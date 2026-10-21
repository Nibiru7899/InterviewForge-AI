import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import LearningExecution from "./LearningExecution";
import { api } from "./api";
import type { JourneyView, PlanResponse } from "./generated/api";

const plan = { id: "p", role_id: "ai-ml-engineer", actions: [] } as unknown as PlanResponse;
const view = { id: "j", root_plan_id: "p", plan_history: ["p"], cycle_id: "c", active: true,
  plan, weekly_minutes: 180, spent_minutes: 0, reserved_minutes: 0, remaining_minutes: 180,
  overrun_minutes: 0, pending_replans: 0, changes: {}, tasks: [{ id: "t", state: "available",
    revision: 3, spent_minutes: 0, reserved_minutes: 0, eligible: true, blocked_reason: null,
    session_id: null, session_status: null, assessment_outcome: null, source_session_ids: [],
    action: { id: "read", topic_id: "ml.python.arrays", kind: "remediation", title: "Array study",
      reason: "Supported need", minutes: 30, instructions: "Compare shared memory.",
      resource_url: "https://example.com/study" } }] } satisfies JourneyView;

afterEach(() => { cleanup(); vi.restoreAllMocks(); });
function setup(journey: JourneyView = view) {
  vi.spyOn(api, "learningJourneys").mockResolvedValue([journey]);
  render(<LearningExecution token="token" plan={plan} sessions={[]} onPlan={() => {}} />);
}
it("logs resource opening separately from self-reported completion with revision checks", async () => {
  const record = vi.spyOn(api, "recordLearning").mockResolvedValue(view);
  setup();
  const resource = await screen.findByRole("link", { name: /Open resource/ });
  expect(api.learningJourneys).toHaveBeenCalledWith("token", "p");
  resource.addEventListener("click", event => event.preventDefault());
  fireEvent.click(resource);
  await waitFor(() => expect(record).toHaveBeenCalledWith("token", "t",
    expect.objectContaining({kind: "resource_opened", expected_revision: 3})));
  fireEvent.click(screen.getByRole("button", { name: "Record self-reported completion" }));
  await waitFor(() => expect(record).toHaveBeenCalledWith("token", "t",
    expect.objectContaining({kind: "completed", expected_revision: 3})));
  expect(screen.queryByText(/mastery/i)).not.toBeInTheDocument();
});
it("retains the request key after a timeout without losing notes", async () => {
  const record = vi.spyOn(api, "recordLearning").mockRejectedValueOnce(new Error("Timed out"))
    .mockResolvedValue(view);
  setup();
  await screen.findByText("Array study");
  fireEvent.change(screen.getByLabelText("Reflection for Array study"), {target:{value:"My notes"}});
  fireEvent.click(screen.getByRole("button", { name: "Save reflection" }));
  await screen.findByRole("alert");
  fireEvent.click(screen.getByRole("button", { name: "Save reflection" }));
  await waitFor(() => expect(record).toHaveBeenCalledTimes(2));
  expect(record.mock.calls[0][2].idempotency_key).toBe(record.mock.calls[1][2].idempotency_key);
  expect(screen.getByLabelText("Reflection for Array study")).toHaveValue("My notes");
});
it("keeps active assessments resumable even when no new budget is available", async () => {
  setup({...view, remaining_minutes:0, tasks:[{...view.tasks[0], state:"in_progress",
    eligible:false, blocked_reason:"Budget exhausted", session_id:"s", session_status:"active"}]});
  expect(await screen.findByRole("link", {name:"Resume assessment"})).toHaveAttribute("href", "/sessions/s");
  expect(screen.getByText("Budget exhausted")).toBeInTheDocument();
});
