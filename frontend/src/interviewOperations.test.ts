import { afterEach, describe, expect, it, vi } from "vitest";
import { api, ApiError } from "./api";
import type { OperationResponse } from "./generated/api";
import { describeFailure, executeOperation, recoverOperation, waitForOperation } from "./interviewOperations";

const operation: OperationResponse = { id: "operation-1", session_id: "session-1", kind: "answer", status: "preparing", retryable: false, message: null, request_key: "original-key" };
const live = { session_id: "session-1", role_name: "Backend Engineer", display_title: "Backend Engineer", status: "active", mode: "adaptive_role", project_name: null, generation_state: "dynamic", question_number: 2, question_budget: 12, elapsed_seconds: 10, time_budget_seconds: 2700, can_resume: false, stopping_reason: null, turn: { id: "turn-2", sequence: 2, category: "API", question: "How do you validate the next boundary?" } };

describe("Recoverable interview operations", () => {
  afterEach(() => { sessionStorage.clear(); vi.restoreAllMocks(); vi.useRealTimers(); });

  it("polls evaluating and preparing states, then clears only the submitted draft", async () => {
    vi.useFakeTimers();
    sessionStorage.setItem("interviewforge:draft:session-1", "submitted answer");
    vi.spyOn(api, "operationStatus").mockResolvedValueOnce({ ...operation, status: "evaluating" }).mockResolvedValueOnce({ ...operation, status: "ready" });
    vi.spyOn(api, "liveInterview").mockResolvedValue(live);
    const onStatus = vi.fn();
    const pending = waitForOperation("token", "session-1", operation, onStatus);
    await vi.advanceTimersByTimeAsync(1500);
    expect(await pending).toEqual(live);
    expect(onStatus).toHaveBeenCalledWith("Evaluating your answer…");
    expect(sessionStorage.getItem("interviewforge:draft:session-1")).toBeNull();
  });

  it("preserves draft and submission key after a lost response", async () => {
    sessionStorage.setItem("interviewforge:draft:session-1", "saved answer");
    const create = vi.spyOn(api, "operation").mockRejectedValueOnce(new Error("Disconnected")).mockResolvedValue({ ...operation, status: "ready" });
    vi.spyOn(api, "liveInterview").mockResolvedValue(live);
    await expect(executeOperation("token", "session-1", "answer", "saved answer", "original-key")).rejects.toThrow("Disconnected");
    expect(sessionStorage.getItem("interviewforge:draft:session-1")).toBe("saved answer");
    await executeOperation("token", "session-1", "answer", "saved answer", "new-key-after-refresh");
    expect(create.mock.calls[1][3]).toBe("original-key");
  });

  it("recovers a persisted pending operation after refresh", async () => {
    vi.useFakeTimers();
    vi.spyOn(api, "currentOperation").mockResolvedValue(operation);
    vi.spyOn(api, "operationStatus").mockResolvedValue({ ...operation, status: "ready" });
    vi.spyOn(api, "liveInterview").mockResolvedValue(live);
    const pending = recoverOperation("token", "session-1");
    await vi.advanceTimersByTimeAsync(750);
    expect(await pending).toEqual(live);
    expect(api.operationStatus).toHaveBeenCalledWith("token", "session-1", "operation-1");
  });

  it("retries a failed operation without resending or changing its answer", async () => {
    vi.spyOn(api, "currentOperation").mockResolvedValue({ ...operation, status: "failed", retryable: true });
    vi.spyOn(api, "retryOperation").mockResolvedValue({ ...operation, status: "ready" });
    vi.spyOn(api, "liveInterview").mockResolvedValue(live);
    expect(await recoverOperation("token", "session-1", undefined, true)).toEqual(live);
    expect(api.retryOperation).toHaveBeenCalledWith("token", "session-1", "operation-1");
  });

  it("does not erase a new answer draft when the latest job already completed", async () => {
    sessionStorage.setItem("interviewforge:draft:session-1", "new unsubmitted answer");
    vi.spyOn(api, "currentOperation").mockResolvedValue({ ...operation, status: "ready" });
    vi.spyOn(api, "liveInterview").mockResolvedValue(live);
    await recoverOperation("token", "session-1");
    expect(sessionStorage.getItem("interviewforge:draft:session-1")).toBe("new unsubmitted answer");
  });
  it("survives brief status-poll connection blips but not repeated or client errors", async () => {
    vi.useFakeTimers();
    vi.spyOn(api, "liveInterview").mockResolvedValue(live);
    const status = vi.spyOn(api, "operationStatus").mockRejectedValueOnce(new TypeError("Failed to fetch")).mockResolvedValueOnce({ ...operation, status: "ready" });
    const pending = waitForOperation("token", "session-1", operation);
    await vi.advanceTimersByTimeAsync(2000);
    expect(await pending).toEqual(live);
    expect(status).toHaveBeenCalledTimes(2);

    status.mockReset().mockRejectedValue(new ApiError("Not found", 404));
    const denied = waitForOperation("token", "session-1", operation);
    const assertion = expect(denied).rejects.toThrow("Not found");
    await vi.advanceTimersByTimeAsync(2000);
    await assertion;
    expect(status).toHaveBeenCalledTimes(1);
  });

  it("describes failures without browser internals or doubled punctuation", () => {
    expect(describeFailure(new TypeError("Failed to fetch"), "x")).toBe("The connection was lost. Reconnect to check whether it completed");
    expect(describeFailure(new Error("Processing is still running. Reconnect to restore it; your answer is saved."), "x")).toBe("Processing is still running. Reconnect to restore it; your answer is saved");
    expect(describeFailure("weird", "Fallback")).toBe("Fallback");
  });
});
