import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import App from "./App";

describe("InterviewForge shell", () => {
  afterEach(() => {
    cleanup();
    localStorage.clear();
    history.replaceState({}, "", "/");
    vi.restoreAllMocks();
  });

  it("keeps assessment internals out of the registration experience", () => {
    render(<App />);
    expect(screen.getByText("Create your workspace")).toBeInTheDocument();
    expect(screen.queryByText(/mastery/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/uncertainty/i)).not.toBeInTheDocument();
  });

  it("redirects a user to resume setup when an assessment prerequisite is missing", () => {
    localStorage.setItem("interviewforge_token", "test-token");
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(JSON.stringify([]), { status: 200 })));
    render(<App />);
    fireEvent.click(screen.getByRole("button", { name: /new assessment/i }));
    expect(screen.getByText("Upload or choose the resume to use.")).toBeInTheDocument();
    expect(screen.getByText(/start with your resume/i)).toBeInTheDocument();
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
    await waitFor(() => expect(screen.getByText("Create your workspace")).toBeInTheDocument());
    expect(localStorage.getItem("interviewforge_token")).toBeNull();
    expect(screen.getByText(/session expired/i)).toBeInTheDocument();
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
      const path = new URL(String(input)).pathname;
      return new Response(JSON.stringify(responses[path]), { status: 200 });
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
    vi.stubGlobal("fetch", vi.fn(async (input: RequestInfo | URL) => new Response(JSON.stringify(responses[new URL(String(input)).pathname]), { status: 200 })));
    render(<App />);
    await screen.findByText("2/2 ready");
    fireEvent.click(screen.getByRole("button", { name: /new assessment/i }));
    fireEvent.click(screen.getByRole("button", { name: /project deep dive/i }));
    expect(screen.queryByRole("button", { name: /backend engineer/i })).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: /create session/i })).toBeDisabled();
    fireEvent.click(screen.getByRole("button", { name: /atlas.*confirmed/i }));
    expect(screen.getByRole("button", { name: /create session/i })).toBeEnabled();
  });

  it("blocks assessed interviews until AI evaluation is explicitly enabled", async () => {
    localStorage.setItem("interviewforge_token", "test-token");
    history.replaceState({}, "", "/sessions/session-ready");
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const path = new URL(String(input)).pathname;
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
      return new Response(JSON.stringify(responses[path]), { status: 200 });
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
      const path = new URL(String(input)).pathname;
      if (path.endsWith("/answers") && init?.method === "POST") return new Response(JSON.stringify({ detail: "Temporary failure" }), { status: 503 });
      const responses: Record<string, unknown> = {
        "/api/auth/me": { id: "user-1", email: "candidate@example.com" },
        "/api/roles": [], "/api/resumes": [],
        "/api/sessions": [{ id: "session-1", role_id: "backend-engineer", role_name: "Backend Engineer", role_version: "v2.0", status: "active", mode: "adaptive_role", project_name: null, competency_count: 8, created_at: "2026-09-17T00:00:00Z" }],
        "/api/consent": { hosted_processing: true, long_term_memory: false, updated_at: "2026-09-17T00:00:00Z" },
        "/api/sessions/session-1/live": { session_id: "session-1", role_name: "Backend Engineer", status: "active", mode: "adaptive_role", project_name: null, generation_state: "dynamic", question_number: 1, question_budget: 12, elapsed_seconds: 30, time_budget_seconds: 2700, can_resume: false, stopping_reason: null, turn: { id: "turn-1", sequence: 1, category: "API design", question: "How would you evolve this API safely?" } },
      };
      return new Response(JSON.stringify(responses[path]), { status: 200 });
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
    vi.stubGlobal("fetch", vi.fn(async (input: RequestInfo | URL) => new Response(JSON.stringify(responses[new URL(String(input)).pathname]), { status: 200 })));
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
      "/api/sessions/session-1/report": { session_id: "session-1", role_id: "backend-engineer", role_name: "Backend Engineer", mode: "adaptive_role", project: null, stopping_reason: "question_budget_exhausted", narrative: "Evidence-backed report narrative.", competencies: [], skill_gaps: [{ competency_id: "backend.python", name: "Python and programming", kind: "verified_gap", priority: 0.4, evidence: ["I used a global mutable list"], detected_gaps: ["State isolation was not explained"], misconceptions: [], contradictions: [], practice_objectives: ["Explain state isolation", "Apply it to an API", "Describe a failure mode"], readiness_criteria: "Give two independent examples.", project_specific: false }], coverage_limitations: [{ competency_id: "backend.async", name: "Concurrency and async", reason: "not assessed" }], practice_roadmap: [] },
    };
    vi.stubGlobal("fetch", vi.fn(async (input: RequestInfo | URL) => new Response(JSON.stringify(responses[new URL(String(input)).pathname]), { status: 200 })));
    render(<App />);
    expect(await screen.findByText("Turn evidence into your next practice.")).toBeInTheDocument();
    expect(screen.getByText("Python and programming")).toBeInTheDocument();
    expect(screen.getByText(/insufficient or missing evidence \(1\)/i)).toBeInTheDocument();
    expect(screen.queryByText(/mastery|uncertainty|utility|rubric/i)).not.toBeInTheDocument();
  });
});
