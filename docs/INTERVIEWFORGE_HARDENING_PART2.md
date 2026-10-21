# InterviewForge — Production Hardening Part 2

Date: 14 October 2026. Scope: F09, safe F06, F08, F16 and targeted F17 only.

## Safety and scope

Existing developer changes and earlier fixes were preserved. Verification used synthetic users, temporary SQLite databases and fake providers. No normal candidate database was migrated or backfilled. No hosted inference, paid API, model-ID change, deployment, commit, push or Git reset occurred. No frontend redesign or Part 3 work was undertaken.

Runtime code, the completed audit, Phase 1/2 verification and Part 1 findings were used; this was not another general audit. FastAPI, PostgreSQL Best Practices and Security Best Practices skills guided the affected boundaries. Existing orchestration was preserved rather than rewritten.

## F09 — Immutable project grounding

Previously, session questions, reports and revision titles could read the mutable project row. Editing it could change an interview's context, or temporarily make it unavailable after confirmation was cleared.

New project-backed sessions freeze the candidate-confirmed payload after the session ID is assigned. The snapshot includes the confirmed facts, claim/source references and explicit provenance. It is encrypted with a context containing owner, session and project IDs. The application refuses a second freeze. Interview generation, report facts/audits, session display titles, revision and privacy export read this snapshot. Editing or reconfirming a project affects future sessions, not existing snapshots. Account deletion removes snapshots with their sessions; no duplicate transcript store was introduced.

Migration **0013_session_project_snapshot**, after **0012_integrity_signals_consent**, adds nullable `assessment_sessions.encrypted_project_snapshot` and `interview_operations.queued_at`. It is additive and forward-only. Existing migration files were not rewritten by this phase.

For historical sessions, the original project revision cannot be recovered from a mutable row. The online migration validates ownership and résumé-version linkage, then freezes currently confirmed context with `legacy_current_at_upgrade` provenance. Missing/unconfirmed context is encrypted as explicitly unavailable; later edits cannot silently substitute new claims. Ownership mismatch aborts instead of guessing. Existing reports and scores are not rewritten. A compatibility reader remains for synthetic/legacy records without snapshots.

The migration requires the existing encryption key and an online connection. Tests execute fresh upgrades and synthetic 0012-to-0013 upgrades. Offline SQL output alone cannot perform this contextual backfill and is deliberately rejected. No real-data upgrade was executed. Large backfill duration and PostgreSQL lock behavior remain unmeasured. Database administrators can still overwrite columns directly; application immutability is not a database trigger.

## F06 — Safe assessment interpretation, policy decisions deferred

Formulas, evidence safeguards, independent-family requirements, mastery/uncertainty thresholds, eligibility, stopping rules and interview budgets were preserved.

Completed evidence screening is now explicitly described as screening, not proof of target mastery or overall role readiness. Recommendations no longer ask an already-screened area to collect its initial two examples unnecessarily. A below-target conservative estimate without supported weakness recommends a different scenario and explicitly states that no verified weakness was established. Project reports explain their actual question budget and selective coverage; missing evidence remains missing evidence, not a gap.

Two inconsistencies require product approval rather than a silent scoring change:

1. A seven-question project interview cannot guarantee two independent primary-answer examples for each of five critical dimensions: that needs at least ten primary-answer turns. Options are to retain selective depth and explicit limitations, or approve a longer budget (at least ten, with room for follow-ups). Secondary evidence cannot be invented to meet coverage.
2. Two perfect independent observations produce mastery **0.755** and uncertainty **0.25** with the existing update rules. Screening may be complete while a **0.85** target remains unmet. Options are to retain screening-based selection with accurate report wording, or approve target-aware eligibility/stopping and its budget consequences. Lowering targets or inflating mastery was not done.

Historical report facts remain immutable. These wording improvements apply to newly finalized facts; stored reports are not silently regenerated.

## F08 — Production configuration/security

- Production settings require PostgreSQL credentials, reject known default passwords (including URL-encoded variants), and require explicit non-wildcard allowed hosts. Existing secret validation remains in place.
- Compose no longer publishes database or backend ports. The frontend binds loopback port 5173 only. Database networking is internal; the backend also has an edge network for permitted provider egress.
- Backend and frontend containers run non-root, with read-only roots, temporary writable paths, dropped capabilities and no-new-privileges. The official PostgreSQL image's initialization/user transition was not rewritten.
- Automatic startup migration was removed. Operators must separately approve and execute upgrades with the existing key and a verified backup; starting an app is not authorization to backfill candidate data.
- FastAPI production boundaries enforce allowed hosts, hide documentation endpoints, bound actual mutation bodies to 16 MiB and upload reception to 15 seconds, add no-store/nosniff/frame/referrer headers, and bound login/register attempts per directly observed peer. Development remains usable; bearer requests do not require credentialed CORS.
- Nginx uses port 8080, hides version details, limits bodies/authentication requests, constrains proxy waiting and adds CSP/security headers. Inline styles remain allowed because the existing UI uses them; scripts remain same-origin. Microphone permission remains available for existing optional transcription.
- Production PostgreSQL connections configure a five-second connect timeout, 15-second statement timeout and five-second lock timeout. Runtime PostgreSQL validation remains blocked.
- Readiness verifies the Alembic revision, not just `SELECT 1`. An old database produces `upgrade_required`, without leaking connection errors or secrets.

Limits: this is not deployment certification. TLS, public-domain routing and external secret management are operator work. Existing bearer/local-storage authentication and 480-minute token policy were not replaced. Backend peer limits conservatively aggregate clients behind the same proxy; forwarded IPs are deliberately not blindly trusted. A correctly configured trusted-proxy policy requires deployment-specific review. Compose syntax validation does not establish container filesystem permissions, Nginx behavior or database availability at runtime.

## F16 — Bounded operations and recovery

Durable operation admission is serialized within the supported single API process and capped at **16** pending/occupied jobs, with four operation workers. Capacity rejection returns **429 / Retry-After: 5** before accepting a new answer or stopping its clock. Existing idempotent repeats can retrieve their original operation despite saturation.

Queued jobs receive a separate `queued_at`; their 120-second queue lifetime is not a worker lease. Retry refreshes queue time without erasing original creation time. Workers claim only eligible pending jobs, then receive a full existing worker lease. Expired queued/leased jobs become recoverable failures; accepted encrypted answers are retained. Existing owner checks, heartbeat and commit fencing prevent stale workers from overwriting replacements or resurrecting privacy-deleted data.

Provider dispatch now bounds submissions as well as worker count (eight transport workers, 16 outstanding transport submissions). Saturation returns a safe unavailable result without another provider call. Nested provider deadlines inherit the earlier deadline instead of extending it. Asynchronous interview processing shares a 60-second provider deadline. This is a provider elapsed-time bound, not a hard kill of arbitrary Python/CPU/database work. Late transport results cannot directly mutate candidate state.

Candidate-safe operation responses add optional processing phase and elapsed age without changing existing routes/status fields. The browser bounds normal API waiting to 15 seconds, transcription requests to 65 seconds, and operation polling to 60 seconds. A timed-out wait does not clear the retry key/draft, or allow a late response to run success cleanup. A newly edited draft survives completion of an older answer. Queue feedback is neutral and recovery remains available.

Existing accepted-answer persistence, idempotency, processing-clock exclusion and consent rechecks remain covered by regressions. No claim is made that a client timeout cancels server work. Native multi-process recovery remains unverified: retain one API process. Synchronous compatibility routes and optional transcription do not acquire a new global hard execution deadline. Continuous live timer rendering was not redesigned.

## F17 — Targeted, measured query work

Aggregate evidence is ordered by turn sequence, creation time and ID; prior-answer matching and candidate question history use stable tie-breakers. Generation loads candidate history once and reuses decrypted question summaries across a fallback search, rather than repeating the same retrieval for every candidate.

Revision pages bulk-load evidence, attempts and bookmarks instead of querying each row independently. Owned legacy project context is fetched in a batch when needed; frozen contexts need no project query. Existing filters, pagination, authorization and detail APIs remain compatible.

Measured with a SQLAlchemy SELECT listener on synthetic SQLite data:

| Revision workload | SELECT count |
| --- | ---: |
| New list path, one question | 4 |
| New list path, eleven questions | 4 |
| Former per-row loading pattern, eleven questions | 34 |

The comparison executes the old loading pattern through existing detail helpers; it is not a checkout of an old release. This proves query-count reduction for that fixture, not production latency or model quality. No speculative indexes were added. PostgreSQL EXPLAIN plans, large histories and unpaginated endpoints remain future measurement work.

## Files changed in this phase

Paths are repository-relative. Many were already dirty; this list does not attribute the whole Git diff to this phase.

- Project snapshot: `backend/app/application/project_context.py`, `sessions.py`, `interviews.py`, `reports.py`, `report_audit.py`, `revision.py`, `privacy.py`, `backend/app/api/routes.py`, `backend/app/infrastructure/models.py`, `migrations/versions/0013_session_project_snapshot.py`.
- Operations/deadlines: `backend/app/application/operations.py`, `backend/app/agents/openrouter.py`, `backend/app/orchestration/workflow.py`, `backend/app/api/schemas.py`, `frontend/src/api.ts`, `frontend/src/interviewOperations.ts`, regenerated `frontend/src/generated/api.ts`.
- Security/runtime: `backend/app/api/security_boundary.py`, `backend/app/config.py`, `backend/app/infrastructure/database.py`, `backend/app/main.py`, `backend/Dockerfile`, `frontend/Dockerfile`, `frontend/nginx.conf`, `compose.yaml`.
- Tests: `tests/test_hardening_part2.py`, `tests/test_api.py`, `tests/test_objectives_revision.py`, `tests/test_phase5.py`, `frontend/src/Deadline.test.ts`.
- Documentation: this file only. Earlier audit/verification documents remain historical evidence.

## Verification

New backend coverage contains 16 cases: frozen context after edits/reconfirmation; new-session isolation, revision, export/deletion and encryption binding; admission saturation before persistence; expired queue retry and durable answers; nested deadlines; transport saturation; revision query counts/tie ordering; readiness revision check; body/header/auth/host protections; two historical migration cases; one history fetch through repeated fallback rejection; screening versus target interpretation; and three default-password variants.

Four new frontend tests cover stalled fetch timeout, durable drafts/retry keys, a hanging operation-status call, and late completion/newer draft safety. Existing Phase 1/2 and Part 1 regressions remain in the complete suites, including lease fencing, interrupted evaluation/generation, consent revocation, insufficient evaluation, encrypted signals, privacy deletion, report immutability and schema parity.

| Check | Actual result |
| --- | --- |
| Focused backend after final integration fix | 17 passed |
| Complete backend final rerun | 236 passed, two existing deprecation warnings; 92.24 seconds |
| Ruff / formatting / mypy final rerun | Passed; 116 files formatted, 63 source files type-checked |
| OpenAPI frontend generation | Passed: 39 types |
| Complete frontend final run | 54 passed across 10 files |
| TypeScript / ESLint / production build | Passed |
| Fresh and historical migration execution | Passed on disposable SQLite through regression fixtures |
| Compose configuration | Passed with synthetic variables and empty env-file; no containers started |
| Docker engine / direct PostgreSQL | Blocked: Docker Linux engine named pipe unavailable |
| Native Nginx/container startup / browser runtime | Not verified in this phase |
| Hosted inference / real database upgrade | Not performed |

Commands used the declared `.venv-checkpoint/Scripts/python.exe`: pytest with `-p no:cacheprovider`, Ruff check/format check and mypy; frontend types generation, `npm test -- --run`, `npx tsc --noEmit`, `npm run lint`, `npm run build`. Full suite verification follows final code changes. One earlier full backend run had 235 passes and an assertion failure because the historical test permitted only per-dimension limitations; it now separately verifies the additive session-budget limitation while preserving original dimension assertions. Existing LangGraph/Starlette deprecation warnings remain.

## Remaining blockers and release boundary

1. The normal candidate database was not touched. New runtime readiness requires **0013**. Do not restart/deploy it against unchanged 0012 without a separately approved coordinated upgrade, backup and existing key.
2. Direct PostgreSQL fresh/historical migrations, constraint behavior, concurrency/lock handling and native container security configuration still require a safe working disposable environment. SQL/Compose validation is not a substitute.
3. Historical original project facts cannot be reconstructed when overwritten before this phase. Migration provenance explicitly states what was frozen; stored reports are preserved.
4. Changes to interview budgets, targets or screening-based eligibility require product approval. F06 is partially addressed, not declared fully resolved.
5. Global admission remains single-process; provider deadlines do not forcibly terminate arbitrary local work. Deployment-specific proxy/IP/TLS decisions and large-history performance need further validation.

Stop after Part 2. No frontend redesign or next hardening phase is authorized by this report.
