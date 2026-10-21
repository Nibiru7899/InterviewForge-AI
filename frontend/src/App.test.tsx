import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import App from "./App";

describe("InterviewForge shell", () => {
  afterEach(() => {
    cleanup();
    localStorage.clear();
    sessionStorage.clear();
    history.replaceState({}, "", "/");
    vi.restoreAllMocks();
  });

  it("keeps assessment internals out of the registration experience", () => {
    render(<App />);
    expect(screen.getByText("Create your workspace")).toBeInTheDocument();
    expect(screen.queryByText(/mastery/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/uncertainty/i)).not.toBeInTheDocument();
  });

  it("requires sign-in before showing the revision route", () => {
    history.replaceState({}, "", "/revision");
    render(<App />);
    expect(screen.getByText("Create your workspace")).toBeInTheDocument();
    expect(screen.queryByText("Review, reflect, and try again.")).not.toBeInTheDocument();
  });

  it("offers role setup when no resume is available", () => {
    localStorage.setItem("interviewforge_token", "test-token");
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(JSON.stringify([]), { status: 200 })));
    render(<App />);
    fireEvent.click(screen.getByRole("button", { name: /new assessment/i }));
    expect(screen.getByRole("heading", { name: "Prepare your interview" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Choose context" }));
    expect(screen.getByRole("checkbox", { name: "Continue without a resume" })).toBeInTheDocument();
  });

  it("returns to sign in when a stored token has expired", async () => {
    localStorage.setItem("interviewforge_token", "expired-token");
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response(JSON.stringify({ detail: "Invalid session" }), { status: 401 }),
      ),
    );
    render(<App />);
    await waitFor(() => expect(screen.getByRole("heading", { name: "Welcome back" })).toBeInTheDocument());
    expect(localStorage.getItem("interviewforge_token")).toBeNull();
    expect(screen.getByText(/session expired/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Sign in" })).toBeInTheDocument();
    expect(screen.getByLabelText("Password")).toHaveAttribute("autocomplete", "current-password");
    expect(screen.queryByRole("button", { name: "Create account" })).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Create an account" }));
    expect(screen.queryByText(/session expired/i)).not.toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Create your workspace" })).toBeInTheDocument();
  });

  it("links empty progress to privacy without changing saved consent", async () => {
    localStorage.setItem("interviewforge_token", "test-token");
    history.replaceState({}, "", "/progress");
    const fetch = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      if (init?.method && init.method !== "GET") throw new Error("Privacy navigation must not write consent");
      const path = new URL(String(input), window.location.origin).pathname;
      return new Response(JSON.stringify(path === "/api/auth/me" ? { id: "user", email: "candidate@example.com" } : path === "/api/consent" ? { hosted_processing: false, long_term_memory: false, revision: 0 } : []), { status: 200 });
    });
    vi.stubGlobal("fetch", fetch);
    render(<App />);
    fireEvent.click(await screen.findByRole("button", { name: "Manage progress memory" }));
    expect(await screen.findByRole("heading", { name: "Your data controls" })).toBeInTheDocument();
    expect(screen.getByRole("checkbox", { name: /Remember validated progress/ })).not.toBeChecked();
    expect(fetch.mock.calls.every(([, init]) => !init?.method || init.method === "GET")).toBe(true);
  });

  it("never renders hidden assessment internals during a live interview", async () => {
    localStorage.setItem("interviewforge_token", "test-token");
    history.replaceState({}, "", "/sessions/session-1");
    const responses: Record<string, unknown> = {
      "/api/auth/me": { id: "user-1", email: "candidate@example.com" },
      "/api/roles": [],
      "/api/resumes": [],
      "/api/sessions": [{ id: "session-1", role_id: "backend-engineer", role_name: "Backend Engineer", role_version: "v2.0", status: "active", competency_count: 8, created_at: "2026-09-17T00:00:00Z" }],
      "/api/consent": { hosted_processing: false, long_term_memory: false, updated_at: "2026-09-17T00:00:00Z" },
      "/api/sessions/session-1/live": { session_id: "session-1", role_name: "Backend Engineer", status: "active", question_number: 1, question_budget: 12, elapsed_seconds: 30, time_budget_seconds: 2700, can_resume: false, stopping_reason: null, turn: { id: "turn-1", sequence: 1, category: "API design", question: "How would you evolve this API safely?" } },
    };
    vi.stubGlobal("fetch", vi.fn(async (input: RequestInfo | URL) => {
      const path = new URL(String(input), window.location.origin).pathname;
      return new Response(JSON.stringify(responses[path] ?? null), { status: 200 });
    }));
    render(<App />);
    expect(await screen.findByText("How would you evolve this API safely?")).toBeInTheDocument();
    expect(screen.queryByText(/mastery|uncertainty|utility|rubric/i)).not.toBeInTheDocument();
  });

  it("offers project mode only with a selected confirmed project", async () => {
    localStorage.setItem("interviewforge_token", "test-token");
    const responses: Record<string, unknown> = {
      "/api/auth/me": { id: "user-1", email: "candidate@example.com" },
      "/api/roles": [{ id: "backend-engineer", name: "Backend Engineer", version: "v2.0", competencies: [] }],
      "/api/resumes": [{ id: "resume-1", original_filename: "resume.pdf", redacted_text: "Atlas", is_confirmed: true }],
      "/api/resumes/resume-1/projects": [{ id: "project-1", name: "Atlas", description: "FastAPI service", technologies: ["FastAPI"], contribution: "API design", architecture: "PostgreSQL", outcomes: [], metrics: [], uncertainties: [], source_span_ids: ["span-1"], is_confirmed: true }],
      "/api/sessions": [],
      "/api/consent": { hosted_processing: true, long_term_memory: false, updated_at: "2026-09-17T00:00:00Z" },
    };
    vi.stubGlobal("fetch", vi.fn(async (input: RequestInfo | URL) => new Response(JSON.stringify(responses[new URL(String(input), window.location.origin).pathname] ?? null), { status: 200 })));
    render(<App />);
    await screen.findByText("Confirmed");
    fireEvent.click(screen.getByRole("button", { name: /new assessment/i }));
    fireEvent.click(screen.getByRole("button", { name: /project deep dive/i }));
    fireEvent.click(screen.getByRole("button", { name: "Choose context" }));
    expect(screen.queryByRole("radio", { name: /backend engineer/i })).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Review configuration" })).toBeDisabled();
    fireEvent.click(screen.getByRole("button", { name: /atlas.*confirmed/i }));
    fireEvent.click(screen.getByRole("button", { name: "Review configuration" }));
    expect(screen.getByRole("button", { name: /create session/i })).toBeEnabled();
  });

  it("requires both role and confirmed project for Combined mode", async () => {
    localStorage.setItem("interviewforge_token", "test-token");
    const responses: Record<string, unknown> = {
      "/api/auth/me": { id: "user-1", email: "candidate@example.com" },
      "/api/roles": [{ id: "backend-engineer", name: "Backend Engineer", version: "v2.0", competencies: [] }],
      "/api/resumes": [{ id: "resume-1", original_filename: "resume.pdf", redacted_text: "Atlas", is_confirmed: true }],
      "/api/resumes/resume-1/projects": [{ id: "project-1", name: "Atlas", description: "FastAPI service", technologies: ["FastAPI"], contribution: "API design", architecture: "PostgreSQL", outcomes: [], metrics: [], uncertainties: [], source_span_ids: ["span-1"], is_confirmed: true }],
      "/api/sessions": [],
      "/api/consent": { hosted_processing: true, long_term_memory: false, updated_at: "2026-09-17T00:00:00Z" },
    };
    vi.stubGlobal("fetch", vi.fn(async (input: RequestInfo | URL) => new Response(JSON.stringify(responses[new URL(String(input), window.location.origin).pathname] ?? null), { status: 200 })));
    render(<App />);
    await screen.findByText("Confirmed");
    fireEvent.click(screen.getByRole("button", { name: /new assessment/i }));
    fireEvent.click(screen.getByRole("button", { name: /combined adaptive interview/i }));
    fireEvent.click(screen.getByRole("button", { name: "Choose context" }));
    expect(screen.getByRole("button", { name: "Review configuration" })).toBeDisabled();
    fireEvent.click(screen.getByRole("radio", { name: /backend engineer/i }));
    expect(screen.getByRole("button", { name: "Review configuration" })).toBeDisabled();
    fireEvent.click(screen.getByRole("button", { name: /atlas.*confirmed/i }));
    fireEvent.click(screen.getByRole("button", { name: "Review configuration" }));
    expect(screen.getByRole("button", { name: /create session/i })).toBeEnabled();
    expect(screen.queryByText(/mastery|uncertainty|rubric|utility/i)).not.toBeInTheDocument();
  });

  it("blocks assessed interviews until AI evaluation is explicitly enabled", async () => {
    localStorage.setItem("interviewforge_token", "test-token");
    history.replaceState({}, "", "/sessions/session-ready");
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const path = new URL(String(input), window.location.origin).pathname;
      if (path === "/api/consent" && init?.method === "PUT") {
        return new Response(JSON.stringify({ hosted_processing: true, long_term_memory: false, updated_at: "2026-09-18T00:00:00Z" }), { status: 200 });
      }
      const responses: Record<string, unknown> = {
        "/api/auth/me": { id: "user-1", email: "candidate@example.com" },
        "/api/roles": [],
        "/api/resumes": [],
        "/api/sessions": [{ id: "session-ready", role_id: null, role_name: null, role_version: null, display_title: "Atlas", status: "ready", mode: "project_deep_dive", project_name: "Atlas", competency_count: 6, created_at: "2026-09-18T00:00:00Z" }],
        "/api/consent": { hosted_processing: false, long_term_memory: false, updated_at: "2026-09-18T00:00:00Z" },
      };
      return new Response(JSON.stringify(responses[path] ?? null), { status: 200 });
    });
    vi.stubGlobal("fetch", fetchMock);
    render(<App />);
    expect(await screen.findByText(/AI evaluation is off/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /begin interview/i })).toBeDisabled();
    fireEvent.click(screen.getByRole("button", { name: /enable AI evaluation/i }));
    await waitFor(() => expect(screen.getByRole("button", { name: /begin interview/i })).toBeEnabled());
  });

  it("keeps an answer draft when submission fails", async () => {
    localStorage.setItem("interviewforge_token", "test-token");
    history.replaceState({}, "", "/sessions/session-1");
    vi.stubGlobal("fetch", vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const path = new URL(String(input), window.location.origin).pathname;
      if (path.endsWith("/operations") && init?.method === "POST") return new Response(JSON.stringify({ detail: "Temporary failure" }), { status: 503 });
      const responses: Record<string, unknown> = {
        "/api/auth/me": { id: "user-1", email: "candidate@example.com" },
        "/api/roles": [], "/api/resumes": [],
        "/api/sessions": [{ id: "session-1", role_id: "backend-engineer", role_name: "Backend Engineer", role_version: "v2.0", status: "active", mode: "adaptive_role", project_name: null, competency_count: 8, created_at: "2026-09-17T00:00:00Z" }],
        "/api/consent": { hosted_processing: true, long_term_memory: false, updated_at: "2026-09-17T00:00:00Z" },
        "/api/sessions/session-1/live": { session_id: "session-1", role_name: "Backend Engineer", status: "active", mode: "adaptive_role", project_name: null, generation_state: "dynamic", question_number: 1, question_budget: 12, elapsed_seconds: 30, time_budget_seconds: 2700, can_resume: false, stopping_reason: null, turn: { id: "turn-1", sequence: 1, category: "API design", question: "How would you evolve this API safely?" } },
      };
      return new Response(JSON.stringify(responses[path] ?? null), { status: 200 });
    }));
    render(<App />);
    const answer = await screen.findByRole("textbox", { name: /your answer/i });
    fireEvent.change(answer, { target: { value: "Keep this detailed answer" } });
    fireEvent.click(screen.getByRole("button", { name: /submit answer/i }));
    await screen.findByText(/answer is still here/i);
    expect(answer).toHaveValue("Keep this detailed answer");
  });

  it("keeps the upload control available after a resume is confirmed", async () => {
    localStorage.setItem("interviewforge_token", "test-token");
    history.replaceState({}, "", "/resume");
    const responses: Record<string, unknown> = {
      "/api/auth/me": { id: "user-1", email: "candidate@example.com" },
      "/api/roles": [],
      "/api/resumes": [{ id: "resume-1", original_filename: "old-resume.pdf", redacted_text: "Projects", is_confirmed: true }],
      "/api/resumes/resume-1/projects": [],
      "/api/sessions": [],
      "/api/consent": { hosted_processing: false, long_term_memory: false, updated_at: "2026-09-17T00:00:00Z" },
    };
    vi.stubGlobal("fetch", vi.fn(async (input: RequestInfo | URL) => new Response(JSON.stringify(responses[new URL(String(input), window.location.origin).pathname] ?? null), { status: 200 })));
    render(<App />);
    expect(await screen.findByText("old-resume.pdf")).toBeInTheDocument();
    expect(screen.getByLabelText(/upload resume/i)).toBeInTheDocument();
    expect(screen.getByText(/upload a newer resume/i)).toBeInTheDocument();
  });

  it("separates verified skill gaps from coverage limitations", async () => {
    localStorage.setItem("interviewforge_token", "test-token");
    history.replaceState({}, "", "/sessions/session-1/report");
    const responses: Record<string, unknown> = {
      "/api/auth/me": { id: "user-1", email: "candidate@example.com" },
      "/api/roles": [], "/api/resumes": [],
      "/api/sessions": [{ id: "session-1", role_id: "backend-engineer", role_name: "Backend Engineer", role_version: "v2.0", status: "completed", mode: "adaptive_role", project_name: null, competency_count: 8, created_at: "2026-09-17T00:00:00Z" }],
      "/api/consent": { hosted_processing: false, long_term_memory: false, updated_at: "2026-09-17T00:00:00Z" },
      "/api/sessions/session-1/report": { session_id: "session-1", display_title: "Backend Engineer", role_id: "backend-engineer", role_name: "Backend Engineer", mode: "adaptive_role", project: null, stopping_reason: "question_budget_exhausted", scoring: { version: "fixture", label: "Provisional", overall_score: null, coverage_percent: 15, confidence_percent: 75, assessed_area_count: 1, total_area_count: 8, is_provisional: true, basis: "Validated fixture evidence" }, narrative: "Evidence-backed report narrative.", competencies: [], skill_gaps: [{ competency_id: "backend.python", name: "Python and programming", kind: "verified_gap", priority: 0.4, evidence: ["I used a global mutable list"], detected_gaps: ["State isolation was not explained"], misconceptions: [], contradictions: [], practice_objectives: ["Explain state isolation", "Apply it to an API", "Describe a failure mode"], readiness_criteria: "Give two independent examples.", project_specific: false }], coverage_limitations: [{ competency_id: "backend.async", name: "Concurrency and async", reason: "not assessed" }], practice_roadmap: [] },
    };
    vi.stubGlobal("fetch", vi.fn(async (input: RequestInfo | URL) => new Response(JSON.stringify(responses[new URL(String(input), window.location.origin).pathname] ?? null), { status: 200 })));
    render(<App />);
    expect(await screen.findByText("Turn evidence into your next practice.")).toBeInTheDocument();
    expect(screen.getByText("Python and programming")).toBeInTheDocument();
    expect(screen.getByText(/insufficient or missing evidence \(1\)/i)).toBeInTheDocument();
    expect(screen.queryByText(/mastery|uncertainty|utility|rubric/i)).not.toBeInTheDocument();
  });
});
