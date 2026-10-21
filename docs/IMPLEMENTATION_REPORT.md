# Implementation report

Stage 7 (20 October 2026) implements supervised local base.en CPU/int8 transcription, separate voice consent, idempotency/cancellation, encrypted ten-minute recovery and explicit review/use/submit with local-only browser TTS. Head is `0019_voice_operations`. Verification: 365 backend / 82 frontend tests, plus 10 voice tests after the final restart-cache correction; real cached ASR and network-disabled Docker inference, disposable PostgreSQL migration/concurrency and desktop/mobile browser journeys passed. Physical microphone, real-device mobile, production load/recovery and independent semantic quality remain unverified. Preserve Stage 6 planner behavior and retain one API process. See [Stage 7 implementation and evidence](INTERVIEWFORGE_2_STAGE_7.md). Stop after Stage 7; Stage 8 requires separate approval. Earlier status below is historical where superseded.


Stage 6 (19 October 2026) adds task execution, independent topic-targeted diagnostics/reassessments, a shared weekly activity ledger and durable deterministic replanning. Head is `0018_learning_execution`. Verification: 355 backend / 80 frontend tests, static checks/build, disposable PostgreSQL migration/concurrency checks and two bounded desktop/mobile visual passes. No hosted inference or normal candidate persistence was used. Stage 4.1 semantic-scoring and human-quality validation remain production-release blockers; retain one API process pending broader recovery validation. See [Stage 6 implementation and evidence](INTERVIEWFORGE_2_STAGE_6.md). Stop after Stage 6; Stage 7 is not authorized. Earlier stage/checkpoint status below is historical where superseded.

Stage 5 (19 October 2026) adds deterministic one-week learning plans from selected finalized evidence, versioned prerequisite/resource catalogs and immutable encrypted plan history. AI/ML introductory resource coverage is 24/24 topics; Backend and DevOps remain partial. Migration head is `0017_learning_plans`. No scoring or hosted-model changes occurred; Stage 4.1 semantic-quality limitations remain unresolved. See [Stage 5 implementation and verification](INTERVIEWFORGE_2_STAGE_5.md). Stop after Stage 5; Stage 6 requires separate approval. Earlier checkpoint status is historical where superseded.

Current Stage 4.1 status: [question repairs, provider evidence and remaining gates](INTERVIEWFORGE_2_STAGE_4_1.md). Natural core probes and technical-relationship validation replace empty wording. Free-model IDs remain configurable and require refreshed catalog checks; the five-request smoke ended at Report HTTP 429. Semantic scoring quality and hosted Report quality remain unverified. Stop after Stage 4.1; earlier checkpoint/provider statements below are historical where superseded.

Current Stage 4 status (19 October 2026): see [implementation, separate gates and evidence](INTERVIEWFORGE_2_STAGE_4.md). Head is `0016_agent_attempt_accounting`; `AgentCall` owns nullable prompt metadata and child HTTP attempts. Local checks passed; quality holdouts retain three false rejections and the Qwen free endpoint returned 404 in the bounded smoke. Spending reservations remain design-only. Retain one API process and stop after Stage 4. Earlier checkpoint/provider results below are historical where superseded.

Current completed work is InterviewForge 2.0 Batch 2, stages 2 and 3. The [Batch 2 report](INTERVIEWFORGE_2_BATCH_2.md) records implemented files, migrations 0014/0015, API compatibility, state ownership, actual tests, synthetic policy comparisons, measured local API work and unverified production/model-quality requirements. Historical implementation sections below are not evidence of new validation. Stage 4 is not implemented.


## Current revision — approved Checkpoint 5

The current evidence record is [Checkpoint 5](CHECKPOINT_5_RESUME_MEASUREMENT_PRODUCTION.md), head `0010_resume_measurement`, with 20 detailed sections and a requirement-by-requirement status table. Final checks passed (126 backend tests, 34 frontend tests, static checks/build), but production maturity, full review/merge, arbitrary layouts/OCR, and human-quality validation are not claimed. The normal candidate database was not migrated or reset during verification.

## Historical Checkpoint 3 snapshot

The earlier record is [Checkpoint 3](CHECKPOINT_3_VOICE_TARGETING_REPORTS.md), head `0009_phase3_targeting`: optional CPU transcription, reviewed job targeting, competency-first evidence-threshold reports, claims/audit explanations, study exports, controlled benchmarks, and isolated production recovery. The following Checkpoint 2 and older snapshots are historical. Live provider failures are documented separately from offline success; no human-quality results are claimed.

## Historical Checkpoint 2 snapshot

Current implementation and verification are documented in [Checkpoint 2](CHECKPOINT_2_AGENT_OPERATIONS.md): operational five-agent dispatch, encrypted Profile cache, one initial Planner proposal, Combined mode, durable asynchronous execution/recovery, 10/15/30-second provider deadlines, and measured latency/request/usage metadata. Schema head is `0008_agent_operations`. Checkpoint 1 objectives, rubrics, evidence, historical sessions, and revision are preserved. Voice and the new Checkpoint 3 features are not implemented.

The older snapshot below is retained for history; its test counts, timeout observations, prompt history limits, and integration descriptions are not current verification results.

## Historical implementation snapshot (through 0006)

The current application includes adaptive role interviews, role-free confirmed-project deep dives, and focused role skill-gap practice. Project interviews use six independent dimensions—ownership, architecture, technical depth, decision-making, debugging, and validation—with 4–7 project-grounded questions. Dynamic hosted questions are bounded by deterministic dimension/competency, rubric, difficulty, grounding, novelty, budget, and stopping rules. The Interviewer receives the prior answer excerpt, validated evidence and follow-up signals, and the previous six questions. Duplicate or invalid model wording is retried once with validation feedback. If hosted generation still fails, a deterministic adaptive fallback varies its wording by project dimension, intent, confirmed technology, previous answer, and question history. Project coverage rotates across dimensions even when an Evaluator endpoint is unavailable, preventing one high-weight dimension from consuming the interview. Assessed interviews now require an explicit hosted-processing opt-in in the UI; setup and readiness screens explain that an offline session cannot produce evaluated evidence. Evaluator output is normalized to one exact grounded quote per immutable criterion and offsets are recalculated before strict validation, allowing safe repair of duplicated rows or incorrect model-provided offsets.

Assessment behavior uses neutral `0.5` mastery and `1.0` uncertainty. Independent evidence updates uncertainty with `U × (1 − 0.50 × reliability)`; repeated evidence uses `U × (1 − 0.12 × reliability)`; contradictions add `0.15`, clamped to `[0,1]`. Primary and justified secondary competencies receive normalized evidence updates. Immutable report facts are persisted separately from optional narrative.

Migrations through `0006_role_free_projects` are additive. `0006` makes role metadata nullable for new project-only sessions, records resume-linked Profile calls, and stores project-extraction provenance. Existing role-grounded project sessions remain readable. Alembic remains the schema authority. Tests use a temporary SQLite database and ignore local `.env` credentials.

Completed reports now separate verified gaps from insufficient or missing evidence. A verified gap can launch a new 5-question, 20-active-minute focused session. The original report remains immutable and the focused session stores its parent and target competency.

The deterministic benchmark runs identical golden scores through fixed, documented heuristic, and optimized adaptive policies and reports counts, estimated time, coverage, uncertainty reduction, contradiction resolution, and stopping reason. It does not claim superiority.

## Verification snapshot

- Backend: 28 tests passed; Ruff check/format and strict mypy passed; PostgreSQL Alembic SQL generation through `0006` passed.
- Frontend: 27 OpenAPI schemas generated; TypeScript, ESLint, 9 Vitest tests, and the Vite production build passed.
- Benchmark fixture: fixed covered 6 competencies in 12 questions / 2520 estimated seconds with mean uncertainty 0.5186; heuristic and adaptive each covered 8 in 12 / 2640 with mean uncertainty 0.4263. All stopped on the question budget; this fixture does not distinguish heuristic from adaptive.
- Live provider smoke: a seven-question authenticated Project Deep Dive completed with seven fresh Interviewer-generated questions. The sequence covered architecture, ownership, technical depth, decisions, debugging, validation, and an answer-aware ownership follow-up; the smoke test found no exact or near-duplicate wording. The free endpoints queued long enough to require a 120-second client timeout, so their availability and latency are not treated as guaranteed.
- Docker Compose configuration validation passed. Container startup could not be completed on this workstation because the installed Docker Desktop engine did not become available; this is an environment limitation, not recorded as a passing smoke test.
