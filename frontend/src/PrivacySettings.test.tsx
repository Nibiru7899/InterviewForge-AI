import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import PrivacySettings from "./PrivacySettings";
import { ApiError, type Consent } from "./api";
import App from "./App";

const consent: Consent = { hosted_processing: false, long_term_memory: false, revision: 1, updated_at: "2026-10-13T00:00:00Z" };
const props = () => ({ consent, busy: false, onSave: vi.fn().mockResolvedValue({ ...consent, hosted_processing: true, revision: 2 }), onReload: vi.fn().mockResolvedValue(consent), onExport: vi.fn(), onDelete: vi.fn() });
afterEach(() => { cleanup(); vi.restoreAllMocks(); vi.unstubAllGlobals(); localStorage.clear(); history.replaceState({}, "", "/"); });

it("keeps unsaved drafts on failure, retries and only acknowledges committed success", async () => {
  const input = props(); input.onSave.mockRejectedValueOnce(new Error("Save failed"));
  render(<PrivacySettings {...input} />);
  fireEvent.click(screen.getByRole("checkbox", { name: /Use hosted/ }));
  fireEvent.click(screen.getByRole("button", { name: "Save preferences" }));
  await screen.findByRole("alert");
  expect(screen.queryByText("Preferences saved.")).not.toBeInTheDocument();
  expect(screen.getByRole("checkbox", { name: /Use hosted/ })).toBeChecked();
  fireEvent.click(screen.getByRole("button", { name: "Retry saving" }));
  await screen.findByText("Preferences saved.");
  expect(input.onSave).toHaveBeenLastCalledWith(true, false, 1);
});

it("shows saving and prevents double submits and editing during persistence", async () => {
  let resolve!: (value: Consent) => void;
  const input = props(); input.onSave.mockReturnValue(new Promise<Consent>((done) => { resolve = done; }));
  render(<PrivacySettings {...input} />);
  fireEvent.click(screen.getByRole("button", { name: "Save preferences" }));
  const saving = screen.getByRole("button", { name: "Saving preferences…" });
  expect(saving).toBeDisabled(); fireEvent.click(saving);
  expect(input.onSave).toHaveBeenCalledTimes(1);
  expect(screen.getByRole("checkbox", { name: /Use hosted/ })).toBeDisabled();
  await act(async () => resolve(consent));
  await screen.findByText("Preferences saved.");
});

it("blocks stale-tab resubmission until authoritative consent is reloaded", async () => {
  const input = props(); input.onSave.mockRejectedValue(new ApiError("Changed in another tab", 409));
  render(<PrivacySettings {...input} />);
  fireEvent.click(screen.getByRole("checkbox", { name: /Use hosted/ }));
  fireEvent.click(screen.getByRole("button", { name: "Save preferences" }));
  await screen.findByRole("alert");
  expect(screen.getByRole("button", { name: "Retry saving" })).toBeDisabled();
  fireEvent.click(screen.getByRole("button", { name: "Reload saved preferences" }));
  await waitFor(() => expect(screen.getByRole("checkbox", { name: /Use hosted/ })).not.toBeChecked());
  expect(screen.queryByText("Preferences saved.")).not.toBeInTheDocument();
});

it("loads privacy from its route with retry rather than showing stale controls", async () => {
  localStorage.setItem("interviewforge_token", "synthetic-token");
  history.replaceState({}, "", "/settings/privacy");
  let fail = true;
  vi.stubGlobal("fetch", vi.fn(async (url: string) => {
    const data = url === "/api/consent" ? consent : url === "/api/auth/me" ? { email: "synthetic@example.com" } : [];
    if (url === "/api/consent" && fail) return new Response(JSON.stringify({ detail: "Load failed" }), { status: 503 });
    return new Response(JSON.stringify(data), { status: 200 });
  }));
  render(<App />);
  await screen.findByRole("button", { name: "Retry loading" });
  expect(screen.queryByRole("checkbox")).not.toBeInTheDocument();
  fail = false; fireEvent.click(screen.getByRole("button", { name: "Retry loading" }));
  await screen.findByRole("checkbox", { name: /Use hosted/ });
});

it("shows export failure without changing saved consent and permits retry", async () => {
  const input = props(); input.onExport.mockRejectedValueOnce(new Error("Export interrupted"));
  render(<PrivacySettings {...input} />);
  fireEvent.click(screen.getByRole("button", { name: "Export my data" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("Export interrupted");
  expect(screen.getByRole("button", { name: "Export my data" })).toBeEnabled();
  expect(input.onSave).not.toHaveBeenCalled();
});
