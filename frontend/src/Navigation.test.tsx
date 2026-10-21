import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import App from "./App";
import { api } from "./api";

const session = (id: string, status = "completed") => ({ id, status, display_title: `${id} interview`, role_name: id, mode: "adaptive_role", created_at: "2026-10-13T00:00:00Z" });
const report = (id: string) => ({ session_id: id, display_title: `${id} report`, role_name: id, mode: "adaptive_role", competencies: [], skill_gaps: [], coverage_limitations: [], narrative: `${id} evidence`, scoring: { overall_score: null, coverage_percent: 0, confidence_percent: 0, assessed_area_count: 0, total_area_count: 8, basis: "Synthetic evidence", label: "More evidence needed" } });
const live = (id: string) => ({ session_id: id, status: "active", display_title: `${id} interview`, role_name: id, question_number: 1, question_budget: 12, elapsed_seconds: 0, time_budget_seconds: 2700, turn: { id: `${id}-turn`, sequence: 1, category: "API design", question: `${id}: explain your validation strategy?` } });
const json = (value: unknown) => new Response(JSON.stringify(value), { status: 200 });
function deferred<T>() { let resolve!: (value: T) => void; const promise = new Promise<T>((done) => { resolve = done; }); return { promise, resolve }; }
function mockApi(overrides: Record<string, () => Promise<Response>> = {}, active = false) {
  return vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const path = new URL(String(input), location.origin).pathname;
    if (overrides[path]) return overrides[path]();
    const values: Record<string, unknown> = {
      "/api/auth/me": { id: "synthetic-user", email: "synthetic@example.com" },
      "/api/roles": [], "/api/resumes": [],
      "/api/sessions": [session("Atlas", active ? "active" : "completed"), session("Backend", active ? "active" : "completed")],
      "/api/consent": { hosted_processing: false, long_term_memory: false },
    };
    for (const id of ["Atlas", "Backend"]) {
      values[`/api/sessions/${id}/report`] = report(id);
      values[`/api/sessions/${id}/live`] = live(id);
      values[`/api/sessions/${id}/pause`] = { ...live(id), status: "paused" };
      values[`/api/sessions/${id}/clarifications`] = { clarification: `${id} clarification` };
      values[`/api/sessions/${id}/operations`] = { id: `${id}-operation`, kind: "answer", status: "ready" };
    }
    void init;
    return json(values[path] ?? null);
  });
}
async function travel(direction: "back" | "forward", path: string) {
  act(() => history[direction]());
  await waitFor(() => expect(location.pathname).toBe(path));
}
describe("route-owned interview context", () => {
  beforeEach(() => { localStorage.setItem("interviewforge_token", "synthetic-token"); });
  afterEach(() => { cleanup(); localStorage.clear(); sessionStorage.clear(); history.replaceState({}, "", "/"); vi.unstubAllGlobals(); });

  it("reproduces Atlas → Overview → Backend → Back → Back and restores Forward and refresh", async () => {
    history.replaceState({}, "", "/sessions/Atlas/report");
    vi.stubGlobal("fetch", mockApi());
    const view = render(<App />);
    await screen.findByRole("heading", { name: "Atlas report" });
    fireEvent.click(screen.getByRole("link", { name: "InterviewForge home" }));
    fireEvent.click(await screen.findByRole("button", { name: /Backend interview.*View report/ }));
    await screen.findByRole("heading", { name: "Backend report" });
    await travel("back", "/");
    await travel("back", "/sessions/Atlas/report");
    await screen.findByRole("heading", { name: "Atlas report" });
    expect(screen.queryByRole("heading", { name: "Backend report" })).not.toBeInTheDocument();
    await travel("forward", "/");
    await travel("forward", "/sessions/Backend/report");
    await screen.findByRole("heading", { name: "Backend report" });
    view.unmount(); render(<App />);
    await screen.findByRole("heading", { name: "Backend report" });
  });

  it("ignores a late report and hides old context while the new report loads", async () => {
    const pending = deferred<Response>();
    history.replaceState({}, "", "/sessions/Atlas/report");
    vi.stubGlobal("fetch", mockApi({ "/api/sessions/Atlas/report": () => pending.promise }));
    render(<App />);
    await waitFor(() => expect(fetch).toHaveBeenCalledWith("/api/sessions/Atlas/report", expect.anything()));
    fireEvent.click(screen.getByRole("link", { name: "InterviewForge home" }));
    fireEvent.click(await screen.findByRole("button", { name: /Backend interview.*View report/ }));
    await screen.findByRole("heading", { name: "Backend report" });
    await act(async () => pending.resolve(json(report("Atlas"))));
    expect(screen.queryByRole("heading", { name: "Atlas report" })).not.toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Backend report" })).toBeInTheDocument();
  });

  it("never leaves a previous report visible on another session's loading or error screen", async () => {
    const pending = deferred<Response>();
    let attempts = 0;
    history.replaceState({}, "", "/sessions/Atlas/report");
    vi.stubGlobal("fetch", mockApi({ "/api/sessions/Backend/report": () => ++attempts === 1 ? pending.promise : Promise.resolve(json(report("Backend"))) }));
    render(<App />);
    await screen.findByRole("heading", { name: "Atlas report" });
    fireEvent.click(screen.getByRole("link", { name: "InterviewForge home" }));
    fireEvent.click(await screen.findByRole("button", { name: /Backend interview.*View report/ }));
    expect(screen.queryByRole("heading", { name: "Atlas report" })).not.toBeInTheDocument();
    expect(await screen.findByText("Loading session…")).toBeInTheDocument();
    await act(async () => pending.resolve(new Response(JSON.stringify({ detail: "Unavailable synthetic report" }), { status: 503 })));
    await screen.findByText("Unavailable synthetic report");
    expect(screen.queryByRole("heading", { name: "Atlas report" })).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Retry loading" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Retry loading" }));
    await screen.findByRole("heading", { name: "Backend report" });
    expect(location.pathname).toBe("/sessions/Backend/report");
  });

  it("restores separate live drafts and sends actions to the URL session after Back", async () => {
    history.replaceState({}, "", "/sessions/Atlas");
    const transport = mockApi({}, true); vi.stubGlobal("fetch", transport);
    const view = render(<App />);
    await screen.findByText("Atlas: explain your validation strategy?");
    fireEvent.change(screen.getByLabelText("Your answer"), { target: { value: "Atlas unsaved draft" } });
    fireEvent.click(screen.getByRole("link", { name: "InterviewForge home" }));
    fireEvent.click(await screen.findByRole("button", { name: /Backend interview.*Continue/ }));
    await screen.findByText("Backend: explain your validation strategy?");
    fireEvent.change(screen.getByLabelText("Your answer"), { target: { value: "Backend unsaved draft" } });
    await travel("back", "/"); await travel("back", "/sessions/Atlas");
    await screen.findByText("Atlas: explain your validation strategy?");
    expect(screen.getByLabelText("Your answer")).toHaveValue("Atlas unsaved draft");
    fireEvent.click(screen.getByRole("button", { name: "Clarify question" }));
    await screen.findByText("Atlas clarification");
    expect(transport).toHaveBeenCalledWith("/api/sessions/Atlas/clarifications", expect.objectContaining({ method: "POST" }));
    fireEvent.click(screen.getByRole("button", { name: "Pause" }));
    await waitFor(() => expect(transport).toHaveBeenCalledWith("/api/sessions/Atlas/pause", expect.objectContaining({ method: "POST" })));
    expect(transport.mock.calls.some(([path]) => path === "/api/sessions/Backend/pause")).toBe(false);
    view.unmount(); render(<App />);
    await screen.findByText("Atlas: explain your validation strategy?");
    expect(screen.getByLabelText("Your answer")).toHaveValue("Atlas unsaved draft");
  });

  it("ignores a late live response after navigating to a different session", async () => {
    const pending = deferred<Response>();
    history.replaceState({}, "", "/sessions/Atlas");
    vi.stubGlobal("fetch", mockApi({ "/api/sessions/Atlas/live": () => pending.promise }, true));
    render(<App />);
    await waitFor(() => expect(fetch).toHaveBeenCalledWith("/api/sessions/Atlas/live", expect.anything()));
    fireEvent.click(screen.getByRole("link", { name: "InterviewForge home" }));
    fireEvent.click(await screen.findByRole("button", { name: /Backend interview.*Continue/ }));
    await screen.findByText("Backend: explain your validation strategy?");
    await act(async () => pending.resolve(json(live("Atlas"))));
    expect(screen.queryByText("Atlas: explain your validation strategy?")).not.toBeInTheDocument();
    expect(screen.getByText("Backend: explain your validation strategy?")).toBeInTheDocument();
  });

  it("cannot navigate or overwrite another session when an old answer finishes", async () => {
    const pending = deferred<Response>();
    history.replaceState({}, "", "/sessions/Atlas");
    const transport = mockApi({ "/api/sessions/Atlas/operations": () => pending.promise }, true);
    vi.stubGlobal("fetch", transport); render(<App />);
    await screen.findByText("Atlas: explain your validation strategy?");
    fireEvent.change(screen.getByLabelText("Your answer"), { target: { value: "Persisted Atlas answer" } });
    fireEvent.click(screen.getByRole("button", { name: "Submit answer" }));
    await waitFor(() => expect(transport).toHaveBeenCalledWith("/api/sessions/Atlas/operations", expect.objectContaining({ method: "POST" })));
    fireEvent.click(screen.getByRole("link", { name: "InterviewForge home" }));
    fireEvent.click(await screen.findByRole("button", { name: /Backend interview.*Continue/ }));
    await screen.findByText("Backend: explain your validation strategy?");
    fireEvent.change(screen.getByLabelText("Your answer"), { target: { value: "Backend draft stays" } });
    await act(async () => pending.resolve(json({ id: "Atlas-op", kind: "answer", status: "ready" })));
    expect(location.pathname).toBe("/sessions/Backend");
    expect(screen.getByLabelText("Your answer")).toHaveValue("Backend draft stays");
  });

  it("preserves the current answer on a failed submission and ignores stale errors", async () => {
    const pending = deferred<Response>();
    history.replaceState({}, "", "/sessions/Atlas");
    vi.stubGlobal("fetch", mockApi({ "/api/sessions/Atlas/operations": async () => new Response(JSON.stringify({ detail: "Synthetic submission failure" }), { status: 503 }), "/api/sessions/Backend/live": () => pending.promise }, true));
    render(<App />); await screen.findByText("Atlas: explain your validation strategy?");
    fireEvent.change(screen.getByLabelText("Your answer"), { target: { value: "Keep this draft" } });
    fireEvent.click(screen.getByRole("button", { name: "Submit answer" }));
    await screen.findByText(/Synthetic submission failure.*Your answer is still here/);
    expect(screen.getByLabelText("Your answer")).toHaveValue("Keep this draft");
    fireEvent.click(screen.getByRole("link", { name: "InterviewForge home" }));
    fireEvent.click(await screen.findByRole("button", { name: /Backend interview.*Continue/ }));
    await waitFor(() => expect(fetch).toHaveBeenCalledWith("/api/sessions/Backend/live", expect.anything()));
    fireEvent.click(screen.getByRole("link", { name: "InterviewForge home" }));
    await act(async () => pending.resolve(new Response(JSON.stringify({ detail: "Stale error" }), { status: 503 })));
    expect(screen.queryByText("Stale error")).not.toBeInTheDocument();
  });

  it("rejects a response with a different session ID instead of displaying it", async () => {
    history.replaceState({}, "", "/sessions/Atlas/report");
    vi.stubGlobal("fetch", mockApi({ "/api/sessions/Atlas/report": async () => json(report("Backend")) }));
    render(<App />);
    await screen.findByText("The report did not match this session. Retry loading.");
    expect(screen.queryByRole("heading", { name: "Backend report" })).not.toBeInTheDocument();
  });

  it("does not expire a new sign-in when an old token request returns 401", async () => {
    const pending = deferred<Response>();
    const unauthorized = vi.fn(); window.addEventListener("interviewforge:unauthorized", unauthorized);
    vi.stubGlobal("fetch", () => pending.promise);
    const request = api.report("old-token", "Atlas").catch((error: Error) => error.message);
    localStorage.setItem("interviewforge_token", "new-token");
    pending.resolve(new Response(JSON.stringify({ detail: "Expired old token" }), { status: 401 }));
    expect(await request).toBe("Expired old token"); expect(unauthorized).not.toHaveBeenCalled();
    expect(localStorage.getItem("interviewforge_token")).toBe("new-token");
    window.removeEventListener("interviewforge:unauthorized", unauthorized);
  });

  it("restores a directly linked owned session absent from the cached list", async () => {
    history.replaceState({}, "", "/sessions/Direct/report");
    vi.stubGlobal("fetch", mockApi({ "/api/sessions/Direct": async () => json(session("Direct")), "/api/sessions/Direct/report": async () => json(report("Direct")) }));
    render(<App />); await screen.findByRole("heading", { name: "Direct report" });
    expect(fetch).toHaveBeenCalledWith("/api/sessions/Direct", expect.anything());
  });

  it("does not show a prior report when a foreign session is forbidden", async () => {
    history.replaceState({}, "", "/sessions/Foreign/report");
    vi.stubGlobal("fetch", mockApi({ "/api/sessions/Foreign": async () => new Response(JSON.stringify({ detail: "Session not found" }), { status: 404 }) }));
    render(<App />); await screen.findByText("Session not found");
    expect(screen.queryByRole("heading", { name: "Atlas report" })).not.toBeInTheDocument();
    expect(fetch).not.toHaveBeenCalledWith("/api/sessions/Foreign/report", expect.anything());
  });
});
