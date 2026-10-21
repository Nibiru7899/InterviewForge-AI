import { useState } from "react";
import type { Project } from "./api";

export default function SetupProjectCard({ project, selected, busy, onSelect, onSave }: {
  project: Project; selected: boolean; busy: boolean;
  onSelect: (project: Project) => void; onSave: (project: Project) => Promise<boolean>;
}) {
  const storageKey = `interviewforge:setup-project:${(localStorage.getItem("interviewforge_token") ?? "").slice(-24)}:${project.id}`;
  const [draft, setDraft] = useState(() => {
    try { return JSON.parse(sessionStorage.getItem(storageKey) ?? "null") as Project | null ?? project; }
    catch { return project; }
  });
  const [message, setMessage] = useState(() => sessionStorage.getItem(storageKey) ? "Your unsaved project correction was restored. Review it before confirming." : "");
  const [editing, setEditing] = useState(Boolean(sessionStorage.getItem(storageKey)));
  const dirty = (["name", "description", "contribution", "architecture"] as const).some((key) => draft[key] !== project[key]);
  function change(value: Partial<Project>) {
    const updated = { ...draft, ...value, is_confirmed: false };
    setDraft(updated); sessionStorage.setItem(storageKey, JSON.stringify(updated));
    if (selected) onSelect({ ...project, is_confirmed: false });
    setMessage("Unsaved corrections are kept in this browser tab. Save and confirm before starting.");
  }
  return <article className={selected ? "project-card selected" : "project-card"}>
    <button className="project-select" aria-pressed={selected} disabled={busy || !project.is_confirmed || dirty} onClick={() => onSelect(project)}>
      <strong>{project.name}</strong><span className="neutral-pill">{dirty ? "Unsaved corrections" : project.is_confirmed ? "Confirmed" : "Review needed"}</span>
    </button>
    <p className="muted">{project.description}</p><p className="project-technologies">{(project.technologies ?? []).join(" · ")}</p>
    <details open={editing} onToggle={(event) => setEditing(event.currentTarget.open)}>
      <summary>Review or correct project facts</summary>
      <label>Project name<input disabled={busy} value={draft.name} onChange={(event) => change({ name: event.target.value })} /></label>
      <label>Description<textarea disabled={busy} rows={3} value={draft.description} onChange={(event) => change({ description: event.target.value })} /></label>
      <label>Your contribution<textarea disabled={busy} rows={3} value={draft.contribution} onChange={(event) => change({ contribution: event.target.value })} /></label>
      <label>Architecture<textarea disabled={busy} rows={3} value={draft.architecture} onChange={(event) => change({ architecture: event.target.value })} /></label>
      <p className="muted">Confirm only facts you can explain. Existing interviews keep their original project context.</p>
      <div className="button-row"><button className="secondary" disabled={busy || !draft.name.trim()} onClick={async () => {
        if (await onSave(draft)) { sessionStorage.removeItem(storageKey); setDraft({ ...draft, is_confirmed: true }); setEditing(false); setMessage("Project facts saved and confirmed."); }
        else setMessage("Could not confirm these facts. Your corrections are saved in this tab; retry when connected.");
      }}>Save and confirm facts</button>
      {dirty && <button className="text-button" disabled={busy} onClick={() => { setDraft(project); sessionStorage.removeItem(storageKey); setMessage("Corrections discarded."); if (selected) onSelect(project); }}>Discard corrections</button>}</div>
    </details>
    {message && <p className="inline-status" role="status">{message}</p>}
  </article>;
}
