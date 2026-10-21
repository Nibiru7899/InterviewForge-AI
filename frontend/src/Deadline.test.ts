import { afterEach, expect, it, vi } from "vitest";
import { api } from "./api";
import { executeOperation, waitForOperation } from "./interviewOperations";
import type { OperationResponse } from "./generated/api";

const operation: OperationResponse = { id: "synthetic-op", session_id: "synthetic-session", kind: "answer", request_key: "synthetic-key", status: "evaluating", retryable: false, message: null };
afterEach(() => { vi.restoreAllMocks(); vi.unstubAllGlobals(); vi.useRealTimers(); sessionStorage.clear(); localStorage.clear(); });

it("bounds a stalled fetch and aborts it without deleting a draft", async () => {
  vi.useFakeTimers();
  const fetch = vi.fn<typeof globalThis.fetch>(() => new Promise<Response>(() => {})); vi.stubGlobal("fetch", fetch);
  sessionStorage.setItem("interviewforge:draft:synthetic-session", "retained draft");
  const checked = expect(api.liveInterview("synthetic-token", "synthetic-session")).rejects.toThrow("Request timed out");
  await vi.advanceTimersByTimeAsync(15001); await checked;
  expect(fetch.mock.calls[0][1]?.signal?.aborted).toBe(true);
  expect(sessionStorage.getItem("interviewforge:draft:synthetic-session")).toBe("retained draft");
});

it("bounds the entire polling wait even when status requests never resolve", async () => {
  vi.useFakeTimers();
  vi.spyOn(api, "operationStatus").mockReturnValue(new Promise(() => {}));
  sessionStorage.setItem("interviewforge:draft:synthetic-session", "accepted answer");
  sessionStorage.setItem("interviewforge:operation:synthetic-session", "submission-key");
  const checked = expect(waitForOperation("synthetic-token", "synthetic-session", operation)).rejects.toThrow("Reconnect");
  await vi.advanceTimersByTimeAsync(60001); await checked;
  expect(sessionStorage.getItem("interviewforge:draft:synthetic-session")).toBe("accepted answer");
  expect(sessionStorage.getItem("interviewforge:operation:synthetic-session")).toBe("submission-key");
});

it("ignores late completion after timeout instead of clearing the saved draft", async () => {
  vi.useFakeTimers();
  let resolve!: (value: OperationResponse) => void;
  vi.spyOn(api, "operationStatus").mockReturnValue(new Promise((done) => { resolve = done; }));
  const live = vi.spyOn(api, "liveInterview");
  sessionStorage.setItem("interviewforge:draft:synthetic-session", "accepted answer");
  const checked = expect(waitForOperation("synthetic-token", "synthetic-session", operation)).rejects.toThrow("Reconnect");
  await vi.advanceTimersByTimeAsync(60001); await checked;
  resolve({ ...operation, status: "ready" }); await vi.advanceTimersByTimeAsync(0);
  expect(live).not.toHaveBeenCalled();
  expect(sessionStorage.getItem("interviewforge:draft:synthetic-session")).toBe("accepted answer");
});

it("preserves an edited draft while a submitted answer finishes", async () => {
  vi.useFakeTimers();
  sessionStorage.setItem("interviewforge:draft:synthetic-session", "submitted answer");
  vi.spyOn(api, "operationStatus").mockResolvedValue({ ...operation, status: "ready" });
  vi.spyOn(api, "liveInterview").mockResolvedValue({ session_id: "synthetic-session" } as Awaited<ReturnType<typeof api.liveInterview>>);
  const pending = waitForOperation("synthetic-token", "synthetic-session", operation);
  sessionStorage.setItem("interviewforge:draft:synthetic-session", "new unsent draft");
  await vi.advanceTimersByTimeAsync(750); await pending;
  expect(sessionStorage.getItem("interviewforge:draft:synthetic-session")).toBe("new unsent draft");
});

it("preserves edits made before the answer acceptance response arrives", async () => {
  let resolve!: (value: OperationResponse) => void;
  vi.spyOn(api, "operation").mockReturnValue(new Promise((done) => { resolve = done; }));
  vi.spyOn(api, "liveInterview").mockResolvedValue({ session_id: "synthetic-session" } as Awaited<ReturnType<typeof api.liveInterview>>);
  sessionStorage.setItem("interviewforge:draft:synthetic-session", "submitted answer");
  const pending = executeOperation("token", "synthetic-session", "answer", "submitted answer", "original-key");
  sessionStorage.setItem("interviewforge:draft:synthetic-session", "new draft before POST returns");
  resolve({ ...operation, status: "ready" }); await pending;
  expect(sessionStorage.getItem("interviewforge:draft:synthetic-session")).toBe("new draft before POST returns");
});
