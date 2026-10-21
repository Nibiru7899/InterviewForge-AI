import type { CoachTopic } from "./api";
import type { JourneyView, Knowledge, LearningAction, PlanResponse, TaskView } from "./generated/api";

export type SkillState = Knowledge["state"];
export type Tone = "good" | "work" | "idle" | "mixed" | "off";

/** Every state has a text label and a glyph so meaning never depends on colour alone. */
export const STATE_META: Record<SkillState, { label: string; tone: Tone; glyph: string; hint: string }> = {
  demonstrated: { label: "Demonstrated", tone: "good", glyph: "✓", hint: "Your interview answers gave direct evidence for this topic." },
  supported_weakness: { label: "Needs work", tone: "work", glyph: "↗", hint: "Evidence from your interview supports a gap here." },
  insufficient_evidence: { label: "Not yet tested", tone: "idle", glyph: "○", hint: "Not enough evidence either way. This is not a mistake." },
  not_assessed: { label: "Not yet tested", tone: "idle", glyph: "○", hint: "Not asked yet. This is not a mistake." },
  contradictory: { label: "Mixed evidence", tone: "mixed", glyph: "◐", hint: "Your answers pointed in different directions; a fresh check will settle it." },
  evaluation_unavailable: { label: "Evaluation unavailable", tone: "off", glyph: "–", hint: "The answer could not be evaluated, so nothing is claimed either way." },
};

export const TIME_CHOICES = [120, 240, 360, 600] as const;

export function hoursLabel(minutes: number): string {
  const hours = minutes / 60;
  return Number.isInteger(hours) ? `${hours}h` : `${hours.toFixed(1)}h`;
}

const titleCase = (value: string) => value.split("-").map((w) => (w.length <= 3 && /^(ml|ai|llm|api|sql|ci|cd|gpu)$/i.test(w) ? w.toUpperCase() : w.charAt(0).toUpperCase() + w.slice(1))).join(" ");

/** Fallback when the catalog label is unavailable: ml.python.arrays -> Python · Arrays. */
export function humanizeId(id: string): string {
  const parts = id.split(".").filter(Boolean);
  const useful = parts.length > 2 ? parts.slice(1) : parts;
  return useful.map(titleCase).join(" · ");
}

export type TopicIndex = Map<string, CoachTopic>;
export const indexTopics = (topics: CoachTopic[]): TopicIndex => new Map(topics.map((t) => [t.id, t]));
export const topicName = (id: string, index: TopicIndex) => index.get(id)?.name ?? humanizeId(id);
export const topicFull = (id: string, index: TopicIndex) => { const t = index.get(id); return t ? `${t.competency_name} · ${t.name}` : humanizeId(id); };

export type Counts = { demonstrated: number; needsWork: number; untested: number; mixed: number; unavailable: number; total: number };
export function countStates(knowledge: Knowledge[]): Counts {
  const c: Counts = { demonstrated: 0, needsWork: 0, untested: 0, mixed: 0, unavailable: 0, total: knowledge.length };
  for (const k of knowledge) {
    const tone = STATE_META[k.state]?.tone ?? "idle";
    if (tone === "good") c.demonstrated++; else if (tone === "work") c.needsWork++; else if (tone === "mixed") c.mixed++; else if (tone === "off") c.unavailable++; else c.untested++;
  }
  return c;
}
export function headline(c: Counts): string {
  const parts = [
    c.demonstrated && `${c.demonstrated} demonstrated`,
    c.needsWork && `${c.needsWork} ${c.needsWork === 1 ? "needs" : "need"} work`,
    c.untested && `${c.untested} not yet tested`,
    c.mixed && `${c.mixed} mixed evidence`,
    c.unavailable && `${c.unavailable} unavailable`,
  ].filter(Boolean);
  return parts.join(" · ") || "No topics yet";
}

export type SkillItem = { id: string; name: string; state: SkillState; evidenceCount: number; limitations: string[] };
export type SkillGroup = { id: string; name: string; importance: number; items: SkillItem[] };

export function groupSkills(knowledge: Knowledge[], index: TopicIndex): SkillGroup[] {
  const groups = new Map<string, SkillGroup>();
  for (const k of knowledge) {
    const meta = index.get(k.topic_id);
    const gid = meta?.competency_id ?? k.topic_id.split(".").slice(0, 2).join(".");
    const group = groups.get(gid) ?? { id: gid, name: meta?.competency_name ?? humanizeId(gid), importance: meta?.importance ?? 0, items: [] };
    group.items.push({ id: k.topic_id, name: topicName(k.topic_id, index), state: k.state, evidenceCount: (k.evidence_ids ?? []).length, limitations: k.limitations ?? [] });
    groups.set(gid, group);
  }
  const rank = (s: SkillState) => (s === "supported_weakness" ? 0 : s === "contradictory" ? 1 : s === "demonstrated" ? 3 : 2);
  return [...groups.values()]
    .map((g) => ({ ...g, items: [...g.items].sort((a, b) => rank(a.state) - rank(b.state) || a.name.localeCompare(b.name)) }))
    .sort((a, b) => b.importance - a.importance || a.name.localeCompare(b.name));
}

export type StageKey = "check" | "learn" | "practice" | "reassess";
export const STAGES: { key: StageKey; label: string; blurb: string }[] = [
  { key: "check", label: "Checkpoint", blurb: "Quick diagnostic to find out where you stand" },
  { key: "learn", label: "Learn", blurb: "Study the exact concept" },
  { key: "practice", label: "Practice", blurb: "Apply it in a small exercise" },
  { key: "reassess", label: "Reassess", blurb: "A fresh question, not a repeat" },
];
export const stageOf = (kind: LearningAction["kind"]): StageKey => kind === "diagnostic" ? "check" : kind === "planned_reassessment" ? "reassess" : kind === "exercise" ? "practice" : "learn";

export type StepUi = "done" | "skipped" | "active" | "ready" | "locked" | "blocked" | "preview" | "superseded";
export type Step = { id: string; action: LearningAction; task: TaskView | null; ui: StepUi; stage: StageKey };

export function stepUi(task: TaskView): StepUi {
  if (task.state === "skipped") return "skipped";
  if (["assessed", "completed_as_activity", "awaiting_assessment"].includes(task.state)) return "done";
  if (task.state === "superseded") return "superseded";
  if (task.state === "in_progress") return "active";
  if (task.eligible) return "ready";
  return /preceding task|prerequisite assessment/i.test(task.blocked_reason ?? "") ? "locked" : "blocked";
}

export function buildSteps(plan: PlanResponse, journey: JourneyView | null): Step[] {
  if (journey) {
    return journey.tasks.map((t) => ({ id: t.id, action: t.action, task: t, ui: stepUi(t), stage: stageOf(t.action.kind) }));
  }
  return plan.actions.map((a) => ({ id: a.id, action: a, task: null, ui: "preview" as const, stage: stageOf(a.kind) }));
}

export type TopicPath = { topicId: string; steps: Step[] };
export function buildPaths(steps: Step[]): TopicPath[] {
  const paths: TopicPath[] = [];
  for (const step of steps) {
    if (step.ui === "superseded") continue;
    let path = paths.find((p) => p.topicId === step.action.topic_id);
    if (!path) { path = { topicId: step.action.topic_id, steps: [] }; paths.push(path); }
    path.steps.push(step);
  }
  return paths;
}

export const nextStep = (steps: Step[]): Step | null => steps.find((s) => s.ui === "active") ?? steps.find((s) => s.ui === "ready") ?? null;

export function pathProgress(path: TopicPath): { done: number; total: number } {
  const live = path.steps.filter((s) => s.ui !== "skipped");
  return { done: live.filter((s) => s.ui === "done").length, total: live.length };
}

export type Verdict = "improved" | "confirmed" | "retry" | "not_yet";
export type ProofRow = { key: string; topicId: string; kind: "reassess" | "check"; before: SkillState | null; after: SkillState; verdict: Verdict; sessionId: string | null };

export function buildProof(journey: JourneyView | null, rootKnowledge: Knowledge[] | null): ProofRow[] {
  if (!journey) return [];
  const before = new Map((rootKnowledge ?? []).map((k) => [k.topic_id, k.state]));
  const rows: ProofRow[] = [];
  for (const t of journey.tasks) {
    const kind = t.action.kind;
    if ((kind !== "planned_reassessment" && kind !== "diagnostic") || !t.assessment_outcome) continue;
    const after = t.assessment_outcome as SkillState;
    const prior = before.get(t.action.topic_id) ?? null;
    let verdict: Verdict = "not_yet";
    if (after === "demonstrated") verdict = kind === "planned_reassessment" && prior && prior !== "demonstrated" ? "improved" : "confirmed";
    else if (after === "supported_weakness") verdict = "retry";
    rows.push({ key: t.id, topicId: t.action.topic_id, kind: kind === "diagnostic" ? "check" : "reassess", before: prior, after, verdict, sessionId: t.session_id });
  }
  return rows;
}

export const VERDICT_META: Record<Verdict, { label: string; glyph: string; text: string }> = {
  improved: { label: "Improved", glyph: "↑", text: "A new, independent question showed direct evidence where there was a gap before." },
  confirmed: { label: "Confirmed", glyph: "✓", text: "A fresh check found direct evidence for this topic." },
  retry: { label: "Needs another try", glyph: "↻", text: "The new evidence still shows a gap. Review the feedback, then reassess again." },
  not_yet: { label: "Not yet", glyph: "…", text: "The new answer did not give enough evidence to change the estimate either way." },
};

export type InterviewGap = { detected: string[]; evidence: string[]; misconceptions: string[] };
const strings = (value: unknown): string[] => (Array.isArray(value) ? value.filter((v): v is string => typeof v === "string") : []);
/** Candidate-safe fields from the saved report's skill gaps, keyed by competency id. */
export function gapsByCompetency(skillGaps: Array<Record<string, unknown>>): Map<string, InterviewGap> {
  const out = new Map<string, InterviewGap>();
  for (const gap of skillGaps) {
    const id = typeof gap.competency_id === "string" ? gap.competency_id : "";
    if (!id) continue;
    out.set(id, { detected: strings(gap.detected_gaps), evidence: strings(gap.evidence), misconceptions: strings(gap.misconceptions) });
  }
  return out;
}

export function latestCompleted<T extends { status: string; role_id: string | null; created_at: string }>(sessions: T[], roleId?: string): T | undefined {
  return sessions.filter((s) => s.status === "completed" && s.role_id && (!roleId || s.role_id === roleId))
    .sort((a, b) => Date.parse(b.created_at) - Date.parse(a.created_at))[0];
}
