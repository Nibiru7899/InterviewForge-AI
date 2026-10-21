import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import App from "./App";

afterEach(() => { cleanup(); localStorage.clear(); sessionStorage.clear(); vi.unstubAllGlobals(); history.replaceState({}, "", "/"); });

function setup(historical = false) {
  localStorage.setItem("interviewforge_token", "synthetic-token");
  history.replaceState({}, "", "/sessions/project/report");
  const report = { session_id: "project", display_title: "Atlas", mode: "project_deep_dive", report_version: historical ? "historical" : "checkpoint6.v1", competencies: [{ competency_id: "ownership", name: "Ownership", status: "not_assessed", evidence_count: 0, independent_evidence_count: 0, evidence_summary: [], misconceptions: [], next_practice: "Collect independent evidence", assessment_basis: "Not reached" }], skill_gaps: [], coverage_limitations: [{ competency_id: "session_scope", name: "Selective coverage", reason: "Seven questions are selective screening." }], narrative: "Immutable synthetic narrative", scoring: { overall_score: null, coverage_percent: 0, confidence_percent: 0, assessed_area_count: 0, total_area_count: 6, label: "More evidence needed", basis: "Not overall readiness" } };
  const snapshot = JSON.stringify(report);
  vi.stubGlobal("fetch", vi.fn(async (url: string) => {
    const values: Record<string, unknown> = { "/api/auth/me": { email: "synthetic@example.com" }, "/api/roles": [], "/api/resumes": [], "/api/consent": { hosted_processing: false, long_term_memory: false }, "/api/sessions": [{ id: "project", status: "completed" }], "/api/sessions/project/report": report };
    return new Response(JSON.stringify(values[url] ?? null), { status: 200 });
  }));
  render(<App />);
  return { report, snapshot };
}

it("leads with honest scope and next action while keeping exact evidence inspectable", async () => {
  const { report, snapshot } = setup();
  await screen.findByRole("heading", { name: "Your evidence, at a glance" });
  expect(screen.getByText(/0 of 6 areas assessed/, { selector: "p" })).toBeVisible();
  expect(screen.getByText(/No well-supported gap/)).toBeVisible();
  expect(screen.getByRole("link", { name: "Review your answers" })).toHaveAttribute("href", "/revision");
  expect(screen.getByText("Not reached")).not.toBeVisible();
  fireEvent.click(screen.getByText(/Competency evidence and next practice/));
  expect(screen.getByText("Not reached")).toBeVisible();
  expect(JSON.stringify(report)).toBe(snapshot);
});

it("preserves historical-report qualification and a keyboard skip destination", async () => {
  setup(true);
  expect(await screen.findByText(/Historical report: saved/)).toBeVisible();
  expect(screen.getByRole("link", { name: "Skip to content" })).toHaveAttribute("href", "#workspace");
  expect(screen.getByRole("main")).toHaveAttribute("id", "workspace");
  expect(screen.getByRole("button", { name: "Sign out" })).toBeInTheDocument();
});
