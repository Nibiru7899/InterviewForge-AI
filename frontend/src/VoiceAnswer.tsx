import { useEffect, useRef, useState } from "react";
import { api } from "./api";
import { clearVoiceDrafts, readVoiceDraft, voiceKey, type VoiceDraft } from "./voiceDrafts";

type VoiceState = "idle" | "requesting" | "recording" | "stopping" | "uploading" | "transcribing" | "ready" | "editing" | "cancelled" | "failed" | "unavailable";
const working = (value: VoiceState) => ["requesting", "recording", "stopping", "uploading", "transcribing"].includes(value);

export function LocalVoiceConsent() {
  const token = localStorage.getItem("interviewforge_token") ?? "";
  const [preference, setPreference] = useState({enabled:false, revision:0});
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => { let valid=true; api.voiceConsent(token).then(value=>{if(valid && value && typeof value.enabled === "boolean") setPreference(value);}).catch(()=>{}); return()=>{valid=false;}; }, [token]);
  return <div className="voice-preference"><label><input type="checkbox" checked={preference.enabled} disabled={busy} onChange={async event=>{
    const enabled=event.target.checked; setBusy(true); setMessage("");
    try { const saved=await api.saveVoiceConsent(token,enabled,preference.revision); setPreference(saved); if(!saved.enabled) clearVoiceDrafts(); window.dispatchEvent(new Event("interviewforge:voice-consent")); }
    catch(error){setMessage((error as Error).message);} finally{setBusy(false);}
  }}/> Allow local microphone transcription</label><small>Audio is temporary. Encrypted unsubmitted transcripts expire after ten minutes. Separate from AI evaluation consent.</small>{message && <p role="alert">{message}</p>}</div>;
}

export function VoiceAnswer({userId, sessionId, turnId = "current", disabled, onTranscript, onBusyChange}: {
  userId:string; sessionId:string; turnId?:string; disabled:boolean; onTranscript:(text:string)=>void; onBusyChange?:(busy:boolean)=>void;
}) {
  const token=localStorage.getItem("interviewforge_token") ?? "";
  const storage=voiceKey(userId,sessionId,turnId);
  const [status,setStatus]=useState<VoiceState>("idle");
  const [review,setReview]=useState("");
  const draft=useRef<VoiceDraft|null>(null), revision=useRef<number|null>(null);
  const preferenceVersion=useRef(0);
  const [message,setMessage]=useState("");
  const [allowed,setAllowed]=useState(false);
  const mounted=useRef(true), generation=useRef(0), edits=useRef(0);
  const recording=useRef<MediaRecorder|null>(null), stream=useRef<MediaStream|null>(null);
  const timer=useRef<ReturnType<typeof setTimeout>>();
  const polling=useRef<ReturnType<typeof setInterval>>();
  const controller=useRef<AbortController|null>(null), blob=useRef<Blob|null>(null);
  const current=useRef(""), active=useRef(false);
  const stopTracks=()=>stream.current?.getTracks().forEach(track=>track.stop());
  const preference = async()=>{
    const version=++preferenceVersion.current;
    try {const value=await api.voiceConsent(token); if(mounted.current && version===preferenceVersion.current){setAllowed(Boolean(value?.enabled)); if(!value?.enabled || (revision.current!==null && revision.current!==value.revision)) {void cancel();} revision.current=value.revision; return value;}}
    catch {if(mounted.current && version===preferenceVersion.current) {setAllowed(false);setReview("");}}
  };
  useEffect(()=>{
    mounted.current=true;
    const changed=()=>{void preference();};
    void preference().then(value=>{
      if(!mounted.current || !value?.enabled)return;
      const saved=readVoiceDraft(userId,sessionId,turnId,value.revision);
      if(!saved)return;
      draft.current=saved; current.current=saved.requestId;
      if(saved.reviewed){setReview(saved.text);setStatus("editing");}
      else void recover();
    });
    window.addEventListener("interviewforge:voice-consent",changed);
    return()=>{
      // eslint-disable-next-line react-hooks/exhaustive-deps -- This counter invalidates async work; it is not a DOM ref.
      mounted.current=false; generation.current++; clearTimeout(timer.current); clearInterval(polling.current); controller.current?.abort();
      if(recording.current?.state==="recording") recording.current.stop(); stopTracks();
      window.removeEventListener("interviewforge:voice-consent",changed);
    };
    // Session/turn remount owns this recording lifecycle; no draft callback belongs in dependencies.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  },[userId,sessionId,turnId,token]);
  useEffect(()=>{onBusyChange?.(working(status));},[status,onBusyChange]);
  useEffect(()=>{
    if(!draft.current)return;
    draft.current.text=review; sessionStorage.setItem(storage,JSON.stringify(draft.current));
    const expiry=setTimeout(()=>{draft.current=null;current.current="";setReview("");sessionStorage.removeItem(storage);setStatus("idle");setMessage("Unsubmitted voice review expired. Your answer draft is unchanged.");},Math.max(0,draft.current.expiresAt-Date.now()));
    return()=>clearTimeout(expiry);
  },[review,storage]);
  async function cancel() {
    generation.current++; active.current=false; clearTimeout(timer.current); clearInterval(polling.current); controller.current?.abort(); blob.current=null;
    if(recording.current?.state==="recording") recording.current.stop(); stopTracks();
    const key=current.current;
    setStatus("cancelled"); setMessage("Recording cancelled. Your typed answer is unchanged.");
    setReview(""); draft.current=null; sessionStorage.removeItem(storage);
    if(key) try{await api.cancelVoice(token,sessionId,key);}catch{setMessage("Cancellation could not be confirmed. Recover status before recording again.");}
  }
  async function transcribe(audio:Blob) {
    const serial=++generation.current, editVersion=edits.current;
    const key=crypto.randomUUID(); current.current=key; active.current=true;
    draft.current={userId,sessionId,turnId,revision:revision.current!,requestId:key,expiresAt:Date.now()+600000,text:review,reviewed:Boolean(review)};
    sessionStorage.setItem(storage,JSON.stringify(draft.current)); setStatus("uploading"); setMessage("");
    const abort=new AbortController(); controller.current=abort;
    const valid=()=>mounted.current && generation.current===serial;
    const poll=setInterval(()=>{void api.voiceResult(token,sessionId,key).then(value=>{
      if(valid() && active.current && value.phase==="transcribing") setStatus("transcribing");
    }).catch(()=>{});},750); polling.current=poll;
    try {
      const result=await api.transcribe(token,sessionId,audio,abort.signal,key);
      if(!valid())return;
      if(draft.current){draft.current.expiresAt=result.expires_at?Date.parse(result.expires_at):draft.current.expiresAt;draft.current.reviewed=true;}
      if(edits.current===editVersion){setReview(result.text);setStatus("ready");}else setStatus("editing");
      setMessage("Review and edit the transcript, then choose Use transcript. Nothing has been submitted.");
      sessionStorage.setItem(`interviewforge:voice-metrics:${sessionId}`,JSON.stringify({asr_processing_ms:result.processing_ms,audio_seconds:result.audio_seconds,real_time_factor:result.real_time_factor}));
    } catch(error) {if(valid()){setStatus("failed");setMessage((error as Error).message);}}
    finally {clearInterval(poll);if(valid())active.current=false;}
  }
  async function record() {
    if(active.current || !allowed)return;
    active.current=true; const serial=++generation.current; setStatus("requesting");setMessage("");
    window.speechSynthesis?.cancel();
    try {
      if(!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder==="undefined") throw new Error("Microphone recording is unavailable. You can still type your answer.");
      const input=await navigator.mediaDevices.getUserMedia({audio:true});
      if(!mounted.current || serial!==generation.current){input.getTracks().forEach(track=>track.stop());return;}
      stream.current=input;
      const mime=["audio/webm;codecs=opus","audio/mp4","audio/ogg;codecs=opus","audio/webm"].find(value=>MediaRecorder.isTypeSupported(value));
      if(!mime)throw new Error("No supported recording format. Type your answer.");
      const capture=new MediaRecorder(input,{mimeType:mime}); recording.current=capture;
      const chunks:BlobPart[]=[]; let size=0;
      capture.ondataavailable=event=>{size+=event.data.size;if(size>8*1024*1024){void cancel();setMessage("Recording exceeded 8 MiB. Type or record a shorter answer.");}else if(event.data.size)chunks.push(event.data);};
      capture.onerror=()=>{void cancel();setStatus("failed");setMessage("Recording failed. Your typed answer is preserved.");};
      capture.onstop=()=>{
        clearTimeout(timer.current);stopTracks();
        if(!mounted.current || serial!==generation.current)return;
        active.current=false; blob.current=new Blob(chunks,{type:mime}); void transcribe(blob.current);
      };
      capture.start(1000);setStatus("recording");
      timer.current=setTimeout(()=>{if(capture.state==="recording"){setStatus("stopping");capture.stop();}},60000);
    }catch(error){stopTracks();active.current=false;if(mounted.current && serial===generation.current){setStatus("unavailable");setMessage((error as Error).message);}}
  }
  async function recover() {
    const key=current.current, serial=generation.current, editVersion=edits.current;
    if(!key || !draft.current || draft.current.expiresAt<=Date.now())return;
    try{const value=await api.voiceResult(token,sessionId,key);if(!mounted.current || serial!==generation.current || edits.current!==editVersion)return;
      if(value.text && value.expires_at && draft.current){draft.current.expiresAt=Date.parse(value.expires_at);draft.current.reviewed=true;if(draft.current.expiresAt<=Date.now())return;if(!review)setReview(value.text);setStatus("ready");setMessage("Recovered transcript. Review before using it.");}
      else {setMessage(`Recording ${value.status}. Record again if it was interrupted or expired.`);if(value.status!=="running"){setReview("");draft.current=null;sessionStorage.removeItem(storage);}}
    }catch(error){if(mounted.current && serial===generation.current)setMessage((error as Error).message);}
  }
  async function acceptTranscript() {
    const serial=generation.current, editVersion=edits.current, text=review;
    const permission=await preference();
    if(!mounted.current || serial!==generation.current || editVersion!==edits.current)return;
    if(!permission?.enabled || !draft.current || draft.current.revision!==permission.revision)return;
    if(!Number.isFinite(draft.current.expiresAt) || draft.current.expiresAt<=Date.now()) {
      setReview("");draft.current=null;sessionStorage.removeItem(storage);setMessage("Voice review expired. Your answer draft is unchanged.");return;
    }
    generation.current++;onTranscript(text);setReview("");draft.current=null;current.current="";blob.current=null;setStatus("idle");sessionStorage.removeItem(storage);setMessage("Transcript added to your draft. Submit the answer when ready.");
  }
  return <div className="voice-answer">
    <LocalVoiceConsent/>
    <div className="live-actions"><button type="button" className="secondary" disabled={disabled || !allowed || (working(status) && status!=="recording")} onClick={()=>{
      if(status==="recording"){setStatus("stopping");if(recording.current?.state==="recording")recording.current.stop();}else void record();
    }}>{status==="recording"?"Stop recording":"Record answer"}</button>
    {(working(status) || review) && <button type="button" className="text-button" onClick={()=>void cancel()}>Cancel recording</button>}
    <button type="button" className="text-button" onClick={()=>void cancel()}>Switch to typed answer</button></div>
    <small>Local transcription · 60-second chunks · temporary audio · review required</small>
    <p role="status" aria-live="polite">{status.replaceAll("_"," ")}{message?` · ${message}`:""}</p>
    {review && <><label>Reviewed transcript<textarea rows={4} value={review} onChange={event=>{edits.current++;setReview(event.target.value);if(!active.current)setStatus("editing");}}/></label><button type="button" className="secondary" disabled={disabled || !allowed || working(status)} onClick={()=>void acceptTranscript()}>Use transcript</button></>}
    {status==="failed" && blob.current && <button type="button" className="secondary" disabled={!allowed || disabled} onClick={()=>void transcribe(blob.current!)}>Retry transcription</button>}
    {(status==="failed" || current.current) && <button type="button" className="text-button" onClick={()=>void recover()}>Recover transcript</button>}
  </div>;
}

export function QuestionPlayback({text,disabled}:{text:string;disabled:boolean}) {
  const [voices,setVoices]=useState<SpeechSynthesisVoice[]>([]);
  const [playing,setPlaying]=useState(false);
  const [message,setMessage]=useState("");
  useEffect(()=>{
    const synth=window.speechSynthesis;
    if(!synth)return;
    const update=()=>setVoices(synth.getVoices().filter(v=>v.localService && v.lang.toLowerCase().startsWith("en")));
    update();synth.addEventListener("voiceschanged",update);
    return()=>{synth.cancel();synth.removeEventListener("voiceschanged",update);};
  },[]);
  useEffect(()=>{window.speechSynthesis?.cancel();setPlaying(false);},[text,disabled]);
  return <div className="question-playback"><button className="text-button" disabled={disabled || !voices.length} onClick={()=>{
    const synth=window.speechSynthesis;if(!synth)return;synth.cancel();const utterance=new SpeechSynthesisUtterance(text);utterance.voice=voices[0];utterance.onend=()=>setPlaying(false);utterance.onerror=()=>{setPlaying(false);setMessage("Question playback is unavailable. The question remains visible.");};setPlaying(true);synth.speak(utterance);
  }}>Play question</button><button className="text-button" disabled={!playing} onClick={()=>{window.speechSynthesis?.cancel();setPlaying(false);}}>Stop playback</button>{(!voices.length || message) && <small>{message || "No local English voice is available; read the question text."}</small>}</div>;
}
