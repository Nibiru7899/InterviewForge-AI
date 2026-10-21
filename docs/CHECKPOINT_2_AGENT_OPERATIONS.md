# Checkpoint 2 — operational agents and responsive interviews

Implemented October 3, 2026, extending the approved Checkpoint 1. New-roadmap Checkpoint 3 is not implemented.

## Functionality

- Five operational LangGraph dispatch nodes invoke actual agent transports. Application services sequence the calls and remain the sole assessment/state authority. The graph is not another database or an LLM supervisor.
- Combined Adaptive mode requires a role plus an owned, confirmed project from the selected confirmed resume. It initializes role states, not project dimensions. Defaults: 12 questions / 45 active minutes.
- The first Combined objective prefers eligible topics mentioned in the selected project. Relevant topics use confirmed project scenarios; remaining role requirements use hypothetical implementation scenarios without inventing project claims.
- Each generated turn has its own identity and immutable objective/rubric snapshot. Generated questions assess one primary competency; scores are not copied into unrelated competencies.
- Role-only and entirely role-free Project Deep Dive remain separate. Checkpoint 1's 70/30 familiarity preference, prerequisites, independent evidence, full-history novelty screening, revision, and historical loading remain active.

## Calls, caching, and deadlines

| Agent | Normal schedule | Total elapsed deadline |
| --- | --- | --- |
| Profile | Confirmed context changes; encrypted version/model/contract cache reused | 10 s |
| Planner | One initial full-coverage proposal per session | 10 s |
| Interviewer | One new question per turn; optional requested clarification | 10 s |
| Evaluator | One invocation per accepted answer | 15 s |
| Report | Optional prose after finalized facts; existing report reused | 30 s |

Planner proposals must include every active competency exactly once and only valid span IDs. Its audited blueprint is advisory; it does not override objective ranking. No Planner call runs after each answer. Evaluator signals and validated application rules drive subsequent transitions. No speculative branches or provider chains were added.

Profile cache entries contain grounded redacted context, never mastery. Candidate review still confirms projects. Cache hits record zero HTTP requests. Failed hosted attempts are negatively cached for 60 seconds; changed consent, confirmed version, configured model, or contract invalidates reuse. Confirmed projects are never automatically replaced by extraction.

Question prompts contain up to 12 recent question summaries (240 characters each), the last answer excerpt (1,600), two evidence excerpts (500 each), and five relevant resume spans. Full owned history is screened locally. Planner receives at most 20 shortened grounded facts and no unconfirmed project objects. Output token limits are bounded.

One reused asynchronous HTTP client handles OpenRouter calls. An `asyncio.timeout` encloses requests and retry together. At most one retry shares the original deadline, rather than starting another timeout. A graph-level deadline also bounds injected slow transports. Only pure transport work may outlive that outer timeout; it cannot mutate persistence. The inner HTTP timeout cancels network work.

Free-only defaults are unchanged. Readiness explicitly labels provider availability **unverified**. A configured key is not a guarantee of provider availability. Offline checks below made no live model calls.

## Durable operations and recovery

- `POST /api/sessions/{id}/operations`: `kind: start|answer|finish`, submission key, optional answer; returns HTTP 202.
- `GET /api/sessions/{id}/operations/current`: latest owned operation for refresh recovery.
- `GET /api/sessions/{id}/operations/{operation_id}`: candidate-safe preparing/evaluating/ready/failed status.
- `POST /api/sessions/{id}/operations/{operation_id}/retry`: retries original persisted work without replacing the answer.

Each operation has a request hash, unique session/submission key, and unique active slot. Changing a request while reusing its key is rejected. Workers atomically claim jobs before processing; repeats cannot dispatch/evaluate them twice. Existing synchronous routes use the same durable service for compatible clients.

Answers are encrypted and committed in the existing turn before evaluation begins—there is no duplicate transcript store. Valid evaluation and evidence commit before generation. If generation is interrupted, retry reuses evaluation/action without rescoring. Startup marks abandoned jobs failed and releases their slots; the candidate explicitly retries them.

The clock stops when work is accepted, including queue/provider time, and restarts when the next question is ready. The frontend saves draft/submission identity before POST, polls neutral states, and offers Reconnect / retry processing. Refresh restores persisted operations; failure retains drafts. Pause remains available between operations.

## Migration, instrumentation, and privacy

Additive `0008_agent_operations` follows `0007_objectives_revision`: encrypted `resume_profile_cache`, durable `interview_operations`, idempotency/active-slot constraints, HTTP request counts, available prompt/completion tokens, operation execution milliseconds, and total elapsed milliseconds. Existing sessions, question IDs, objectives, rubric snapshots, and scoring facts are not rewritten.

Agent latency uses a monotonic clock. Total operation latency includes queue time; execution duration is measured separately. Provider-supplied token usage is recorded when available, otherwise null. Fake token data is fixture input, not provider measurement. API status reveals no prompts, scores, rubrics, model IDs, or raw exception strings.

Export includes owned profile cache and operation history; deletion removes both. Deletion waits for in-flight processing to prevent late content recreation. PostgreSQL account locks serialize operation creation against account deletion.

## Verification and changed files

The final command results are recorded below after completion. Existing Checkpoint 1 tests are retained. Added tests exercise all five nodes, caching across sessions, one Planner per session, Combined prerequisites/ownership, primary-only scoring, answers visible during blocked evaluation, stopped clocks, duplicate submissions, interrupted recovery, post-evaluation generation failure without rescoring, invalid profile/blueprint outputs, deadlines, metadata, export, and deletion. Frontend tests cover Combined prerequisites, polling, refresh recovery, retry identity, and preserved drafts.

New runtime files: `application/profiles.py`, `application/operations.py`, `frontend/src/interviewOperations.ts`. Changed: agent transport/provider/services/contracts; operational workflow; session/interview/report/privacy services; API routes/schemas; normalized models and app lifespan; objective selection (Combined-only project preference); frontend setup/recovery/client/contracts/styles. Added migration `0008`, backend Phase 2 tests, and frontend operation tests. Documentation updated in place. No files were deleted or unrelated artifacts cleaned up.

## Limits and next approval boundary

- Single-process executor with four operation workers, not a distributed queue. Restart makes interrupted jobs retryable, not silently resumed. Do not enable multiple API processes until leased worker ownership exists.
- Deadlines bound provider operations, not worker queue wait; total minus execution latency makes queue time inspectable. Heavy load can delay preparation.
- Rules and source-span/token checks are conservative safeguards, not semantic proof. Model rejection/outage may use a validated fresh fallback.
- Blueprint proposals remain advisory. There is no additional LLM supervisor.
- Live model quality, OpenRouter latency/availability, PostgreSQL runtime concurrency, and Docker deployment are not established by fake-provider tests.
- Voice, job-description targeting, report interpretation redesign, human-reviewed research datasets, reviewer agreement, and fine-tuning were not added. They require Checkpoint 3 approval.

Stop here after verification and request approval before implementing Checkpoint 3.

## Actual final verification — October 3, 2026

| Command/check | Actual result |
| --- | --- |
| `.venv-checkpoint` Python `-m pytest -q --tb=short -p no:cacheprovider` | 71 passed; final full run 64.72 seconds |
| `python -m ruff check .` | Passed |
| `python -m ruff format --check .` | Passed; 74 files already formatted |
| `python -m mypy` | Passed; 44 source files |
| `python -m alembic upgrade head --sql` with a disposable PostgreSQL URL | Passed; complete SQL through `0008`, no database connection |
| `python -m app.evals.runner` | Passed; preserved controlled scenarios 5/5, 8/8, 18/18, 3/3; offline policy fixture only, not model-quality measurement |
| `npm run types:generate` | Passed; 34 OpenAPI schema types |
| TypeScript no-emit check using `frontend/tsconfig.app.json` | Passed |
| `npm run lint` | Passed |
| `npm test` | 21 passed across 3 files |
| `npm run build` | Passed; 30 modules |
| Authenticated Combined flows for all 3 roles | Passed through offline fake transports, including answers and final report |
| Local `python -m alembic upgrade head` / `alembic current` | Passed; `0008_agent_operations (head)` |

The local SQLite database was backed up consistently to ignored `interviewforge.pre-0008-4c05d599.db` before additive migration. Tests use isolated temporary databases, not this candidate database. Existing historical-session migration tests also pass through the new head. Two non-failing third-party deprecation warnings remain (LangGraph serializer default and Starlette's older 422 constant).

No live OpenRouter inference or Docker startup was run in this checkpoint. No real provider performance or human-scoring agreement is claimed. The tests prove measured instrumentation and deadline enforcement with offline controlled providers, not live-model speed or quality.
