# InterviewForge mathematical upgrade — final engineering report

20 October 2026. This report covers the authorized Part 2 implementation against the
existing working tree. Part 1's failed selector-promotion gate is preserved. No Stage 8C,
deployment, hosted inference, paid call, normal candidate database access, new dependency,
product infrastructure, model gateway or Git commit/reset operation was performed.

## 1. Implemented algorithms and authority

| Implementation path | Behavior and boundary |
|---|---|
| `backend/app/assessment/provenance.py` | Versioned criterion/source diagnostics: immutable rubric identity, raw/accepted spans, exact versus uniquely repaired location, repeated occurrences, reused quotes, criterion membership counts and optional metadata presence. No answer/quote text is added to diagnostics. |
| `backend/app/application/interviews.py` | Rechecks question/version, frozen rubric, turn/session/competency and exact saved-answer identity before evidence application. Rejects nonfinite scores/reliability, empty references and duplicate application, including pending evidence. Stores provenance in existing context-encrypted signals. |
| `backend/app/assessment/shadow.py` | Groups accepted observations by evidence family, distinguishes strength from semantic verification, records observational conflict/availability and conservative recommendations. No probability or scoring authority. |
| `backend/app/evals/human_assessment.py` | Executable review agreement, coverage, independently adjudicated error/entailment/partial-credit/abstention and explicit-probability Brier metrics, with missing-data and revision-binding gates. |
| `backend/app/learning/optimization.py` | Bounded exact search over unions of existing prerequisite bundles, with deterministic ties, budget/resource/precedence/assessment screens and incumbent comparison. Offline shadow only. |
| `backend/app/learning/planner.py` | One private optional priority filter enables reuse of existing bundle construction. Its default output remains the incumbent; preserved-source parity is tested. |

Public APIs, frontend models and persistence schema remain unchanged. No migration was
introduced. Source migration head remains `0020_inference_budgets`; no normal database
migration or readiness certification was attempted. The five existing model roles and
their deterministic authority boundaries remain intact.

The source-of-truth trace is Evaluator schema → immutable rubric membership → unique-only
offset normalization/exact references → validated diagnostics and consent/ownership → source
identity recheck → existing evidence/family assignment → unchanged `SkillState.apply_evidence`
→ unchanged report classification/facts → finalized-evidence projection in `learning/evidence.py`
→ incumbent weekly planner → activity ledger → independently targeted reassessment → durable
replan publication. No parallel store or second source of assessment truth was introduced.

`assessment_shadow_mode=shadow` reads accepted aggregate observations from the owned session
and matching source turns, and stores an internal result in the existing encrypted signals.
It cannot change question ranking, mastery, uncertainty, report labels or learning knowledge.
Unavailable evaluation is recorded separately; missing evidence never becomes a candidate
weakness through this policy. The default is `off`.

## 2. Evidence safety, uncertainty and human evaluation

### Structural checks and remaining semantic limits

The earlier offset normalization is retained: valid occurrences, including repeated text
in different negation contexts, keep their exact offsets. Invalid offsets are repaired only
for one exact source occurrence; ambiguous repetitions and empty quotes are rejected.
Criterion identity and duplicate membership remain mandatory. The new application guard
also binds scores to the saved question/rubric/answer and prevents the same turn being
applied again before or after a flush. These are deterministic correctness checks, not
technical-entailment classifiers.

The current Evaluator output does not echo a rubric-version field. Version checking binds
the application request/result to the immutable server-side turn snapshot; it cannot prove
that the model reasoned against the correct rubric or that its quote entails its score.

Raw and repaired spans are preserved as content-free integer diagnostics, with a rubric
fingerprint and source-turn identity, inside existing encrypted storage. Unknown criterion
payloads are counted rather than logged verbatim. Missing optional completeness/diagnostic
metadata is distinguished from a measured value. Raw structured responses and historical
pilot artifacts are not rewritten. Optional topic proposals still pass their separate
source/hash/role/stance boundary; they do not authorize mastery updates.

An exact quote can be technically wrong or support a different criterion. The adversarial
tests intentionally accept a syntactically valid high-scoring evaluation of an authored
incorrect assertion, preserve its scores and mark semantic correctness unverified. No
keyword score cap, semantic negation heuristic or extra Evaluator was introduced. Existing
validated contradiction handling retains authority; the shadow's numeric disagreement is
only a conflict among observations, not an inferred technical contradiction.

### Shadow recommendations and sensitivity

The shadow separates structural acceptance, accepted-evidence strength, semantic verification,
measurement limitations and uncalibrated decision confidence. Strong observations require
distinct families meeting existing score/reliability screening thresholds, but this alone
does not produce `evidence_sufficient` when semantic verification is absent. Runtime callers
never mark model output independently reviewed. Recommendations are more targeted evidence,
contradictory evidence, evaluation unavailable, or sufficient independently reviewed evidence.
There is no statistical confidence percentage or posterior in this prototype.

Seventy-two frozen authored fault controls replay six existing Stage 8A incorrect cases at
six reliability values, with assumed independent versus dependent families. The core rubric
references are structurally valid and assigned score 0.95. Eight observations are passed
through the existing mastery/uncertainty formulas and actual role classification targets.
The independent-family arm is a mathematical assumption, not a claim that repeatedly
submitting the same answer creates independent runtime evidence. The dependent arm retains
one family. Exact results and assumptions are in `benchmark.json`.

These controls demonstrate that confidently wrong but structurally accepted evaluations can
still affect live mastery, reports and downstream learning. The shadow records this risk;
it does not secretly repair or recalibrate those scores. Counts from authored incorrect cases
are not an independently measured false-mastery rate. Bayesian mastery, IRT, conformal
promotion and reliability-as-precision were deferred because suitable calibration evidence
and justified statistical assumptions are missing.

### Human evaluation infrastructure

The original Stage 8A 18-case packet and blank reviewer forms were reused unchanged. The
inspected forms contain **zero completed independent reviews**. No reviewer contact,
ratings, qualifications, agreement or adjudication was fabricated. The 36-case authored
Stage 8A dataset remains separate from independently labeled evaluation.

`scripts/evaluate_math_human.py` executes the benchmark and exports both existing pilot arms
for future adjudication. Each arm covers two selected historical cases. This is a replay of
saved outputs, not a new inference run or model comparison with human ground truth.
Normalized quote validity is evaluated separately from raw pilot offset failures.

The harness checks reviewer declarations, complete criterion coverage/explicit abstentions,
exact source quotations, duplicate/unknown identifiers and separately declared adjudication.
Adjudication binds canonical packet, prediction and review revisions. Reviewer identity,
competence and independence still require external verification; declarations are not proof.
Missing labels or denominators produce `null`, not perfect accuracy or zero error.

Truth-dependent metrics require explicit adjudicated labels. Unassessable judgments must
have no numeric score. False mastery/weakness metrics use explicit benchmark-unit
classifications, not inferred longitudinal competency truth. Brier scoring requires an
explicit correctness probability and adjudicated binary label; LLM reliability is never
renamed into that probability. Technical correctness, partial credit, entailment and
selective coverage are separate outputs. All real truth/calibration metrics remain
unavailable in this batch. See [the executable protocol](verification/math-upgrade-final/HUMAN_EVALUATION.md).

## 3. Baseline comparisons and end-to-end integration

### Part 1 selector diagnosis

All **18/18** changed single-decision signatures had **equal** incumbent and experimental
information gains; there were **zero strict gain increases**. Primary-only vectors make
different topics/methods/scenarios within one competency share a direction. Stable signature
tie-breaking can therefore change the selected objective without increasing information.
Existing eligibility, breadth, prerequisite and budget guards further constrain trajectories.
Part 1's measured redundancy reduction remains **0%**, with no competency-coverage or rank
gain. No secondary dimensions were invented, fixtures changed or selector retuned.

### Bounded learning optimization

The objective is an editorial planning proxy: sum role importance times the existing NEED
weight once per supported topic with a complete planned reassessment bundle. Diagnostic
uncertainty priorities receive one quarter of the existing NEED weight. Unknown evidence
does not receive a remediation label. Scores/reliability are not learning-gain estimates.

Candidate bundles are constructed by the incumbent planner, preserving its prerequisite
recursion, catalog/resource selection and missing-evidence behavior. Up to 12 bundles are
retained deterministically; a binary subset search visits at most 8,191 nodes. Shared
activities are deduplicated by stable IDs. Selection enforces available weekly minutes,
positive durations, dependency order, hard prerequisites, reviewed free resources and
reviewed transfer-case coverage. Scheduled prerequisite reassessment is conditional on its
future result; completed study or an unsuccessful completed assessment is not mastery.
Actual freshness/eligibility remains the application's authority before starting assessment.

Optimality is only within the retained pool, not the full catalog. A feasible incumbent is
also considered, so its proxy value cannot be reduced on comparable cases. Equal values
break ties by used time and stable action order. Default weekly planning and historical plan
publication are unchanged. Source parity against the saved pre-Part 2 planner is tested on
27 role/state/budget combinations.

The comparison uses Stage 6 execution-mode scheduling. Initial Stage 5 plan creation retains
its original default mode; no initial-plan or replan publication policy was switched.

The frozen comparison covers **27 cases** across three roles, three weekly budgets and
three evidence states. All **27 experimental selections are feasible** under the experimental
screen. **24 baselines are comparable**, and **8 have higher experimental objective values**.
The small gains mostly reallocate diagnostic relevance; the two AI/ML differences are only
0.025 objective units each. This does not justify live scheduler replacement.

Three baselines fail the experiment's stricter reviewed-transfer coverage screen. The
incumbent describes future reassessment conditionally and the live application checks
freshness/availability before admission. These three offline classifications are not proof
that an actual candidate executed an invalid reassessment. They are not counted as comparable
optimization wins. Both missing evidence and falsely demonstrated-state perturbations have
separate feasibility/Jaccard measurements; schedule changes are not measured robustness or
educational success. Resource absence and exhausted time are covered by focused tests.

### Genuine application workflows

Four synthetic arms exercise incumbent behavior, opt-in criterion targeting, assessment
shadow, and both. They run the real resume/JD, Profile/Planner, question/answer, accepted
evaluation, report, plan activation, study/exercise completion, independent reassessment and
automatic replan paths. Synthetic knowledge is not manually inserted to bypass the
assessment-to-learning path. Offline optimizer comparisons read the resulting plan knowledge;
experimental schedules are not published into the live journey.

Activity completions are synthetic HTTP events. No person studied a resource or completed
a real educational exercise as part of these tests.

Each initial run recorded **18 fake agent invocations**, **8 accepted evaluations**,
successful replanning and preserved original report/plan responses. Current final-run
artifacts supersede initial timings. Reassessment uses the existing independent reviewed
scenario path; self-reported activity completion never updates mastery. Existing tests also
cover unavailable evaluation, source rejection, interrupted publication, out-of-order and
duplicate requests, cancellation, wrong-account access and privacy deletion.

The four-arm controls do not independently validate technical answers, real user learning,
natural question quality or real provider latency. A separate accepted-verification-gap test
checks criterion targeting; these full workflows use assigned fake scores and cannot prove
semantic benefit. No additional agent role or mathematical-selection/optimization model
call was introduced. Real hosted inference-cost differences remain unmeasured; this batch
made zero new hosted or provider metadata requests.

## 4. Promotion decisions, compatibility and remaining gates

| Feature | Decision | Evidence/limit |
|---|---|---|
| Source identity, finite/nonempty reference checks and private provenance diagnostics | Promote to default | Deterministic structural checks and adverse regressions; no semantic-truth claim |
| D-optimal selector | Shadow-only | All 18 changed decisions tied on gain; 0% redundancy improvement |
| Criterion-targeted follow-ups | Experimental flag | Remains default-off; bounded API checks are not independent quality validation |
| Conservative assessment recommendations | Shadow-only | Default-off; never replace live scores, reports or uncertainty math |
| Bounded learning optimizer | Shadow-only | Small planning-proxy gains with restricted pool/transfer coverage; preserve incumbent publication |
| Human evaluation harness | Promote as an offline verification tool | Infrastructure verified; semantic promotion blocked by absent independent labels |
| Bayesian/IRT/conformal mastery or calibrated confidence | Reject for this release | No independently calibrated data or justified statistical model |

Defaults:

```text
INTERVIEWFORGE_MEASUREMENT_SELECTOR_MODE=off
INTERVIEWFORGE_CRITERION_TARGETED_FOLLOWUPS=false
INTERVIEWFORGE_ASSESSMENT_SHADOW_MODE=off
```

The learning optimizer has no live-enable flag or publication integration. Call its explicit
offline comparison to inspect proposals. Restoring all three defaults and restarting the
existing single API process removes optional runtime experiments for future requests.
Historical evaluations, questions, reports and learning plans are not reinterpreted or
rewritten. Structural source checks remain active as an application integrity boundary.

| Model role | Actual effect |
|---|---|
| Profile | Existing redaction, attribution and grounded profile flow preserved; exercised with fake outputs |
| Planner | Existing bounded blueprint/order preserved; no extra planning-model request for mathematical scheduling |
| Interviewer | Existing Part 1 opt-in criterion targeting retained; no new phrasing agent or default activation |
| Evaluator | Same score authority/proposals, with stronger deterministic source checks and encrypted provenance |
| Report | Same finalized facts/classifications and fallback; no uncalibrated shadow probability is surfaced |

Independent criterion correctness/entailment labels, representative human review, reliability
calibration, Profile attribution and natural question/report quality remain open. Production
provider billing certification, unknown-liability handling, key/backup custody and operational
recovery gates from Stage 8B.1 also remain open. One API process remains required. This work
does not authorize Stage 8C, deployment or further automatic development.

## 5. Verification and preservation

The final command manifests record actual commands, return codes, durations and separate
logs. Focused checks precede one final full verification cycle. Active backend/tests/migrations
and the new tooling are checked without rewriting historical source copies or unrelated
scripts. Part 1's repository-wide Ruff limitations remain a distinct pre-existing issue;
this report does not claim those unrelated files were cleaned up.

The retained, explicitly synthetic PostgreSQL container from Part 1 was reused; no new
infrastructure was started. It had about 50 MiB free in its 256 MiB tmpfs. Ten affected
concurrency/learning/privacy/budget tests were selected with assessment shadow mode enabled;
**10 passed, 42 deselected**. The historical Part 1 full 52-test PostgreSQL result is not
reported as a fresh Part 2 full-suite result. No schema was dropped and no existing container
or normal database was modified to make space. The synthetic container remains retained.

Existing tests emit new synthetic replays into historical checkpoint directories. The
verification wrapper preserves fresh outputs under this batch and restores the original
historical bytes from the pre-test snapshot. Source/evidence hash verification distinguishes
intended runtime/config/status edits from unchanged Part 1, Stage 8A, schema, frontend,
scoring and historical evidence. Normal candidate databases were not opened or hashed.

Final measured counts, timing and preservation certificates are recorded below. No aggregate quality score or invented 90/100 rating is used.


### Final measured acceptance and corrective checks

One complete backend run collected **511 cases:509 passed/2 failed**. The older privacy
assertion was updated to require the new content-free encrypted provenance while retaining
raw-text exclusions. The Stage 8A synthetic contradiction control now freezes both its
initial and reconciliation question snapshots. This fixes its source setup; no source
identity guard, frozen dataset, authored expectation or semantic score was relaxed.
The affected-module recheck had **131 passes/1 remaining fixture failure**; the final
Stage 8A module recheck passed **30 cases**, including that remaining case. Thus all511
cases have passing observations across the cycle. **No single green511-case full run was
performed or claimed**, and the original nonzero full-run result remains in the manifest.
The corrective changes affected test assertions/synthetic harness construction; passing
unaffected full-suite cases were not repeatedly rerun.

Final results are **95 frontend tests passed**, **10 affected disposable PostgreSQL tests
passed/42 deselected**, and **151 focused cases passed**. These overlapping counts must not
be summed. Active Ruff/format checks pass (161 files), mypy passes99 source files, and
TypeScript/ESLint/build, unchanged OpenAPI contracts and deterministic benchmarks pass.
Post-correction static checks also pass. Repository-wide unrelated/historical Ruff issues
remain separate and unresolved. Warnings concern existing LangGraph/Starlette deprecations.

| Final bounded comparison | Measurement |
|---|---|
| Comparable learning cases | 24 of27 |
| Higher objective values | 8 comparable cases |
| Sum of objective differences over comparable cases | 0.800 policy units |
| Supported priorities covered:net gain in comparable cases | 0 |
| Median standalone greedy generation | 0.499 ms |
| Median complete comparison, including incumbent/candidate construction/search | 12.444 ms |
| Maximum complete comparison | 371.501 ms |
| Missing-evidence schedule Jaccard:median | 0.333 |
| Falsely demonstrated-state perturbation Jaccard:median | 1.000 |
| Runtime semantic certifications by shadow | 0 |
| New hosted/provider metadata requests | 0 |

The separate timing supplement also asserts that independently generated incumbent plans
match the comparison baseline. Its numerical objectives, selections and sensitivity rows
match the final-cycle benchmark exactly after excluding wall-time fields. Earlier results
are retained in `benchmark-before-timing-supplement.json`; no frozen expectations were tuned.

The72 authored confidence controls produced42 insufficient-evidence,9 below-target-estimate,
18 meets-target and3 strong-evidence classifications under the unchanged incumbent formulas.
The21 positive classifications illustrate false-confidence propagation under assigned scores
and assumed independence; they are **not** an independently measured21/72 model error rate.
Every shadow recommendation retained semantic uncertainty rather than certifying the model.

All four application arms recorded18 fake agent invocations (Profile1, Planner2,
Interviewer5, Evaluator8, Report2),8 accepted evaluations, successful replan and unchanged
original report/plan responses. The fake Report role uses the existing narrative-validation
fallback; invocation counts are not claims that every model proposal passed application
validation. Numerical/computational comparison and history preservation are verified;
semantic superiority, real educational gain and actual external inference savings are not.

A source/evidence starting manifest and `preservation.json` verify the protected historical
remainder. Intentional original-file changes are application source guards/provenance/shadow,
configuration, the private planner filter, current checkpoint documentation, the strengthened
privacy regression and two snapshot fields in the executable Stage 8A synthetic harness.
Part 1 artifacts/fixtures, Stage 8A frozen packet/pilot, scoring functions, frontend source,
schema/migrations and saved historical test outputs remain unchanged. New files are the four
runtime/research modules, two test modules, three verification/benchmark scripts and this
batch's reports/protocol/fixtures/results. Normal candidate databases were never opened.

Final readiness:structural safeguards and offline tooling are implemented and bounded
synthetic verification is complete. Independent semantic/calibration and production gates
remain unresolved. Retain the defaults, incumbent scheduler and rollback paths. Stop here.
