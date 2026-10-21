import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import LearningWorkspace from "./LearningWorkspace";
import { api, type Role } from "./api";
import type { PlanResponse } from "./generated/api";

const role = { id: "ai-ml-engineer", name: "AI / ML Engineer", version: "v2.0", competencies: [] } satisfies Role;
const saved: PlanResponse = {
  id: "synthetic-plan", created_at: "2026-10-19T00:00:00Z", role_id: role.id,
  target_description: "AI / ML Engineer · role target", assessment_id: null,
  target_session_id: null, weekly_minutes: 180, estimated_minutes: 15,
  policy_version: "weekly-bundles.v1", catalog_version: "test-catalog", input_fingerprint: "fixture",
  knowledge: [], actions: [{ id: "diagnostic", topic_id: "ml.python.arrays", kind: "diagnostic",
    title: "Diagnostic: Array computation", instructions: "Explain shape and memory costs.",
    minutes: 15, reason: "Not assessed; diagnose before inferring a deficit." }],
  unmet: [{ topic_id: "ml.production.inference", reason: "Conditional: verify prerequisite" }],
  limitations: ["Practice is unscored."],
};

afterEach(() => { cleanup(); vi.restoreAllMocks(); });

function setup(history: PlanResponse[] = []) {
  vi.spyOn(api, "learningJourneys").mockResolvedValue([]);
  vi.spyOn(api, "learningPlans").mockResolvedValue(history);
  vi.spyOn(api, "learningCatalog").mockResolvedValue({ version: "test", policy_version: "v1", content_hash: "fixture",
    coverage: [{ role_id: role.id, covered_topics: 24, total_topics: 24, missing_topic_ids: [] }] });
  vi.spyOn(api, "learningTargets").mockResolvedValue([]);
  render(<LearningWorkspace token="test-token" roles={[role]} sessions={[]} />);
  fireEvent.click(screen.getByRole("button", { name: "Open learning plan" }));
}

it("generates diagnostics without an assessment and explains conditional work", async () => {
  const generate = vi.spyOn(api, "createLearningPlan").mockResolvedValue(saved);
  setup();
  await screen.findByText(/24 of 24 topics/);
  fireEvent.click(screen.getByRole("button", { name: "Generate weekly plan" }));
  expect(await screen.findByText("Diagnostic: Array computation")).toBeInTheDocument();
  expect(generate).toHaveBeenCalledWith("test-token", expect.objectContaining({ assessment_id: null, weekly_minutes: 180 }));
  expect(screen.getByText(/Conditional: verify prerequisite/)).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: /complete reassessment/i })).not.toBeInTheDocument();
});

it("retains a request key across a timeout and recovers immutable saved plans", async () => {
  const generate = vi.spyOn(api, "createLearningPlan").mockRejectedValueOnce(new Error("Request timed out"))
    .mockResolvedValue(saved);
  setup([saved]);
  await screen.findByText("Diagnostic: Array computation");
  fireEvent.click(screen.getByText("Change target or weekly budget"));
  fireEvent.click(screen.getByRole("button", { name: "Generate weekly plan" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("Request timed out");
  fireEvent.click(screen.getByRole("button", { name: "Generate weekly plan" }));
  await screen.findByText("15 / 180 min planned");
  expect(generate.mock.calls[0][1].idempotency_key).toBe(generate.mock.calls[1][1].idempotency_key);
});
