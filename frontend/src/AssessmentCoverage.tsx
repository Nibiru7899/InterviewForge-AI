import type { Report } from "./api";

export default function AssessmentCoverage({ report }: { report: Report }) {
  const measurement = report.assessment_measurement as { coverage?: Record<string, number> } | undefined;
  if (!measurement?.coverage) return null;
  return <section className="coverage-note" aria-label="Assessment evidence coverage">
    <h3>Evidence coverage by area</h3>
    <p className="muted">How much independent evidence was collected — not a skill score. Unobserved areas are not weaknesses.</p>
    {report.competencies.map((item) => {
      const value = measurement.coverage?.[item.competency_id] ?? 0;
      return <div className="coverage-row" key={item.competency_id}>
        <label htmlFor={`coverage-${item.competency_id}`}>{item.name}</label>
        <meter id={`coverage-${item.competency_id}`} min={0} max={1} value={value} />
        <span>{Math.round(value * 100)}% · {item.independent_evidence_count} independent</span>
      </div>;
    })}
  </section>;
}
