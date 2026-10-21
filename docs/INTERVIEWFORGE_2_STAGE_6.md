# Stage 6 — Actionable learning, reassessment and replanning

19 October 2026. Implemented locally, with disposable verification only. Stage 4.1 semantic-scoring and broader human-quality validation remain production-release blockers. This batch demonstrates workflow correctness with controlled synthetic evidence; it does not demonstrate human learning gains. Stop after Stage 6.

## What changed

The existing weekly planner now has an execution layer. Candidates can activate a plan, study a resource, begin an exercise, save encrypted reflections, correct reported time, start a precisely targeted diagnostic or reassessment, resume it after refresh, review its independent report and return to an automatically updated plan. Progress and Practice retain the existing top navigation, themes and design tokens. Configuration collapses once a saved plan is selected so task actions remain visible on mobile.

Recommendations remain immutable. Mutable task state, reservations and append-only activity live outside the original `LearningPlan` and ordered action snapshots. No sixth agent, inference gateway, external queue, paid inference, automatic tracing, new role, voice expansion or production evaluation was added. No normal candidate database was opened or migrated for verification.

## Architecture and decisions

See [ADR 003](adr/003-learning-execution.md) and [state transitions](STAGE_6_STATE_TRANSITIONS.md).

* **One candidate-owned cycle:** changing targets selects another journey inside the same cycle. Recorded time and reservations across all its journeys reduce the same allocation. Only an explicit new-week action creates another cycle. Activating the selected successor in a new week carries completed study forward without carrying spent time or creating assessment credit.
* **Authoritative ledger:** study begins reserve the remaining estimate; completion converts it to recorded time once. Link clicks cost zero. Time corrections append signed deltas and increment a task revision. Honest overruns remain recorded, with zero remaining allocation. Active assessments remain finishable. A 15-minute planning estimate reserves setup and assessment activity; the live assessment itself is capped at four questions and 720 active seconds.
* **Short native transactions:** all learning mutations lock the candidate row before reading the shared budget. Uniqueness constraints enforce request-key, journey, task, session and event identity. Distinct stale revisions receive 409; exact retries reuse their result. Provider calls never run while holding the learning ledger lock.
* **Frozen attempt context:** each `LearningAttempt` stores the originating plan/action, role, topic, competency, typed purpose, catalog version, assigned learning content, owner-checked source sessions and demonstrated prerequisites in bound encryption. Session purpose/topic are derived from this record, avoiding changes to historical session table columns and migrations.
* **Existing assessment engine:** `learning_diagnostic` and `learning_reassessment` select one precise topic through ordinary objective selection. Unknown prerequisites permit bounded diagnosis. The focused eligibility change allows fresh probes after a competency's coverage flag is completed; scoring formulas and stopping remain unchanged. Existing verified-gap practice eligibility remains intact.
* **Fresh transfer work:** the AI/ML pilot has two authored transfer cases for each of 24 topics, separate from study exercises. They use the incumbent methods and immutable rubric definitions. Reassessment wording deliberately uses the reviewed deterministic scenarios; the existing optional evaluator still runs behind its normal consent and validation boundaries. It is not an unverified hosted rewrite. Prior questions and assigned study instructions participate in novelty checks. Exhaustion returns an unavailable task and commits no empty session. Backend/DevOps transfer catalogs remain unavailable rather than pretending coverage.
* **Read-only evidence composition:** only the starting snapshot and explicitly linked finalized, same-role sessions participate. Evidence is ordered by assessment finalization, not attachment time. Earlier accepted provenance is retained; unavailable or insufficient later results do not erase it. The incumbent independent-evidence requirements prevent one weak answer establishing a new verified weakness. Later conclusive evidence can alter recommendations with an explanation. No score or source report is rewritten.
* **Historical conflicts:** only owner-checked, topic-matched linked conflicts enter resolution context. The existing exact quote/offset, reliability and score validation is reused. A historical resolution appends references to the current journey; its originating conflict and finalized report are unchanged. Different numeric scores alone do not create a semantic conflict. Historical competency-wide or numeric-only ambiguity can remain unresolved.
* **Transactional outbox:** report finalization releases the reservation and creates a uniquely fingerprinted pending event in the same transaction when accepted aggregate evidence exists. An explicitly attached report with no accepted evidence is recorded as `no_evidence`. The existing executor processes pending events, publishes an immutable successor and its encrypted change explanation atomically, and recovers pending work at startup. A failed transaction leaves the event pending. No provider calls occur in this worker. Superseded-target events cannot replace the selected target. Candidate deletion removes pending events and all execution records under the same ownership lock.

## Migration and API inventory

Additive, forward-only head: `0018_learning_execution`, after `0017_learning_plans`. Seven new tables: `learning_cycles`, `learning_journeys`, `learning_tasks`, `learning_activities`, `learning_attempts`, `learning_replan_events`, `learning_plan_revisions`. Existing assessment/session/report tables and old migration files were not extended by this migration. The disposable PostgreSQL upgrade preserved a Stage 5 encrypted plan and produced no metadata differences. An authorized normal deployment still needs the online migration with the existing encryption key; it was not run here.

All paths below are under `/api/learning`, require the authenticated owner and retain existing API behavior:

| Method/path | Purpose |
|---|---|
| POST `/plans/{id}/activate` | Select journey, or explicitly start a new cycle |
| GET `/journeys`, `/journeys/{id}` | Paginated journeys and current execution projection; optional owner-scoped `plan_id` lookup recovers older-plan activity beyond the newest page |
| GET `/journeys/{id}/activity` | Owner-scoped activity with limit/offset |
| POST `/tasks/{id}/activity` | Idempotent activity and revision-checked time corrections |
| POST `/tasks/{id}/assessments` | Start or recover diagnostic/reassessment; objectives remain server-owned |
| POST `/journeys/{id}/assessments` | Explicitly attach a finalized, same-role report |
| GET `/sessions/{id}/origin` | Durable task-linked return navigation and purpose |
| GET `/plans?limit=&offset=` | Existing immutable plan listing with older-page support |

Journey responses contain pending replan count, predecessor/successor plan history, triggering evidence, completed/retained/added/no-longer-recommended tasks, unresolved needs, resource/budget deferrals and the shared ledger totals. Privacy export includes cycles, tasks, decrypted owner notes/context, attempts, events and plan differences. Account deletion traverses all seven new tables before removing existing learning and assessment records. Clients cannot provide scores, classifications or custom objectives through these endpoints.

## Verification and provenance

The executable evidence is in [verification/stage6](verification/stage6). Baseline source copies and hashes were frozen before implementation. [Preservation checks](verification/stage6/preservation.json) confirm byte-identical assessment skill-state mathematics, Stage 5 evidence projection, original plan generation and authoritative agent accounting/services. AST comparison shows only `ensure_report` changed in the reports module, to attach the finalization hook; report construction functions are unchanged.

[Source inventory and hashes](verification/stage6/final-source-manifest.json) distinguish this batch from the unrelated dirty checkout. New execution/context/privacy services, typed schemas, transfer content, migration, frontend task controls and verification scripts are additive. Existing sessions, objectives, reports, operations, privacy, API/UI integration and planner files contain the scoped hooks. The OpenAPI generator now handles named literal/enum schemas through its existing type resolver; otherwise the new typed assessment purpose was incorrectly emitted as an object. No existing endpoint contract was removed. No files were deleted or deprecated.

The 20 named journey cases were frozen before execution-policy evaluation; their names alone are not independent holdouts. The planner input file additionally freezes the complete states, budgets and journey constraints. All fixtures and expectations are implementation-authored technical reviews, not independent expert evaluations.

| Scenario | Executed evidence |
|---|---|
| No prior assessment/resume | Bounded diagnostic plan, exact topic, four/720 limits, resumable start test |
| Supported leakage/misconception remediation | Stage 5 accepted-state projection and hard-prerequisite bundle tests; Stage 6 executed remediation journey |
| Strong Python | Prior demonstrated preservation test; fake improved reassessment; redundant beginner work suppressed |
| Unknown deployment | Existing hard-prerequisite diagnostic-only tests and frozen planner case |
| LoRA mention only | Existing resume/prior exclusion test and frozen planner case; no assumed adaptation knowledge |
| Contradictory evidence | Valid/invalid exact historical resolution tests; originating record remains OPEN |
| Evaluation unavailable | Reservation released once, unavailable outcome, no accepted-evidence replan |
| Resource opened | Actual UI and API: zero spent minutes, no ability change |
| Resource completed | Self-reported activity only; estimated time converted without double charge |
| Failed reassessment | Assigned fake low scores retain supported need; independent report and successor saved |
| Improved reassessment | Assigned fake high scores produce demonstrated topic evidence and changed plan |
| Target switch | Shared ledger retained; late old-target event marked superseded |
| Budget exhausted | Start rejected before session creation; corrections retain overrun; active session remains finishable |
| Missing resource | Begin disabled/rejected, no reservation or fabricated evidence |
| Refresh active session | Idempotent starts, durable origin, existing operation and draft recovery regressions |
| Duplicate requests | API idempotency plus real PostgreSQL simultaneous starts/time requests |
| Concurrent replans | Four real PostgreSQL deliveries publish one successor |
| Cross account | Journey/task/report access and explicit attachment ownership checks |
| Deletion with pending work | Pending event removed before recovery; no worker resurrection |
| Immutable history | Original root recommendation/report unchanged; Stage 5 migration ciphertext retained |

Focused tests additionally cover time corrections while an assessment is active, new-week carry-forward, no-fresh-objective empty-session prevention and all 288 topic/method/scenario renderings against production wording validators. These checks establish deterministic acceptance and safety, not technical-answer grading quality.

Commands use repo root for Python and `frontend/` for npm; interpreter `.venv-checkpoint\Scripts\python.exe` (Python 3.12.14). Test configuration explicitly uses `test`, disposable SQLite, a synthetic encryption key, no provider key and no tracing. PostgreSQL verification asserts its exact localhost port/database and refuses a nonempty target. Windows sandbox temp/network restrictions required authorized reruns; failed setup attempts are not counted as test passes.

* Full backend: **355 passed**, two existing dependency deprecation warnings; [backend-tests.txt](verification/stage6/backend-tests.txt).
* Focused execution: **22 passed**; [focused-tests.txt](verification/stage6/focused-tests.txt), including a final rerun after adding owner-scoped historical-plan lookup. This avoids losing an old journey's activity when it falls outside the newest journey page.
* Frontend: 80 tests; five learning-specific tests rerun after the historical lookup addition. TypeScript, lint and production build passed.
* Backend Ruff, formatting and mypy passed for runtime code and Stage 6 sources. No obsolete warnings were hidden. The suite retains dependency deprecation warnings.
* Fresh disposable PostgreSQL: full migration chain, Stage 5→6 preservation, metadata diff `[]`, four concurrent activations→one journey, same-key time requests charged once, stale-revision corrections→one accepted/three 409, four assessment starts→one session/reservation and four replan deliveries→one successor. [Actual results](verification/stage6/postgresql.json).
* `alembic upgrade 0017_learning_plans:head --sql` passed without connecting to a database; [SQL](verification/stage6/0018-upgrade.sql). This does not replace the online migration test.
* Existing offline assessment benchmarks executed: [complete output](verification/stage6/assessment-benchmarks.json). These remain scripted policy/capability checks, not hosted or human assessment validation.

An expanded test initially used the misspelled scenario identifier `changed_constraint`; the production enum is `changed_constraints`. The test was corrected and extended to all three incumbent scenario values, rather than weakening validation. Earlier sandbox setup failures and this test-authoring failure were corrected before final acceptance.

The final named-purpose schema also exposed the generator's object-only assumption; TypeScript caught it. After correcting the generator and regenerating contracts, TypeScript, lint and the production build passed. [Generation](verification/stage6/types-generate.txt), [frontend build](verification/stage6/frontend-build.txt), [frontend tests](verification/stage6/frontend-tests.txt), [Ruff](verification/stage6/ruff.txt), [formatting](verification/stage6/format.txt) and [mypy](verification/stage6/mypy.txt) preserve the final command outcomes.

## Planner comparison and costs

[Benchmark](verification/stage6/benchmark.json): identical 34 inputs per strategy, 136 records total. Thirty inherited state/budget inputs plus four frozen journey cases compare Stage 5, execution v2 and the existing static/gap-only baselines.

| Aggregate over 34 cases | Stage 5 | Stage 6 |
|---|---:|---:|
| Missing supported priorities | 71 | 68 |
| Hard-prerequisite violations | 0 | 0 |
| Unsupported reasons / unnecessary beginner work | 0 / 0 | 0 / 0 |
| Unallocated minutes | 220 | 4,135 |
| Sum of distinct-topic counts | 345 | 76 |
| Feasible and deterministic | all | all |

Execution v2 retains complete-bundle feasibility, weights current need with frozen role/JD importance, carries completed work, honors remaining time and schedules at most two diagnostics instead of using low-priority diagnosis to fill a week. It passes the authored safety/coverage gate with a modest improvement. The reduction in diagnostic breadth and much greater unused allocation are explicit regressions/trade-offs, not concealed wins. The static and gap-only baselines miss fewer isolated priorities (58 and 53), but violate prerequisite constraints (157 and 2); they are not equivalent complete-bundle policies. Millisecond timings in the JSON measure only this local deterministic function, not user-visible latency or production throughput.

Planning, activity and replanning make **zero model calls**. No hosted requests were made anywhere in this batch, so no live token, provider latency, price or model-quality claim is available. Reassessment replay scores are assigned by `OperationalAgents`; they test plumbing and acceptance boundaries. The existing `AgentCall`/`AgentAttempt` system remains authoritative and byte-identical. No parallel inference ledger or spending-reservation mechanism was introduced.

## Browser evidence and bounded visual reviews

The disposable synthetic host serves the actual built frontend and real FastAPI routes at localhost. The browser script records an actual study→exercise→reassessment→four answers→report→return→successor journey with deterministic fake providers. [Transcript and assertions](verification/stage6/browser/review1/results.json), plus separate [failed](verification/stage6/replays/reassessment-0.2.json) and [improved](verification/stage6/replays/reassessment-1.0.json) API replays, preserve provenance.

Two bounded review passes inspected Progress and Practice in light/dark at 1440×900, 1920×1080 and 390×844. Assessment transitions were captured in both themes on desktop/mobile. Pass one found configuration crowding mobile tasks, unstyled primary task actions, excessive row spacing and an ambiguous offline-generation notice. One correction batch collapses configuration for existing plans, applies existing control tokens, tightens rows and distinguishes deterministic transfer questions. Pass two confirms task visibility, theme consistency and no horizontal overflow; 12 layout checks and zero page errors. On the controlled desktop viewport roughly two complete rows and a third task heading fit; mobile now presents the first task action without scrolling through configuration. The previous mobile capture had no task action visible. No CSS zoom or transform was used.

* [Progress desktop, dark](verification/stage6/browser/review2/progress-dark-1440.png)
* [Practice mobile, light](verification/stage6/browser/review2/practice-light-390.png)
* [Live reassessment](verification/stage6/browser/review1/assessment-dark-1440.png)
* [Report return navigation](verification/stage6/browser/review1/assessment-report-return.png)

The screenshots of the first live run predate the corrected transfer notice; the underlying interview layout is preserved. Impeccable's source detector reported no deterministic findings; browser inspection, rather than that result, drove the corrections. FastAPI guidance informed owner-scoped typed interfaces; PostgreSQL guidance informed short transactions, candidate-row locking and database uniqueness; Impeccable guidance informed density, inherited tokens, mobile form sizing and the two-pass review ceiling.

## Limits and stopping point

Stage 6 workflow gates pass locally, subject to the actual command logs. This is not approval for production assessment quality. Stage 4.1 semantic-scoring and broader independent human-quality validation remain blockers. Transfer cases are authored technical content, not expert-rated items. Same-scenario alternative methods can remain eligible while exact or overly similar wording is rejected; the finite catalog can exhaust and returns unavailable. Backend/DevOps learning resources and transfer scenarios remain partial. External resource consumption cannot be independently verified. Historical ambiguity without exact semantic resolution remains unknown. PostgreSQL checks cover bounded concurrency, not production-scale multi-process failure recovery, sustained load, or real mobile hardware.

No Stage 7 implementation, normal database upgrade, commit, push, reset or hosted evaluation was performed. Normal deployment and production evaluation require separate authorization.
