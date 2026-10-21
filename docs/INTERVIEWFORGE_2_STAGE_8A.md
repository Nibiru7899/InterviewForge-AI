# InterviewForge 2.0 - Stage 8A: offline assessment-quality checkpoint

20 October 2026. **Offline checkpoint complete; hosted assessment quality remains unverified.** Stage 8B/C were not started. No hosted generation or provider-availability request was made. Independent reviews completed: zero. Passing a schema, quote, coverage or report validator is not semantic validation.

## 1. Current architecture and trust boundaries

Exactly five model roles remain: Profile extracts candidate-reported claims; Planner proposes bounded coverage/order/actions; Interviewer phrases the approved objective; Evaluator proposes rubric scores/evidence; Report explains finalized facts. Deterministic code owns authorization, consent, objective selection, scoring aggregation, mastery/uncertainty, accepted persistence, stopping, report facts, learning eligibility and budgets. LangGraph coordinates the existing services; AgentCall/AgentAttempt remain the telemetry authority. No new gateway or production component was added.

The current source, prompts, rubrics, formulas, catalog content, evaluation fixtures and historical Stage 4/4.1 baseline datasets were frozen before the runtime correction: **133 files**, SHA256 manifest and copies in [baseline](verification/stage8a/baseline/) / [manifest](verification/stage8a/baseline-manifest.json). Current working-tree state was captured without a reset. The pre-Stage8 repair report, Stage6 execution/evidence projection, Stage7 supervised-ASR ADR and attempt accounting were inspected. Historical hosted observations are not fresh results.

| Pipeline boundary | Actual source and behavior | Residual semantic risk |
|---|---|---|
| Approved question/answer | `application/interviews.py:submit_answer`, immutable turn rubric/objective snapshot | A technically weak or misleading but lexically aligned question can still produce unsuitable evidence. No independent question-depth review exists. |
| Evaluator call | `agents/services.py:evaluate_answer`, existing adapter, strict EvaluatorOutput | Correct JSON and a complete criterion list do not establish correct reasoning or partial credit. Model reliability is a proposal, not an independently calibrated probability. |
| Acceptance | `_normalize_evaluation`, `_valid_evaluation`, `_evaluate_with_validation` | Criterion IDs, score bounds, exact quotes and references are checked; criterion-specific entailment and technical truth are not computed. |
| Accepted evidence/state | `_apply_evaluation`, `_update_competency_state`, `SkillState.apply_evidence` | A confidently wrong score moves mastery and reduces uncertainty. Distinct evidence families and text-repeat protection limit repetition but do not prove technical correctness. |
| Contradiction/correction | `application/contradictions.py:reconcile_evidence` | Provenance/quote/high-score gates still depend on the model's reconciliation judgment. A true reconciliation flag with an unrelated exact quote can be accepted. |
| Final report | `_facts`, `_classification`, `ensure_report`, `_validated_report_narrative` | Report prose is tightly faithful to finalized facts, but those facts can inherit erroneous accepted scores. Faithfulness is not truth. |
| Learning | `learning/evidence.py:project`, `learning/planner.py:plan`, Stage6 execution/replanning | Independent reliable evidence thresholds and prerequisites/resources constrain recommendations; confidently incorrect evidence can still label topics demonstrated/weak and alter activities. |

The unchanged aggregation is `S=sum(weight_i*score_i)/sum(weight_i)`. Mastery uses `m_next=clip(m+0.30*r*(S-m))`; independent uncertainty multiplies by `1-0.50*r`, repeated evidence by `1-0.12*r`, with the incumbent contradiction adjustment. Neutral initialization remains mastery0.50/uncertainty1.00; resume mentions are not demonstrated ability. Report thresholds and learning evidence rules remain unchanged. Two reliable distinct weak families can establish a supported weakness; the guards cannot determine whether the supplied scores are technically deserved.

## 2. Dataset, references and provenance

[36 frozen cases](verification/stage8a/datasets/evaluator.json) cover six topics, each with correct, partial, incorrect, ambiguous/term-only, contradictory and unassessable answers. AI/ML: preprocessing leakage and imbalance; Backend: payment idempotency and concurrent inventory updates; DevOps/SRE: container resource diagnosis and DNS-versus-transport isolation. Each stores the actual existing objective/rubric IDs/descriptions/weights, authored wording/answer, provisional criterion-score intervals, rationale, source links and review status.

The numeric intervals are implementation-authored expectations, not expert ground truth. **24 development /12 authored frozen holdouts /0 independently reviewed.** The holdouts were visible to the implementer and are not an independent blind test. Files were hashed before evaluation; expectations/answers were not retuned to outcomes. Auxiliary boundary/fault-injection controls and twelve positive propagation answers are development material in the frozen harness, separate from those holdouts. Historical Stage4/4.1 cases are explicitly previously inspected regressions.

Primary documentation supports technical rationale rather than numeric labels: [scikit-learn leakage](https://scikit-learn.org/stable/common_pitfalls.html#data-leakage), [classification metrics](https://scikit-learn.org/stable/modules/model_evaluation.html#classification-metrics), [PostgreSQL transaction isolation](https://www.postgresql.org/docs/current/transaction-iso.html), [Stripe idempotent requests](https://docs.stripe.com/api/idempotent_requests), [Docker resource constraints](https://docs.docker.com/engine/containers/resource_constraints/), [Kubernetes DNS debugging](https://kubernetes.io/docs/tasks/administer-cluster/dns-debugging-resolution/). These are conceptual references, not reviewer endorsement or claims about installed software versions.

For actual review, [the blank opaque-ID form](verification/stage8a/independent-review-blinded.json) omits category/expected scores; keep its ID map away from reviewers. Independently administered ordering, reviewer identities, criterion ratings, agreement/adjudication and review notes remain required. The earlier frozen pending export includes category metadata and is not blinded. No reviewer approval was invented.

## 3. Evaluator results - separate acceptance from semantics

**No new model judgment was measured.** Real-provider criterion agreement, false evidence rates, token counts, latency, schema/provider success and billed cost are all **unmeasured/null**, rather than zero or passing.

[Offline results](verification/stage8a/offline-results.json) deliberately inject assigned scores into the actual validator. Every available control has exact answer quotes and three criterion outputs per case. This is an adversarial boundary experiment, not a model-accuracy benchmark:

| Assigned control | Application accepted /36 | Criteria within authored bands /108 | Unsupported positive credit controls | Unsupported negative credit controls |
|---|---:|---:|---:|---:|
| Authored interval midpoints |36|108|0|0|
| All scores1.0 |36|18|90|0|
| All scores0.0 |36|78|0|18|
| Evaluation unavailable |0|not applicable|not applicable|not applicable|

Positive-credit controls count assigned scores >=0.70 when the authored interval upper bound is <0.70; negative-credit controls count scores <=0.20 when the interval lower bound is >=0.65. Other interval misses remain visible in the raw results.

The midpoint result is a self-consistency check because scores are derived from the same intervals. The other rows demonstrate that quote/schema acceptance cannot detect invented generosity or harshness. Counts describe deliberately injected criterion controls, not false-accept/reject rates of Dots or any provider. No observed partial-credit agreement can be claimed until actual judgments are obtained and independently reviewed.

Additional regressions verify missing/duplicate criteria and invented quotes are rejected, unique Unicode offsets are repaired using Python codepoints, and repeated-answer evidence remains dependent. Unsupported legacy diagnosis strings are not promoted into report explanations under the existing code. Ambiguity/term mentions and unassessability still require a semantically appropriate model judgment/reliability; the schema alone does not enforce abstention.

## 4. Other four agents and deterministic comparisons

| Agent | Fresh offline evidence | What is not established |
|---|---|---|
| Profile | Six controlled outputs: exact own contribution retained; negation-flipped Redis and invented metric rejected. A teammate-attribution fragment and cross-project contribution swap were retained despite authored expectations. A deliberately omitted valid claim stayed missing. Deterministic fallback preserves source claims without extracting model projects. | Semantic attribution/recall on real model outputs. The omission is a hypothetical proposal omission, not a validator falsely rejecting a supplied fact. Lexical contiguous excerpts do not guarantee ownership or project linkage. |
| Planner | Twelve controlled proposals across three roles: complete reversed order accepted for each role; missing/duplicate/invented IDs rejected. Effective catalog coverage after deterministic fallback12/12; deterministic full order also12/12. Existing source separately validates project probe span IDs. | Full required-role/JD semantic coverage, grounded prioritization quality, adaptive usefulness or value of an extra model call. No measured advantage over deterministic ordering is established by these controls. |
| Interviewer | Previously inspected Stage4.1 holdout rerun:12 positive/12 negative; current gate0 false accepts/0 false rejects, compared with archived predecessor2/6. No set is described as newly unseen. Current prompts include depth, prerequisite, novelty, non-leading and previous-answer constraints. | Human technical specificity/naturalness, actual follow-up usefulness, JD breadth and real-model acceptance across roles. No semantic usefulness score is fabricated from lexical validation. |
| Report | Six controlled outputs: faithful fact copy accepted; invented strength, hiring/readiness prose, unsupported explanation, missing coverage and invented reference rejected. Deterministic fallback remains available. | Independent actionability/preference versus fallback or technical truth of upstream facts. Tight fact copying reduces free prose authority but does not repair bad evaluator evidence. |

The existing five prompt/schema interfaces were captured locally without a network transport and saved with results. The proposed prompt variant is evaluation-only and has not replaced the runtime prompt. Historical Stage4.1 hosted observations remain qualified: Evaluator verification credit appeared generous; Planner coverage was incomplete; Profile copying removed some information; Report had a429. Those are recorded observations from the previous authorized run, not current model performance.

## 5. End-to-end evidence propagation

Twenty-one disposable scenarios use the real normalization, evidence application, state update, report construction, learning evidence projection and planner: seven controls for each existing role. Questions use existing objective methods/rubrics; judgments and candidate answers are explicitly assigned/authored. This does not simulate a live adaptive policy choosing every question, and it is not fake output substituted for unavailable provider evaluation.

| Scenario | Observed result |
|---|---|
| Correct high evidence | AI/ML and DevOps reached meets_target/demonstrated; Backend remained below_target_estimate/insufficient_evidence at mastery0.841955 under its higher target. No formula was tuned to force a pass. |
| Incorrectly generous | All three reached meets_target and demonstrated topic knowledge despite deliberately unsuitable answers. Backend scheduled advanced plus planned reassessment, bypassing the needed diagnostic in this controlled case. |
| Incorrectly harsh | All three produced improvement_needed/supported_weakness on authored technically sound answers. These are false weakness controls, not provider failure rates. |
| Partially supported criterion scores | All three produced supported_weakness under the assigned low aggregate. Whether any actual partial answer deserves that label remains a semantic review question. |
| Unavailable evaluation | Zero criterion/aggregate rows; answered_evaluation_unavailable and evaluation_unavailable; diagnostic activity. No negative score was manufactured. |
| Contradictory score/evidence sequence | unresolved_contradiction/contradictory, with diagnostic activities. Numeric contrast and semantic conflict records are distinct mechanisms. |
| Repeated correct answer | Independent count remained1; insufficient_evidence and diagnostic activity, despite repeated high assigned scores. |

[Full scenario and activity-stability data](verification/stage8a/learning-stability.json) retain the underlying role/control counts. Finalized synthetic report ciphertext/narrative stayed unchanged on reload in every scenario. Actual normal candidate records were never opened, queried or rewritten.

Activity-set Jaccard versus the corresponding assigned-correct scenario was Backend0.5714 (generous) /0.8462 (harsh), AI/ML1.0/1.0, DevOps1.0/1.0. The latter stability is masked by hard prerequisites and partial resource coverage: no target remediation/application activity was scheduled. Stable activities do not prove the intermediate false knowledge/weakness state is safe. Full action lists and unmet reasons are retained.

Three extra reconciliation controls show the trust boundary precisely: a strong answer with no resolution flag does not resolve; an explicitly correct reconciliation resolves; an unrelated but exact long quote plus injected `reconciled=true` also resolves. This confirms a residual semantic correctness gap in the model judgment, not a license to replace it with an unverified keyword heuristic.

## 6. Confirmed defect and bounded correction

Two before-fix tests failed because `_normalize_evaluation` always used `answer.find(quote)`: it changed valid second-occurrence offsets to the first occurrence, and silently selected an occurrence for ambiguous invalid offsets. Negation or attribution can differ around identical text.

The sole existing runtime change preserves a valid exact offset; repairs an invalid offset only when the quote has one possible position; rejects an ambiguous repair. It does not alter scores, weights, rubric versions, prompts, mastery/uncertainty formulas, schemas, migrations or old reports. Existing retry/unavailable fallback remains available. [Preservation evidence](verification/stage8a/preservation.json) identifies only `_normalize_evaluation` as a changed runtime function among133 frozen files. New code is the offline harness and its test/data tooling.

Profile attribution, criterion entailment, reliability calibration and semantic reconciliation remain release blockers. A generic heuristic patch could reject legitimate resume bullets or correct explanations; none was added or presented as a solved truth check. They require actual model evidence and independent review.

## 7. Concrete hosted pilot proposed - NOT executed

[Reviewable prompt pairs and budget](verification/stage8a/hosted-proposal.json), with [exact execution order](verification/stage8a/experiment-runbook.json), contain exact baseline/candidate system prompts, identical user answers/rubric hashes and schemas. Two development cases: correct AI/ML leakage answer and Backend implementation-only idempotency answer. Each would run once per prompt arm, alternating baseline/candidate order across the two cases to limit order effects. The candidate prompt adds explicit distinctions among implementation, proposed tests and observed results; it is a hypothesis, not a verified improvement.

| Budget item | Proposed bound |
|---|---|
| Provider/model | OpenRouter `https://openrouter.ai/api/v1`; exact `dots-studio/dots-3-note-preview:free` for Evaluator only. No substitute or paid fallback. |
| Generation | At most4 HTTP attempts total:2 cases x2 prompt arms. Existing OpenRouterAdapter and `SmokeBudget(4,90)`; one attempt/call, no automatic transport retry or domain-validation retry. |
| Availability preflight | Separately included in approval: at most2 GETs, `/models` and the exact Dots model's `/endpoints`. Existing `agents/catalog.py:validate_model(...,strict=True)` must accept current free pricing/identity/parameters/endpoint. Stop if not available. |
| Total requests/time | At most6 HTTP requests including metadata;90 seconds overall. Initialize the shared deadline before preflight. Evaluator service deadline15 seconds; configured per-HTTP timeout10 seconds; no deadline extension. |
| Output budget | Existing adapter cap1800 completion tokens/request, at most7200 total. Optional reasoning disabled only through existing supported configuration. |
| Input bound | Messages at most8000 UTF-8 bytes and serialized body at most24000 bytes/request, enforced before HTTP. Frozen message byte/character counts are saved. Input tokens cannot honestly be counted without provider/tokenizer evidence; actual reported usage remains required. |
| Spending | Expected advertised cost$0 only if fresh model and endpoint metadata show zero prices under the exact free ID. Authorization requested is free-only, no positive spending. Stop on missing/unknown/nonzero pricing; billing not independently reconciled. |
| Telemetry | Disposable synthetic database; existing AgentCall plus AgentAttempt for each actual request, requested/returned IDs, HTTP/schema/domain acceptance, prompt hash/bytes, reported usage, latency and failures. Missing token/cost fields stay unknown; no trace/content export or normal candidate persistence. |
| Stop conditions | First429; any transport/schema/application validation failure; absent/nonfree/incompatible endpoint; returned model mismatch; byte/time/request cap; inability to enforce budget. Semantic score errors are recorded for paired comparison, not hidden with regeneration. |

Compare per-criterion scores with frozen provisional bands, verification false credit, exact grounding, reliability/abstention and semantic rationale review. Count provider/schema/domain acceptance separately. Report raw four outcomes and paired differences; do not claim statistical significance, human accuracy or release readiness. Independent review is still needed. Profile/Planner/Interviewer/Report hosted comparisons would require another explicit budget after this pilot; none are silently included.

Offline configuration inspection found that explicit local Profile/Interviewer/Report overrides still resolve to `qwen/qwen3.8-27b:free` while current defaults are Xing; Planner/Evaluator resolve to Dots. These overrides were preserved. Availability is unverified, including whether that Qwen endpoint exists today. No silent model substitution or stale availability claim was made.

## 8. Verification and reproduction

Fresh command logs/results are in [verification/stage8a](verification/stage8a). Focused verification: **89 passed**. Final full backend: **406 passed**, two existing warnings,178.79 seconds pytest time. Ruff, formatting, mypy (93 application files), the deterministic assessment benchmark and the complete offline runner passed; actual exit codes/durations are in `command-outcomes.json`. Full applicable regression was justified by the runtime quote-location correction. Frontend/API types/migrations were not changed; pre-repair frontend88 is historical here, not a fresh Stage8A execution.

```powershell
$env:PYTHONPATH='backend'
.\.venv-checkpoint\Scripts\python.exe scripts/evaluate_stage8a.py
```

The offline entry point explicitly selects synthetic settings, temporary SQLite, empty hosted credentials and tracing disabled before application imports. Provider HTTP methods are blocked during the run. It has no live-inference switch. The initial source/data freeze and new evaluator/fault-injection tooling are distinct from real-provider results. Existing tests continue using fakes and temporary databases.

## 9. Remaining blockers

Independent technical annotation/adjudication; actual current-model criterion accuracy/partial credit, reliable abstention and semantic contradiction correction; Profile attribution/recall; Planner coverage/usefulness; Interviewer depth/JD/follow-up quality; Report usefulness and faithful interpretation of technically valid facts. Additional limitations remain from Stage6/7: partial Backend/DevOps resources/reassessment catalogs, physical voice devices/mobile/audible TTS, representative ASR quality and broader operational validation.

The datasets are small, authored and cover only six technical topics. The proposed four generations are a bounded pilot, not a representative evaluation. No production deployment, normal database, paid API, commit/push/reset, new role/DSA, new agent or UI redesign was involved.

## 10. Stage 8B decision and stopping point

**Do not advance from this checkpoint to Stage8B.** Offline foundation and the source-location repair are verified; semantic model quality and independent evidence review remain open. Stage8B/C are neither started nor authorized by this run. Keep one API process and existing production-release qualifications.

Stop here. User approval is required for the explicitly bounded four-generation/two-metadata-request pilot above. Approval of that pilot would not authorize production changes, deployment, a larger evaluation or Stage8B/C.


APPROVED HOSTED PILOT — 20 October 2026 IST

Executed the separately approved bounded pilot once: 2 metadata GETs + 4 Evaluator generations, exact Dots free ID, 15.609s including preflight. Preflight passed, all four HTTP200/schema/normalized criterion checks passed; provider usage 1950 prompt/890 completion tokens and reported cost0. All12 raw criterion offsets were incorrect and repaired by existing normalization. Candidate changed criterion scores and lowered reliability on both synthetic cases; no independent accuracy conclusion or production promotion. Four AgentCall/AgentAttempt pairs committed in disposable synthetic SQLite, exported then database removed. Frozen inputs/source preserved. Detailed raw evidence, usage, scores, references and limitations: verification/stage8a/hosted-pilot-20261020/REPORT.md and results.json. No further provider requests authorized by this consumed budget; STOP for review. Stage8B/C and deployment remain unauthorized. Earlier awaiting-approval/no-hosted-results statements above describe the previous offline checkpoint.


OFFLINE CALIBRATION FOLLOW-UP — 20 October 2026

Completed the explicitly requested offline review of the consumed pilot; no hosted rerun or provider GET. Raw12/12 criterion offsets invalid (one zero-length), uniquely repairable12/12; normalization preserved scores/reliability. Actual optional pilot proposals produced0 anchors in4 paired disposable trials; selection/familiarity/mastery/learning boundaries matched no-proposal controls. No runtime/prompt/formula/config/API/migration changes. All123 frozen/source artifacts checked unchanged.

Prepared18 opaque-ID review cases (6 per role,3 per authored category), exact questions/rubrics/answers, independent instructions,2 blank reviewer forms and a separate administrative map/adjudication template. No reviewers/ratings/adjudication invented. Semantic quality remains unverified. Reliability directly weights existing updates; all4 provider messages omitted completeness and defaulted to0.5; no calibration or weight change. Prompt winner not established.

Fresh verification:131 focused tests passed (45.94s), then final calibration file31 passed (9.25s) after5 added metadata checks;136 distinct cases across the two runs. Ruff/format exit0. Full suite not rerun for development-only additions. Existing warning plus cache permission warning on first run; final file run disabled cacheprovider. Historical406-test run is not fresh evidence here.

Detailed follow-up: INTERVIEWFORGE_2_STAGE_8A_CALIBRATION.md. Evidence/blank packet: verification/stage8a/calibration-followup-20261020/. Future48-generation /24-GET ceiling is a proposal only:12 batches,4 generations+2 GETs/90s each,1800 completion tokens/call,86400 total; requires new explicit approval and independent review. It is NOT approved or executed; consumed pilot authorization cannot be reused. No normal candidate database access, scoring changes, production promotion, new agents, Stage8B/C, deployments, commits/pushes/resets. STOP for review.
