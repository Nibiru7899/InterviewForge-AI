import { StateChip } from "./CoachSkillMap";
import { VERDICT_META, type ProofRow, type TopicIndex, topicFull } from "./coachModel";

export default function CoachProof({ rows, index }: { rows: ProofRow[]; index: TopicIndex }) {
  const improved = rows.filter((r) => r.verdict === "improved").length;
  return <section className="coach-section" aria-labelledby="coach-proof-title">
    <div className="coach-section-head"><div><h2 id="coach-proof-title">Proof of improvement</h2><p className="muted">Compares your first evidence with what a new, independent assessment found. Studying alone never moves this.</p></div></div>
    {rows.length === 0 ? <div className="coach-empty" role="status"><strong>Finish a checkpoint reassessment to see how your ability changes.</strong><p className="muted">After you learn and practise a topic, take a new assessment on it. The result appears here with before and after evidence.</p></div>
      : <>
        {improved > 0 && <p className="coach-celebrate" role="status"><span className="coach-spark" aria-hidden="true"><i /><i /><i /><i /><i /><i /></span>{improved === 1 ? "One topic improved on independent evidence." : `${improved} topics improved on independent evidence.`}</p>}
        <ul className="coach-proof">{rows.map((row, i) => {
          const meta = VERDICT_META[row.verdict];
          return <li key={row.key} className={`coach-proof-row verdict-${row.verdict}`} style={{ "--i": i } as React.CSSProperties}>
            <div className="coach-proof-top"><h3>{topicFull(row.topicId, index)}</h3><span className={`coach-verdict verdict-${row.verdict}`}><span aria-hidden="true">{meta.glyph}</span>{meta.label}</span></div>
            <div className="coach-beforeafter"><span className="muted">{row.kind === "reassess" ? "Reassessment" : "Checkpoint"}</span>
              {row.before ? <StateChip state={row.before} /> : <span className="muted">No earlier evidence</span>}<span aria-hidden="true">→</span><span className="sr-only"> became </span><StateChip state={row.after} /></div>
            <p className="muted">{meta.text}</p>
            {row.sessionId && <a href={`/sessions/${row.sessionId}/report`}>See the new evidence</a>}
          </li>;
        })}</ul></>}
  </section>;
}
