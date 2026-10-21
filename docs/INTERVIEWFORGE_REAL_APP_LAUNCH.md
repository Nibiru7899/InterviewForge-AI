# Real application launch

14 October 2026. User explicitly approved backup, repair of two dangling references, migration and real application startup.

## Persistent database and preservation

- Actual database: `C:/Users/SAI KRISHNA/OneDrive/Documents/EndSemester/interviewforge.db`. Its existing absolute `.env` location was retained; no new runtime database or account was created.
- Verified SQLite backup: `interviewforge.pre-0013-20261014T060743Z-0efec4fa.db` in the repository root. Existing `*.db` Git ignore coverage applies. This is a sensitive real-data backup, not a fixture: keep it private.
- Backup used SQLite's backup API from a read-only transaction. All original table rows, integrity results, foreign-key results and 257 populated encrypted fields were verified before any repair.
- Exactly two invalid `agent_calls.resume_version_id` references were set to NULL. Both agent-call records and all their other fields remain. The backup preserves their exact original references. No record was deleted or fabricated.
- Applied existing online migrations `0009 → 0010 → 0011 → 0012 → 0013` with the existing encryption key. No migration validation was bypassed and no historical migration source was changed.
- All original record identities and fields were compared. The only expected representation changes were encrypted report facts/turn signals and the two approved references. Report and signal JSON values were compared after decryption; their meaning was unchanged.
- Preserved counts: **5 users, 9 resumes, 8 resume versions, 20 projects, 15 sessions, 6 reports, 76 turns and 133 agent calls**.
- Final integrity check passed, foreign-key violations: **0**. All **345** populated encrypted fields decrypt successfully after new encryption/snapshots. Original `.env` bytes were unchanged.
- Manifest: `docs/verification/real-database-upgrade-20261014T060743Z.json`. It contains counts/digests/status, not candidate content or credentials.
- The one-time approved maintenance command was `python scripts/upgrade_real_database.py --apply-approved-migration`; it refuses a repeat against a database no longer at 0009.

## Actual running services

- Backend: `http://127.0.0.1:8001`, normal `app.main:app`, original `.env`, one Uvicorn worker, normal provider factory. No fake adapter injection.
- Frontend: **http://127.0.0.1:5173/**, actual React/Vite code with the existing same-origin `/api` proxy to port 8001.
- Both development servers were left running when handed back. These are foreground development processes, not installed Windows services; closing their host/app/process can stop them.
- Backend health: HTTP 200. Readiness: `ready=true`, database available, schema compatible.
- Frontend: HTTP 200. Unauthenticated `/api/auth/me`, `/api/resumes` and `/api/sessions`: HTTP 401, as expected.
- Playwright loaded the actual application and switched to existing-account sign-in, without API fixtures or uncaught browser errors. No credentials were submitted or accounts recreated.

## Real provider checks and limits

- The configured OpenRouter key authenticated successfully against its non-inference `/key` endpoint (HTTP 200).
- Paid models remain disabled. All configured IDs remain `:free`; none were changed.
- Public model catalog check: `dots-studio/dots-3-note-preview:free` is listed with zero prompt/completion token prices. This is the configured Planner/Evaluator model.
- `qwen/qwen3.8-27b:free`, configured for Profile/Interviewer/Report, was absent from the current public catalog. This configuration issue must not be described as a bad/exhausted API key: authentication succeeded. A catalog check is not an inference test.
- Its individual endpoint metadata returned HTTP 200 for the correct model ID but an empty endpoint list (**zero providers, zero free endpoints**). The model metadata still exists, but there is no advertised serving endpoint at this check. Changing the API key alone does not supply an unavailable endpoint.
- No LLM inference, candidate-content submission, live interview creation, project confirmation, new answer, consent change, export or deletion was initiated during real-data startup verification. Existing-account authentication and authenticated feature checks require the owner to sign in; no token was forged to bypass that.
- Real hosted question quality, evaluation quality and end-to-end provider success remain unverified. A free-model replacement, if needed, is a separate configuration decision; no fake/simulated model output was substituted here.

The preflight document remains the historical pre-change record. PostgreSQL/container runtime and the broader production limitations from Part 3 remain outside this local SQLite launch.
