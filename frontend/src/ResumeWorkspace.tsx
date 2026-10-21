import { useEffect, useState } from "react";
import { api, type Project } from "./api";
import type { CandidateResume, ResumeItem } from "./generated/api";
import { Icon } from "./Icon";

const tabs = ["Overview", "Skills", "Projects", "Experience", "Education", "Original Resume"] as const;

export default function ResumeWorkspace({ token, resumeId, section, onProjectsChange }: { token: string; resumeId: string; section?: string; onProjectsChange?: (projects: Project[]) => void }) {
  const [data, setData] = useState<CandidateResume | null>(null);
  const [projects, setProjects] = useState<Project[]>([]);
  const [tab, setTab] = useState<typeof tabs[number]>("Overview");
  const [message, setMessage] = useState("");
  const [saving, setSaving] = useState(false);
  const [source, setSource] = useState<ResumeItem | null>(null);
  const [editingProject, setEditingProject] = useState<Project | null>(null);
  const [loadedResume, setLoadedResume] = useState("");
  const [reload, setReload] = useState(0);
  const [query, setQuery] = useState("");
  const [selectedProjectId, setSelectedProjectId] = useState(() => new URLSearchParams(location.search).get("project") ?? "");
  useEffect(() => { const names: Record<string, typeof tabs[number]> = { resume: "Overview", skills: "Skills", projects: "Projects", experience: "Experience", education: "Education" }; if (section && names[section]) setTab(names[section]); }, [section]);

  useEffect(() => { if (loadedResume === resumeId) onProjectsChange?.(projects); }, [projects, loadedResume, resumeId, onProjectsChange]);
  const ownerKey = token.slice(-24);
  const draftKey = `interviewforge:resume-review:${ownerKey}:${resumeId}`;
  const projectDraftKey = `interviewforge:project-review:${ownerKey}:${resumeId}`;
  useEffect(() => {
    let alive = true;
    setData(null); setMessage(""); setEditingProject(null); setSource(null); setProjects([]); setLoadedResume("");
    Promise.all([api.resumeStructure(token, resumeId), api.projects(token, resumeId)])
      .then(([structure, extracted]) => { if (alive) {
        const saved = sessionStorage.getItem(draftKey);
        let review = structure;
        if (saved) {
          try {
            const draft = JSON.parse(saved) as CandidateResume;
            if (draft.source_version === structure.source_version && draft.revision === structure.revision) review = draft;
            else sessionStorage.removeItem(draftKey);
          } catch { sessionStorage.removeItem(draftKey); }
        }
        setData(review); setProjects(extracted); setLoadedResume(resumeId);
        const savedProject = sessionStorage.getItem(projectDraftKey);
        if (savedProject) {
          try {
            const draft = JSON.parse(savedProject) as { version: string; revision: number; project: Project };
            if (draft.version === structure.source_version && draft.revision === structure.revision && extracted.some((item) => item.id === draft.project.id)) {
              setEditingProject(draft.project); setTab("Projects");
              setMessage("Your unsaved project correction was restored.");
            } else { sessionStorage.removeItem(projectDraftKey); setMessage("The saved project draft belongs to an older review. Open the latest project before editing."); }
          } catch { sessionStorage.removeItem(projectDraftKey); }
        }
      } })
      .catch((error: Error) => { if (alive) setMessage(error.message); });
    return () => { alive = false; };
  }, [token, resumeId, draftKey, projectDraftKey, reload]);
  useEffect(() => { if (data && loadedResume === resumeId) sessionStorage.setItem(draftKey, JSON.stringify(data)); }, [data, draftKey, loadedResume, resumeId]);
  useEffect(() => {
    if (data && editingProject && loadedResume === resumeId) sessionStorage.setItem(projectDraftKey, JSON.stringify({ version: data.source_version, revision: data.revision, project: editingProject }));
  }, [data, editingProject, projectDraftKey, loadedResume, resumeId]);
  async function save() {
    if (!data) return;
    setSaving(true); setMessage("");
    try { setData(await api.reviewResumeStructure(token, resumeId, data)); setMessage("Review saved. Resume familiarity is not mastery."); }
    catch (error) { setMessage(error instanceof Error ? error.message : "Unable to save; your changes are still here."); }
    finally { setSaving(false); }
  }
  function update(id: string, change: Partial<ResumeItem>) {
    setData((current) => current ? { ...current, items: (current.items ?? []).map((item) => item.id === id ? { ...item, ...change } : item) } : current);
  }
  const skills = data?.items?.filter((item) => item.category === "SKILLS") ?? [];
  const items = data?.items ?? [];
  useEffect(() => {
    function restoreSelection() {
      const params = new URLSearchParams(location.search);
      const sections: Record<string, typeof tabs[number]> = { resume: "Overview", skills: "Skills", projects: "Projects", experience: "Experience", education: "Education" };
      const restoredTab = location.pathname === "/resume" ? "Overview" : sections[location.pathname.split("/")[2]];
      if (restoredTab) setTab(restoredTab);
      setSelectedProjectId(params.get("project") ?? "");
      setSource(data?.items?.find((item) => item.id === params.get("item")) ?? null);
    }
    restoreSelection();
    window.addEventListener("popstate", restoreSelection);
    return () => window.removeEventListener("popstate", restoreSelection);
  }, [data]);
  const reviewed = items.filter((item) => item.confirmed).length;
  const confirmedProjects = projects.filter((project) => project.is_confirmed).length;
  const counts: Partial<Record<typeof tabs[number], number>> = { Skills: skills.length, Projects: projects.length, Experience: items.filter((item) => item.category === "EXPERIENCE").length, Education: items.filter((item) => item.category === "EDUCATION").length };
  function selectTab(name: typeof tabs[number]) {
    setTab(name); setQuery(""); setSource(null);
    if (section && name !== "Original Resume") {
      const segment = name === "Overview" ? "resume" : name.toLowerCase();
      history.pushState({}, "", `/profile/${segment}`);
    }
  }
  function inspect(item: ResumeItem) { setSource(item); const url = new URL(location.href); url.searchParams.set("item", item.id); history.replaceState({}, "", url); if (matchMedia("(max-width: 760px)").matches) requestAnimationFrame(() => document.querySelector(".profile-inspector")?.scrollIntoView({ block: "start" })); }
  const selectedProject = projects.find((project) => project.id === selectedProjectId) ?? projects[0];
  const recordList = (records: ResumeItem[]) => records.filter((item) => item.displayed_name.toLowerCase().includes(query.toLowerCase())).map((item) => <div className={source?.id === item.id ? "claim-record selected" : "claim-record"} key={item.id}>
    <div><input aria-label={`Edit ${item.displayed_name}`} value={item.displayed_name} onChange={(event) => update(item.id, { displayed_name: event.target.value, confirmed: false })} /><small>{item.source_type === "USER_CONFIRMED_ADDITION" ? "Candidate addition" : item.confirmed ? "Confirmed claim" : "Needs review"}</small></div>
    <div className="claim-actions"><button className="text-button" onClick={() => inspect(item)}>Source</button><button className="text-button" onClick={() => update(item.id, { confirmed: true })}>Confirm</button><button className="text-button" aria-label={`Remove ${item.displayed_name}`} onClick={() => setData((current) => current ? { ...current, items: (current.items ?? []).filter((other) => other.id !== item.id) } : current)}>Remove</button></div>
  </div>);
  async function confirmProject(project: Project) {
    setSaving(true); setMessage("");
    try { const updated = await api.confirmProject(token, resumeId, project.id); setProjects((current) => current.map((item) => item.id === updated.id ? updated : item)); }
    catch (error) { setMessage(error instanceof Error ? error.message : "Unable to confirm project."); }
    finally { setSaving(false); }
  }
  return <section className="profile-workspace" aria-label="Structured resume workspace">
    <nav className="section-tabs profile-tabs" aria-label="Resume sections">{tabs.map((name) => <button key={name} aria-label={name} aria-current={tab === name ? "page" : undefined} onClick={() => selectTab(name)}>{name === "Overview" ? "Resume" : name}{counts[name] !== undefined && <span className="tab-count">{counts[name]}</span>}</button>)}</nav>
    {message && <p className="inline-status" role="status">{message}</p>}
    {!data ? <div className="extraction-loading" role="status"><h3>{message ? "Extraction could not be loaded" : "Loading structured extraction…"}</h3><p className="muted">Your saved resume has not been changed.</p>{message && <button className="secondary" onClick={() => setReload((value) => value + 1)}>Retry extraction view</button>}</div> : <>
      <div className={tab === "Projects" ? "profile-project-layout" : "profile-record-layout"}>
      {tab === "Projects" ? <>
        <aside className="project-index"><div className="panel-heading"><h3>Projects</h3><small>{projects.length} records</small></div>{projects.map((project) => <button className={selectedProject?.id === project.id ? "project-record selected" : "project-record"} key={project.id} onClick={() => { setSelectedProjectId(project.id); const url = new URL(location.href); url.searchParams.set("project", project.id); history.replaceState({}, "", url); }}><strong>{project.name}</strong><small>{project.is_confirmed ? "Confirmed" : "Review needed"}</small></button>)}{!projects.length && <p className="muted">No grounded project found. Re-scan projects in interview setup.</p>}</aside>
        <div className="project-detail">{selectedProject && <><div className="panel-heading"><div><h2>{selectedProject.name}</h2><span className={selectedProject.is_confirmed ? "confirmed-text" : "review-needed"}>{selectedProject.is_confirmed ? "CONFIRMED" : "NEEDS_REVIEW"}</span></div><button className="secondary" onClick={() => setEditingProject(selectedProject)}>Edit project</button></div><p className="project-summary">{selectedProject.description}</p><dl className="project-facts"><div><dt>Technologies</dt><dd>{selectedProject.technologies?.join(", ") || "Not established"}</dd></div><div><dt>Your contribution</dt><dd>{selectedProject.contribution || "Not established; review before interviewing."}</dd></div><div><dt>Architecture</dt><dd>{selectedProject.architecture || "Not established"}</dd></div><div><dt>Outcomes and results</dt><dd>{[...(selectedProject.outcomes ?? []), ...(selectedProject.results_outcomes ?? [])].join("; ") || "No outcome claim recorded"}</dd></div><div><dt>Reported metrics</dt><dd>{[...(selectedProject.metrics ?? []), ...(selectedProject.evaluation_metrics ?? [])].join("; ") || "No metric claim recorded"}</dd></div></dl><details className="report-disclosure"><summary>Source references</summary>{(data.blocks ?? []).filter((block) => selectedProject.source_span_ids.includes(block.id)).map((block) => <blockquote key={block.id}>{block.text}</blockquote>)}{!selectedProject.source_span_ids.length && <p className="muted">No extracted source references are available.</p>}</details><button className="secondary" disabled={saving} onClick={() => void confirmProject(selectedProject)}>Confirm project</button></>}</div>
      </> : <>
        <div className="profile-records">
        {(tab === "Overview" || tab === "Original Resume") && <><div className="panel-heading"><h3>Redacted resume</h3><span className="muted">Extracted text</span></div><p className="muted">Redacted extracted copy; the original binary is not retained.</p><article className="profile-document" aria-label="Redacted resume document">{(data.blocks ?? []).map((block) => <section key={block.id}><small>{block.page ? `Page ${block.page} · ` : ""}{block.kind ?? "Text"}</small><p>{block.text}</p></section>)}{!data.blocks?.length && <p className="muted">No source blocks are available for this historical resume.</p>}</article></>}
        {tab === "Skills" && <><div className="panel-heading"><div><h2>Skills</h2><p className="muted">Claims from your resume, separate from assessed ability.</p></div><button className="secondary" onClick={() => setData({ ...data, items: [...(data.items ?? []), { id: crypto.randomUUID(), displayed_name: "New skill", raw_text: "", normalized_name: "new skill", canonical_id: null, category: "SKILLS", source_type: "USER_CONFIRMED_ADDITION", source_span_ids: [], explicitly_listed: false, project_derived: false, confidence: 1, confirmed: false }] })}>Add skill</button></div><label className="record-search"><span className="sr-only">Search skills</span><input type="search" placeholder="Find a skill…" value={query} onChange={(event) => setQuery(event.target.value)} /></label><h3>Explicit skills</h3>{recordList(skills.filter((item) => item.explicitly_listed))}<h3>Project-derived technologies</h3>{recordList(skills.filter((item) => item.project_derived && !item.explicitly_listed))}<h3>Other mentions / additions</h3>{recordList(skills.filter((item) => !item.explicitly_listed && !item.project_derived))}{!skills.length && <p className="muted">No skill claims extracted. You can add a claim and review it.</p>}</>}
        {(tab === "Experience" || tab === "Education") && <><h2>{tab}</h2>{recordList(items.filter((item) => item.category === tab.toUpperCase()))}{!items.some((item) => item.category === tab.toUpperCase()) && <p className="muted">No {tab.toLowerCase()} records were extracted from this version.</p>}</>}
        </div>
        <aside className="profile-inspector" aria-label="Source and review inspector">
          {source ? <section className="resume-source"><h3>{source.displayed_name} · source</h3><p className="muted">{source.source_type === "USER_CONFIRMED_ADDITION" ? "Candidate addition" : source.project_derived ? "Project-derived mention" : "Explicit resume mention"}</p>{(data.blocks ?? []).filter((block) => (source.source_span_ids ?? []).includes(block.id)).map((block) => <blockquote key={block.id}>{block.text}</blockquote>)}{!source.source_span_ids?.length && <p>Candidate addition; not extracted from the resume.</p>}{projects.filter((project) => project.source_span_ids.some((id) => source.source_span_ids?.includes(id))).map((project) => <p key={project.id}>Related source: {project.name}</p>)}<button className="text-button" onClick={() => { setSource(null); const url = new URL(location.href); url.searchParams.delete("item"); history.replaceState({}, "", url); }}>Close source</button></section> : <><h3>Review your context</h3><p className="muted">Select a claim’s Source action to inspect the exact excerpt behind it.</p></>}
          <div className="review-progress"><h3>Extraction completed · review your context</h3><div><strong>Extraction review</strong><span>{reviewed} of {items.length} items confirmed</span></div><progress aria-label="Extraction review progress" value={reviewed} max={Math.max(1, items.length)} /><small>{items.length - reviewed} items need review. This is context review, not an assessment score.</small></div>
          <div className="review-shortcuts"><button className="text-button" onClick={() => selectTab("Skills")}>Review extracted skills<Icon name="arrow" /></button><button className="text-button" onClick={() => selectTab("Projects")}>Review projects<Icon name="arrow" /></button><span className="muted">{confirmedProjects} of {projects.length} projects confirmed</span></div>
          <details className="extraction-notes"><summary>How this context is used</summary><p className="muted">Resume mentions guide relevance. Interview answers demonstrate ability.</p>{(data.warnings ?? []).map((warning) => <p key={warning}>{warning}</p>)}</details>
        </aside>
      </>}
      </div>
      {editingProject && <form className="project-edit-form" onSubmit={async (event) => {
        event.preventDefault(); setSaving(true); setMessage("");
        try { const updated = await api.updateProject(token, resumeId, editingProject); setProjects((current) => current.map((item) => item.id === updated.id ? updated : item)); sessionStorage.removeItem(projectDraftKey); setEditingProject(null); setMessage("Project correction saved. Review and confirm before interviewing."); }
        catch (error) { setMessage(error instanceof Error ? error.message : "Unable to save project; your edits are still here."); }
        finally { setSaving(false); }
      }}><h3>Correct project facts</h3><label>Project name<input required value={editingProject.name} onChange={(event) => setEditingProject({ ...editingProject, name: event.target.value })} /></label><label>Description<textarea value={editingProject.description} onChange={(event) => setEditingProject({ ...editingProject, description: event.target.value })} /></label><label>Your contribution<textarea value={editingProject.contribution} onChange={(event) => setEditingProject({ ...editingProject, contribution: event.target.value })} /></label><label>Architecture<textarea value={editingProject.architecture} onChange={(event) => setEditingProject({ ...editingProject, architecture: event.target.value })} /></label><label>Technologies (comma separated)<input value={editingProject.technologies?.join(", ") ?? ""} onChange={(event) => setEditingProject({ ...editingProject, technologies: event.target.value.split(",").map((value) => value.trim()).filter(Boolean) })} /></label><p className="muted">Corrections are candidate-added claims, not extracted evidence or demonstrated ownership.</p><div className="button-row"><button className="primary" disabled={saving}>Save project correction</button><button type="button" className="text-button" onClick={() => { sessionStorage.removeItem(projectDraftKey); setEditingProject(null); }}>Discard changes</button></div></form>}
      <div className="review-save"><span className="muted">Corrections are saved only when you choose Save review.</span><button className="primary" disabled={saving || items.some((item) => !item.displayed_name.trim())} onClick={save}>{saving ? "Saving review…" : "Save review"}</button></div>
    </>}
  </section>;
}

