import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { api } from "./api";
import { JobTargeting } from "./JobTargeting";
import { VoiceAnswer, QuestionPlayback } from "./VoiceAnswer";
import App from "./App";

beforeEach(() => { vi.spyOn(api, "voiceConsent").mockResolvedValue({enabled:true, revision:1}); });

afterEach(() => { cleanup(); vi.restoreAllMocks(); vi.unstubAllGlobals(); sessionStorage.clear(); localStorage.clear(); history.replaceState({}, "", "/"); });

it("discards a late ASR response after switching to typed input", async () => {
  fakeMic();
  let resolve!: (value: {text:string;processing_ms:number;audio_seconds:number;real_time_factor:number})=>void;
  vi.spyOn(api,"transcribe").mockImplementation(()=>new Promise(done=>{resolve=done;}));
  vi.spyOn(api,"cancelVoice").mockResolvedValue({});
  const changed=vi.fn();
  render(<VoiceAnswer userId="user" sessionId="late" disabled={false} onTranscript={changed}/>);
  await waitFor(()=>expect(screen.getByRole("button",{name:"Record answer"})).toBeEnabled());
  fireEvent.click(screen.getByRole("button",{name:"Record answer"}));
  fireEvent.click(await screen.findByRole("button",{name:"Stop recording"}));
  await waitFor(()=>expect(api.transcribe).toHaveBeenCalled());
  fireEvent.click(screen.getByRole("button",{name:"Switch to typed answer"}));
  resolve({text:"Late text",processing_ms:10,audio_seconds:1,real_time_factor:.01});
  await waitFor(()=>expect(screen.getByRole("status")).toHaveTextContent("cancelled"));
  expect(screen.queryByLabelText("Reviewed transcript")).not.toBeInTheDocument();
  expect(changed).not.toHaveBeenCalled();
});

it("plays the displayed question using only a local voice", async () => {
  const speak=vi.fn();
  const local={localService:true,lang:"en-US",name:"Local"};
  vi.stubGlobal("speechSynthesis",{cancel:vi.fn(),speak,getVoices:()=>[
    {localService:false,lang:"en-US",name:"Remote"},local],addEventListener:vi.fn(),removeEventListener:vi.fn()});
  vi.stubGlobal("SpeechSynthesisUtterance",class {constructor(public text:string){} });
  render(<QuestionPlayback text="How do retries work?" disabled={false}/>);
  fireEvent.click(screen.getByRole("button",{name:"Play question"}));
  expect(speak.mock.calls[0][0].text).toBe("How do retries work?");
  expect(speak.mock.calls[0][0].voice).toBe(local);
});

function fakeMic() {
  const stop = vi.fn();
  vi.stubGlobal("navigator", { mediaDevices: { getUserMedia: vi.fn().mockResolvedValue({ getTracks: () => [{ stop }] }) } });
  class Recorder {
    static isTypeSupported() { return true; }
    state = "inactive";
    ondataavailable?: (event: { data: Blob }) => void;
    onstop?: () => void;
    start() { this.state = "recording"; }
    stop() { this.state = "inactive"; this.ondataavailable?.({ data: new Blob(["fake audio"]) }); this.onstop?.(); }
  }
  vi.stubGlobal("MediaRecorder", Recorder);
  return stop;
}

it("transcribes locally and requires review rather than auto-submitting", async () => {
  const stop = fakeMic();
  const onTranscript = vi.fn();
  vi.spyOn(api, "transcribe").mockResolvedValue({ text: "I tested retries.", processing_ms: 30, audio_seconds: 2, real_time_factor: 0.015 });
  render(<VoiceAnswer userId="user" sessionId="session" disabled={false} onTranscript={onTranscript} />);
  await waitFor(() => expect(screen.getByRole("button", { name: "Record answer" })).toBeEnabled());
  fireEvent.click(screen.getByRole("button", { name: "Record answer" }));
  await screen.findByRole("button", { name: "Stop recording" });
  fireEvent.click(screen.getByRole("button", { name: "Stop recording" }));
  await screen.findByLabelText("Reviewed transcript");
  expect(onTranscript).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole("button", { name: "Use transcript" }));
  await waitFor(()=>expect(onTranscript).toHaveBeenCalledWith("I tested retries."));
  expect(screen.getByText(/Transcript added to your draft/)).toBeInTheDocument();
  expect(stop).toHaveBeenCalled();
  expect(sessionStorage.getItem("interviewforge:voice-metrics:session")).toContain("asr_processing_ms");
});

it("keeps text input available after ASR failure and permits retry", async () => {
  fakeMic();
  const onTranscript = vi.fn();
  vi.spyOn(api, "transcribe").mockRejectedValue(new Error("Local voice model is not installed; text answers still work"));
  render(<VoiceAnswer userId="user" sessionId="session" disabled={false} onTranscript={onTranscript} />);
  await waitFor(() => expect(screen.getByRole("button", { name: "Record answer" })).toBeEnabled());
  fireEvent.click(screen.getByRole("button", { name: "Record answer" }));
  fireEvent.click(await screen.findByRole("button", { name: "Stop recording" }));
  await screen.findByText(/Local voice model is not installed/);
  expect(onTranscript).not.toHaveBeenCalled();
  expect(screen.getByRole("button", { name: "Record answer" })).toBeEnabled();
});

it("explains microphone unavailability without losing the answer", async () => {
  vi.stubGlobal("navigator", {});
  render(<VoiceAnswer userId="user" sessionId="session" disabled={false} onTranscript={vi.fn()} />);
  await waitFor(() => expect(screen.getByRole("button", { name: "Record answer" })).toBeEnabled());
  fireEvent.click(screen.getByRole("button", { name: "Record answer" }));
  expect(await screen.findByText(/Microphone recording is unavailable/)).toBeInTheDocument();
});

it("shows unmapped JD requirements and retains the reviewed draft", async () => {
  vi.spyOn(api, "previewJob").mockResolvedValue({ requirements: [{ text: "Quantum optics", kind: "required", topic_ids: [] }] });
  const change = vi.fn();
  render(<JobTargeting roleId="backend-engineer" text="Quantum optics" onChange={change} />);
  fireEvent.click(screen.getByText(/Interview me for this job/));
  fireEvent.click(screen.getByRole("button", { name: "Preview mapping" }));
  expect(await screen.findByText("Not covered by this role catalog")).toBeInTheDocument();
  fireEvent.change(screen.getByLabelText("Reviewed job description"), { target: { value: "Python" } });
  expect(change).toHaveBeenCalledWith("Python");
});

it("preserves reviewed voice text across refresh and a failed answer submission", async () => {
  fakeMic();
  localStorage.setItem("interviewforge_token", "test-token");
  history.replaceState({}, "", "/sessions/voice-session");
  vi.spyOn(api, "transcribe").mockResolvedValue({ text: "I tested retries.", processing_ms: 30, audio_seconds: 2, real_time_factor: 0.015 });
  vi.stubGlobal("fetch", vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const path = new URL(String(input), window.location.origin).pathname;
    if (path.endsWith("/operations") && init?.method === "POST") return new Response(JSON.stringify({ detail: "Temporary failure" }), { status: 503 });
    const responses: Record<string, unknown> = {
      "/api/auth/me": { id: "user", email: "synthetic@example.com" },
      "/api/roles": [], "/api/resumes": [],
      "/api/sessions": [{ id: "voice-session", role_id: "backend-engineer", status: "active", mode: "adaptive_role", display_title: "Backend Engineer" }],
      "/api/consent": { hosted_processing: true, long_term_memory: false },
      "/api/sessions/voice-session/live": { session_id: "voice-session", status: "active", mode: "adaptive_role", question_number: 1, question_budget: 12, elapsed_seconds: 0, time_budget_seconds: 2700, turn: { id: "turn", category: "API design", question: "How do you handle retries?" } },
    };
    return new Response(JSON.stringify(responses[path] ?? null), { status: 200 });
  }));
  const view = render(<App />);
  fireEvent.change(await screen.findByRole("textbox", { name: /your answer/i }), { target: { value: "Typed context" } });
  await waitFor(() => expect(screen.getByRole("button", { name: "Record answer" })).toBeEnabled());
  fireEvent.click(screen.getByRole("button", { name: "Record answer" }));
  fireEvent.click(await screen.findByRole("button", { name: "Stop recording" }));
  await screen.findByLabelText("Reviewed transcript");
  fireEvent.click(screen.getByRole("button", { name: "Use transcript" }));
  await waitFor(() => expect(screen.getByRole("textbox", { name: /your answer/i })).toHaveValue("Typed context\nI tested retries."));
  await waitFor(() => expect(sessionStorage.getItem("interviewforge:draft:user:voice-session:turn")).toBe("Typed context\nI tested retries."));
  view.unmount();
  render(<App />);
  expect(await screen.findByRole("textbox", { name: /your answer/i })).toHaveValue("Typed context\nI tested retries.");
  fireEvent.click(screen.getByRole("button", { name: /submit answer/i }));
  await screen.findByText(/answer is still here/i);
  expect(screen.getByRole("textbox", { name: /your answer/i })).toHaveValue("Typed context\nI tested retries.");
});
