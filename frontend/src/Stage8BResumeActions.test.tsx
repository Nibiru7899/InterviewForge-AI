import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import type { ComponentProps } from "react";
import { afterEach, expect, it, vi } from "vitest";
import App from "./App";
import type AssessmentSetup from "./AssessmentSetup";
import { api, type Project } from "./api";

// Exercise App's real async callbacks without reproducing the setup wizard in each race.
vi.mock("./AssessmentSetup", () => ({ default: (props: ComponentProps<typeof AssessmentSetup>) => <div>
  <button onClick={() => { void props.onResume(props.resumes[1]); }}>Select alternate resume</button>
  <button onClick={props.onExtract}>Extract projects</button>
  <button onClick={() => { void props.onSaveProject(props.projects[0]); }}>Save project</button>
  {props.projects.map((p) => <span key={p.id}>{p.name}</span>)}
  <span>{props.selectedProject?.name}</span>
</div> }));

afterEach(() => {
  cleanup(); localStorage.clear(); sessionStorage.clear();
  history.replaceState({}, "", "/"); vi.restoreAllMocks(); vi.unstubAllGlobals();
});

it.each(["select", "extract", "save"] as const)("does not publish old-account %s results into the next workspace", async (action) => {
  const project: Project = { id: "project-A", name: "A-private-project", description: "synthetic", technologies: [], contribution: "", architecture: "", outcomes: [], metrics: [], uncertainties: [], source_span_ids: [], is_confirmed: true };
  const resumes = ["first", "second"].map((id) => ({ id, original_filename: `${id}.pdf`, redacted_text: "Synthetic", is_confirmed: true }));
  let resolve!: (value: Project[]) => void;
  const pending = new Promise<Project[]>((yes) => { resolve = yes; });
  vi.spyOn(api, "projects").mockImplementation(async (_token, id) => id === "second" && action === "select" ? pending : [project]);
  vi.spyOn(api, "extractProjects").mockReturnValue(pending);
  vi.spyOn(api, "updateProject").mockImplementation(() => pending.then((rows) => rows[0]));
  vi.spyOn(api, "confirmProject").mockResolvedValue(project);
  vi.spyOn(api, "login").mockResolvedValue({ access_token: "account-B" });
  vi.stubGlobal("fetch", vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const path = new URL(String(input), window.location.origin).pathname;
    const account = new Headers(init?.headers).get("Authorization") === "Bearer account-B" ? "B" : "A";
    const value = path === "/api/auth/me" ? { id: account, email: `${account.toLowerCase()}@example.com` }
      : path === "/api/resumes" && account === "A" ? resumes
      : path === "/api/consent" ? { hosted_processing: false, long_term_memory: false, revision: 1 } : [];
    return new Response(JSON.stringify(value), { status: 200 });
  }));
  localStorage.setItem("interviewforge_token", "account-A");
  history.replaceState({}, "", "/assessments/new");
  render(<App />);
  await screen.findByText("A-private-project");
  fireEvent.click(screen.getByRole("button", { name: { select: "Select alternate resume", extract: "Extract projects", save: "Save project" }[action] }));
  fireEvent.click(screen.getByRole("button", { name: "Sign out" }));
  fireEvent.change(screen.getByLabelText("Email"), { target: { value: "b@example.com" } });
  fireEvent.change(screen.getByLabelText("Password"), { target: { value: "synthetic-password-123" } });
  fireEvent.click(screen.getByRole("button", { name: "Create account" }));
  await screen.findByText("b@example.com");
  history.pushState({}, "", "/assessments/new"); fireEvent.popState(window);
  await screen.findByRole("button", { name: "Extract projects" });
  await act(async () => { resolve([project]); });
  expect(screen.queryByText("A-private-project")).not.toBeInTheDocument();
  expect(screen.queryByText(/Project facts confirmed|Project candidates refreshed/)).not.toBeInTheDocument();
});
