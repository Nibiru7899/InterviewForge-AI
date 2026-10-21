import { useRef } from "react";

export default function ConfirmAction({ label, title, description, confirmLabel, disabled, destructive, onConfirm }: {
  label: string; title: string; description: string; confirmLabel: string; disabled?: boolean; destructive?: boolean; onConfirm: () => void | Promise<unknown>;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  return <><button className={destructive ? "danger" : "text-button"} disabled={disabled} onClick={() => dialog.current?.showModal()}>{label}</button><dialog className="confirmation-dialog" aria-label={title} ref={dialog}><h2>{title}</h2><p>{description}</p><div className="button-row"><button className="secondary" autoFocus onClick={() => dialog.current?.close()}>Cancel</button><button className={destructive ? "danger" : "primary"} disabled={disabled} onClick={() => { dialog.current?.close(); void onConfirm(); }}>{confirmLabel}</button></div></dialog></>;
}
