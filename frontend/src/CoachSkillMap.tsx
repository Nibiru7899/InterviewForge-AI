import { useEffect, useState } from "react";
import { STATE_META, type Counts, type InterviewGap, type SkillGroup, type SkillState, headline } from "./coachModel";

export function StateChip({ state }: { state: SkillState }) {
  const meta = STATE_META[state] ?? STATE_META.not_assessed;
  return <span className={`coach-chip tone-${meta.tone}`}><span aria-hidden="true">{meta.glyph}</span>{meta.label}</span>;
}

const RADIUS = 52;
const CIRCUMFERENCE = 2 * Math.PI * RADIUS;

/** Animated ring: filled share is topics with direct evidence of ability; the rest is not a score. */
export function ProgressRing({ counts }: { counts: Counts }) {
  const [on, setOn] = useState(false);
  useEffect(() => { const id = requestAnimationFrame(() => setOn(true)); return () => cancelAnimationFrame(id); }, []);
  const total = Math.max(counts.total, 1);
  const segments = [{ key: "good", n: counts.demonstrated }, { key: "work", n: counts.needsWork }, { key: "mixed", n: counts.mixed }];
  let offset = 0;
  return <svg className="coach-ring" viewBox="0 0 140 140" role="img" aria-label={`${counts.demonstrated} of ${counts.total} topics demonstrated. ${headline(counts)}`}>
    <circle className="ring-track" cx="70" cy="70" r={RADIUS} fill="none" />
    {segments.map((s) => {
      const length = (s.n / total) * CIRCUMFERENCE;
      const node = s.n > 0 ? <circle key={s.key} className={`ring-seg ring-${s.key}`} cx="70" cy="70" r={RADIUS} fill="none" transform="rotate(-90 70 70)"
        strokeDasharray={on ? `${Math.max(length - 3, 0.5)} ${CIRCUMFERENCE}` : `0 ${CIRCUMFERENCE}`} strokeDashoffset={-offset} /> : null;
      offset += length;
      return node;
    })}
    <text className="ring-number" x="70" y="68" textAnchor="middle">{counts.demonstrated}<tspan className="ring-of">/{counts.total}</tspan></text>
    <text className="ring-caption" x="70" y="88" textAnchor="middle">demonstrated</text>
  </svg>;
}

export function Legend({ counts }: { counts: Counts }) {
  const items: { tone: string; glyph: string; label: string; n: number }[] = [
    { tone: "good", glyph: "✓", label: "Demonstrated", n: counts.demonstrated },
    { tone: "work", glyph: "↗", label: "Needs work", n: counts.needsWork },
    { tone: "idle", glyph: "○", label: "Not yet tested", n: counts.untested },
    { tone: "mixed", glyph: "◐", label: "Mixed evidence", n: counts.mixed },
    { tone: "off", glyph: "–", label: "Evaluation unavailable", n: counts.unavailable },
  ];
  return <ul className="coach-legend" aria-label="Topic states">{items.filter((i) => i.n > 0).map((i) => <li key={i.label} className={`tone-${i.tone}`}><span aria-hidden="true">{i.glyph}</span><strong>{i.n}</strong> {i.label}</li>)}</ul>;
}

type Filter = "all" | "work" | "idle" | "good";
const FILTERS: { key: Filter; label: string }[] = [{ key: "all", label: "All" }, { key: "work", label: "Needs work" }, { key: "idle", label: "Not yet tested" }, { key: "good", label: "Demonstrated" }];
const matches = (filter: Filter, state: SkillState) => filter === "all" || (STATE_META[state]?.tone ?? "idle") === filter;

export default function CoachSkillMap({ groups, counts, reportHref, gaps, competencyOf, pathTopics }: {
  groups: SkillGroup[]; counts: Counts; reportHref: string | null; gaps: Map<string, InterviewGap>;
  competencyOf: (topicId: string) => string; pathTopics: Set<string>;
}) {
  const [filter, setFilter] = useState<Filter>("all");
  return <section className="coach-section" aria-labelledby="coach-map-title">
    <div className="coach-section-head"><div><h2 id="coach-map-title">Where you stand</h2><p className="muted">Each topic shows what your evidence supports. Topics no one has tested yet are never counted as mistakes.</p></div>
      <div className="coach-filters" role="group" aria-label="Filter topics">{FILTERS.map((f) => <button key={f.key} type="button" className="coach-filter" aria-pressed={filter === f.key} onClick={() => setFilter(f.key)}>{f.label}</button>)}</div></div>
    <div className="coach-map">
      {groups.map((group, index) => {
        const shown = group.items.filter((i) => matches(filter, i.state));
        if (!shown.length) return null;
        const done = group.items.filter((i) => i.state === "demonstrated").length;
        return <article key={group.id} className="coach-group" style={{ "--i": index } as React.CSSProperties}>
          <header><h3>{group.name}</h3><span className="muted coach-group-count">{done}/{group.items.length}</span></header>
          <div className="coach-cells" aria-hidden="true">{group.items.map((i) => <span key={i.id} className={`cell tone-${STATE_META[i.state]?.tone ?? "idle"}`} />)}</div>
          <ul>{shown.map((item) => {
            const gap = item.state === "supported_weakness" ? gaps.get(competencyOf(item.id)) : undefined;
            return <li key={item.id} className="coach-skill">
              <div className="coach-skill-row"><span className="coach-skill-name">{item.name}</span><StateChip state={item.state} /></div>
              {item.state === "supported_weakness" && <p className="coach-evidence">
                {gap?.detected[0] ? <>What the interview showed: {gap.detected[0]}. </> : <>{item.evidenceCount > 0 ? `Supported by ${item.evidenceCount} ${item.evidenceCount === 1 ? "piece" : "pieces"} of evidence from your interview. ` : "Your interview evidence points to a gap here. "}</>}
                {gap?.misconceptions[0] && <>Misconception noted: {gap.misconceptions[0]}. </>}
                {reportHref && <a href={reportHref}>See the evidence</a>}
                {pathTopics.has(item.id) && <> · <a href={`#path-${item.id.replaceAll(".", "-")}`}>Jump to your plan</a></>}
              </p>}
              {item.state === "contradictory" && <p className="coach-evidence">{STATE_META.contradictory.hint}</p>}
              {item.state === "evaluation_unavailable" && <p className="coach-evidence">{STATE_META.evaluation_unavailable.hint}</p>}
              {item.limitations.length > 0 && item.state !== "demonstrated" && <p className="coach-evidence muted">{item.limitations.join(" ")}</p>}
            </li>;
          })}</ul>
        </article>;
      })}
    </div>
    <p className="coach-note muted">Ability is estimated from independent interview evidence. Studying or finishing an exercise does not change it; only a new assessment does.</p>
    {counts.total === 0 && <p>No topics are available for this role yet.</p>}
  </section>;
}
