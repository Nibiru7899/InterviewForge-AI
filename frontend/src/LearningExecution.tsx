import { useCallback, useEffect, useRef, useState } from "react";
import { api, type Session } from "./api";
import type { ActivityRequest, ActivityView, JourneyView, PlanResponse, TaskView } from "./generated/api";

type Kind = ActivityRequest["kind"];

function TaskControls({ task, busy, record, assess }: { task: TaskView; busy: boolean;
  record: (task: TaskView, kind: Kind, minutes?: number, notes?: string) => void;
  assess: (task: TaskView) => void }) {
  const [notes, setNotes] = useState("");
  const [minutes, setMinutes] = useState(task.spent_minutes);
  useEffect(() => { setMinutes(task.spent_minutes); }, [task.spent_minutes]);
  const assessment = ["diagnostic", "planned_reassessment"].includes(task.action.kind);
  const active = task.session_id && task.session_status !== "completed";
  const done = ["completed_as_activity", "awaiting_assessment", "assessed", "skipped"].includes(task.state);
  return <li className="learning-execution-task">
    <div className="panel-heading"><h4>{task.action.title}</h4><span className="status">{task.state.replaceAll("_", " ")}</span></div>
    <p className="muted">{task.action.reason} · {task.action.minutes} min estimated</p>
    {(task.source_session_ids ?? []).map((id) => <a className="learning-evidence" key={id} href={`/sessions/${id}/report`}>Review source assessment</a>)}
    {task.assessment_outcome && <p>Assessment evidence: {task.assessment_outcome.replaceAll("_", " ")}. This describes recorded evidence, not a measured learning gain.</p>}
    <div className="live-actions">
      {active ? <a className="button secondary" href={`/sessions/${task.session_id}`}>Resume assessment</a> : assessment ? <button className="primary" disabled={busy || !task.eligible} onClick={() => assess(task)}>{task.action.kind === "diagnostic" ? "Start diagnostic" : "Reassess"}</button> : !done && <button className="primary" disabled={busy || !task.eligible} onClick={() => record(task, "began")}>{["exercise", "advanced"].includes(task.action.kind) ? "Begin exercise" : "Begin study"}</button>}
      {task.action.resource_url && <a href={task.action.resource_url} target="_blank" rel="noreferrer" onClick={() => record(task, "resource_opened")}>Open resource · free</a>}
      {!assessment && !done && <button className="secondary" disabled={busy} onClick={() => record(task, "completed")}>Record self-reported completion</button>}
      {!active && !done && <button className="text-button" disabled={busy || !task.eligible} onClick={() => record(task, "skipped")}>Skip</button>}
      {task.session_status === "completed" && <a href={`/sessions/${task.session_id}/report`}>Review evidence and feedback</a>}
    </div>
    {task.blocked_reason && <p className="muted">{task.blocked_reason}</p>}
    <details><summary>Instructions, reflection and time</summary><p>{task.action.instructions}</p>
      <p className="muted">{task.spent_minutes} min recorded · {task.reserved_minutes} min reserved. External study completion is self-reported.</p>
      <label>Reflection for {task.action.title}<textarea rows={3} value={notes} maxLength={10000} onChange={(e) => setNotes(e.target.value)} /></label>
      <button className="secondary" disabled={busy || !notes.trim()} onClick={() => record(task, "reflection", undefined, notes)}>Save reflection</button>
      <label>Total minutes spent on {task.action.title}<input type="number" min={0} max={2400} value={minutes} onChange={(e) => setMinutes(e.target.valueAsNumber)} /></label>
      <button className="secondary" disabled={busy || !Number.isFinite(minutes) || minutes < 0 || minutes > 2400} onClick={() => record(task, "time_correction", minutes)}>Correct recorded time</button>
    </details>
  </li>;
}

export default function LearningExecution({ token, plan, sessions, onPlan }: {
  token: string; plan: PlanResponse; sessions: Session[]; onPlan: (p: PlanResponse) => void;
}) {
  const [journey, setJourney] = useState<JourneyView | null>(null);
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  const [history, setHistory] = useState<ActivityView[]>([]);
  const [attach, setAttach] = useState("");
  const keys = useRef(new Map<string, string>());
  const alive = useRef(true);
  const generation = useRef(0);
  const polls = useRef(0);
  const key = (body: object) => { const id = JSON.stringify(body); if (!keys.current.has(id)) keys.current.set(id, crypto.randomUUID()); return keys.current.get(id)!; };
  const adopt = useCallback((value: JourneyView) => {
    setJourney(value);
    onPlan(value.plan);
  }, [onPlan]);
  useEffect(() => {
    alive.current = true;
    generation.current++;
    setBusy(false);
    let valid = true;
    api.learningJourneys(token, plan.id).then((values) => {
      if (valid) setJourney(values.find((j) => j.plan_history.includes(plan.id)) ?? null);
    }).catch((error: Error) => { if (valid) setNotice(error.message); });
    return () => { valid = false; alive.current = false; };
  }, [token, plan.id]);
  useEffect(() => {
    if (!journey?.pending_replans || polls.current >= 5) return;
    const timer = setTimeout(() => {
      polls.current++;
      api.learningJourney(token, journey.id).then((value) => { if (alive.current) adopt(value); })
        .catch((error: Error) => { if (alive.current) setNotice(error.message); });
    }, 1500);
    return () => clearTimeout(timer);
  }, [journey, token, adopt]);
  async function perform(run: () => Promise<JourneyView>) {
    const currentGeneration = generation.current;
    setBusy(true); setNotice("");
    try { const result = await run(); if (alive.current && currentGeneration === generation.current) adopt(result); }
    catch (error) { if (alive.current && currentGeneration === generation.current) setNotice((error as Error).message); }
    finally { if (alive.current && currentGeneration === generation.current) setBusy(false); }
  }
  async function activate(newWeek = false) {
    const body = { plan: plan.id, new_week: newWeek };
    await perform(() => api.activateLearning(token, plan.id, { new_week: newWeek, idempotency_key: key(body) }));
  }
  function record(task: TaskView, kind: Kind, minutes?: number, notes = "") {
    const body = { task: task.id, kind, minutes, notes, expected_revision: task.revision };
    void perform(() => api.recordLearning(token, task.id, { kind, minutes, notes,
      expected_revision: task.revision, idempotency_key: key(body) }));
  }
  async function assess(task: TaskView) {
    const body = { task: task.id, expected_revision: task.revision, purpose: "assessment" };
    await perform(() => api.assessLearning(token, task.id, { expected_revision: task.revision, idempotency_key: key(body) }));
  }
  async function loadActivity(more = false) {
    if (!journey) return;
    try { const rows = await api.learningActivity(token, journey.id, more ? history.length : 0); if (alive.current) setHistory(more ? [...history, ...rows] : rows); }
    catch (error) { setNotice((error as Error).message); }
  }
  return <section className="learning-execution" aria-label="Learning activity">
    {notice && <p role="alert" className="notice">{notice}</p>}
    {!journey ? <div className="live-actions"><button disabled={busy} onClick={() => void activate()}>Activate this plan</button><small>Study activity and assessment evidence stay separate.</small></div> : journey.plan.id !== plan.id ? <p>This is a historical recommendation. <button className="text-button" onClick={() => onPlan(journey.plan)}>View current journey plan</button></p> : <>
      <div className="panel-heading"><h3>This study week</h3><span>{journey.remaining_minutes} min available · {journey.spent_minutes} recorded · {journey.reserved_minutes} reserved</span></div>
      {journey.overrun_minutes > 0 && <p role="status">Recorded time exceeds this week's budget by {journey.overrun_minutes} minutes. Your activity is retained.</p>}
      <div className="live-actions"><button className="secondary" disabled={busy} onClick={() => void perform(() => api.learningJourney(token, journey.id))}>Refresh activity</button><button className="secondary" disabled={busy || journey.reserved_minutes > 0} onClick={() => void activate(true)}>Start new week</button></div>
      {journey.pending_replans > 0 && <p role="status">Updating the learning path from accepted evidence. Refresh activity if this remains pending.</p>}
      <ol className="learning-actions">{journey.tasks.map((task) => <TaskControls key={task.id} task={task} busy={busy} record={record} assess={(value) => void assess(value)} />)}</ol>
      <details><summary>Why this plan changed</summary><p>{journey.changes.trigger_session_id ? `Triggered by assessment ${String(journey.changes.trigger_session_id)}.` : "Activated for this study week."}</p>{Object.entries(journey.changes).filter(([name, value]) => Array.isArray(value) && value.length > 0 && name !== "unmet").map(([name, value]) => <p key={name}><strong>{name.replaceAll("_", " ")}</strong>: {(value as string[]).join(", ")}</p>)}</details>
      <details><summary>Attach another completed assessment</summary><p>Only an explicit attachment adds an unrelated report to this journey.</p><label>Assessment to attach<select value={attach} onChange={(e) => setAttach(e.target.value)}><option value="">Select a completed assessment</option>{sessions.filter((s) => s.status === "completed" && s.role_id === plan.role_id).map((s) => <option key={s.id} value={s.id}>{s.display_title} · {new Date(s.created_at).toLocaleDateString()}</option>)}</select></label><button className="secondary" disabled={busy || !attach} onClick={() => void perform(() => api.attachLearningAssessment(token, journey.id, {session_id: attach, idempotency_key: key({ journey: journey.id, attach })}))}>Attach assessment</button></details>
      <details onToggle={(event) => { if (event.currentTarget.open) void loadActivity(); }}><summary>Activity history</summary><ol>{history.map((a) => <li key={a.id}>{a.kind.replaceAll("_", " ")} · {a.minutes_delta >= 0 ? "+" : ""}{a.minutes_delta} min · {new Date(a.created_at).toLocaleString()}{a.notes && <p>{a.notes}</p>}{a.reference_id && a.kind.startsWith("assessment_") && <a href={`/sessions/${a.reference_id}${a.kind === "assessment_completed" || a.kind === "assessment_attached" ? "/report" : ""}`}>Review linked assessment</a>}</li>)}</ol>{history.length > 0 && history.length % 30 === 0 && <button className="secondary" onClick={() => void loadActivity(true)}>Load older activity</button>}</details>
    </>}
  </section>;
}

export function LearningReturnLink({ token, sessionId }: { token: string; sessionId: string }) {
  const [journey, setJourney] = useState("");
  useEffect(() => { let valid = true; api.learningOrigin(token, sessionId).then((origin) => { if (valid) setJourney(origin?.journey_id ?? ""); }).catch(() => {}); return () => { valid = false; }; }, [token, sessionId]);
  return journey ? <a className="learning-return" href={`/progress?journey=${journey}`}>Return to your learning journey</a> : null;
}
