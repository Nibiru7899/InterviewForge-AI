import { useEffect, useRef, useState } from "react";
import type { LiveSession } from "./api";
import { VoiceAnswer, QuestionPlayback } from "./VoiceAnswer";
import { GenerationNotice } from "./GenerationNotice";
import ConfirmAction from "./ConfirmAction";
import { wordCount } from "./wordCount";

type Props = { userId: string; live: LiveSession; busy: boolean; hostedEnabled: boolean; onEnableHosted: () => Promise<void>; onAction: (action: "answer" | "pause" | "resume" | "finish", answer?: string, key?: string) => Promise<boolean>; onClarify: (text: string) => Promise<{ clarification: string }> };
export default function LiveInterview({ userId, live, busy, hostedEnabled, onEnableHosted, onAction, onClarify }: Props) {
  const draftKey = `interviewforge:draft:${userId}:${live.session_id}:${live.turn?.id ?? "pending"}`;
  const [voiceBusy, setVoiceBusy] = useState(false);
  const [answer, setAnswer] = useState(() => {
    // The parent has loaded this live session through the authenticated owner API.
    const legacyKey = `interviewforge:draft:${live.session_id}`;
    const saved = sessionStorage.getItem(draftKey) ?? sessionStorage.getItem(legacyKey) ?? "";
    sessionStorage.removeItem(legacyKey);
    return saved;
  });
  const [key, setKey] = useState(crypto.randomUUID());
  const [clarification, setClarification] = useState("");
  const offlineKey = `interviewforge:offline-choice:${userId}:${live.session_id}`;
  const [offlineTurn, setOfflineTurn] = useState(() => sessionStorage.getItem(offlineKey));
  const offline = live.generation_state === "standard_fallback";
  const offlineAllowed = !offline || offlineTurn === live.turn?.id;
  const sending = useRef(false);
  const question = useRef<HTMLHeadingElement>(null);
  const minutes = Math.max(0, Math.ceil((live.time_budget_seconds - live.elapsed_seconds) / 60));
  useEffect(() => { sessionStorage.setItem(draftKey, answer); }, [answer, draftKey]);
  useEffect(() => { question.current?.focus({ preventScroll: true }); }, [live.turn?.id]);
  async function submit() {
    if (sending.current || busy || voiceBusy || !answer.trim() || !offlineAllowed) return;
    sending.current = true;
    try {
      if (await onAction("answer", answer, key)) {
        if (sessionStorage.getItem(draftKey) === null || sessionStorage.getItem(draftKey) === answer) { setAnswer(""); sessionStorage.removeItem(draftKey); }
        setKey(crypto.randomUUID()); setClarification("");
      }
    } finally { sending.current = false; }
  }
  if (live.status === "paused") return <section className="paused-workspace"><span className="status">Paused</span><h2>Your place and answer draft are saved.</h2><p className="muted">Return to the same question when you’re ready.</p><button className="primary" disabled={busy} onClick={() => onAction("resume")}>Resume</button></section>;
  return <section className="live-studio" aria-label="Live interview workspace">
    <header className="live-studio-toolbar"><div><h2>{live.display_title || live.project_name || live.role_name || "Interview"}</h2><span className="muted">Question {live.question_number} of {live.question_budget} · {live.turn?.category}</span><span className="pl-dots" aria-hidden="true">{Array.from({ length: Math.min(live.question_budget, 20) }, (_, n) => <i key={n} className={n + 1 < live.question_number ? "done" : n + 1 === live.question_number ? "current" : ""} />)}</span></div><div className="live-session-controls"><span className="live-clock">{minutes} active min remaining</span><button className="secondary" disabled={busy || voiceBusy} onClick={() => onAction("pause")}>Pause</button><ConfirmAction label="Finish" title="Finish this interview?" description="Your submitted answers will be used for the completed report. The current unsubmitted draft is not assessment evidence." confirmLabel="Finish interview" disabled={busy || voiceBusy} onConfirm={() => onAction("finish")} /></div></header>
    {offline && <GenerationNotice message={live.generation_message} enabled={hostedEnabled} busy={busy} onEnable={onEnableHosted} onContinueOffline={!offlineAllowed ? () => { if (live.turn) { sessionStorage.setItem(offlineKey, live.turn.id); setOfflineTurn(live.turn.id); } } : undefined} onPause={() => { void onAction("pause"); }} />}
    {!offline && live.generation_message && <p role="status">{live.generation_message}</p>}
    {live.turn && !offlineAllowed && <p className="muted">Your saved offline question: {live.turn.question}</p>}
    {live.turn && offlineAllowed && <div className="live-studio-layout"><div className={busy ? "live-writing pl-busy" : "live-writing"}><article className="live-question"><h3 ref={question} tabIndex={-1}>{live.turn.question}</h3><QuestionPlayback text={live.turn.question} disabled={busy || voiceBusy} />{clarification && <p className="clarification" role="status">{clarification}</p>}<button className="text-button" disabled={busy} onClick={async () => { try { setClarification((await onClarify("Please restate the question without revealing the rubric.")).clarification); } catch { setClarification("Clarification could not load. Your answer is unchanged; please try again."); } }}>Clarify question</button></article><details className="voice-disclosure"><summary>Voice input</summary><VoiceAnswer userId={userId} sessionId={live.session_id} turnId={live.turn.id} onBusyChange={setVoiceBusy} disabled={busy} onTranscript={(text) => setAnswer((current) => current ? `${current}\n${text}` : text)} /></details><div className="answer-editor"><div className="panel-heading"><label htmlFor="interview-answer">Your answer</label><small>{answer.trim() ? "Draft saved in this browser" : "Your draft stays in this browser"}</small><small className="pl-wordcount">{wordCount(answer)} {wordCount(answer) === 1 ? "word" : "words"}</small></div><textarea id="interview-answer" rows={12} value={answer} onChange={(event) => setAnswer(event.target.value)} onKeyDown={(event) => { if ((event.ctrlKey || event.metaKey) && event.key === "Enter") { event.preventDefault(); void submit(); } }} /></div><div className="submission-bar">{busy && <span className="pl-processing-bar" aria-hidden="true" />}<small>{busy ? "Processing your answer. Your place is saved." : "Submit when you’re ready to continue."}</small><span className="pl-submit"><kbd className="pl-hint">Ctrl / Cmd + Enter</kbd><button className="primary" disabled={busy || voiceBusy || !answer.trim()} onClick={() => void submit()}>{busy ? "Evaluating and preparing next…" : "Submit answer"}</button></span></div></div><aside className="interview-utilities"><h3>While you answer</h3><p>Explain your approach and the decisions behind it. You can ask for clarification or pause.</p><details><summary>Keyboard shortcut</summary><p><kbd>Ctrl / Cmd Enter</kbd> submits a non-empty answer. Enter inserts a new line.</p></details><p className="interview-note">Feedback is available after completion.</p></aside></div>}
  </section>;
}
