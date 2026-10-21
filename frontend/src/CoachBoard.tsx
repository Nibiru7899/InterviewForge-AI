import { useEffect, useMemo, useState } from "react";
import { api, type CoachTopic, type Role, type Session } from "./api";
import type { Knowledge, PlanResponse } from "./generated/api";
import { useLearningJourney } from "./useLearningJourney";
import CoachPath from "./CoachPath";
import { primaryAction, type StepActions } from "./coachActions";
import CoachProof from "./CoachProof";
import CoachSkillMap, { Legend, ProgressRing } from "./CoachSkillMap";
import {
  TIME_CHOICES, buildPaths, buildProof, buildSteps, countStates, gapsByCompetency, groupSkills, headline, hoursLabel,
  indexTopics, nextStep, topicName, type InterviewGap, type TopicIndex,
} from "./coachModel";

export function CoachToolbar({ roles, role, onRole, minutes, onMinutes, busy, confirm }: {
  roles: Role[]; role: string; onRole: (id: string) => void; minutes: number; onMinutes: (m: number) => void; busy: boolean;
  confirm?: { minutes: number; onYes: () => void; onNo: () => void } | null;
}) {
  const choices = [...new Set<number>([...TIME_CHOICES, minutes])].sort((a, b) => a - b);
  return <div className="coach-toolbar">
    <div className="coach-control"><span className="coach-control-label" id="coach-role-label">Target role</span>
      <div className="coach-chips" role="group" aria-labelledby="coach-role-label">{roles.map((r) => <button key={r.id} type="button" className="coach-chip-button" aria-pressed={r.id === role} disabled={busy} onClick={() => onRole(r.id)}>{r.name}</button>)}</div></div>
    <div className="coach-control"><span className="coach-control-label" id="coach-time-label">Study time per week</span>
      <div className="coach-chips" role="group" aria-labelledby="coach-time-label">{choices.map((m) => <button key={m} type="button" className="coach-chip-button" aria-pressed={m === minutes} disabled={busy} onClick={() => onMinutes(m)}>{hoursLabel(m)}</button>)}</div></div>
    {confirm && <div className="coach-confirm" role="alertdialog" aria-label="Change weekly study time"><p>Switch to {hoursLabel(confirm.minutes)} per week? This creates a new plan version. Your recorded activity stays saved with the earlier one.</p>
      <div className="coach-step-actions"><button type="button" className="primary" onClick={confirm.onYes}>Switch to {hoursLabel(confirm.minutes)}</button><button type="button" className="secondary" onClick={confirm.onNo}>Keep current plan</button></div></div>}
  </div>;
}

export default function CoachBoard({ token, plan, plans, roles, role, onRole, sessions, minutes, onMinutes, topics, onPlan, onSelectPlan, onNavigate, newer, onUseNewer, planBusy }: {
  token: string; plan: PlanResponse; plans: PlanResponse[]; roles: Role[]; role: string; onRole: (id: string) => void; sessions: Session[];
  minutes: number; onMinutes: (m: number) => void; topics: CoachTopic[]; onPlan: (p: PlanResponse) => void; onSelectPlan: (p: PlanResponse) => void; onNavigate: (path: string) => void;
  newer: { id: string; date: string } | null; onUseNewer: () => void; planBusy: boolean;
}) {
  const jr = useLearningJourney(token, plan, onPlan);
  const { journey } = jr;
  const index: TopicIndex = useMemo(() => indexTopics(topics), [topics]);
  const [gaps, setGaps] = useState<Map<string, InterviewGap>>(new Map());
  const [rootKnowledge, setRootKnowledge] = useState<Knowledge[] | null>(null);
  const [pendingMinutes, setPendingMinutes] = useState<number | null>(null);
  const [attach, setAttach] = useState("");
  const shown = journey && journey.plan.id === plan.id ? journey.plan : plan;
  const historical = Boolean(journey && journey.plan.id !== plan.id);
  const live = journey && !historical ? journey : null;

  useEffect(() => {
    let valid = true;
    setGaps(new Map());
    if (plan.assessment_id) api.report(token, plan.assessment_id).then((r) => { if (valid) setGaps(gapsByCompetency(r.skill_gaps)); }).catch(() => {});
    return () => { valid = false; };
  }, [token, plan.assessment_id]);

  const rootId = journey?.root_plan_id;
  useEffect(() => {
    let valid = true;
    setRootKnowledge(null);
    if (!rootId) return;
    const known = plans.find((p) => p.id === rootId);
    if (known) setRootKnowledge(known.knowledge);
    else api.learningPlan(token, rootId).then((p) => { if (valid) setRootKnowledge(p.knowledge); }).catch(() => {});
    return () => { valid = false; };
  }, [token, rootId, plans]);

  const knowledge: Knowledge[] = useMemo(() => {
    const seen = new Set(shown.knowledge.map((k) => k.topic_id));
    const extra: Knowledge[] = topics.filter((t) => t.role_id === plan.role_id && !seen.has(t.id)).map((t) => ({ topic_id: t.id, state: "not_assessed", source_status: "catalog" }));
    return [...shown.knowledge, ...extra];
  }, [shown.knowledge, topics, plan.role_id]);
  const counts = useMemo(() => countStates(knowledge), [knowledge]);
  const groups = useMemo(() => groupSkills(knowledge, index), [knowledge, index]);
  const stateByTopic = useMemo(() => new Map(knowledge.map((k) => [k.topic_id, k.state])), [knowledge]);
  const steps = useMemo(() => buildSteps(shown, live), [shown, live]);
  const paths = useMemo(() => buildPaths(steps), [steps]);
  const titles = useMemo(() => new Map(steps.map((s) => [s.action.id, s.action.title])), [steps]);
  const proof = useMemo(() => buildProof(live, rootKnowledge), [live, rootKnowledge]);
  const competencyOf = (id: string) => index.get(id)?.competency_id ?? "";
  const next = live ? nextStep(steps) : null;
  const weakness = groups.flatMap((g) => g.items).find((i) => i.state === "supported_weakness");
  const weaknessGap = weakness ? gaps.get(competencyOf(weakness.id)) : undefined;

  async function runAssess(task: Parameters<StepActions["assess"]>[0]) {
    const result = await jr.assess(task);
    const started = result?.tasks.find((t) => t.id === task.id);
    if (started?.session_id && started.session_status !== "completed") onNavigate(`/sessions/${started.session_id}`);
  }
  const actions: StepActions = {
    busy: jr.busy || planBusy,
    record: (task, kind, mins, notes) => { void jr.record(task, kind, mins, notes); },
    assess: (task) => { void runAssess(task); },
    open: (sessionId) => onNavigate(`/sessions/${sessionId}`),
  };
  const nextAction = next ? primaryAction(next, actions) : null;
  const minutesLeft = live ? `${live.remaining_minutes} min left this week` : `${shown.estimated_minutes} of ${shown.weekly_minutes} min planned`;
  const reportHref = plan.assessment_id ? `/sessions/${plan.assessment_id}/report` : null;

  return <div className="coach-board" aria-live="polite">
    <CoachToolbar roles={roles} role={role} onRole={onRole} minutes={minutes} busy={jr.busy || planBusy}
      onMinutes={(m) => { if (m === minutes) return; if (journey && journey.spent_minutes > 0) setPendingMinutes(m); else onMinutes(m); }}
      confirm={pendingMinutes ? { minutes: pendingMinutes, onYes: () => { onMinutes(pendingMinutes); setPendingMinutes(null); }, onNo: () => setPendingMinutes(null) } : null} />
    {jr.notice && <p role="alert" className="notice">{jr.notice}</p>}
    {historical && journey && <p className="coach-banner" role="status">This is an earlier recommendation. <button type="button" className="text-button" onClick={() => onPlan(journey.plan)}>View your current journey plan</button></p>}
    {newer && !journey && <p className="coach-banner" role="status">You have a newer completed interview ({newer.date}). <button type="button" className="text-button" disabled={planBusy} onClick={onUseNewer}>Update my plan from it</button></p>}

    <section className="coach-hero" aria-label="Your learning summary">
      <div className="coach-hero-ring"><ProgressRing counts={counts} /><div><p className="coach-kicker">Where you stand</p><h2 className="coach-headline">{headline(counts)}</h2><Legend counts={counts} /></div></div>
      <div className="coach-next" aria-label="Your next step">
        <p className="coach-kicker">Your next step</p>
        {weakness && <p className="coach-narrative">You struggled with <strong>{weakness.name}</strong>{weaknessGap?.detected[0] ? <>: {weaknessGap.detected[0]}</> : null}.</p>}
        {next ? <>
          {weakness && next.action.topic_id !== weakness.id && <p className="muted coach-why-first">Start here: it comes before {weakness.name} in your path.</p>}
          <h2 className="coach-next-title">{next.action.title}</h2>
          <p className="muted">{next.action.minutes} min · {next.action.reason}</p>
          {nextAction && <button type="button" className="primary" disabled={actions.busy || (nextAction.needsEligible && !next.task?.eligible)} onClick={nextAction.run}>{nextAction.label}</button>}
        </> : !jr.loaded ? <p role="status" className="muted">Loading your path…</p>
          : !live ? <>
            {weakness && paths[0] && paths[0].topicId !== weakness.id && <p className="muted coach-why-first">Start here: it comes before {weakness.name} in your path.</p>}
            <h2 className="coach-next-title">{paths[0] ? `Start with ${topicName(paths[0].topicId, index)}` : "Your week is ready"}</h2>
            <p className="muted">{minutesLeft}. Start this week to unlock your first step.</p>
            {!historical && <button type="button" className="primary" disabled={jr.busy} onClick={() => void jr.activate()}>{jr.busy ? "Starting…" : "Start this week"}</button>}
          </> : <><h2 className="coach-next-title">Nothing left to do this week</h2><p className="muted">{live.remaining_minutes > 0 ? "Reassess a studied topic, or review what is waiting for next week." : "You have used this week's time. Start a new week when you are ready."}</p></>}
        <p className="coach-time muted">{minutesLeft}{live && live.overrun_minutes > 0 ? ` · over by ${live.overrun_minutes} min (your activity is kept)` : ""}</p>
        {live && live.pending_replans > 0 && <p role="status" className="muted">Updating your path from new evidence…</p>}
      </div>
    </section>

    <CoachSkillMap groups={groups} counts={counts} reportHref={reportHref} gaps={gaps} competencyOf={competencyOf} pathTopics={new Set(paths.map((p) => p.topicId))} />
    {jr.loaded ? <CoachPath paths={paths} knowledge={stateByTopic} index={index} gaps={gaps} competencyOf={competencyOf} actions={actions} titles={titles}
      previewing={!live && !historical} onStart={() => void jr.activate()} starting={jr.busy} unmet={shown.unmet} nextWeekLabel="Waiting for next week" /> : <p role="status" className="muted">Loading your path…</p>}
    <CoachProof rows={proof} index={index} />

    <details className="coach-section coach-tools"><summary>Plan details and tools</summary>
      {live ? <div className="coach-tools-body">
        <div className="coach-step-actions"><button type="button" className="secondary" disabled={jr.busy} onClick={() => void jr.refresh()}>Refresh activity</button><button type="button" className="secondary" disabled={jr.busy || live.reserved_minutes > 0} onClick={() => void jr.activate(true)}>Start new week</button></div>
        <p className="muted">{live.spent_minutes} min recorded · {live.reserved_minutes} min reserved · {live.remaining_minutes} min available.</p>
        <details><summary>Why this plan changed</summary><p>{live.changes.trigger_session_id ? `Triggered by assessment ${String(live.changes.trigger_session_id)}.` : "Activated for this study week."}</p>{Object.entries(live.changes).filter(([name, value]) => Array.isArray(value) && value.length > 0 && name !== "unmet").map(([name, value]) => <p key={name}><strong>{name.replaceAll("_", " ")}</strong>: {(value as string[]).map((id) => topicName(id.split(":")[0], index)).join(", ")}</p>)}</details>
        <details><summary>Attach another completed assessment</summary><p className="muted">Only an explicit attachment adds an unrelated report to this journey.</p>
          <label>Assessment to attach<select value={attach} onChange={(e) => setAttach(e.target.value)}><option value="">Select a completed assessment</option>{sessions.filter((s) => s.status === "completed" && s.role_id === plan.role_id).map((s) => <option key={s.id} value={s.id}>{s.display_title} · {new Date(s.created_at).toLocaleDateString()}</option>)}</select></label>
          <button type="button" className="secondary" disabled={jr.busy || !attach} onClick={() => void jr.attachAssessment(attach)}>Attach assessment</button></details>
        <details onToggle={(event) => { if (event.currentTarget.open) void jr.loadActivity(); }}><summary>Activity history</summary>
          <ol className="coach-history">{jr.history.map((a) => <li key={a.id}>{a.kind.replaceAll("_", " ")} · {a.minutes_delta >= 0 ? "+" : ""}{a.minutes_delta} min · {new Date(a.created_at).toLocaleString()}{a.notes && <p>{a.notes}</p>}{a.reference_id && a.kind.startsWith("assessment_") && <a href={`/sessions/${a.reference_id}${a.kind === "assessment_completed" || a.kind === "assessment_attached" ? "/report" : ""}`}>Review linked assessment</a>}</li>)}</ol>
          {jr.history.length > 0 && jr.history.length % 30 === 0 && <button type="button" className="secondary" onClick={() => void jr.loadActivity(true)}>Load older activity</button>}</details>
      </div> : null}
      <details><summary>Evidence and planning limitations</summary><p className="muted">{shown.catalog_version} · {shown.policy_version}. Earlier plan versions stay unchanged.</p><ul>{shown.limitations.map((text) => <li key={text}>{text}</li>)}</ul>{shown.knowledge.filter((k) => (k.limitations ?? []).length).map((k) => <p key={k.topic_id}>{topicName(k.topic_id, index)}: {(k.limitations ?? []).join(" ")}</p>)}</details>
      {plans.length > 1 && <label className="coach-versions">Saved plan version<select value={plan.id} onChange={(e) => { const next = plans.find((p) => p.id === e.target.value); if (next) onSelectPlan(next); }}>{plans.filter((p) => p.role_id === plan.role_id).map((p) => <option key={p.id} value={p.id}>{p.target_description} · {hoursLabel(p.weekly_minutes)}/week · {new Date(p.created_at).toLocaleString()}</option>)}</select></label>}
    </details>
  </div>;
}
