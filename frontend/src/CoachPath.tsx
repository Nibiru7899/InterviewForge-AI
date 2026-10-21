import { useEffect, useState } from "react";
import { primaryAction, type StepActions } from "./coachActions";
import { STAGES, pathProgress, type InterviewGap, type SkillState, type Step, type StepUi, type TopicIndex, type TopicPath, topicFull, topicName } from "./coachModel";
import { StateChip } from "./CoachSkillMap";
import type { TaskView } from "./generated/api";

const UI_LABEL: Record<StepUi, string> = { done: "Done", skipped: "Skipped", active: "In progress", ready: "Ready", locked: "Locked", blocked: "Blocked", preview: "Preview", superseded: "Replaced" };
const UI_GLYPH: Record<StepUi, string> = { done: "✓", skipped: "–", active: "▶", ready: "●", locked: "◌", blocked: "!", preview: "○", superseded: "–" };

function StepNotes({ task, record, busy }: { task: TaskView; record: StepActions["record"]; busy: boolean }) {
  const [notes, setNotes] = useState("");
  const [minutes, setMinutes] = useState(task.spent_minutes);
  useEffect(() => { setMinutes(task.spent_minutes); }, [task.spent_minutes]);
  return <details className="coach-notes"><summary>Notes and time</summary>
    <p className="muted">{task.spent_minutes} min recorded · {task.reserved_minutes} min reserved. External study is self-reported.</p>
    <label>Reflection for {task.action.title}<textarea rows={3} value={notes} maxLength={10000} onChange={(e) => setNotes(e.target.value)} /></label>
    <button type="button" className="secondary" disabled={busy || !notes.trim()} onClick={() => { record(task, "reflection", undefined, notes); setNotes(""); }}>Save reflection</button>
    <label>Total minutes spent on {task.action.title}<input type="number" min={0} max={2400} value={Number.isFinite(minutes) ? minutes : ""} onChange={(e) => setMinutes(e.target.valueAsNumber)} /></label>
    <button type="button" className="secondary" disabled={busy || !Number.isFinite(minutes) || minutes < 0 || minutes > 2400} onClick={() => record(task, "time_correction", minutes)}>Correct recorded time</button>
  </details>;
}

function StepCard({ step, actions, titles }: { step: Step; actions: StepActions; titles: Map<string, string> }) {
  const { action, task, ui } = step;
  const assessment = action.kind === "diagnostic" || action.kind === "planned_reassessment";
  const { busy, record } = actions;
  const prerequisites = (action.depends_on ?? []).map((id) => titles.get(id) ?? id);
  const doFirst = (ui === "locked" || ui === "preview") && prerequisites.length > 0;
  const sessionOpen = Boolean(task?.session_id) && task?.session_status !== "completed";
  const primary = primaryAction(step, actions);
  return <li className={`coach-step ui-${ui}`} data-stage={step.stage}>
    <div className="coach-step-head">
      <span className="coach-step-stage">{STAGES.find((s) => s.key === step.stage)?.label}</span>
      <h4>{action.title}</h4>
      <span className={`coach-step-state ui-${ui}`}><span aria-hidden="true">{UI_GLYPH[ui]}</span>{UI_LABEL[ui]}</span>
    </div>
    <p className="coach-step-meta muted">{action.minutes} min · {action.reason}</p>
    {doFirst && <p className="coach-first"><strong>Do this first:</strong> {prerequisites.join(", ")}</p>}
    {ui === "blocked" && task?.blocked_reason && <p className="coach-first" role="note"><strong>Blocked:</strong> {task.blocked_reason}</p>}
    {assessment && ui !== "done" && <p className="coach-step-note muted">{action.kind === "diagnostic" ? "A short interview on this topic. It adds evidence; it never counts missing evidence against you." : "A brand-new question on this topic, not a repeat. Only this can change your estimate."}</p>}
    {task && ui !== "preview" && <div className="coach-step-actions">
      {primary && <button type="button" className="primary" disabled={busy || (primary.needsEligible && !task.eligible)} onClick={primary.run}>{primary.label}</button>}
      {action.resource_url && ui !== "locked" && <a className="button secondary coach-resource" href={action.resource_url} target="_blank" rel="noreferrer" onClick={() => { if (task && ui !== "done") record(task, "resource_opened"); }}>Open resource · free{action.signup_required ? " · signup required" : ""}</a>}
      {!assessment && ui === "ready" && <button type="button" className="secondary" disabled={busy} onClick={() => record(task, "completed")}>Mark done (self-reported)</button>}
      {(ui === "ready" || ui === "active") && !sessionOpen && <button type="button" className="text-button" disabled={busy || !task.eligible} onClick={() => record(task, "skipped")}>Skip</button>}
      {task.session_status === "completed" && <a href={`/sessions/${task.session_id}/report`}>Review evidence and feedback</a>}
    </div>}
    {!task && action.resource_url && <div className="coach-step-actions"><a className="button secondary coach-resource" href={action.resource_url} target="_blank" rel="noreferrer">Preview resource · free{action.signup_required ? " · signup required" : ""}</a></div>}
    {task && task.assessment_outcome && <p className="coach-step-note">New evidence: {task.assessment_outcome.replaceAll("_", " ")}. This describes recorded evidence, not a measured learning gain.</p>}
    <details className="coach-notes"><summary>How to do this</summary><p>{action.instructions}</p></details>
    {task && ui !== "superseded" && <StepNotes task={task} record={record} busy={busy} />}
  </li>;
}

function Stager({ steps }: { steps: Step[] }) {
  return <ol className="coach-stages" aria-label="Stages for this topic">{STAGES.map((stage) => {
    const items = steps.filter((s) => s.stage === stage.key && s.ui !== "skipped");
    const state = !items.length ? "none" : items.every((s) => s.ui === "done") ? "done" : items.some((s) => s.ui === "active" || s.ui === "ready") ? "now" : "next";
    return <li key={stage.key} className={`stage-${state}`} title={stage.blurb}><span aria-hidden="true">{state === "done" ? "✓" : state === "none" ? "–" : state === "now" ? "●" : "○"}</span>{stage.label}<span className="sr-only"> {state === "none" ? "not needed" : state === "done" ? "complete" : state === "now" ? "current" : "upcoming"}</span></li>;
  })}</ol>;
}

export default function CoachPath({ paths, knowledge, index, gaps, competencyOf, actions, titles, previewing, onStart, starting, unmet, nextWeekLabel }: {
  paths: TopicPath[]; knowledge: Map<string, SkillState>; index: TopicIndex; gaps: Map<string, InterviewGap>; competencyOf: (id: string) => string;
  actions: StepActions; titles: Map<string, string>; previewing: boolean; onStart: () => void; starting: boolean;
  unmet: { topic_id: string; reason: string; prerequisite_path?: string[] }[]; nextWeekLabel: string;
}) {
  return <section className="coach-section" aria-labelledby="coach-path-title">
    <div className="coach-section-head"><div><h2 id="coach-path-title">Your path this week</h2><p className="muted">Learn the exact concept, practise it, then prove it with a new question. Each stage unlocks the next.</p></div></div>
    {previewing && <div className="coach-preview" role="status"><div><strong>This is a preview of your week.</strong> Start it to track time, unlock steps and take checkpoints.</div><button type="button" className="primary" disabled={starting} onClick={onStart}>{starting ? "Starting…" : "Start this week"}</button></div>}
    {paths.length === 0 ? <p className="coach-empty">No complete step fits this week yet. See what is waiting below.</p> : <ol className="coach-timeline">{paths.map((path, i) => {
      const state = knowledge.get(path.topicId) ?? "not_assessed";
      const progress = pathProgress(path);
      const finished = progress.total > 0 && progress.done === progress.total;
      const gap = state === "supported_weakness" ? gaps.get(competencyOf(path.topicId)) : undefined;
      const compact = path.steps.every((s) => s.stage === "check");
      return <li key={path.topicId} id={`path-${path.topicId.replaceAll(".", "-")}`} className={`coach-node${finished ? " is-finished" : ""}${compact ? " is-compact" : ""}`} style={{ "--i": i } as React.CSSProperties}>
        <span className="coach-marker" aria-hidden="true">{finished ? "✓" : i + 1}</span>
        <div className="coach-node-card">
          <header><div><h3>{topicFull(path.topicId, index)}</h3><p className="muted">{progress.done} of {progress.total} steps done</p></div><StateChip state={state} /></header>
          {!compact && <p className="coach-story">{state === "supported_weakness" ? <>You struggled with <strong>{topicName(path.topicId, index)}</strong>{gap?.detected[0] ? <>: {gap.detected[0]}</> : null}. Learn it, practise it, then take a new assessment.</> : state === "demonstrated" ? <>You showed this already. This step stretches it further.</> : <>We have not tested <strong>{topicName(path.topicId, index)}</strong> yet. A short checkpoint shows where you stand.</>}</p>}
          {!compact && <Stager steps={path.steps} />}
          <ol className="coach-steps">{path.steps.map((step) => <StepCard key={step.id} step={step} actions={actions} titles={titles} />)}</ol>
        </div>
      </li>;
    })}</ol>}
    {unmet.length > 0 && <div className="coach-next-week"><h3>{nextWeekLabel}</h3><p className="muted">These matter, but they do not fit this week or need a prerequisite checked first.</p>
      <ul>{unmet.map((u, i) => <li key={`${u.topic_id}-${i}`}><strong>{topicFull(u.topic_id, index)}</strong><span className="muted"> · {u.reason}</span>{(u.prerequisite_path ?? []).length > 0 && <small>Start with: {(u.prerequisite_path ?? []).map((id) => topicName(id, index)).join(" → ")}</small>}</li>)}</ul></div>}
  </section>;
}
