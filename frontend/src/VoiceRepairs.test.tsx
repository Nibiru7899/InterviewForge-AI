import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { api } from "./api";
import { VoiceAnswer } from "./VoiceAnswer";
import { clearVoiceDrafts, readVoiceDraft, voiceKey, type VoiceDraft } from "./voiceDrafts";

afterEach(() => { cleanup(); vi.restoreAllMocks(); vi.unstubAllGlobals(); sessionStorage.clear(); localStorage.clear(); });

function microphone() {
  const stop = vi.fn();
  vi.stubGlobal("navigator", {mediaDevices: {getUserMedia: vi.fn().mockResolvedValue({getTracks: () => [{stop}]})}});
  class Recorder {
    static isTypeSupported() { return true; }
    state = "inactive";
    ondataavailable?: (event: {data: Blob}) => void;
    onstop?: () => void;
    start() { this.state = "recording"; }
    stop() { this.state = "inactive"; this.ondataavailable?.({data: new Blob(["audio"])}); this.onstop?.(); }
  }
  vi.stubGlobal("MediaRecorder", Recorder);
  return stop;
}

it("unmount releases microphone without cancelling a server result with a lost response", async () => {
  const stop = microphone();
  vi.spyOn(api, "voiceConsent").mockResolvedValue({enabled: true, revision: 1});
  vi.spyOn(api, "transcribe").mockImplementation(() => new Promise(() => {}));
  const cancel = vi.spyOn(api, "cancelVoice").mockResolvedValue({});
  const view = render(<VoiceAnswer userId="user" sessionId="lost" disabled={false} onTranscript={vi.fn()} />);
  await waitFor(() => expect(screen.getByRole("button", {name: "Record answer"})).toBeEnabled());
  fireEvent.click(screen.getByRole("button", {name: "Record answer"}));
  fireEvent.click(await screen.findByRole("button", {name: "Stop recording"}));
  await waitFor(() => expect(api.transcribe).toHaveBeenCalled());
  view.unmount();
  expect(stop).toHaveBeenCalled();
  expect(cancel).not.toHaveBeenCalled();
  vi.spyOn(api, "voiceResult").mockResolvedValue({status: "ready", text: "Recovered only", expires_at: new Date(Date.now()+60000).toISOString()});
  const used=vi.fn();
  render(<VoiceAnswer userId="user" sessionId="lost" disabled={false} onTranscript={used} />);
  expect(await screen.findByLabelText("Reviewed transcript")).toHaveValue("Recovered only");
  expect(used).not.toHaveBeenCalled();
});

const saved = (expiresAt=Date.now()+60000): VoiceDraft => ({userId:"user",sessionId:"session",turnId:"current",revision:1,requestId:"original-request",expiresAt,text:"Private review",reviewed:true});

it("discards expired, malformed, legacy, wrong-owner and revoked drafts without changing typed work", () => {
  const key=voiceKey("user","session","current");
  sessionStorage.setItem("interviewforge:draft:user:session:turn","Typed work");
  for(const value of [saved(Date.now()-1), {...saved(),userId:"other"}, {...saved(),revision:0}, {...saved(),expiresAt:null}, "old text"]){
    sessionStorage.setItem(key,JSON.stringify(value));
    expect(readVoiceDraft("user","session","current",1)).toBeNull();
    expect(sessionStorage.getItem(key)).toBeNull();
  }
  sessionStorage.setItem("interviewforge:voice-review:session:current","legacy");
  expect(readVoiceDraft("user","session","current",1)).toBeNull();
  sessionStorage.setItem(key,JSON.stringify(saved()));
  expect(readVoiceDraft("other","session","current",1)).toBeNull();
  clearVoiceDrafts();
  expect(sessionStorage.getItem(key)).toBeNull();
  expect(sessionStorage.getItem("interviewforge:draft:user:session:turn")).toBe("Typed work");
});

it("expires a mounted review and preserves the absolute expiry through edits", async () => {
  vi.spyOn(api,"voiceConsent").mockResolvedValue({enabled:true,revision:1});
  const key=voiceKey("user","session","current"), expiresAt=Date.now()+300;
  sessionStorage.setItem(key,JSON.stringify(saved(expiresAt)));
  render(<VoiceAnswer userId="user" sessionId="session" disabled={false} onTranscript={vi.fn()}/>);
  fireEvent.change(await screen.findByLabelText("Reviewed transcript"),{target:{value:"Edited review"}});
  expect(JSON.parse(sessionStorage.getItem(key)!).expiresAt).toBe(expiresAt);
  await waitFor(()=>expect(screen.queryByLabelText("Reviewed transcript")).not.toBeInTheDocument());
  expect(sessionStorage.getItem(key)).toBeNull();
});

it("revocation clears a ready review and explicit cancel invalidates its request", async () => {
  const consent=vi.spyOn(api,"voiceConsent").mockResolvedValue({enabled:true,revision:1});
  const cancel=vi.spyOn(api,"cancelVoice").mockResolvedValue({});
  const key=voiceKey("user","session","current");
  sessionStorage.setItem(key,JSON.stringify(saved()));
  render(<VoiceAnswer userId="user" sessionId="session" disabled={false} onTranscript={vi.fn()}/>);
  await screen.findByLabelText("Reviewed transcript");
  consent.mockResolvedValue({enabled:false,revision:2});
  window.dispatchEvent(new Event("interviewforge:voice-consent"));
  await waitFor(()=>expect(screen.queryByLabelText("Reviewed transcript")).not.toBeInTheDocument());
  expect(cancel).toHaveBeenCalledWith("","session","original-request");
  expect(sessionStorage.getItem(key)).toBeNull();
});

it("rechecks consent before Use transcript even without a local revocation event", async () => {
  const consent=vi.spyOn(api,"voiceConsent").mockResolvedValue({enabled:true,revision:1});
  vi.spyOn(api,"cancelVoice").mockResolvedValue({});
  sessionStorage.setItem(voiceKey("user","session","current"),JSON.stringify(saved()));
  const used=vi.fn();
  render(<VoiceAnswer userId="user" sessionId="session" disabled={false} onTranscript={used}/>);
  await screen.findByLabelText("Reviewed transcript");
  consent.mockResolvedValue({enabled:false,revision:2});
  fireEvent.click(screen.getByRole("button",{name:"Use transcript"}));
  await waitFor(()=>expect(screen.queryByLabelText("Reviewed transcript")).not.toBeInTheDocument());
  expect(used).not.toHaveBeenCalled();
});

it("does not recover deleted review text over an explicit empty edit on refresh", async () => {
  vi.spyOn(api,"voiceConsent").mockResolvedValue({enabled:true,revision:1});
  const recovery=vi.spyOn(api,"voiceResult");
  const key=voiceKey("user","session","current");
  sessionStorage.setItem(key,JSON.stringify(saved()));
  const view=render(<VoiceAnswer userId="user" sessionId="session" disabled={false} onTranscript={vi.fn()}/>);
  fireEvent.change(await screen.findByLabelText("Reviewed transcript"),{target:{value:""}});
  await waitFor(()=>expect(JSON.parse(sessionStorage.getItem(key)!).text).toBe(""));
  view.unmount();
  render(<VoiceAnswer userId="user" sessionId="session" disabled={false} onTranscript={vi.fn()}/>);
  await waitFor(()=>expect(screen.getByRole("button",{name:"Record answer"})).toBeEnabled());
  expect(recovery).not.toHaveBeenCalled();
});
