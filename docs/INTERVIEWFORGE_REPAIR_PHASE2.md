# Repair Phase 2 — Evaluator evidence reliability

21 October 2026. Current local checkout. Phase 2 only.

The evidence-contract repair is implemented. It removes the requirement to invent
a score and quotation for an unaddressed criterion, preserves defensible observed
criterion evidence, and abstains from aggregate scoring when coverage is
incomplete. Exact source identity, immutable rubric checks and quote validation
remain mandatory. **Technical grading accuracy is not independently established.**
Two deliberately false, source-exact semantic judgments still pass the structural
contract; see the limitations below. This is not production-quality certification.

## Confirmed defects and pipeline audit

The reported two HTTP-200/schema-success/quote-rejection calls are consistent
with the reproduced contract defect. No normal candidate database or original
production-like answer was accessed; the original model outputs were not
independently inspected in this batch.

Current source locations: `backend/app/agents/services.py:142`
(`evaluate_answer`), `backend/app/agents/contracts.py:45`
(`CriterionEvaluation`), `backend/app/application/interviews.py:1695`
(`_valid_evaluation`), `:1729` (`_normalize_evaluation`), `:1820`
(`_apply_evaluation`), `:2040` (`_plan_after_answer`), `:2098`
(`_evaluate_with_validation`) and `:2231` (`submit_answer`). Report classification
is at `backend/app/application/reports.py:215`; learning projection is at
`backend/app/learning/evidence.py:15`.

| Boundary | Inspected current behavior and defect | Repair |
| --- | --- | --- |
| Instructions | `agents/services.py::evaluate_answer` demanded a nonempty quote and 0–1 score for **every** criterion, even absent ones | Explicit supported, contradicted, partial, unobserved and ambiguous states; nullable scores for abstention |
| Prompt construction | Current question, immutable criterion IDs/descriptions, current answer, prior evidence and conflicts share the context | State explicitly that scored quotes come only from the current answer; prior/project/rubric text cannot supply quotations |
| Model schema | `agents/contracts.py::CriterionEvaluation` required a float score and offsets/quote, with no abstention representation | Add nullable score, evidence status and bounded additional evidence spans; retain legacy observed payload readability |
| Provider and graph | `openrouter.py` schema parsing and `orchestration/workflow.py::run_agent` can succeed without validating answer evidence | Keep the existing provider, graph, model choices, deadlines, attempt limits and application acceptance boundary |
| Normalization | `application/interviews.py::_normalize_evaluation` required source-present quotes for every rubric ID, so one genuinely unobserved criterion rejected all observations | Preserve explicit abstentions, validate every quoted span, and retain unique-offset repair without rewriting quotations |
| Validation | `_valid_evaluation` checked IDs, score/reliability bounds and source locations; source-exact text could still be wrong or about another criterion | Validate new cross-field state/score rules and all spans; continue to label semantics unverified |
| Scoring/persistence | `_apply_evaluation` assumed a numeric score for every criterion and always applied the weighted aggregate to mastery | Store scored observations only; store statuses/offsets in existing encrypted turn signals; no aggregate or state update for incomplete/zero-weight evaluations |
| Mastery | Existing `assessment/skill_state.py::SkillState.apply_evidence` is a reliability-weighted numeric update, not an independent technical judge | Leave arithmetic unchanged; only invoke it for complete scored coverage with positive reliability |
| Planner handoff | `submit_answer` and `_plan_after_answer` use deterministic actions; this path does **not** call an LLM Planner | Preserve bounded clarification/switch rules; incomplete evidence carries explicit reason codes and missing-evidence context rather than a verified gap |
| Reports/learning | Aggregate rows drive final scores and supported weaknesses; previously no distinction existed between accepted abstention and unavailable evaluation | Accepted incomplete evaluations project as insufficient evidence; invalid/unavailable evaluations retain the existing unavailable state |

The schema, instructions and normalization were incompatible with missing
evidence. Simply accepting missing quotes, changing quote text, filling zeros,
renormalizing the observed weights or raising acceptance rates would not fix that
contract safely. Those approaches were not used.

## Reviewed scoring and evidence contract

`CriterionEvaluation` still occurs exactly once for every supplied rubric ID.
Unknown, duplicate and missing IDs reject the evaluation. Its states are:

| State | Numeric score | Quote requirement | Interpretation |
| --- | --- | --- | --- |
| `supported` | 0.5–1 | Exact nonblank current-answer substring | Model claims this evidence supports the criterion |
| `contradicted` | 0–0.5 | Exact nonblank current-answer substring | Model identifies an explicit technically incorrect statement |
| `partial` | 0–1, defensible under the rubric | Exact nonblank current-answer substring | Observable but incomplete reasoning that can defensibly be scored |
| `unobserved` | `null` | Empty quote, zero offsets, no additional spans | Candidate did not address the criterion; no negative judgment |
| `ambiguous` | `null` | Exact quote if ambiguity is cited, otherwise empty/zero offsets | A defensible score cannot be assigned |
| `observed` | 0–1 | Existing exact-quote requirements | Compatibility state for older payloads without explicit status |

The midpoint bounds on the new supported/contradicted labels are explicit
consistency rules, not calibrated truth thresholds. `partial` must not be used
to penalize an entirely absent criterion: unobserved/ambiguous with `null` is
required when there is no defensible numeric judgment. All-unscored evaluations
must have reliability zero. Reliability remains uncalibrated model metadata.

Each criterion has one primary quote and at most five additional spans. Every
nonempty span must be a contiguous substring of the current answer. Existing
correct offsets are preserved, including the selected occurrence of repeated
text. Incorrect offsets are repaired **only** when the unchanged quote has one
unique occurrence, using Python Unicode codepoint offsets. Ambiguous repair,
fabrication, paraphrase, whitespace-only scored evidence and invalid additional
spans reject the evaluation. Invalid quotes are never silently replaced with
unobserved states. The existing bounded retry requests a corrected contract;
there is no new retry allowance.

Observed scores retain the existing weighted mean:

```text
sum(criterion_score * immutable_weight) / sum(immutable_weight)
```

It is computed only when all rubric criteria have scored observations and
reliability is positive. The existing mastery coefficient `0.30 * reliability`
and independent-evidence uncertainty reduction `0.50 * reliability` are unchanged.
If one criterion is unscored, scored criterion rows survive but **no aggregate**
row is created; mastery, uncertainty, independent evidence, contradictions and
completion receive no numeric update. Zero-reliability observations likewise
create no aggregate or earned evidence count. This conservative gating is an
explicit policy change, not a change to the formula or a hidden zero imputation.
It trades immediate competency-level estimates for safe abstention when the
current competency model cannot represent a partial-rubric aggregate faithfully.

New observation metadata records only criterion IDs, statuses and source offsets
under `criterion-evidence.v2` in existing context-bound encrypted turn signals.
Scored primary quotes remain in encrypted normalized evidence rows. Additional
spans reference the already encrypted immutable answer. No unobserved or
ambiguous score is inserted into the non-null SQL score column. Multiple spans
do not create extra independent evidence. Provenance version v2 distinguishes
abstentions from rejected quotations while retaining `semantic_correctness:
unverified`.

The existing turn status `evaluated_without_evidence` is reused for a turn with
no aggregate, including an accepted incomplete evaluation. Versioned encrypted
observation metadata distinguishes that case from provider/validation failure;
follow-up context identifies it as `partial`. This avoids an incompatible new
workflow state while keeping actual criterion observations available.

## Files and compatibility

- `backend/app/agents/contracts.py`: additive internal evidence-span/status
  contract and cross-field consistency validation.
- `backend/app/agents/services.py`: aligned Evaluator instructions; follow-up
  instructions explicitly distinguish incomplete evidence from an accepted gap.
- `backend/app/application/interviews.py`: normalization, application acceptance,
  encrypted observation recording, conservative scoring eligibility and bounded
  deterministic clarification handoff. Source/rubric/answer guards and duplicate
  application protection remain; abstention-only application is also fenced.
- `backend/app/application/candidate_context.py`: nullable scores cannot be used
  as demonstrated-knowledge anchors.
- `backend/app/application/reports.py`: accepted incomplete observations produce
  insufficient-evidence classification rather than evaluation-unavailable.
- `backend/app/learning/evidence.py`: incomplete observations cannot become a
  demonstrated topic or supported weakness; use insufficient evidence.
- `backend/app/assessment/provenance.py`: status and additional source locations,
  without raw answer/quote content in the diagnostic metadata.
- `tests/test_evaluator_phase2.py` and `tests/fixtures/evaluator_phase2/`: authored
  development cases, separate hashed holdout, contract/offset/state checks and
  fake-adapter API → persistence → deterministic planner → final-report checks.
- `tests/test_phase2_trust.py`: extend the existing exact metadata-key assertion
  for the new encrypted observation record and retain/add content-leak checks.

**No database migration is necessary.** Existing encrypted JSON can encode
unobserved/ambiguous state; existing evidence rows can encode actual scored
observations. SQL models, tables, nullability, indexes and migration head are
unchanged. Historical candidate answers, evaluations, reports and budget records
were not rewritten. Old numeric payloads still parse with `observed` status and
use the same complete-rubric arithmetic. New nullable-score payloads require the
updated internal consumers, all of which were inspected; older external clients
of this internal model must be updated before consuming the new states.

No FastAPI route or public response schema was added or changed; frontend
contract regeneration and styling changes were not required. Existing report
classification values are reused. Increased prompt/schema size and actual
provider support for the richer response remain unmeasured because no hosted
request was authorized. Existing completion-token limits and admission remain
authoritative and can fail closed. No model, LangGraph, agent-count, infrastructure,
provider, inference budget, frontend styling, deployment or Git publication change
was made.

## Before/after examples

These are authored contract examples, not outputs from a live model or
independent expert accuracy labels. Reproduce normalized payloads with
`docs/verification/repair-phase2/measure.py`.

| Answer | Before | After |
| --- | --- | --- |
| Correct: “A retry key identifies the payment. Durable storage costs a database write. I would replay the request and assert a single charge.” | Could be accepted with valid quotes for all three criteria; a fabricated/paraphrased quote still caused rejection | Exact per-criterion spans and supported scores 1, 0.8, 0.9 are accepted. Aggregate 0.90; with reliability 0.8, neutral mastery becomes 0.596 and uncertainty 0.60. Same arithmetic as before |
| Incomplete: “A retry key identifies the payment.” | Could not represent unaddressed trade-off/verification criteria without supplying scores and quotes; a null-score response failed schema | Concept 0.9 persists; other criteria are unobserved/null with no quotes or numeric evidence rows. No aggregate; mastery 0.50 and uncertainty 1.00 remain unchanged. Ask one bounded clarification |
| Explicit misconception: “Retries always create a new payment even with the same key.” | Forced numeric/quote entries for unrelated absent criteria, or rejected the evaluation | Exact contradictory concept evidence scored 0.1 persists. Unaddressed criteria remain null; no fabricated aggregate. If all three criteria contain explicit wrong statements, the complete synthetic 0.1/0.1/0.1 case yields aggregate 0.1 and mastery 0.404 at reliability 0.8 |
| Correct concept without evidence for a different criterion | A mechanism-only quote could be reused for verification without proving verification | A conforming new response marks verification unobserved. Source-exact but falsely labeled reuse is still a semantic limitation, documented below |

Vague and contradictory answers can abstain as ambiguous without claiming that
the candidate demonstrated a misconception. A blank public submission retains
its existing rejection before any Evaluator call; the internal all-unobserved
contract also supports the empty-answer case without invented evidence.

## Tests and verification

The unchanged focused baseline completed before edits: **106 passed**. See
[baseline.txt](verification/repair-phase2/baseline.txt).

The development contract files contain 16 synthetic cases. The separately hashed
holdout contains six different cases, authored before development tests were
exercised. The holdout passed on its first run: **6 passed / 34 deselected** at
that point. Its data was not tuned in response to holdout results. Later
regressions add a whitespace test without changing holdout data. The cases are
not independently authored expert labels and do not estimate generalization or
grading accuracy.

Coverage includes fully correct, partially correct, explicit misconception,
ambiguous, unaddressed, multiple spans, unique wrong-offset repair, non-verbatim,
fabricated, unsupported positive and negative scores on unobserved criteria,
contradictory answer, empty answer, unknown criterion, a criterion claiming
evidence while declaring itself unobserved, zero reliability, malformed
judgment/score combinations, rejected evaluation followed by deterministic
planning, idempotency, encrypted persistence, final reports and learning
projection. Repeated/overlapping quote ambiguity and immutable historical/source
guards also remain covered by the existing suites.

Final verification of the saved runtime source:

| Check | Actual result |
| --- | --- |
| Focused Evaluator/scoring/persistence/planner/privacy/report/learning and Phase 1 regressions | **393 passed**, 1 existing dependency warning; see [focused.txt](verification/repair-phase2/focused.txt) |
| New Evaluator tests, included above | **41 passed** |
| Development contract fixtures | **16/16 expected contract decisions**, including rejection controls |
| Separate holdout contract fixtures | **6/6 expected contract decisions**, first run passed |
| Full offline backend suite | **630 passed / 20 failed / 0 skipped**, 2 existing deprecation warnings; see [final-full.txt](verification/repair-phase2/final-full.txt) and [JUnit](verification/repair-phase2/final-full.xml) |
| Changed-source/test/helper Ruff check and formatting | Passed, 10 files |
| mypy | Passed, 100 source files |

The initial broad run was **624 passed / 25 failed**. Four failures exposed the
new context-field compatibility issue and one required the privacy assertion to
recognize the new encrypted observation key; both were repaired. Twenty other
failures occur in provider-admission/mock-transport expectations before revised
evidence validation. Their budgets were not weakened or reset to obtain a green
suite.

Final full-suite failures by existing test file:

| File | Failures | Observed boundary |
| --- | --- | --- |
| `tests/test_local_live_price_guard.py` | 5 | Expected fake repair calls never reach MockTransport |
| `tests/test_local_live_recovery.py` | 1 | Admission returns `budget_unavailable` before the expected timeout path |
| `tests/test_phase2_operations.py` | 7 | Admission blocks expected connection/retry/content/model-metadata behavior |
| `tests/test_phase5.py` | 2 | Admission blocks expected fake 429/503 suppression responses |
| `tests/test_stage4_quality.py` | 5 | Admission blocks expected schema-repair, smoke and attempt-ledger behavior |

These 20 failures occur before the revised evidence-validation code. Twelve
Stage 4/Phase 2 adapter failures were also reproduced by the preceding Phase 1
baseline replay. The other eight were not in this phase's original 106-test
baseline; they are classified by the observed failure path, not claimed as a
fresh pre-edit reproduction. No admission, ownership, billing or budget code
was changed to bypass them. The full suite is **not green**.

See [handoff and exact commands](verification/repair-phase2/HANDOFF.md) and
[failure audit](verification/repair-phase2/final-failure-audit.json).

Static verification uses active changed source/tests, not preserved historical
source copies. Ruff, formatting and mypy results are recorded in the evidence
directory. PostgreSQL integration, hosted inference, independent human grading,
browser/mobile presentation verification and frontend suites were not run in
this phase. SQL schema was unchanged and persistence checks used disposable
SQLite; hosted calls were prohibited. No frontend code or API-route contract
changed, and Phase 3 presentation verification was not started.

## Remaining semantic limitations and readiness

The following measured controls are **still structurally accepted but not
semantically justified** in [decisions.json](verification/repair-phase2/decisions.json):

1. Assigning the exact mechanism statement “A retry key identifies the payment.”
   to verification and giving it a supported score of 1.
2. Assigning the same correct statement a contradicted score of 0.1.

The validator establishes source location, criterion identity and state/score
consistency; it cannot establish technical truth or criterion-specific
entailment. A model may still mislabel a statement, misuse context or provide
an unsupported positive/negative judgment with a source-exact quote. Legacy
`observed` payload compatibility also does not add semantic validation. These
are unresolved semantic false acceptances, not passing grading tests.

The synthetic tests prove that **contract-declared absence** cannot become zero
or unsupported numeric mastery. They do not prove the model always declares
absence correctly. Conflicting statements marked scored by the model can still
be wrongly graded; marking them ambiguous preserves abstention but does not
independently detect every contradiction. Reliability is not calibrated and
source-exact evidence is not a correctness label. Historical report semantics
and complete-score model judgments retain those limitations.

The repair is suitable for a separately reviewed **offline/fake-adapter
end-to-end verification** of this contract. It is not a clean full-suite release,
live-provider or semantic-quality signoff. Independent grading/criterion
entailment review and provider compatibility remain gates. Phase 3 has not been
started; stop after this Phase 2 handoff.
