import { useCallback, useEffect, useRef, useState } from "react";
import { api, type Role, type Session } from "./api";
import type { CatalogResponse, LearningTarget, PlanResponse } from "./generated/api";
import LearningExecution from "./LearningExecution";

export default function LearningWorkspace({ token, roles, sessions }: { token: string; roles: Role[]; sessions: Session[] }) {
  const [role, setRole] = useState("ai-ml-engineer");
  const [assessment, setAssessment] = useState("");
  const [target, setTarget] = useState("");
  const [minutes, setMinutes] = useState(180);
  const [plans, setPlans] = useState<PlanResponse[]>([]);
  const [current, setCurrent] = useState<PlanResponse | null>(null);
  const [catalog, setCatalog] = useState<CatalogResponse | null>(null);
  const [targets, setTargets] = useState<LearningTarget[]>([]);
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  const [opened, setOpened] = useState(false);
  const [morePlans, setMorePlans] = useState(false);
  const adoptPlan = useCallback((value: PlanResponse) => {
    setCurrent(value);
    setPlans((old) => [value, ...old.filter((p) => p.id !== value.id)]);
  }, []);
  const pending = useRef<{ fingerprint: string; key: string } | null>(null);
  const generation = useRef(0);
  const invalidate = useCallback(() => { generation.current++; }, []);
  useEffect(() => {
    if (!opened) return;
    let valid = true;
    Promise.all([api.learningPlans(token), api.learningCatalog(token), api.learningTargets(token)]).then(([history, data, savedTargets]) => {
      if (!valid) return;
      setPlans(history);
      setMorePlans(history.length === 20);
      setCatalog(data);
      setTargets(savedTargets);
      const requested = new URLSearchParams(location.search).get("plan");
      const saved = history.find((p) => p.id === requested) ?? history[0];
      if (saved) setCurrent(saved);
      const requestedJourney = new URLSearchParams(location.search).get("journey");
      if (requestedJourney) void api.learningJourney(token, requestedJourney).then((value) => {
        if (valid) adoptPlan(value.plan);
      }).catch((error: Error) => { if (valid) setNotice(error.message); });
    }).catch((error: Error) => { if (valid) setNotice(error.message); });
    return () => { valid = false; invalidate(); };
  }, [opened, token, invalidate, adoptPlan]);
  async function generate() {
    const sequence = ++generation.current;
    setBusy(true); setNotice("");
    const body = { role_id: role, assessment_id: assessment || null, target_session_id: target || null, weekly_minutes: minutes };
    const fingerprint = JSON.stringify(body);
    if (pending.current?.fingerprint !== fingerprint) pending.current = { fingerprint, key: crypto.randomUUID() };
    try {
      const result = await api.createLearningPlan(token, { ...body, idempotency_key: pending.current.key });
      if (sequence !== generation.current) return;
      setCurrent(result);
      setPlans((old) => [result, ...old.filter((p) => p.id !== result.id)]);
    } catch (error) { if (sequence === generation.current) setNotice((error as Error).message); }
    finally { if (sequence === generation.current) setBusy(false); }
  }
  const coverage = catalog?.coverage.find((c) => c.role_id === role);
  return <section className="learning-workspace" aria-label="Weekly learning plan">
    <div className="panel-heading"><div><h2>Weekly learning plan</h2><p className="muted">A focused next step from recorded evidence. No readiness score.</p></div><button className="secondary" aria-expanded={opened} disabled={busy} onClick={() => setOpened(!opened)}>{opened ? "Hide plan" : "Open learning plan"}</button></div>
    {opened && <>
      <details className="learning-target-config" open={!current}><summary>Change target or weekly budget</summary>
      <form className="learning-config" onSubmit={(event) => { event.preventDefault(); void generate(); }}>
        <label>Target role<select value={role} disabled={busy} onChange={(e) => { setRole(e.target.value); setTarget(""); }}>
          {roles.map((r) => <option key={r.id} value={r.id}>{r.name}</option>)}
        </select></label>
        <label>Evidence snapshot<select value={assessment} disabled={busy} onChange={(e) => setAssessment(e.target.value)}><option value="">No assessment · diagnostics only</option>{sessions.filter((s) => s.status === "completed").map((s) => <option key={s.id} value={s.id}>{s.display_title} · {new Date(s.created_at).toLocaleDateString()}</option>)}</select></label>
        <label>Target snapshot<select value={target} disabled={busy} onChange={(e) => setTarget(e.target.value)}><option value="">Standard role target</option>{targets.filter((s) => s.role_id === role).map((s) => <option key={s.session_id} value={s.session_id}>{s.label}</option>)}</select></label>
        <label>Minutes this week<input type="number" min={15} max={2400} step={1} required value={minutes} disabled={busy} onChange={(e) => setMinutes(e.target.valueAsNumber)} /></label>
        <button className="primary" disabled={busy || !roles.length}>{busy ? "Preparing plan…" : "Generate weekly plan"}</button>
      </form>
      <p className="muted">Choose a session target only if its JD was explicitly reviewed. {coverage ? `${coverage.covered_topics} of ${coverage.total_topics} topics have reviewed free resources. ` : ""}Unknown prerequisites receive diagnostics; dependent work stays conditional.</p>
      </details>
      {notice && <p role="alert" className="notice">{notice}</p>}
      {plans.length > 0 && <label>Saved plan version<select value={current?.id ?? ""} disabled={busy} onChange={(e) => setCurrent(plans.find((p) => p.id === e.target.value) ?? null)}>{plans.map((p) => <option key={p.id} value={p.id}>{p.target_description} · {p.weekly_minutes} min · {new Date(p.created_at).toLocaleString()}</option>)}</select></label>}
      {current && <div className="learning-plan" aria-live="polite">
        <header className="panel-heading"><h3>{current.target_description}</h3><span>{current.estimated_minutes} / {current.weekly_minutes} min planned</span></header>
        <p className="muted">{current.catalog_version} · {current.policy_version}. Earlier versions stay unchanged.</p>
        <LearningExecution token={token} plan={current} sessions={sessions} onPlan={adoptPlan} />
        <details><summary>Saved recommendation instructions</summary>
        {current.actions.length ? <ol className="learning-actions">{current.actions.map((a) => <li key={a.id}><div className="panel-heading"><h4>{a.title}</h4><span>{a.minutes} min</span></div><p className="muted">{a.reason}</p>{a.resource_url && <a href={a.resource_url} target="_blank" rel="noreferrer">{a.resource_title} · free{a.signup_required ? " · signup required" : ""}</a>}
          <details><summary>Task instructions and evidence</summary><p>{a.instructions}</p>{(a.evidence_ids ?? []).length > 0 && current.assessment_id ? <a className="learning-evidence" href={`/sessions/${current.assessment_id}/report`}>Source assessment · {(a.evidence_ids ?? []).length} evidence references</a> : <small>Uncertainty or preparatory task; no new ability claim.</small>}
          {(a.depends_on ?? []).length > 0 && <small>After: {(a.depends_on ?? []).map((id) => current.actions.find((item) => item.id === id)?.title ?? id).join(", ")}</small>}</details>
        </li>)}</ol> : <p>No complete eligible bundle fits this plan.</p>}
        <details><summary>Unscheduled priorities and conditional work ({current.unmet.length})</summary><ul>{current.unmet.map((u, i) => <li key={`${u.topic_id}-${i}`}><strong>{u.topic_id}</strong>: {u.reason}{(u.prerequisite_path ?? []).length > 0 && <small>{(u.prerequisite_path ?? []).join(" → ")}</small>}</li>)}</ul></details>
        <details><summary>Evidence and planning limitations</summary><ul>{current.limitations.map((text) => <li key={text}>{text}</li>)}</ul>{current.knowledge.filter((k) => (k.limitations ?? []).length).map((k) => <p key={k.topic_id}>{k.topic_id}: {(k.limitations ?? []).join(" ")}</p>)}</details>
        </details>
      </div>}
      {morePlans && <button className="secondary" onClick={() => {
        api.learningPlans(token, plans.length).then((older) => {
          setPlans((old) => [...old, ...older.filter((p) => !old.some((item) => item.id === p.id))]);
          setMorePlans(older.length === 20);
        }).catch((error: Error) => setNotice(error.message));
      }}>Load older plan versions</button>}
    </>}
  </section>;
}
