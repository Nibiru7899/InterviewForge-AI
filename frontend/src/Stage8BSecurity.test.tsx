import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import App from "./App";
import { api, type Resume } from "./api";

describe("Stage 8B account isolation", () => {
  afterEach(() => {
    cleanup(); localStorage.clear(); sessionStorage.clear();
    history.replaceState({}, "", "/"); vi.restoreAllMocks(); vi.unstubAllGlobals();
  });

  it.each(["upload-ready", "upload-failed", "confirm-ready", "confirm-failed"])("ignores an old account's %s response after sign-out and account switch", async (action) => {
    localStorage.setItem("interviewforge_token", "account-A");
    history.replaceState({}, "", "/resume");
    let resolve!: (value: Resume) => void;
    let reject!: (error: Error) => void;
    const pending = new Promise<Resume>((yes, no) => { resolve = yes; reject = no; });
    vi.spyOn(api, "uploadResume").mockReturnValue(pending);
    vi.spyOn(api, "confirmResume").mockImplementation(() => pending.then(() => ({ version_id: "version-A" })));
    vi.spyOn(api, "login").mockResolvedValue({ access_token: "account-B" });
    vi.stubGlobal("fetch", vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const path = new URL(String(input), window.location.origin).pathname;
      const account = new Headers(init?.headers).get("Authorization") === "Bearer account-B" ? "B" : "A";
      const value = path === "/api/auth/me" ? { id: `user-${account}`, email: `${account.toLowerCase()}@synthetic.invalid` }
        : path === "/api/resumes" && account === "A" && action.startsWith("confirm") ? [{ id: "A-private", original_filename: "A-private.pdf", redacted_text: "A-private content", is_confirmed: false }]
        : path === "/api/consent" ? { hosted_processing: false, long_term_memory: false, revision: 1 } : [];
      return new Response(JSON.stringify(value), { status: 200 });
    }));
    render(<App />);
    await screen.findByText("a@synthetic.invalid");
    if (action.startsWith("confirm")) {
      fireEvent.click(screen.getByRole("button", { name: "Confirm this version" }));
      expect(api.confirmResume).toHaveBeenCalledOnce();
    } else {
      fireEvent.change(screen.getByLabelText("Upload resume"), { target: { files: [new File(["synthetic"], "A-private.pdf", { type: "application/pdf" })] } });
      expect(api.uploadResume).toHaveBeenCalledOnce();
    }
    fireEvent.click(screen.getByRole("button", { name: "Sign out" }));
    fireEvent.change(screen.getByLabelText("Email"), { target: { value: "b@synthetic.invalid" } });
    fireEvent.change(screen.getByLabelText("Password"), { target: { value: "synthetic-password-123" } });
    fireEvent.click(screen.getByRole("button", { name: "Create account" }));
    await waitFor(() => expect(localStorage.getItem("interviewforge_token")).toBe("account-B"));
    await screen.findByText("b@synthetic.invalid");
    history.pushState({}, "", "/resume"); fireEvent.popState(window);
    await screen.findByText("Add your interview context");
    await act(async () => {
      if (action.endsWith("ready")) resolve({ id: "A-private", original_filename: "A-private.pdf", redacted_text: "A-private content", is_confirmed: false });
      else reject(new Error("A-private upload failure"));
    });
    expect(screen.queryByText("A-private.pdf")).not.toBeInTheDocument();
    expect(screen.queryByDisplayValue("A-private content")).not.toBeInTheDocument();
    expect(screen.queryByText("A-private upload failure")).not.toBeInTheDocument();
    if (action.startsWith("upload")) expect(localStorage.getItem("interviewforge:selected-resume:a@synthetic.invalid")).toBeNull();
  });
});
