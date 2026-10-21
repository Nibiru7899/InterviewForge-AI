# InterviewForge mathematical upgrade — Part 1

20 October 2026. Part 1 implementation only. Neither experimental feature is promoted.
No Part 2, deployment, hosted request, dependency installation, normal candidate database
access or Git commit/reset operation was performed.

## Implementation and integration

The current working tree was the baseline. It already contained measurement coverage,
cosine redundancy, optional NumPy SVD/rank/effective rank, bounded objective selection,
validated Evaluator evidence, immutable question snapshots and durable hosted admission.
These mechanisms were extended rather than replaced. The engineering master plan,
historical implementation audit, Stage 8B.1 report/handoff and Stage 8A calibration
follow-up were inspected. A separately titled "AI System Upgrade Engineering Plan"
was not found; the user-approved Part 1 plan governs this batch.

| Existing mechanism | Part 1 addition |
|---|---|
| `assessment/measurement.py` incumbent coverage and optional SVD | Separate `measurement-experiment.v1` observations, spectral diagnostics and stable information-gain calculations |
| `assessment/objectives.py` eligibility, prerequisites, breadth and novelty guards | Shared post-guard scored candidates; D-optimal comparison always returns the incumbent |
| `application/interviews.py` accepted evaluation and deterministic next action | Default-off criterion targeting; encrypted source-turn diagnostics and filtered next-question context |
| `config.py` existing configuration | `measurement_selector_mode=off` and `criterion_targeted_followups=false` |
| Existing API/client contracts | Unchanged; no new live candidate diagnostics or UI |

No agent, model gateway, scoring formula, rubric score weight, mastery/uncertainty update,
report classification, learning scheduler, migration or production dependency was added
or changed. Profile, Planner, Interviewer, Evaluator and Report retain their authorities.
The deterministic selector and follow-up targeting make no agent calls.

## A. Actual question-generation boundary

Source path: React API client → configured frontend proxy → authenticated FastAPI route
→ owned session/hosted consent → durable operation → initial Planner and approved objective
→ owned Interviewer adapter → PostgreSQL budget admission → provider/schema and wording
validation → encrypted question plus immutable rubric/objective snapshot → candidate-safe
live response. Planner order remains bounded after hard objective constraints.

The development proxy points to loopback port 8001. Container Nginx configurations have
their own upstreams; a saved interview is not evidence about the currently selected backend.
No running normal-account backend or candidate database was queried to diagnose identity.
Current launch identity and real provider availability therefore remain unverified.

Admission intentionally denies hosted work when budgets are zero, model bounds are not
certified, or durable PostgreSQL admission is unavailable. SQLite remains useful for
disposable offline tests and is not a replacement admission backend. Existing fallback
reasons are persisted internally and mapped to candidate-safe messages; raw provider
details are not exposed. The existing rejected-wording regression verifies preservation
of the original failure even when fallback searches other objectives.

No new runtime integration defect was reproduced. Accordingly no speculative provider,
proxy, consent or budget repair was made. Fake-provider API journeys verify successful
dynamic generation, persisted snapshots and idempotent answer handling. Existing full
regressions and fresh PostgreSQL tests exercise rejection, timeouts, cancellation,
interruption recovery and exhausted-budget fallback. These are integration/structural
results, not evidence of real model quality or successful external generation.

## B. Measurement construction and assumptions

`criterion_mapping` keys eligibility by immutable rubric version, criterion identity and
primary competency. Reviewed `objectives.v1` criteria `concept`, `tradeoff` and
`verification` map only to that objective's primary competency. Their generated descriptions
explicitly assess the primary topic. Unknown versions/criteria receive no inferred mapping.
No secondary competency relationship was introduced.

The experiment reads accepted persisted criterion rows alongside an accepted aggregate
for the same turn, competency and evidence family. It requires turn/session attribution,
primary-competency identity, membership in the frozen rubric and positive finite reliability
with a nonnegative, positive-length span. Exact quote/source bounds remain the existing
upstream acceptance authority; this projection does not claim to rejudge technical truth.
Rows from another session/competency and unsupported criteria are excluded.

One `(competency, evidence family)` contributes one unit-weight L2-normalized vector.
Multiple criteria on the same scalar rubric and repeated dependent evidence do not add
independent rows. This relies on the existing evidence-family assignment; it does not
establish statistical independence between different families. Scores do not determine
measurement precision. Reliability greater than zero is an inclusion boundary only:
changing a positive reliability value does not rescale experimental information.

Experimental coverage is directional unit-observation mass, not the incumbent bounded
coverage value, mastery, correctness probability or learning gain. Diagnostics include
cosine redundancy, matrix rank, singular values, entropy effective rank and numerical
null-space directions. Empty matrices have rank/effective rank zero. Optional installed
NumPy computes spectral metrics; its absence is reported explicitly. Runtime shadow
selection does not require NumPy and does not calculate SVD.

## C. D-optimal shadow selector

`_select_scored` receives the existing post-guard candidates; it does not reconstruct a
second eligibility engine. Reviewed mandatory opening questions retain their existing
direct selection path. All other shadow choices are members of the shared candidate set.

For accepted independent vectors, `M = I + sum(a a.T)`. Candidate gain is
`log1p(a.T solve(M, a))`, evaluated by Cholesky factorization and triangular solves,
without explicit inversion or raw determinant subtraction. The identity ridge is fixed
at one in this experiment. Gains break ties by incumbent utility and stable objective
signature. Numerical/input failures return the incumbent and record a failure marker.
Successful shadow comparisons record numeric gains/change indicators in the existing
internal selection audit. They never substitute the shadow question into live execution.

The benchmark uses the current incumbent selector and actual measurement-summary and
skill-update functions. Eighteen frozen scenarios span all three roles: empty/repeated
observations, weak/strong assigned scores, a confident-wrong fault control and unavailable
evaluation. Twelve scenarios are development and six are frozen holdout; they are authored
synthetic cases, not independent expert labels. Fixture bytes and SHA-256 were fixed
before comparisons and were not changed after outcomes.

Paired single-state comparisons use identical state and eligible objectives. Eight-step
trajectories are separate closed-loop simulations; after a changed choice their histories
and accepted synthetic scores evolve independently. They do not exercise a real model or
predict actual candidate learning. The predefined redundancy metric is mean maximum cosine
similarity to earlier asked vectors, excluding the first question. Timings are observations
of this host, not production latency certification.

See [benchmark results](verification/math-upgrade-part1/benchmark.json) for per-case decisions,
coverage, rank/effective rank, gain proxies and timings. The summary and final verification
measurements are recorded in the final measured acceptance section below.

## D. Criterion-targeted follow-ups

Only structurally accepted evaluations enter `_plan_after_answer`. With the flag enabled,
the lowest accepted criterion score below the incumbent 0.45 low-score threshold is selected;
ties use rubric order. This is a follow-up signal, not independent proof of a technical gap.
Validated contradiction handling takes priority. Missing/unmapped criteria or unavailable
evaluation retain existing behavior; optional completeness defaults are not treated as labels.

Versioned mapping: concept → mechanism; tradeoff → decision; verification → validation.
For example, accepted concept/tradeoff scores of 0.9 with verification 0.1 request an
approved validation objective instead of the generic mechanism probe. Existing prerequisites,
breadth guards, depth limits and novelty restrictions still decide what is eligible. If the
requested method is unavailable, existing selection continues without a fabricated target.

The Interviewer receives bounded approved criterion identity/description, the source turn
and existing bounded answer context only when selected competency, topic, method and
follow-up intent match. A switch to another competency or breadth question cannot inherit
the stale target. The normal objective validation and deterministic fallback apply.
Descriptions remain in encrypted follow-up signals; the new question's internal objective
snapshot stores only version/criterion/method/source-turn identifiers. Candidate responses
contain none of these diagnostics. No additional agent call is introduced.

## Verification, preservation and operational limits

The working `.venv-checkpoint` was used; `.venv` points to a missing Anaconda executable.
No package was installed. Sandbox loopback restrictions blocked TestClient event-loop
creation before app startup; the synthetic tests passed with approved sandbox escalation.
Initial failed test-harness attempts are retained, not counted as successful tests:
the PostgreSQL script needed repository-root `PYTHONPATH`, and the first criterion API
fixture accidentally returned evaluation-unavailable rather than accepted scores.

Commands and separate logs live in [the evidence folder](verification/math-upgrade-part1/).
Focused tests ran before the complete regression attempts. New numerical checks cover closed-form
and NumPy equivalence, empty/singular/near-singular inputs, nonfinite values, information-gain
monotonicity, basis permutation and exact reproducibility apart from wall time. Existing
adversarial provenance, operation, privacy, budget and historical loading tests remain intact.

A new resource-limited cached-image PostgreSQL container, `interviewforge-math-part1-pg`,
uses tmpfs, synthetic-only credentials and loopback port 18090. Existing containers/databases
were untouched. Its schemas are retained; no container/data deletion or automatic cleanup
was performed. This is temporary test infrastructure, not a deployed service or production
database. The existing Stage 8B.1 PostgreSQL tests were reused without altering their sources.

No migration was needed or applied to normal data; migration sources and head `0020` are
preserved. A pre-change manifest records 460 source/evidence files. Final preservation
evidence distinguishes intended runtime/config edits from untouched scoring, frontend,
migrations and historical Stage 8A/8B.1 artifacts. It verifies saved artifacts, not normal
candidate database contents, which were never opened.

## Defaults, rollback and Part 2 gate

Both features remain off by default and are documented in `.env.example`:

```text
INTERVIEWFORGE_MEASUREMENT_SELECTOR_MODE=off
INTERVIEWFORGE_CRITERION_TARGETED_FOLLOWUPS=false
```

Enable `shadow` only for internal comparison; it cannot promote the D-optimal choice.
Criterion targeting is opt-in experimental behavior. Restoring the defaults and restarting
the existing single API process restores incumbent future selection behavior. Existing saved
questions, reports and plans are not rewritten by either setting.

Real hosted request count in this batch: zero. Real baseline-versus-new inference cost,
semantic accuracy, question usefulness and independent technical correctness: unmeasured.
Fake-provider call counts are not real billing results. Stage 8A's completed independent
review count remains zero in the inspected saved review status; no new review was collected.

Part 2 must separately examine criterion provenance, reliability sensitivity, conservative
uncertainty recommendations and feasible learning optimization. It must preserve the original
policy fallback and cannot assume Part 1 passed promotion. Calibrated Bayesian mastery,
IRT/conformal confidence, cross-competency measurement weights and semantic acceptance rules
are deferred pending justified metadata and independent calibration. Production quality,
provider billing certification, backup/key custody and operational release gates remain open.
Stop after this Part 1 report and handoff; no automatic further stage.


## Final measured acceptance

The corrected complete pass finished with **486 backend tests passed** (235.90 seconds
inside pytest), **95 frontend tests passed** and all twelve final command groups returning
zero. The separate fresh PostgreSQL run passed **52 tests**; focused verification passed
80 tests. The 76-test affected transport-module recheck also passed. These counts overlap
and must not be added together.

The first complete attempt had 466 passes/20 failures because this batch's wrapper omitted
`environment=test`, preventing the existing MockTransport-only test exemption from applying.
It was retained in `initial-final-backend.log`. The follow-up import required explicitly
isolated synthetic encryption/signing keys. No provider code, admission rules or assertions
were changed to suppress those failures. After correcting the wrapper, a second complete
pass was justified by the unresolved full-run failures. Both attempts and rechecks remain
separate in the evidence.

Active backend/tests/migrations plus both new scripts pass Ruff and formatting (152 files),
mypy passes 95 source files, and frontend TypeScript/ESLint/build pass. The generated
OpenAPI contract hash is unchanged. Existing deterministic evaluations and the new paired
comparison pass. The originally attempted whole-repository Ruff/format commands remain
failed due to preserved historical source copies, an unrelated existing launcher and invalid
UTF-8 in historical Markdown. Those failures are not presented as a clean repository-wide
static result; unrelated files were not reformatted.

| Frozen comparison measure | Observed result |
|---|---|
| Identical-state comparisons | 18, across three roles |
| Changed single objective signatures | 18/18 |
| Changed trajectory objective signatures | 141/144 |
| Baseline mean directional redundancy | 0.079365079 |
| Experimental mean directional redundancy | 0.079365079 |
| Relative redundancy reduction | 0%; 10% promotion target not met |
| Asked-competency coverage differences | Zero in all 18 trajectories |
| Matrix-rank differences | Zero in all 18 trajectories |
| Hard eligibility/prerequisite violations | Zero in the bounded comparison |
| Median baseline / shadow selection | 1.699 / 2.716 ms |
| Median paired overhead / maximum shadow time | 0.950 / 3.400 ms |
| Additional hosted requests for mathematical selection | Zero |

Signature changes include deterministic tie-breaking between equally directional objectives;
they are not evidence of better questions. Primary-only vectors, existing breadth guards and
the short trajectories explain why rank/coverage/redundancy can stay equal despite different
question decisions. Initial matrix-seed probes vary observations around neutral skill priors;
they are not reconstructed persisted production sessions. No expectation was adjusted to
force a win. Timings are one bounded local comparison, not a statistically established
latency improvement.

| Quality gate | Decision |
|---|---|
| Numerical calculations and deterministic reproducibility | Passed bounded numerical/property tests |
| Source/provenance, authorization, budgets and persistence | Relevant synthetic regressions passed |
| D-optimal default promotion | Not supported; retain shadow-only |
| Criterion targeting | Implemented and API-tested; retain default-off flag |
| Independent semantic accuracy / reliability calibration | Unverified; no new human labels |
| Real hosted generation / inference-cost improvement | Unmeasured; no external requests |
| Production release / Part 2 | Not authorized by this batch |

Protected-file hashes are recorded in `preservation.json`. No immutable score, report, plan,
frontend source, migration or historical Stage 8A/8B.1 evidence file in the starting manifest
was changed. Intentional changes are runtime measurement/selection/follow-up integration,
configuration examples and the current repository checkpoint note. `.gitignore` additionally
ignores only this batch's generated test directories. Added source files are
`tests/test_math_upgrade.py`, `scripts/benchmark_math_part1.py` and
`scripts/verify_math_part1.py`, alongside this report and its verification artifacts.
