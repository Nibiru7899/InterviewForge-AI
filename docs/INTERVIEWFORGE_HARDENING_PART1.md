# InterviewForge — Production Hardening Part 1

Date: 13 October 2026. Scope: **F07, F02 and F10 only**. Implementation and offline verification; not a deployment or a new full audit.

## Outcome and boundaries

Added forward-only Alembic revision `0012_integrity_signals_consent`, following `0011_evidence_contradictions`. No historical migration was rewritten. The normal candidate database was not migrated, backfilled, queried by the test workflows, or otherwise modified. Existing developer changes were retained. No inference, model changes, scoring changes, budget changes, dependencies, infrastructure, commits or deployment were introduced.

Direct PostgreSQL execution is **BLOCKED / NOT VERIFIED**: Docker is installed but its Linux engine pipe is unavailable; `psql`, `initdb` and `pg_ctl` were not available. PostgreSQL SQL compilation is a dialect check, not PostgreSQL execution. These fixes must not be described as fully production-certified until disposable PostgreSQL migration/concurrency verification is completed.

## F07 — Schema parity and integrity

### Reproduction and intended differences

A fresh disposable SQLite database was built through Alembic to `0011`, then compared with runtime metadata using Alembic `compare_metadata`. The original assertion failed with **20 differences**:

- Sixteen runtime-required columns were nullable in migration-built schemas: session mode, active seconds, question/time budgets; criterion ID; contradiction session ID; turn question source, intent, difficulty, generation validation and signals; selection exclusions; project extraction source/validation; competency coverage status/highest difficulty.
- SQLite lacked the selected-project foreign key because historical `0004` deliberately skipped it.
- ORM metadata omitted the existing unique answer-submission index. Autogeneration could therefore remove a critical idempotency protection.
- Email metadata requested a unique index while historical migrations used an email unique constraint and a separate lookup index. The paired index changes accounted for the remaining differences.

Email metadata now reflects the existing constraint/index design rather than changing historical uniqueness. ORM metadata retains `uq_interview_turn_session_idempotency`. Revision `0012` tightens the required columns and adds SQLite's project FK through Alembic's data-preserving batch mechanism. Nullable role fields and optional idempotency keys remain intentionally nullable.

### Safe migration behavior

Before any schema changes, the migration rejects duplicate consent rows, required SQL NULLs, foreign-key orphans, missing selected projects and non-object legacy signals. It never chooses a consent winner, fabricates assessment values or deletes invalid records. Failure messages contain table/column identifiers, not candidate values.

SQLite batch migration copies/switches tables while preserving records, indexes and constraints. The online runner explicitly begins a SQLite transaction: sqlite3's legacy mode otherwise permits auto-committed DDL. An injected failure during consent table reconstruction verifies rollback of both encryption changes and new columns. PostgreSQL uses native ALTER operations inside its transaction; actual lock/runtime behavior remains unverified.

Fresh migration-built metadata now has **zero differences**. Synthetic historical `0011` data retains question/session IDs, report ciphertext and session status. Applying head twice does not rewrite ciphertext. The prior `0009` ↔ `0011` historical report round-trip test is explicitly pinned to that historical boundary; the new forward-only revision is tested separately.

### Dialect differences

- SQLite needs `PRAGMA foreign_keys=ON` on every runtime connection. The application's local SQLite engine now enables it; migrated API tests explicitly enable it on their independent fixture engine too. PostgreSQL enforces FKs natively.
- SQLite uses batch table reconstruction for nullable/constraint changes; PostgreSQL supports native ALTER.
- Nullable idempotency keys may coexist; duplicate non-null `(session_id, idempotency_key)` pairs cannot. This is intentional on both dialects.
- Atomic consent persistence selects each dialect's `INSERT ... ON CONFLICT` implementation. PostgreSQL compilation verifies the candidate conflict target; it is not a substitute for concurrent PostgreSQL tests.
- Server defaults retained from historical migrations and Python runtime defaults are not considered schema drift in the parity comparison (`compare_server_default` is not enabled). Type, nullability, FK, index and uniqueness comparisons remain active.

## F02 — Encrypted derived signals

`InterviewTurn.follow_up_signals` is now a compatibility property backed by `encrypted_follow_up_signals`. New assignments require session context, assign a turn ID when necessary, encrypt with the existing Fernet boundary and clear the legacy JSON field to `{}`. The authenticated envelope context is `turn:{turn_id}:{session_id}:signals`. Ciphertext moved to another turn/session fails context validation.

Legacy JSON remains readable when ciphertext is absent. The online migration validates and encrypts historical signal objects with the existing key before clearing the plaintext copy. Synthetic private markers cannot be read from new raw JSON/ciphertext without decryption. Empty JSON metadata remains permitted; sensitive strings are not duplicated there.

This is storage hardening, not a change to diagnostic trust or scoring. Phase 2's exact criterion/quote/span and earlier-evidence reference validation remains intact. Legacy freeform diagnostics are **not** promoted into trusted evaluator evidence, live prompts or new report classifications. Existing encrypted criterion evidence, conflict records and immutable reports remain unchanged. Historical diagnostic content is preserved for owned export, not retroactively rescored.

The owned privacy export includes decrypted `evaluation_signals` with each turn. Existing ownership filters and deletion ordering apply; another candidate cannot export the marker or access its session. Account deletion removes the encrypted turn payload with the turn. No raw candidate content, envelope, prompt or key was added to logs, operation failures or live responses.

`0012` requires **online execution and the existing encryption key**. Offline SQL emission cannot safely perform data-dependent validation/encryption and is intentionally refused. Downgrade is refused rather than restoring plaintext or weakening consent constraints. No real-data backfill was performed. Database backups made before the change may still contain old plaintext; this migration does not sanitize historical backups.

## F10 — Authoritative, concurrent consent

One consent per candidate is enforced by `uq_consents_user_id`. Initial reads use atomic conflict-safe insertion with both permissions disabled. Legacy PUT requests use atomic upsert instead of select-then-insert. A monotonically increasing `revision` is returned; new clients send optional `expected_revision` for compare-and-set updates. Competing writes from the same version yield one success and one HTTP 409, without silently enabling permissions from a stale snapshot.

Requests without `expected_revision` retain legacy last-write-wins semantics for API compatibility. They do not have stale-tab protection; making revision mandatory for old clients would require a separately approved compatibility change. The current UI uses revision checks for privacy saves and the explicit enable-hosted action.

Consent save responses are returned only after commit. A failed commit does not alter persisted permissions. Hosted gates read the current database column rather than trusting a cached ORM object. Profile, initial Planner, question generation, evaluator corrective attempts and final reporting check consent at their relevant call boundaries. Memory consent is refreshed after report processing before a progress write. Queued work rechecks committed consent when executed.

Revocation cannot recall data already sent or cancel an already-dispatched HTTP request/provider retry. No promise of retroactive cancellation was introduced. Tests verify queued-before-dispatch revocation and bypass of stale identity-map consent. PostgreSQL uses its configured transaction isolation; repeatable-read/serializable deployment semantics require verification separately.

### Privacy UI

Kept existing classes, layout, export/delete functionality and routing architecture. A dedicated privacy component adds:

- Fresh, route-owned consent loading and loading-error retry.
- Visible unsaved drafts, saving state and disabled duplicate submits/editing while saving.
- Success only after a committed response; failed saves preserve drafts and show retry feedback.
- Stale-version errors block resubmission until saved preferences are reloaded.
- Reload failure does not silently dismiss an existing conflict.
- Existing navigation epoch/token guards fence parent state updates from old routes.

No unrelated styling or design-hook suppressions were added. Impeccable guidance influenced only explicit feedback and safe recovery states.

## Changed files in this phase

- Added: `backend/app/application/consent.py`, `migrations/versions/0012_integrity_signals_consent.py`, `tests/test_hardening_part1.py`, `frontend/src/PrivacySettings.tsx`, `frontend/src/PrivacySettings.test.tsx`, this document.
- Backend modified: `infrastructure/models.py`, `infrastructure/database.py`, `api/schemas.py`, `api/routes.py`, `application/interviews.py`, `application/profiles.py`, `application/reports.py`, `application/privacy.py` under `backend/app`.
- Migration runner modified: `migrations/env.py` for transactional SQLite DDL.
- Frontend modified: `frontend/src/App.tsx`, `frontend/src/api.ts`, regenerated `frontend/src/generated/api.ts`.
- Historical test boundary clarified: `tests/test_phase5.py`; latest-head expectation updated in `tests/test_objectives_revision.py`. Historical migration files themselves unchanged.

## Verification

All database tests used temporary SQLite files and synthetic users. Agent integration tests used fake transports; the autouse test fixture removes the hosted key. Frontend tests used jsdom/mocked requests, not the normal candidate browser or hosted inference.

New backend regressions cover parity, historical encryption/report preservation, repeated upgrade, four invalid-history blockers, migration interruption rollback, FK/nullability/email/consent/idempotency constraints, eight concurrent initial creations, competing revision updates, failed commit, stale identity-map revocation, bound encryption, migrated API isolation, queued revocation, export and deletion. Existing Phase 1/2 regressions remain in the complete suite.

| Check | Actual result |
| --- | --- |
| Original parity reproduction | Failed as expected: 20 differences |
| Focused hardening regressions | 16 passed |
| Earlier focused hardening/trust/historical selection | 61 passed |
| Complete final backend regression suite | Passed: 220 tests, 2 existing deprecation warnings; 198.56 seconds |
| Ruff check | Passed |
| Ruff format check | Passed |
| Mypy | Passed: 61 source files |
| OpenAPI type generation | Passed: 39 schema types |
| Complete frontend tests | Passed: 50 tests across 9 files |
| TypeScript, ESLint, production build | Passed |
| Direct PostgreSQL | Blocked: engine/tools unavailable |
| Real database migration/backfill/deployment | Not performed |

Commands used the declared `.venv-checkpoint/Scripts/python.exe`: `python -m pytest -q -p no:cacheprovider`, targeted pytest selections, `python -m ruff check .`, `python -m ruff format --check .`, `python -m mypy`; frontend `npm run types:generate` with `PYTHON` pointing to that interpreter, `npm test`, `npx tsc --noEmit`, `npm run lint`, `npm run build`. Cache suppression avoids a pre-existing unwritable pytest cache. Existing warnings concern the LangGraph serializer and Starlette's deprecated 422 constant; neither was changed in this scoped phase.

The first full run reported 219 passing tests and one failure: a historical migration test expected the previous literal head `0011` after successfully upgrading to `0012`. Its expected head was updated without removing the historical-user/session/turn assertions. A complete final rerun is recorded in the table above.

## Remaining risks and blocked work

1. Direct PostgreSQL fresh/historical upgrade, lock behavior and multi-connection consent testing remain required before production certification. No connection to an unknown service was attempted.
2. A real database containing duplicate consent, invalid required NULLs, orphans or invalid signal objects will deliberately refuse upgrade. Reconciliation requires explicit approval; no destructive or guessed repair is supplied.
3. Apply any later approved real migration only with a verified backup, the existing encryption key, stopped writers/maintenance window and sufficient space for SQLite batch copies. Large-database backfill/lock performance has not been measured; current backfill stages ciphertext in process memory.
4. Historical backups remain outside this phase. Live browser/native PostgreSQL deployment verification has not been claimed.
5. Old API clients omitting revision retain compatible last-write-wins behavior. In-flight provider work cannot be retroactively undone.
6. The new runtime expects schema `0012`. Do not restart/deploy it against the unchanged normal `0011` candidate database without a separately approved coordinated upgrade. This phase intentionally does not make that operational change.

Stop here. Part 2 is not implemented or started.
