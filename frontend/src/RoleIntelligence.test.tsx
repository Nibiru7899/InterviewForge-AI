import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import App from "./App";
import { JobTargeting } from "./JobTargeting";
import { api } from "./api";

afterEach(() => { cleanup(); vi.restoreAllMocks(); vi.unstubAllGlobals(); localStorage.clear(); history.replaceState({}, "", "/"); });

it("creates a role interview without inventing a resume", async () => {
  localStorage.setItem("interviewforge_token", "synthetic-token");
  const created = vi.spyOn(api, "createSession").mockRejectedValue(new Error("Synthetic stop after creation request"));
  vi.stubGlobal("fetch", vi.fn(async (input: RequestInfo | URL) => {
    const responses: Record<string, unknown> = {
      "/api/auth/me": { id: "synthetic", email: "synthetic@example.com" },
      "/api/roles": [{ id: "backend-engineer", name: "Backend Engineer", version: "v2.0", competencies: [] }],
      "/api/resumes": [], "/api/sessions": [], "/api/consent": { hosted_processing: true, long_term_memory: false },
    };
    return new Response(JSON.stringify(responses[new URL(String(input), location.origin).pathname] ?? null));
  }));
  render(<App />);
  fireEvent.click(await screen.findByRole("button", { name: "New assessment" }));
  fireEvent.click(screen.getByRole("button", { name: "Choose context" }));
  fireEvent.click(screen.getByRole("checkbox", { name: "Continue without a resume" }));
  fireEvent.click(screen.getByRole("radio", { name: /Backend Engineer/ }));
  fireEvent.click(screen.getByRole("button", { name: "Review configuration" }));
  fireEvent.click(screen.getByRole("button", { name: "Create session" }));
  await waitFor(() => expect(created).toHaveBeenCalledWith("synthetic-token", "backend-engineer", undefined, "adaptive_role", undefined, "", undefined));
});

it("requires an explicit review and invalidates it when the description changes", async () => {
  vi.spyOn(api, "previewJob").mockResolvedValue({ digest: "a".repeat(64), requirements: [{ text: "SQL", kind: "required", topic_ids: ["backend.databases.indexes"] }] });
  const confirm = vi.fn(); const change = vi.fn();
  render(<JobTargeting roleId="backend-engineer" text="Required SQL" onChange={change} onConfirm={confirm} />);
  fireEvent.click(screen.getByText(/Interview me for this job/));
  fireEvent.click(screen.getByRole("button", { name: "Preview mapping" }));
  fireEvent.click(await screen.findByRole("checkbox", { name: /I reviewed these priorities/ }));
  expect(confirm).toHaveBeenCalledWith("a".repeat(64));
  fireEvent.change(screen.getByLabelText("Reviewed job description"), { target: { value: "Required Redis" } });
  expect(change).toHaveBeenCalledWith("Required Redis");
  expect(screen.queryByRole("checkbox")).not.toBeInTheDocument();
});
