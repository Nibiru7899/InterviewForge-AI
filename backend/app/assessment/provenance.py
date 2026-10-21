"""Content-free source-location diagnostics. Structural acceptance is not entailment."""

import hashlib
import json
from dataclasses import asdict

from app.agents.contracts import EvaluatorOutput
from app.assessment.questions import QuestionDefinition

VERSION = "criterion-provenance.v2"


def rubric_identity(question: QuestionDefinition) -> str:
    contract = {
        "id": question.id,
        "version": question.version,
        "competency": question.primary_competency_id,
        "rubric": [asdict(c) for c in question.rubric],
    }
    return hashlib.sha256(json.dumps(contract, sort_keys=True).encode()).hexdigest()


def diagnostics(
    raw: EvaluatorOutput | None,
    normalized: EvaluatorOutput | None,
    question: QuestionDefinition,
    answer: str,
    turn_id: str,
) -> dict[str, object]:
    references = []
    expected_ids = {c.id for c in question.rubric}
    supplied_ids = [c.criterion_id for c in raw.criteria] if raw else []
    for criterion in question.rubric:
        original = (
            next((c for c in raw.criteria if c.criterion_id == criterion.id), None) if raw else None
        )
        accepted = (
            next((c for c in normalized.criteria if c.criterion_id == criterion.id), None)
            if normalized
            else None
        )
        exact = bool(
            original
            and original.quote
            and 0 <= original.start_offset < original.end_offset <= len(answer)
            and answer[original.start_offset : original.end_offset] == original.quote
        )
        occurrences = 0
        if original and original.quote:
            start = answer.find(original.quote)
            while start >= 0:
                occurrences += 1
                start = answer.find(original.quote, start + 1)
        references.append(
            {
                "criterion_id": criterion.id,
                "raw_span": [original.start_offset, original.end_offset] if original else None,
                "accepted_span": [accepted.start_offset, accepted.end_offset]
                if accepted and accepted.quote
                else None,
                "evidence_status": accepted.evidence_status if accepted else None,
                "additional_spans": [
                    [span.start_offset, span.end_offset] for span in accepted.additional_evidence
                ]
                if accepted
                else [],
                "raw_exact": exact,
                "location_status": accepted.evidence_status
                if accepted and accepted.score is None and not accepted.quote
                else "exact"
                if exact and accepted
                else "unique_repair"
                if accepted
                else "rejected",
                "occurrences": occurrences,
                "quote_reuse_count": sum(c.quote == original.quote for c in raw.criteria)
                if raw and original and original.quote
                else 0,
            }
        )
    return {
        "version": VERSION,
        "source_turn_id": turn_id,
        "rubric_identity": rubric_identity(question),
        "rubric_version": question.version,
        "structural_acceptance": normalized is not None,
        "criterion_identity_valid": bool(raw)
        and set(supplied_ids) == expected_ids
        and len(supplied_ids) == len(expected_ids),
        "unknown_criterion_count": len(set(supplied_ids) - expected_ids),
        "missing_criterion_count": len(expected_ids - set(supplied_ids)),
        "duplicate_criterion_count": len(supplied_ids) - len(set(supplied_ids)),
        "diagnostic_count_raw": len(raw.diagnostics) if raw else 0,
        "diagnostic_count_source_valid": len(normalized.diagnostics) if normalized else 0,
        "semantic_correctness": "unverified",
        "reliability_interpretation": "uncalibrated model metadata",
        "metadata_present": sorted(
            set(raw.model_fields_set)
            & {"reliability", "answer_completeness", "diagnostics", "topic_proposals"}
        )
        if raw
        else [],
        "references": references,
    }
