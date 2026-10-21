import { useRef, useState } from "react";
import { api } from "./api";

export function JobTargeting({ roleId, text, onChange, onConfirm }: {
  roleId?: string; text: string; onChange: (text: string) => void; onConfirm?: (digest: string) => void;
}) {
  const [preview, setPreview] = useState<{ digest?: string; requirements?: { text: string; kind: string; topic_ids: string[] }[] } | null>(null);
  const context = useRef({ roleId, text }); context.current = { roleId, text };
  const [error, setError] = useState("");
  return <details className="job-targeting"><summary>Interview me for this job (optional)</summary>
    <label>Reviewed job description<textarea rows={5} value={text} maxLength={20000}
      onChange={(event) => { onChange(event.target.value); setPreview(null); }} /></label>
    <p>Matched requirements increase interview priority, never assessment scores. Unmapped requirements remain coverage limitations.</p>
    <button className="secondary" disabled={!roleId || !text.trim()} onClick={async () => {
      try { setError(""); const mapped = await api.previewJob(localStorage.getItem("interviewforge_token") ?? "", roleId!, text); if (context.current.roleId === roleId && context.current.text === text) setPreview(mapped); }
      catch (failure) { setError(failure instanceof Error ? failure.message : "Preview failed"); }
    }}>Preview mapping</button>
    {error && <p role="alert">{error}</p>}
    {preview?.requirements?.map((item, index) => <p key={index}><strong>{item.kind}:</strong> {item.text}<br /><small>{item.topic_ids.length ? item.topic_ids.join(", ") : "Not covered by this role catalog"}</small></p>)}
    {preview?.digest && <label className="context-review-toggle"><input type="checkbox" onChange={(event) => onConfirm?.(event.target.checked ? preview.digest! : "")} /><span>I reviewed these priorities and coverage limitations</span></label>}
  </details>;
}
