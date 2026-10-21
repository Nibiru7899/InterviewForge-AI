import type { ConsentResponse, LiveSessionResponse, ProgressResponse, ProjectResponse, ReportResponse, ResumeResponse, RoleResponse, SessionResponse, RevisionQuestionResponse, OperationResponse } from "./generated/api";
import type { CandidateResume } from "./generated/api";

export type Role = RoleResponse;
export type Resume = ResumeResponse;
export type Session = SessionResponse;
export type LiveSession = LiveSessionResponse;
export type Report = ReportResponse;
export type Progress = ProgressResponse;
export type Consent = ConsentResponse & { hosted_processing: boolean; long_term_memory: boolean };
export type Project = ProjectResponse;
export type RevisionQuestion = RevisionQuestionResponse;
export type CoachTopic = { id: string; name: string; role_id: string; competency_id: string; competency_name: string; importance: number; prerequisites: string[] };
export type CoachResponse = { role_id: string | null; topics: CoachTopic[] };
export type InterviewMode = "adaptive_role" | "project_deep_dive" | "combined_adaptive";

// Both development (Vite) and production (Nginx) proxy /api to FastAPI. Keeping
// browser requests same-origin prevents local CORS failures altogether.
const baseUrl = "/api";

export class ApiError extends Error {
  constructor(message: string, public readonly status: number) { super(message); }
}

async function request<T>(path: string, token?: string, init?: RequestInit, timeoutMs = 15000): Promise<T> {
  const controller = new AbortController();
  const abort = () => controller.abort(init?.signal?.reason);
  if (init?.signal?.aborted) abort();
  init?.signal?.addEventListener("abort", abort, { once: true });
  let timer: ReturnType<typeof setTimeout> | undefined;
  let ended = false;
  const timedOut = new Promise<never>((_, reject) => {
    timer = setTimeout(() => { reject(new Error("Request timed out. Reconnect to check completion before retrying; your draft is retained.")); controller.abort(); }, timeoutMs);
  });
  const perform = async (): Promise<T> => {
  const response = await fetch(`${baseUrl}${path}`, { ...init, signal: controller.signal, headers: { ...(init?.headers ?? {}), ...(token ? { Authorization: `Bearer ${token}` } : {}) } });
  if (ended) throw new Error("Request wait ended. Reconnect safely.");
  if (response.status === 401 && token && localStorage.getItem("interviewforge_token") === token) window.dispatchEvent(new Event("interviewforge:unauthorized"));
  if (!response.ok) {
    const body = await response.json().catch(() => ({ detail: "Request failed" }));
    throw new ApiError(typeof body.detail === "string" ? body.detail : "Request failed", response.status);
  }
  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
  };
  try { return await Promise.race([perform(), timedOut]); }
  finally { ended = true; clearTimeout(timer); init?.signal?.removeEventListener("abort", abort); }
}

const json = (body: unknown): RequestInit => ({ method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });

export const api = {
  learningCoach: (token: string, roleId?: string) => request<CoachResponse>(`/learning/coach${roleId ? `?role_id=${encodeURIComponent(roleId)}` : ""}`, token),
  learningJourneys: (token: string, planId?: string) => request<import("./generated/api").JourneyView[]>(`/learning/journeys${planId ? `?plan_id=${encodeURIComponent(planId)}` : ""}`, token),
  learningJourney: (token: string, id: string) => request<import("./generated/api").JourneyView>(`/learning/journeys/${id}`, token),
  activateLearning: (token: string, id: string, body: import("./generated/api").ActivateRequest) => request<import("./generated/api").JourneyView>(`/learning/plans/${id}/activate`, token, json(body)),
  learningActivity: (token: string, id: string, offset = 0) => request<import("./generated/api").ActivityView[]>(`/learning/journeys/${id}/activity?offset=${offset}`, token),
  recordLearning: (token: string, id: string, body: import("./generated/api").ActivityRequest) => request<import("./generated/api").JourneyView>(`/learning/tasks/${id}/activity`, token, json(body)),
  assessLearning: (token: string, id: string, body: import("./generated/api").AssessmentTaskRequest) => request<import("./generated/api").JourneyView>(`/learning/tasks/${id}/assessments`, token, json(body)),
  attachLearningAssessment: (token: string, id: string, body: import("./generated/api").AttachRequest) => request<import("./generated/api").JourneyView>(`/learning/journeys/${id}/assessments`, token, json(body)),
  learningOrigin: (token: string, id: string) => request<import("./generated/api").LearningOrigin | null>(`/learning/sessions/${id}/origin`, token),
  learningTargets: (token: string) => request<import("./generated/api").LearningTarget[]>("/learning/targets", token),
  learningCatalog: (token: string) => request<import("./generated/api").CatalogResponse>("/learning/catalog", token),
  learningPlans: (token: string, offset = 0) => request<import("./generated/api").PlanResponse[]>(`/learning/plans${offset ? `?offset=${offset}` : ""}`, token),
  learningPlan: (token: string, id: string) => request<import("./generated/api").PlanResponse>(`/learning/plans/${id}`, token),
  createLearningPlan: (token: string, body: import("./generated/api").PlanRequest) => request<import("./generated/api").PlanResponse>("/learning/plans", token, json(body)),
  resumeStructure: (token: string, id: string) => request<CandidateResume>(`/resumes/${id}/structure`, token),
  reviewResumeStructure: (token: string, id: string, body: CandidateResume) => request<CandidateResume>(`/resumes/${id}/structure`, token, { ...json(body), method: "PATCH" }),
  transcribe: (token: string, id: string, audio: Blob, signal?: AbortSignal, key?: string) => request<{ text: string; processing_ms: number; audio_seconds: number; real_time_factor: number | null; expires_at?: string | null }>(`/sessions/${id}/transcriptions`, token, { method: "POST", headers: { "Content-Type": audio.type, ...(key ? { "Idempotency-Key": key } : {}) }, body: audio, signal }, 65000),
  voiceConsent: (token: string) => request<{enabled:boolean; revision:number}>("/voice/consent", token),
  saveVoiceConsent: (token: string, enabled: boolean, revision: number) => request<{enabled:boolean; revision:number}>("/voice/consent", token, {...json({enabled, revision}),method:"PUT"}),
  voiceResult: (token: string, id: string, key: string) => request<{status:string; text?:string; phase?:string; error?:string; expires_at?:string | null}>(`/sessions/${id}/transcriptions/${encodeURIComponent(key)}`,token),
  cancelVoice: (token: string, id: string, key: string) => request(`/sessions/${id}/transcriptions/${encodeURIComponent(key)}`,token,{method:"DELETE"}),
  previewJob: (token: string, role_id: string, text: string) => request<{ digest?: string; requirements: { text: string; kind: string; topic_ids: string[] }[] }>("/job-targeting/preview", token, json({ role_id, text })),
  studyExport: (token: string, id: string) => request<Record<string, unknown>>(`/sessions/${id}/research-export`, token),
  revisionQuestions: (token: string, query = "") => request<RevisionQuestion[]>(`/revision/questions${query ? `?${query}` : ""}`, token),
  revisionQuestion: (token: string, id: string) => request<RevisionQuestion>(`/revision/questions/${id}`, token),
  bookmarkRevision: (token: string, id: string, bookmarked: boolean) => request<RevisionQuestion>(`/revision/questions/${id}`, token, { ...json({ bookmarked }), method: "PATCH" }),
  revisionAttempt: (token: string, id: string, answer: string, idempotency_key: string) => request<RevisionQuestion>(`/revision/questions/${id}/attempts`, token, json({ answer, idempotency_key })),
  login: (email: string, password: string, register = false) => request<{ access_token: string }>(`/auth/${register ? "register" : "login"}`, undefined, json({ email, password })),
  me: (token: string) => request<{ id: string; email: string }>("/auth/me", token),
  roles: (token: string) => request<Role[]>("/roles", token),
  resumes: (token: string) => request<Resume[]>("/resumes", token),
  sessions: (token: string) => request<Session[]>("/sessions", token),
  session: (token: string, id: string) => request<Session>(`/sessions/${id}`, token),
  consent: (token: string) => request<Consent>("/consent", token),
  updateConsent: (token: string, hosted_processing: boolean, long_term_memory: boolean, expected_revision?: number) => request<Consent>("/consent", token, { ...json({ hosted_processing, long_term_memory, expected_revision }), method: "PUT" }),
  uploadResume: (token: string, file: File) => { const body = new FormData(); body.append("file", file); return request<Resume>("/resumes", token, { method: "POST", body }); },
  confirmResume: (token: string, id: string, corrected_redacted_text: string) => request<{ version_id: string }>(`/resumes/${id}/confirm`, token, json({ corrected_redacted_text })),
  projects: (token: string, resumeId: string) => request<Project[]>(`/resumes/${resumeId}/projects`, token),
  extractProjects: (token: string, resumeId: string) => request<Project[]>(`/resumes/${resumeId}/projects/extract`, token, { method: "POST" }),
  updateProject: (token: string, resumeId: string, project: Project) => request<Project>(`/resumes/${resumeId}/projects/${project.id}`, token, { ...json(project), method: "PATCH" }),
  confirmProject: (token: string, resumeId: string, projectId: string) => request<Project>(`/resumes/${resumeId}/projects/${projectId}/confirm`, token, { method: "POST" }),
  createSession: (token: string, role_id: string | undefined, resume_id: string | undefined, mode: InterviewMode, project_id?: string, job_description?: string, job_target_digest?: string) => request<Session>("/sessions", token, json({ ...(role_id ? { role_id } : {}), resume_id, mode, project_id, job_description, job_target_digest })),
  operation: (token: string, id: string, kind: "start" | "answer" | "finish", idempotency_key: string, answer?: string) => request<OperationResponse>(`/sessions/${id}/operations`, token, json({ kind, idempotency_key, answer })),
  currentOperation: (token: string, id: string) => request<OperationResponse | null>(`/sessions/${id}/operations/current`, token),
  operationStatus: (token: string, id: string, operationId: string) => request<OperationResponse>(`/sessions/${id}/operations/${operationId}`, token),
  retryOperation: (token: string, id: string, operationId: string) => request<OperationResponse>(`/sessions/${id}/operations/${operationId}/retry`, token, { method: "POST" }),
  startInterview: (token: string, id: string) => request<LiveSession>(`/sessions/${id}/start`, token, { method: "POST" }),
  liveInterview: (token: string, id: string) => request<LiveSession>(`/sessions/${id}/live`, token),
  answerInterview: (token: string, id: string, answer: string, idempotency_key: string) => request<LiveSession>(`/sessions/${id}/answers`, token, json({ answer, idempotency_key })),
  clarify: (token: string, id: string, text: string) => request<{ clarification: string }>(`/sessions/${id}/clarifications`, token, json({ request: text })),
  pauseInterview: (token: string, id: string) => request<LiveSession>(`/sessions/${id}/pause`, token, { method: "POST" }),
  resumeInterview: (token: string, id: string) => request<LiveSession>(`/sessions/${id}/resume`, token, { method: "POST" }),
  finishInterview: (token: string, id: string) => request<LiveSession>(`/sessions/${id}/finish`, token, { method: "POST" }),
  report: (token: string, id: string) => request<Report>(`/sessions/${id}/report`, token),
  practiceGap: (token: string, sessionId: string, competencyId: string) => request<Session>(`/sessions/${sessionId}/skill-gaps/${competencyId}/practice`, token, { method: "POST" }),
  progress: (token: string) => request<Progress[]>("/progress", token),
  exportData: (token: string) => request<Record<string, unknown>>("/privacy/export", token),
  deleteSession: (token: string, id: string) => request<void>(`/sessions/${id}`, token, { method: "DELETE" }),
  deleteAccount: (token: string, password: string) => request<void>("/privacy/account", token, { ...json({ password }), method: "DELETE" }),
};
