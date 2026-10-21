import { api, ApiError, type LiveSession } from "./api";
import type { OperationResponse } from "./generated/api";

/** Turns transport failures into candidate-safe wording without leaking browser/network internals. */
export function describeFailure(error: unknown, fallback: string): string {
  if (error instanceof ApiError) return error.message.replace(/[.\s]+$/, "");
  if (error instanceof DOMException && error.name === "AbortError") return "The request was interrupted. Reconnect to check whether it completed";
  if (error instanceof TypeError) return "The connection was lost. Reconnect to check whether it completed";
  if (error instanceof Error && error.message) return error.message.replace(/[.\s]+$/, "");
  return fallback;
}

const transient = (error: unknown) => !(error instanceof ApiError) || error.status >= 500;

export async function waitForOperation(token: string, sessionId: string, initial: OperationResponse, onStatus?: (value: string) => void, submittedDraft?: string): Promise<LiveSession> {
  let cancelled = false;
  const originalDraft = submittedDraft ?? sessionStorage.getItem(`interviewforge:draft:${sessionId}`);
  let timer: ReturnType<typeof setTimeout> | undefined;
  const expired = new Promise<never>((_, reject) => {
    timer = setTimeout(() => { cancelled = true; reject(new Error("Processing is still running. Reconnect to restore it; your answer is saved.")); }, 60000);
  });
  const check = () => { if (cancelled) throw new Error("Processing wait ended; reconnect safely."); };
  const poll = async (): Promise<LiveSession> => {
  let operation = initial;
  let failures = 0;
  // A disconnected browser stops polling; the persisted job and draft remain recoverable.
  while (!cancelled) {
    if (operation.status === "ready") {
      const live = await api.liveInterview(token, sessionId);
      check();
      const transcriptTime = sessionStorage.getItem(`interviewforge:transcript-time:${sessionId}`);
      if (operation.kind === "answer" && transcriptTime) {
        const metricsKey = `interviewforge:voice-metrics:${sessionId}`;
        const metrics = JSON.parse(sessionStorage.getItem(metricsKey) ?? "{}");
        sessionStorage.setItem(metricsKey, JSON.stringify({ ...metrics,
          transcript_to_next_question_ms: Date.now() - Number(transcriptTime),
          scope: "Browser measurement includes candidate review and network polling time.",
        }));
        sessionStorage.removeItem(`interviewforge:transcript-time:${sessionId}`);
      }
      if (operation.kind === "answer" && sessionStorage.getItem(`interviewforge:draft:${sessionId}`) === originalDraft) sessionStorage.removeItem(`interviewforge:draft:${sessionId}`);
      sessionStorage.removeItem(`interviewforge:operation:${sessionId}`);
      onStatus?.("");
      return live;
    }
    if (operation.status === "failed") throw new Error(operation.message ?? "Processing failed. Retry safely.");
    onStatus?.(operation.phase === "queued" ? "Waiting for a processing slot. You can reconnect safely…" : operation.status === "evaluating" ? "Evaluating your answer…" : operation.status === "updating" ? "Updating assessment…" : operation.kind === "finish" ? "Preparing your report…" : "Preparing your next question…");
    await new Promise((resolve) => setTimeout(resolve, 750));
    check();
    // One or two brief connection/5xx blips must not abandon a job the server is still running.
    try { operation = await api.operationStatus(token, sessionId, operation.id); failures = 0; }
    catch (error) { check(); if (!transient(error) || ++failures > 2) throw error; continue; }
    check();
  }
  throw new Error("Processing is still running. Reconnect to restore it; your answer is saved.");
  };
  try { return await Promise.race([poll(), expired]); }
  finally { cancelled = true; clearTimeout(timer); }
}

export async function executeOperation(token: string, sessionId: string, kind: "start" | "answer" | "finish", answer?: string, key?: string, onStatus?: (value: string) => void): Promise<LiveSession> {
  const storageKey = `interviewforge:operation:${sessionId}`;
  const saved = JSON.parse(sessionStorage.getItem(storageKey) ?? "null") as { kind: string; key: string } | null;
  const requestKey = saved?.kind === kind ? saved.key : key ?? crypto.randomUUID();
  // Save before POST: a lost response must not turn a retry into a different submission.
  sessionStorage.setItem(storageKey, JSON.stringify({ kind, key: requestKey }));
  const operation = await api.operation(token, sessionId, kind, requestKey, answer);
  sessionStorage.setItem(storageKey, JSON.stringify({ kind, key: requestKey, id: operation.id }));
  return waitForOperation(token, sessionId, operation, onStatus, kind === "answer" ? answer : undefined);
}

export async function recoverOperation(token: string, sessionId: string, onStatus?: (value: string) => void, retry = false): Promise<LiveSession> {
  let operation = await api.currentOperation(token, sessionId);
  const saved = JSON.parse(sessionStorage.getItem(`interviewforge:operation:${sessionId}`) ?? "null") as { id?: string; key: string } | null;
  if (!operation || (operation.status === "ready" && saved?.id !== operation.id && saved?.key !== operation.request_key)) return api.liveInterview(token, sessionId);
  if (operation.status === "failed" && retry) operation = await api.retryOperation(token, sessionId, operation.id);
  return waitForOperation(token, sessionId, operation, onStatus);
}
