import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import LearningWorkspace from "./LearningWorkspace";
import { api, type Role, type Session } from "./api";
import type { JourneyView, PlanResponse } from "./generated/api";

const role = { id: "ai-ml-engineer", name: "AI / ML Engineer", version: "v2.0", competencies: [] } satisfies Role;
const topics = [
  { id: "ml.python.arrays", name: "Array computation", role_id: role.id, competency_id: "ml.python", competency_name: "Python", importance: 0.9, prerequisites: [] },
  { id: "ml.evaluation.metrics", name: "Evaluation metrics", role_id: role.id, competency_id: "ml.evaluation", competency_name: "Model evaluation", importance: 0.8, prerequisites: [] },
];
const saved: PlanResponse = {
  id: "plan-1", created_at: "2026-10-19T00:00:00Z", role_id: role.id,
  target_description: "AI / ML Engineer · role target", assessment_id: "s1",
  target_session_id: null, weekly_minutes: 240, estimated_minutes: 45,
  policy_version: "weekly-bundles.v2", catalog_version: "test-catalog", input_fingerprint: "fixture",
  knowledge: [{ topic_id: "ml.python.arrays", state: "supported_weakness", source_status: "accepted" }, { topic_id: "ml.evaluation.metrics", state: "not_assessed", source_status: "accepted" }],
  actions: [
    { id: "ml.python.arrays:remediation", topic_id: "ml.python.arrays", kind: "remediation", title: "Remediation: Array computation", instructions: "Revisit.", minutes: 30, reason: "Supported need", resource_url: "https://example.com/a" },
    { id: "ml.python.arrays:planned_reassessment", topic_id: "ml.python.arrays", kind: "planned_reassessment", title: "Planned reassessment: Array computation", instructions: "Fresh scenario.", minutes: 15, reason: "Verify", depends_on: ["ml.python.arrays:remediation"] },
  ],
  unmet: [{ topic_id: "ml.evaluation.metrics", reason: "Conditional: verify prerequisite" }],
  limitations: ["Practice is unscored."],
};
const sessions = [{ id: "s1", role_id: role.id, status: "completed", created_at: "2026-10-18T00:00:00Z", display_title: "AI / ML Engineer" }] as unknown as Session[];
const task = (id: string, action: PlanResponse["actions"][number], over = {}) => ({ id, action, state: "available", revision: 2, spent_minutes: 0, reserved_minutes: 0, session_id: null, session_status: null, assessment_outcome: null, eligible: true, blocked_reason: null, source_session_ids: [], ...over });
const journey = (over: Partial<JourneyView> = {}): JourneyView => ({ id: "j1", root_plan_id: "plan-1", plan_history: ["plan-1"], cycle_id: "c", active: true, plan: saved, weekly_minutes: 240, spent_minutes: 0, reserved_minutes: 0, remaining_minutes: 240, overrun_minutes: 0, pending_replans: 0, changes: {},
  tasks: [task("t1", saved.actions[0]), task("t2", saved.actions[1], { eligible: false, blocked_reason: "Complete the preceding task before starting this action" })], ...over });

afterEach(() => { cleanup(); vi.restoreAllMocks(); history.replaceState({}, "", "/"); });

function setup(plans: PlanResponse[], journeys: JourneyView[] = [], navigate = vi.fn()) {
  vi.spyOn(api, "learningPlans").mockResolvedValue(plans);
  vi.spyOn(api, "learningCoach").mockResolvedValue({ role_id: null, topics });
  vi.spyOn(api, "learningJourneys").mockResolvedValue(journeys);
  vi.spyOn(api, "report").mockRejectedValue(new Error("none"));
  render(<LearningWorkspace token="t" roles={[role]} sessions={sessions} onNavigate={navigate} />);
  return navigate;
}

it("auto-creates a plan from the latest completed interview with no setup form", async () => {
  const create = vi.spyOn(api, "createLearningPlan").mockResolvedValue(saved);
  setup([]);
  expect((await screen.findAllByText(/1 needs work · 1 not yet tested/)).length).toBeGreaterThan(0);
  expect(create).toHaveBeenCalledWith("t", expect.objectContaining({ role_id: role.id, assessment_id: "s1", weekly_minutes: 240 }));
  expect(screen.queryByLabelText(/Minutes this week/)).not.toBeInTheDocument();
  expect(screen.getAllByText("Needs work").length).toBeGreaterThan(0);
  expect(screen.getAllByText("Not yet tested").length).toBeGreaterThan(0);
  expect(await screen.findByText(/Waiting for next week/)).toBeInTheDocument();
});

it("retains the idempotency key when plan creation is retried after a timeout", async () => {
  const create = vi.spyOn(api, "createLearningPlan").mockRejectedValueOnce(new Error("Request timed out")).mockResolvedValue(saved);
  setup([]);
  expect(await screen.findByRole("alert")).toHaveTextContent("Request timed out");
  fireEvent.click(screen.getByRole("button", { name: "Try again" }));
  await screen.findAllByText(/1 needs work/);
  expect(create.mock.calls[0][1].idempotency_key).toBe(create.mock.calls[1][1].idempotency_key);
});

it("previews the week and activates it with an idempotency key", async () => {
  const activate = vi.spyOn(api, "activateLearning").mockResolvedValue(journey());
  setup([saved]);
  expect(await screen.findByText(/preview of your week/)).toBeInTheDocument();
  fireEvent.click(screen.getAllByRole("button", { name: "Start this week" })[0]);
  await waitFor(() => expect(activate).toHaveBeenCalledWith("t", "plan-1", expect.objectContaining({ new_week: false, idempotency_key: expect.any(String) })));
  expect((await screen.findAllByRole("button", { name: "Begin study" })).length).toBeGreaterThan(0);
});

it("shows locked steps with what to do first and records activity with the task revision", async () => {
  const record = vi.spyOn(api, "recordLearning").mockResolvedValue(journey());
  setup([saved], [journey()]);
  const begin = (await screen.findAllByRole("button", { name: "Begin study" }))[0];
  expect(screen.getByText(/Do this first:/).parentElement).toHaveTextContent("Remediation: Array computation");
  fireEvent.click(begin);
  await waitFor(() => expect(record).toHaveBeenCalledWith("t", "t1", expect.objectContaining({ kind: "began", expected_revision: 2, idempotency_key: expect.any(String) })));
});

it("starts a reassessment and goes straight into the new interview", async () => {
  const ready = journey({ tasks: [task("t1", saved.actions[0], { state: "completed_as_activity" }), task("t2", saved.actions[1])] });
  const started = journey({ tasks: [task("t1", saved.actions[0], { state: "completed_as_activity" }), task("t2", saved.actions[1], { state: "in_progress", session_id: "new-session", session_status: "ready" })] });
  const assess = vi.spyOn(api, "assessLearning").mockResolvedValue(started);
  const navigate = setup([saved], [ready]);
  fireEvent.click((await screen.findAllByRole("button", { name: "Take a new assessment" }))[0]);
  await waitFor(() => expect(assess).toHaveBeenCalledWith("t", "t2", expect.objectContaining({ expected_revision: 2 })));
  await waitFor(() => expect(navigate).toHaveBeenCalledWith("/sessions/new-session"));
});

it("shows an honest empty proof state", async () => {
  setup([saved], [journey()]);
  expect(await screen.findByText("Finish a checkpoint reassessment to see how your ability changes.")).toBeInTheDocument();
});

it("shows an improvement after an independent reassessment", async () => {
  const done = journey({ plan: { ...saved, knowledge: [{ topic_id: "ml.python.arrays", state: "demonstrated", source_status: "accepted" }, saved.knowledge[1]] },
    tasks: [task("t1", saved.actions[0], { state: "completed_as_activity" }), task("t2", saved.actions[1], { state: "assessed", session_id: "s2", session_status: "completed", assessment_outcome: "demonstrated" })] });
  setup([saved], [done]);
  expect(await screen.findByText("Improved")).toBeInTheDocument();
  expect(screen.getByRole("link", { name: "See the new evidence" })).toHaveAttribute("href", "/sessions/s2/report");
});

it("asks before switching weekly time once activity is recorded", async () => {
  const create = vi.spyOn(api, "createLearningPlan").mockResolvedValue({ ...saved, id: "plan-2", weekly_minutes: 360 });
  setup([saved], [journey({ spent_minutes: 20 })]);
  fireEvent.click(await screen.findByRole("button", { name: "6h" }));
  expect(create).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole("button", { name: "Switch to 6h" }));
  await waitFor(() => expect(create).toHaveBeenCalledWith("t", expect.objectContaining({ weekly_minutes: 360, assessment_id: "s1" })));
});

it("offers a starter path and interview when the role has no completed interview", async () => {
  vi.spyOn(api, "learningPlans").mockResolvedValue([]);
  vi.spyOn(api, "learningCoach").mockResolvedValue({ role_id: null, topics });
  const create = vi.spyOn(api, "createLearningPlan").mockResolvedValue(saved);
  const start = vi.fn();
  render(<LearningWorkspace token="t" roles={[role]} sessions={[]} onStartInterview={start} />);
  fireEvent.click(await screen.findByRole("button", { name: "Start an interview" }));
  expect(start).toHaveBeenCalled();
  expect(create).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole("button", { name: /starter path/ }));
  await waitFor(() => expect(create).toHaveBeenCalledWith("t", expect.objectContaining({ assessment_id: null })));
});

it("keeps ?journey= deep links working", async () => {
  history.replaceState({}, "", "/progress?journey=j1");
  vi.spyOn(api, "learningJourney").mockResolvedValue(journey());
  setup([], [journey()]);
  expect((await screen.findAllByRole("button", { name: "Begin study" })).length).toBeGreaterThan(0);
  expect(api.learningJourney).toHaveBeenCalledWith("t", "j1");
});
