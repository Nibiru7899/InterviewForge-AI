import { useCallback, useEffect, useRef, useState } from "react";
import { api, type CoachTopic, type Role, type Session } from "./api";
import type { PlanResponse } from "./generated/api";
import CoachBoard, { CoachToolbar } from "./CoachBoard";
import { latestCompleted } from "./coachModel";

const DEFAULT_MINUTES = 240;

type PlanBody = { role_id: string; assessment_id: string | null; target_session_id: string | null; weekly_minutes: number };

/** Adaptive learning coach: picks the role and plan automatically and shows the roadmap at once. */
export default function LearningWorkspace({ token, roles, sessions, onNavigate, onStartInterview }: {
  token: string; roles: Role[]; sessions: Session[]; onNavigate?: (path: string) => void; onStartInterview?: () => void;
}) {
  const [plans, setPlans] = useState<PlanResponse[]>([]);
  const [topics, setTopics] = useState<CoachTopic[]>([]);
  const [current, setCurrent] = useState<PlanResponse | null>(null);
  const [role, setRole] = useState("");
  const [minutes, setMinutes] = useState(DEFAULT_MINUTES);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  const [retry, setRetry] = useState<PlanBody | null>(null);
  const pending = useRef<{ fingerprint: string; key: string } | null>(null);
  const generation = useRef(0);
  const plansRef = useRef<PlanResponse[]>([]);
  const sessionsRef = useRef(sessions);
  sessionsRef.current = sessions;
  const go = onNavigate ?? ((path: string) => location.assign(path));

  const adoptPlan = useCallback((value: PlanResponse) => {
    setCurrent(value);
    setPlans((old) => { const next = [value, ...old.filter((p) => p.id !== value.id)]; plansRef.current = next; return next; });
    setRole(value.role_id);
    setMinutes(value.weekly_minutes);
  }, []);

  /** Same fingerprint reuses the same idempotency key, so a retry after a timeout cannot duplicate a plan. */
  const createPlan = useCallback(async (body: PlanBody) => {
    const sequence = ++generation.current;
    setBusy(true); setNotice(""); setRetry(null);
    const fingerprint = JSON.stringify(body);
    if (pending.current?.fingerprint !== fingerprint) pending.current = { fingerprint, key: crypto.randomUUID() };
    try {
      const result = await api.createLearningPlan(token, { ...body, idempotency_key: pending.current.key });
      if (sequence !== generation.current) return;
      adoptPlan(result);
    } catch (error) {
      if (sequence === generation.current) { setNotice((error as Error).message); setRetry(body); }
    } finally { if (sequence === generation.current) setBusy(false); }
  }, [token, adoptPlan]);

  const choose = useCallback((roleId: string, preferred?: PlanResponse) => {
    setRole(roleId); setNotice(""); setRetry(null);
    const url = new URL(location.href);
    url.searchParams.set("role", roleId);
    history.replaceState(history.state, "", url);
    const plan = preferred ?? plansRef.current.find((p) => p.role_id === roleId);
    if (plan) { generation.current++; setBusy(false); setCurrent(plan); setMinutes(plan.weekly_minutes); return; }
    setCurrent(null);
    const latest = latestCompleted(sessionsRef.current, roleId);
    if (latest) void createPlan({ role_id: roleId, assessment_id: latest.id, target_session_id: null, weekly_minutes: DEFAULT_MINUTES });
  }, [createPlan]);

  useEffect(() => {
    let valid = true;
    setLoading(true);
    Promise.all([api.learningPlans(token), api.learningCoach(token)]).then(async ([history_, catalog]) => {
      if (!valid) return;
      plansRef.current = history_;
      setPlans(history_);
      setTopics(Array.isArray(catalog?.topics) ? catalog.topics : []);
      const params = new URLSearchParams(location.search);
      let requested = history_.find((p) => p.id === params.get("plan"));
      const journeyId = params.get("journey");
      if (!requested && journeyId) {
        try { const view = await api.learningJourney(token, journeyId); requested = view.plan; if (valid) adoptPlan(view.plan); } catch (error) { if (valid) setNotice((error as Error).message); }
      }
      if (!valid) return;
      const known = (id: string | null) => roles.some((r) => r.id === id);
      const wanted = params.get("role");
      const roleId = requested?.role_id ?? (known(wanted) ? wanted : null) ?? latestCompleted(sessionsRef.current)?.role_id ?? history_[0]?.role_id ?? roles[0]?.id;
      setLoading(false);
      if (requested) { setRole(requested.role_id); setCurrent(requested); setMinutes(requested.weekly_minutes); }
      else if (roleId) choose(roleId);
    }).catch((error: Error) => { if (valid) { setNotice(error.message); setLoading(false); } });
    const sequence = generation;
    return () => { valid = false; sequence.current++; };
  // Intentionally once per token: plan choice afterwards is user-driven.
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [token]);

  const latest = latestCompleted(sessions, role);
  const newer = current && latest && !current.target_session_id && current.assessment_id !== latest.id ? { id: latest.id, date: new Date(latest.created_at).toLocaleDateString() } : null;
  const changeMinutes = (value: number) => {
    setMinutes(value);
    if (current) void createPlan({ role_id: current.role_id, assessment_id: current.assessment_id, target_session_id: current.target_session_id, weekly_minutes: value });
  };

  return <section className="coach" aria-label="Learning coach">
    <header className="coach-title-block">
      <p className="coach-kicker">Learning coach</p>
      <h1>Know what to learn next, then prove it.</h1>
      <p className="muted">Your interview shows where you stand. The coach turns each gap into a short path: learn the concept, practise it, then take a new assessment. Only a new assessment changes your estimate.</p>
    </header>
    {notice && <p role="alert" className="notice">{notice}{retry && <> <button type="button" className="text-button" disabled={busy} onClick={() => void createPlan(retry)}>Try again</button></>}</p>}
    {loading ? <div className="coach-skeleton" role="status" aria-label="Loading your coach"><span /><span /><span /></div>
      : current ? <CoachBoard key={role} token={token} plan={current} plans={plans} roles={roles} role={role} onRole={(id) => choose(id)} sessions={sessions}
        minutes={minutes} onMinutes={changeMinutes} topics={topics} onPlan={adoptPlan} onSelectPlan={(p) => { setCurrent(p); setMinutes(p.weekly_minutes); }}
        onNavigate={go} newer={newer} onUseNewer={() => void createPlan({ role_id: current.role_id, assessment_id: latest!.id, target_session_id: null, weekly_minutes: current.weekly_minutes })} planBusy={busy} />
      : <>
        <CoachToolbar roles={roles} role={role} onRole={(id) => choose(id)} minutes={minutes} onMinutes={setMinutes} busy={busy} />
        {busy ? <div className="coach-skeleton" role="status" aria-label="Building your plan"><span /><span /><span /></div>
          : <div className="coach-empty-card">
            <h2>Take an interview to see where you stand</h2>
            <p className="muted">The coach builds your path from interview evidence. You have no completed interview for this role yet, so nothing is claimed about your skills.</p>
            <div className="coach-step-actions">
              {onStartInterview && <button type="button" className="primary" onClick={onStartInterview}>Start an interview</button>}
              {role && <button type="button" className="secondary" disabled={busy} onClick={() => void createPlan({ role_id: role, assessment_id: null, target_session_id: null, weekly_minutes: minutes })}>Build a starter path from short checkpoints</button>}
            </div>
          </div>}
      </>}
  </section>;
}
