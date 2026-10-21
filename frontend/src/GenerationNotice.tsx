export function GenerationNotice({ message, enabled, busy, onEnable, onContinueOffline, onPause }: {
  message?: string | null; enabled: boolean; busy: boolean; onEnable: () => Promise<void>;
  onContinueOffline?: () => void; onPause?: () => void;
}) {
  return <aside className="fallback-note" role="status">
    <span>{message ?? "Using offline interview mode for this question."}</span>
    {onContinueOffline && <><p>Offline questions are not validated AI follow-ups. Continue with this question or pause to preserve your place and stop the active timer.</p><button className="secondary" disabled={busy} onClick={onContinueOffline}>Continue with this offline question</button></>}
    {onPause && <button className="secondary" disabled={busy} onClick={onPause}>Pause interview</button>}
    {!enabled && <button className="secondary" disabled={busy} onClick={onEnable}>Enable AI for next questions</button>}
  </aside>;
}
