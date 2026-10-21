import type { TaskView } from "./generated/api";
import type { Kind } from "./useLearningJourney";
import type { Step } from "./coachModel";

export type StepActions = {
  busy: boolean;
  record: (task: TaskView, kind: Kind, minutes?: number, notes?: string) => void;
  assess: (task: TaskView) => void;
  open: (sessionId: string) => void;
};

export function primaryAction(step: Step, { assess, record, open }: StepActions): { label: string; run: () => void; needsEligible: boolean } | null {
  const { action, task, ui } = step;
  if (!task || ui === "preview") return null;
  const assessment = action.kind === "diagnostic" || action.kind === "planned_reassessment";
  if (task.session_id && task.session_status !== "completed" && assessment) return { label: "Resume assessment", run: () => open(task.session_id!), needsEligible: false };
  if (assessment && ui === "ready") return { label: action.kind === "diagnostic" ? "Start checkpoint" : "Take a new assessment", run: () => assess(task), needsEligible: true };
  if (!assessment && ui === "ready") return { label: ["exercise", "advanced"].includes(action.kind) ? "Begin exercise" : "Begin study", run: () => record(task, "began"), needsEligible: true };
  if (!assessment && ui === "active") return { label: "Mark done (self-reported)", run: () => record(task, "completed"), needsEligible: false };
  return null;
}

