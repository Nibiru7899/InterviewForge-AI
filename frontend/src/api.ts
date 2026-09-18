import type { ConsentResponse, LiveSessionResponse, ProgressResponse, ProjectResponse, ReportResponse, ResumeResponse, RoleResponse, SessionResponse } from "./generated/api";

export type Role = RoleResponse;
export type Resume = ResumeResponse;
export type Session = SessionResponse;
export type LiveSession = LiveSessionResponse;
export type Report = ReportResponse;
export type Progress = ProgressResponse;
export type Consent = ConsentResponse & { hosted_processing: boolean; long_term_memory: boolean };
export type Project = ProjectResponse;

const baseUrl = import.meta.env.VITE_API_BASE_URL ?? (import.meta.env.DEV ? "http://127.0.0.1:8000/api" : "/api");

async function request<T>(path: string, token?: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${baseUrl}${path}`, { ...init, headers: { ...(init?.headers ?? {}), ...(token ? { Authorization: `Bearer ${token}` } : {}) } });
  if (response.status === 401 && token) window.dispatchEvent(new Event("interviewforge:unauthorized"));
  if (!response.ok) {
    const body = await response.json().catch(() => ({ detail: "Request failed" }));
    throw new Error(typeof body.detail === "string" ? body.detail : "Request failed");
  }
  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
}

const json = (body: unknown): RequestInit => ({ method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });

export const api = {
  login: (email: string, password: string, register = false) => request<{ access_token: string }>(`/auth/${register ? "register" : "login"}`, undefined, json({ email, password })),
  me: (token: string) => request<{ id: string; email: string }>("/auth/me", token),
  roles: (token: string) => request<Role[]>("/roles", token),
  resumes: (token: string) => request<Resume[]>("/resumes", token),
  sessions: (token: string) => request<Session[]>("/sessions", token),
  consent: (token: string) => request<Consent>("/consent", token),
  updateConsent: (token: string, hosted_processing: boolean, long_term_memory: boolean) => request<Consent>("/consent", token, { ...json({ hosted_processing, long_term_memory }), method: "PUT" }),
  uploadResume: (token: string, file: File) => { const body = new FormData(); body.append("file", file); return request<Resume>("/resumes", token, { method: "POST", body }); },
  confirmResume: (token: string, id: string, corrected_redacted_text: string) => request<{ version_id: string }>(`/resumes/${id}/confirm`, token, json({ corrected_redacted_text })),
  projects: (token: string, resumeId: string) => request<Project[]>(`/resumes/${resumeId}/projects`, token),
  extractProjects: (token: string, resumeId: string) => request<Project[]>(`/resumes/${resumeId}/projects/extract`, token, { method: "POST" }),
  updateProject: (token: string, resumeId: string, project: Project) => request<Project>(`/resumes/${resumeId}/projects/${project.id}`, token, { ...json(project), method: "PATCH" }),
  confirmProject: (token: string, resumeId: string, projectId: string) => request<Project>(`/resumes/${resumeId}/projects/${projectId}/confirm`, token, { method: "POST" }),
  createSession: (token: string, role_id: string | undefined, resume_id: string, mode: "adaptive_role" | "project_deep_dive", project_id?: string) => request<Session>("/sessions", token, json({ ...(role_id ? { role_id } : {}), resume_id, mode, project_id })),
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
  deleteAccount: (token: string, password: string) => request<void>("/privacy/account", token, { ...json({ password }), method: "DELETE" }),
};
