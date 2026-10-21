export function GenerationNotice({ message, enabled, busy, onEnable, onContinueOffline, onPause }: {
  message?: string | null; enabled: boolean; busy: boolean; onEnable: () => Promise<void>;
  onContinueOffline?: () => void; onPause?: () => void;
}) {
  return <aside className="fallback-note" role="status">
    <div className="pl-notice-head"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M12 8v5m0 3.5h.01M10.3 4.2 2.6 17.5A2 2 0 0 0 4.3 20.5h15.4a2 2 0 0 0 1.7-3L13.7 4.2a2 2 0 0 0-3.4 0Z" /></svg><strong>A quick heads-up about this question</strong></div><span className="pl-notice-message">{message ?? "Using offline interview mode for this question."}</span>
    {onContinueOffline && <><p>Offline questions are not validated AI follow-ups. You can carry on with this one, or pause: your place is saved and the timer stops.</p><button className="secondary" disabled={busy} onClick={onContinueOffline}>Continue with this offline question</button></>}
    {onPause && <button className="secondary" disabled={busy} onClick={onPause}>Pause interview</button>}
    {!enabled && <button className="secondary" disabled={busy} onClick={onEnable}>Enable AI for next questions</button>}
  </aside>;
}
