# InterviewForge intelligence plan: what is built, measured and expected

Date: 21 October 2026. Everything below was measured on this checkout; nothing is assumed.

## Principle

The five LLM roles propose content. Deterministic code decides eligibility, scoring updates, next actions, stopping and persistence. A model failure never lowers a score and never ends the interview: the interview continues with an AI-generated clarification, and an offline question is only a last resort.

## The five agents

| Agent | Built behavior | Guard rails |
|---|---|---|
| Profile | Extracts facts and projects with source span IDs from the confirmed, redacted resume. Mentioned does not mean mastered: resume claims set familiarity only, never mastery. | Spans must index the stored text; cached per resume version. |
| Planner | Proposes coverage order once per session (thinking on). Next actions after answers are deterministic (`_deterministic_next_action`, `criterion_targeted_followups`). | Must return every competency exactly once. |
| Interviewer | One question per turn from an approved objective (competency, subtopic, method, scenario, difficulty), built on the previous answer. Up to three attempts with specific corrective hints. | Safety checks are hard (one bounded question, no leaked internals, no repeats, no unsupported project claims). Relevance keyword checks are soft: a safe question that misses only those is kept. |
| Evaluator | Criterion-level scores with exact answer quotes, calibrated by explicit score anchors, abstains instead of guessing, runs without thinking (fast, never truncated). | Fabricated quotes are rejected; quotes that differ only by case, whitespace or typography are re-anchored to the candidate's exact text. One retry on malformed output. |
| Report | Narrates finalized facts only; evidence-linked per area, with coverage and confidence. | Cannot change any score or status. |

## Strategies: decided by measurement

| Strategy | Finding | Decision |
|---|---|---|
| 70/30 candidate-grounded vs independent coverage | The default `candidate_context_policy=incumbent` already implements a soft 0.7 preference as a split of selection mass, with overrides for opening, project-first, breadth guard, depth limit, contradiction cap and prerequisites. The option literally named `70/30` is a weaker capped bonus (at most +8%) and tied the default on every offline benchmark (breadth 0.889, 0 violations). | Keep the default. Do not switch to the `70/30` option. |
| Maximum information gain (D-optimal) | Shadow D-optimal changed 18 of 18 choices but gave 0% redundancy reduction; the offline measurement-aware simulation reached coverage 1.0 and uncertainty 0.440 vs 0.875 and 0.479. | Keep `measurement_selector_mode=off`. |
| Adaptive difficulty and depth | Strong answer raises difficulty, partial answer or low score gives a targeted clarification (`verify_gap`), contradiction a reconciliation question, missing evidence a switch. Verified in live interviews. | Built in. |
| Evidence before mastery | No imputed zero. A criterion left unobserved is excluded; if at least 60% of the rubric weight is observed, mastery updates with confidence scaled by the observed share (a provisional policy, not validated calibration). | Built in. |

## Evaluator calibration (live, DeepSeek, 30 authored answers x 2 runs)

Five questions across Linux, containers, API design and ML evaluation, each answered at six quality levels (excellent, good, partial, vague, wrong, irrelevant), expected score bands fixed before running.

- Before the score anchors: excellent answers scored 0.80 to 0.90; after: 0.915 to 0.95 (mean about 0.93), stable across repeats.
- Result with anchors: 60 of 60 runs inside their expected band. Good answers 0.67 to 0.87, partial answers 0.35 to 0.50 or too little coverage to move mastery, wrong answers 0.0 with high confidence, irrelevant text abstains (no score).
- Report level: `evidence_score` weights observed evidence at 90% to 95% (was 75%), and consistently excellent answers from two distinct families (minimum 0.80, average 0.88 or more) are `strong_evidence`. A weak answer followed by a strong one is no longer counted as a contradiction; only a sharp drop after a strong answer is.

Corpus: `backend/app/evals/fixtures/evaluator_calibration.json`. To re-run against the live stack (about $0.20, optional):

Run `scripts/calibrate_evaluator.py` inside the API container (usage in its docstring). Scores are calibrated for DeepSeek `deepseek-v4-pro` without thinking at the prompt in `backend/app/agents/services.py`; changing the model or prompt requires re-running it.

## End-to-end check (live, two full 12-question interviews)

- Expert answers throughout (role interview): overall report score 91, every area with two independent pieces of evidence is `strong_evidence` (scores 0.91 to 0.92). Three further areas scored about 0.9 but stay `insufficient_evidence` because one question cannot certify an area; coverage is 42% because 12 questions cannot cover 8 areas twice.
- Mixed answers (combined interview: expert, shallow, one confidently wrong, two vague): overall 78, the vague answers produced no evidence rather than a low score, the wrong answer pulled the Python area to 0.61, no fallback questions.
- Strong, repeated evidence is now labelled `meets_target` even while the slow mastery estimate trails it (it was labelled `below_target_estimate` at evidence scores of 0.83 to 0.92).

## Limits

- The calibration corpus is authored by us, not independent human labels. It proves repeatability and ordering, not expert agreement.
- Scores are reproducible at the criterion level; absolute numbers depend on the rubric text, which is generic for some objectives.
- Report-level weights and the 60% coverage threshold are provisional policy.
