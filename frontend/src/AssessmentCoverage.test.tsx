import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, it } from "vitest";
import AssessmentCoverage from "./AssessmentCoverage";
import type { Report } from "./api";

afterEach(cleanup);
it("labels completed evidence coverage separately from ability and research rank", () => {
  const report = {
    assessment_measurement: { coverage: { "backend.python": 0.4 }, effective_rank: 7 },
    competencies: [{ competency_id: "backend.python", name: "Python", independent_evidence_count: 1 }],
  } as unknown as Report;
  render(<AssessmentCoverage report={report} />);
  expect(screen.getByRole("meter")).toHaveAttribute("value", "0.4");
  expect(screen.getByText(/not a skill score/i)).toBeInTheDocument();
  expect(screen.queryByText(/effective rank/i)).not.toBeInTheDocument();
});
it("does not invent measurement data for historical reports", () => {
  render(<AssessmentCoverage report={{ competencies: [] } as unknown as Report} />);
  expect(screen.queryByRole("meter")).not.toBeInTheDocument();
});
