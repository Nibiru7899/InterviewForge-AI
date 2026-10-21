import { Icon } from "./Icon";
import { useEffect, useRef, useState } from "react";
import { BookmarkMark, Chip } from "./PolishBits";
import { wordCount } from "./wordCount";
import { api, type Project, type RevisionQuestion, type Role, type Session } from "./api";

export default function RevisionView({ token, sessions, roles, projects }: {
  token: string; sessions: Session[]; roles: Role[]; projects: Project[];
}) {
  const [items, setItems] = useState<RevisionQuestion[]>([]);
  const [selected, setSelected] = useState<RevisionQuestion | null>(null);
  const [filters, setFilters] = useState(() => { const query = new URLSearchParams(location.search); return { session_id: query.get("session_id") ?? "", role_id: query.get("role_id") ?? "", project_id: query.get("project_id") ?? "", topic: query.get("topic") ?? "", since: query.get("since") ?? "", until: query.get("until") ?? "", bookmarked: query.get("bookmarked") === "true" }; });
  const [page, setPage] = useState(() => Math.max(0, Math.floor(Number(new URLSearchParams(location.search).get("offset") ?? 0) / 30)) || 0);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [notice, setNotice] = useState("");
  const [draft, setDraft] = useState("");
  const [submissionKey, setSubmissionKey] = useState(crypto.randomUUID());
  const [historicalProjects, setHistoricalProjects] = useState<Record<string, string>>({});
  const filterQuery = new URLSearchParams(Object.entries(filters).filter(([, value]) => value !== "" && value !== false).map(([key, value]) => [key, String(value)])).toString();
  const currentContext = `${token}:${filterQuery}:${page}`;
  const contextRef = useRef(currentContext);
  const detailRequest = useRef(0);
  contextRef.current = currentContext;
  const selectedTurn = selected?.turn_id;
  useEffect(() => {
    if (selectedTurn && matchMedia("(max-width: 760px)").matches) requestAnimationFrame(() => {
      const detail = document.querySelector<HTMLElement>(".revision-detail");
      detail?.scrollIntoView({ block: "start" }); detail?.focus({ preventScroll: true });
    });
  }, [selectedTurn]);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setSelected(null);
    detailRequest.current += 1;
    setItems([]);
    api.revisionQuestions(token, `${filterQuery}${filterQuery ? "&" : ""}offset=${page * 30}`)
      .then((data) => { if (active) { setItems(data); setNotice(""); setHistoricalProjects((current) => ({ ...current, ...Object.fromEntries(data.filter((item) => item.project_id).map((item) => [item.project_id!, item.display_title])) })); } })
      .catch((error: Error) => { if (active) setNotice(error.message); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [token, filterQuery, page]);

  useEffect(() => { const url = new URL(location.href); url.search = filterQuery; if (page) url.searchParams.set("offset", String(page * 30)); history.replaceState({}, "", url); }, [filterQuery, page]);

  function updateFilter(key: keyof typeof filters, value: string | boolean) {
    setFilters((current) => ({ ...current, [key]: value })); setPage(0);
  }
  async function open(item: RevisionQuestion) {
    if (saving) return;
    setNotice("");
    const requestedContext = contextRef.current;
    const request = ++detailRequest.current;
    try {
      const detail = await api.revisionQuestion(token, item.turn_id);
      if (requestedContext !== contextRef.current || request !== detailRequest.current) return;
      setSelected(detail); setDraft(sessionStorage.getItem(`interviewforge:revision:${item.turn_id}`) ?? "");
      setSubmissionKey(crypto.randomUUID());
    } catch (error) { if (requestedContext === contextRef.current && request === detailRequest.current) setNotice(error instanceof Error ? error.message : "Unable to open question"); }
  }
  function changeDraft(value: string) {
    setDraft(value);
    if (selected) sessionStorage.setItem(`interviewforge:revision:${selected.turn_id}`, value);
  }
  async function bookmark(item: RevisionQuestion) {
    setSaving(true);
    try {
      const updated = await api.bookmarkRevision(token, item.turn_id, !item.bookmarked);
      setItems((current) => current.map((row) => row.turn_id === updated.turn_id ? updated : row));
      setSelected(updated);
    } catch (error) { setNotice(error instanceof Error ? error.message : "Unable to save bookmark"); }
    finally { setSaving(false); }
  }
  async function saveAttempt() {
    if (!selected || !draft.trim()) return;
    setSaving(true);
    try {
      const updated = await api.revisionAttempt(token, selected.turn_id, draft, submissionKey);
      setSelected(updated); setItems((current) => current.map((row) => row.turn_id === updated.turn_id ? updated : row));
      sessionStorage.removeItem(`interviewforge:revision:${selected.turn_id}`); setDraft(""); setSubmissionKey(crypto.randomUUID());
      setNotice("Practice answer saved. Your original assessment and report are unchanged.");
    } catch (error) { setNotice(`${error instanceof Error ? error.message : "Unable to save"}. Your draft is still here.`); }
    finally { setSaving(false); }
  }

  return <section className="revision-workspace">
    <h2>Your question library</h2>
    <p className="muted">Revisit questions from your interviews. Revision attempts are saved for practice and do not change assessment scores.</p>
    <div className="practice-frame"><aside className="practice-facets"><details open={!matchMedia("(max-width: 760px)").matches} className="filter-disclosure"><summary>Filter questions{filterQuery ? ` (${Object.values(filters).filter(Boolean).length} active)` : ""}</summary>
    <div className="revision-filters">
      <label>Session<select value={filters.session_id} onChange={(event) => updateFilter("session_id", event.target.value)}><option value="">All sessions</option>{sessions.map((item) => <option key={item.id} value={item.id}>{item.display_title ?? item.role_name} · {new Date(item.created_at).toLocaleDateString()}</option>)}</select></label>
      <label>Role<select value={filters.role_id} onChange={(event) => updateFilter("role_id", event.target.value)}><option value="">All roles</option>{roles.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label>
      <label>Project<select value={filters.project_id} onChange={(event) => updateFilter("project_id", event.target.value)}><option value="">All projects</option>{Object.entries({ ...historicalProjects, ...Object.fromEntries(projects.map((item) => [item.id, item.name])) }).map(([id, name]) => <option key={id} value={id}>{name}</option>)}</select></label>
      <label>Topic<input value={filters.topic} onChange={(event) => updateFilter("topic", event.target.value)} placeholder="e.g. API contracts" /></label>
      <label>From<input type="date" value={filters.since} onChange={(event) => updateFilter("since", event.target.value)} /></label>
      <label>Until<input type="date" value={filters.until} onChange={(event) => updateFilter("until", event.target.value)} /></label>
      <label className="revision-bookmark-filter"><input type="checkbox" checked={filters.bookmarked} onChange={(event) => updateFilter("bookmarked", event.target.checked)} />Bookmarked only</label>
    </div></details></aside><div className="practice-main">
    {filterQuery && <div className="filter-summary"><span>Filtered question history</span><button className="text-button" onClick={() => { setFilters({ session_id: "", role_id: "", project_id: "", topic: "", since: "", until: "", bookmarked: false }); setPage(0); }}>Clear filters</button></div>}
    {notice && <p className="notice" role="status">{notice}</p>}
    {loading ? <div className="pl-skeleton-list"><p className="pl-loading-label" role="status">Loading question history…</p>{[0, 1, 2, 3].map((n) => <div className="pl-skeleton-card" key={n} aria-hidden="true"><i /><i /></div>)}</div> : <div className="revision-layout">
      <div><div className="session-list">{items.length ? items.map((item, index) => <button key={item.turn_id} className="session-row pl-question-card" aria-pressed={selected?.turn_id === item.turn_id} disabled={saving} style={{ ["--i" as string]: Math.min(index, 8) }} onClick={() => open(item)}><span className="pl-question-text"><strong>{item.question}</strong><span className="pl-meta"><Chip tone="accent">{item.topic}</Chip><small>{item.display_title} · {new Date(item.asked_at).toLocaleDateString()}</small>{item.bookmarked && <Chip tone="warning"><BookmarkMark filled /> Bookmarked</Chip>}{item.attempts.length > 0 && <Chip tone="success">{item.attempts.length} {item.attempts.length === 1 ? "attempt" : "attempts"}</Chip>}</span></span><span className="revision-open"><span>Open</span><Icon name="arrow" /></span></button>) : <div className="pl-empty"><Icon name="revision" /><h3>{filterQuery ? "Nothing matches these filters" : "Your library is empty for now"}</h3><p className="muted">{filterQuery ? "No questions match your filters. Clear them to see your full history." : "No questions yet. Complete an interview to build your revision history."}</p></div>}</div>
      <div className="live-actions"><button className="secondary" disabled={page === 0 || loading || saving} onClick={() => setPage(page - 1)}>Previous</button><button className="secondary" disabled={items.length < 30 || loading || saving} onClick={() => setPage(page + 1)}>Next</button></div></div>
      {selected ? <article className="revision-detail" tabIndex={-1}><div className="pl-detail-head"><div><p className="muted">{selected.display_title}</p><div className="pl-meta"><Chip tone="accent">{selected.topic}</Chip><Chip>{new Date(selected.asked_at).toLocaleDateString()}</Chip></div></div><button className="secondary pl-bookmark-button" disabled={saving} onClick={() => bookmark(selected)}><BookmarkMark filled={selected.bookmarked} />{selected.bookmarked ? "Remove bookmark" : "Bookmark question"}</button></div><h3>{selected.question}</h3>
      <details open className="original-answer"><summary>Your original answer</summary><p className="revision-answer">{selected.answer ?? "No answer was submitted."}</p></details>
      <h4>Validated evidence from the original assessment</h4>{selected.feedback.length ? selected.feedback.map((quote) => <blockquote key={quote}>{quote}</blockquote>) : <p className="muted">{selected.evaluation_status === "available_after_completion" ? "Evidence is available only after the interview finishes." : "No validated evaluation evidence is available for this answer."}</p>}
      {selected.can_practice && <><label>Try your answer again<textarea rows={7} value={draft} onChange={(event) => changeDraft(event.target.value)} /></label><p className="pl-count">{wordCount(draft)} {wordCount(draft) === 1 ? "word" : "words"}</p><button className="primary" disabled={saving || !draft.trim()} onClick={saveAttempt}>{saving ? "Saving…" : "Save practice answer"}</button><p className="muted">Practice attempts are not scored.</p></>}
      {selected.attempts.map((attempt, index) => <div key={attempt.id}><h4>Practice attempt {index + 1}</h4><p className="revision-answer">{attempt.answer}</p><small>{new Date(attempt.created_at).toLocaleString()}</small></div>)}
      </article> : <aside className="revision-placeholder"><Icon name="revision" /><h3>Select a question to revisit.</h3><p>Open a question to review your original answer and available evidence.</p><ol className="pl-steps"><li>Read the question again</li><li>Compare with your original answer</li><li>Try a fresh answer, unscored</li></ol><small>Practice attempts stay separate from your assessment.</small></aside>}
    </div>}
  </div></div>
  </section>;
}



