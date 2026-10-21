export type VoiceDraft = { userId: string; sessionId: string; turnId: string; revision: number; requestId: string; expiresAt: number; text: string; reviewed: boolean };
export const voiceKey = (userId: string, sessionId: string, turnId: string) => `interviewforge:voice-review:${userId}:${sessionId}:${turnId}`;

export function clearVoiceDrafts() {
  for (const key of Object.keys(sessionStorage)) if (key.startsWith("interviewforge:voice-")) sessionStorage.removeItem(key);
}

export function readVoiceDraft(userId: string, sessionId: string, turnId: string, revision: number): VoiceDraft | null {
  const key = voiceKey(userId, sessionId, turnId);
  // Legacy reviews have no trustworthy retention deadline.
  sessionStorage.removeItem(`interviewforge:voice-review:${sessionId}:${turnId}`);
  sessionStorage.removeItem(`interviewforge:voice-review:${sessionId}:${turnId}:request`);
  try {
    const value = JSON.parse(sessionStorage.getItem(key) ?? "null") as VoiceDraft | null;
    if (value && value.userId === userId && value.sessionId === sessionId && value.turnId === turnId && value.revision === revision && Number.isFinite(value.expiresAt) && value.expiresAt > Date.now() && typeof value.text === "string" && typeof value.reviewed === "boolean" && typeof value.requestId === "string") return value;
  } catch { /* Discard malformed browser storage. */ }
  sessionStorage.removeItem(key);
  return null;
}
