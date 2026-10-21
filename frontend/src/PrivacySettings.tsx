import { useEffect, useRef, useState } from "react";
import { ApiError, type Consent } from "./api";
import ConfirmAction from "./ConfirmAction";

export default function PrivacySettings({ consent, busy, onSave, onReload, onExport, onDelete }: {
  consent: Consent; busy: boolean;
  onSave: (h: boolean, m: boolean, revision: number) => Promise<Consent>;
  onReload: () => Promise<Consent>;
  onExport: () => Promise<void>; onDelete: (password: string) => Promise<void>;
}) {
  const [hosted, setHosted] = useState(consent.hosted_processing);
  const [memory, setMemory] = useState(consent.long_term_memory);
  const [deletePassword, setDeletePassword] = useState("");
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");
  const [saved, setSaved] = useState(false);
  const [conflict, setConflict] = useState(false);
  const [action, setAction] = useState<"export" | "delete" | null>(null);
  const inFlight = useRef(false);
  useEffect(() => { setHosted(consent.hosted_processing); setMemory(consent.long_term_memory); }, [consent]);
  async function persist(reload = false) {
    if (inFlight.current) return;
    inFlight.current = true; setPending(true); setError(""); setSaved(false);
    try {
      const value = reload ? await onReload() : await onSave(hosted, memory, consent.revision);
      setHosted(value.hosted_processing); setMemory(value.long_term_memory);
      setConflict(false); setSaved(!reload);
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : "Preferences were not saved. Please retry.");
      if (!reload) setConflict(failure instanceof ApiError && failure.status === 409);
    } finally { inFlight.current = false; setPending(false); }
  }
  async function perform(kind: "export" | "delete") {
    if (action) return;
    setAction(kind); setError("");
    try { if (kind === "export") await onExport(); else await onDelete(deletePassword); }
    catch (failure) { setError(failure instanceof Error ? failure.message : "Could not complete this action. Please retry."); }
    finally { setAction(null); }
  }
  const disabled = busy || pending || action !== null;
  const changed = hosted !== consent.hosted_processing || memory !== consent.long_term_memory;
  return <section className="settings-card"><h2>Your data controls</h2><p className="muted">You control external processing and progress memory. Changes apply only after a successful save.</p>
    <label className="toggle-row"><input type="checkbox" checked={hosted} disabled={disabled} onChange={(event) => { setHosted(event.target.checked); setSaved(false); }} /><span><strong>Use hosted free models</strong><small>Only redacted, minimum-required context is sent.</small></span></label>
    <label className="toggle-row"><input type="checkbox" checked={memory} disabled={disabled} onChange={(event) => { setMemory(event.target.checked); setSaved(false); }} /><span><strong>Remember validated progress</strong><small>Stores summaries, never raw answers.</small></span></label>
    <button className="primary" disabled={disabled || conflict} onClick={() => void persist()}>{pending ? "Saving preferences…" : error ? "Retry saving" : "Save preferences"}</button>
    {changed && !pending && <p role="status">Unsaved preferences. Saved consent remains unchanged until saving succeeds.</p>}
    {saved && <p role="status">Preferences saved.</p>}
    {error && <p role="alert">{error}</p>}
    {conflict && <button className="secondary" disabled={disabled} onClick={() => void persist(true)}>Reload saved preferences</button>}
    <section className="settings-export"><div><h3>Take a copy of your data</h3><p className="muted">Download your saved account and interview records.</p></div><button className="secondary" disabled={disabled} onClick={() => void perform("export")}>{action === "export" ? "Preparing export…" : "Export my data"}</button></section>
    <div className="danger-zone"><h3>Delete account</h3><p className="muted">Permanently remove your account and stored interview data. This cannot be undone.</p><label>Confirm account password<input disabled={disabled} autoComplete="current-password" type="password" placeholder="Confirm your password" value={deletePassword} onChange={(event) => setDeletePassword(event.target.value)} /></label><ConfirmAction destructive label={action === "delete" ? "Deleting account…" : "Delete permanently"} title="Delete your account permanently?" description="Your account and stored interview records will be removed. This cannot be undone." confirmLabel="Delete account and data" disabled={disabled || deletePassword.length < 12} onConfirm={() => perform("delete")} /></div>
  </section>;
}
