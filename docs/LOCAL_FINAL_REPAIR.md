# Final local repair and verification

20 October 2026. The authorized retained local application repair is complete. Open
[InterviewForge](http://localhost:5174). Real hosted inference is **UNVERIFIED**;
zero OpenRouter generation, metadata or model-discovery requests were made.

## Actual retained runtime

- Frontend: `interviewforge-local-live-web`, localhost:5174, existing Nginx proxy.
- Backend: `interviewforge-local-live-api-repaired`, one Uvicorn process, repaired
  source mounted read-only. Startup at `2026-10-20T17:37:56.027806147Z`, PID 17429
  at verification. Existing frontend upstream `172.24.0.4:8000` was preserved.
- PostgreSQL: `interviewforge-local-live-db:5432`, database `interviewforge_local`,
  host port 18095. Schema is now `0021_inference_slot_releases`.
- All five agents retain `dots-studio/dots-3-note-preview:free` through OpenRouter.
  Credentials are present and copied unchanged; their provider-side validity and
  model availability have not been tested. The live API uses the real adapter;
  deterministic test doubles ran only in the separate controlled test host.
- The previous API is preserved **stopped** as
  `interviewforge-local-live-api-repaired-before-0021`. Do not run both APIs.

## Backup, migration and audited recovery

A consistent read-only exported PostgreSQL snapshot produced an encrypted custom
dump. A full restore into a network-isolated container matched all 41 tables and
1,079 rows by counts and server-side row hashes. Plain archive SHA256:
`9d4032c6133496cb56f5e73d30a389d51e6610c684ec420a86c1e0674836b255`.
The encrypted backup and encrypted previous container configuration are under
ignored `build/local-live/repair-0021/`. Decryption requires the preserved private
runtime Fernet key; no credentials are included in this report.

Migration 0021 was first applied successfully to that restored copy. All 40
original non-version tables remained identical. The retained database was at
0020, so no earlier-0021-draft repair was needed. The intended API stopped with
PID 0 at `17:21:47Z`; maintenance applied at `17:37:23Z`, after the complete
900-second offline quarantine and reservation-age checks. The recovery preview,
fingerprint and explicit authorization were revalidated.

Only these historical slots were released through the existing audited policy:

| Reservation | Usage state retained | Tokens retained |
|---|---|---:|
| `344b2364-f609-4a20-aac2-36ff7bfb8114` | unknown / usage_unknown | 514,500 |
| `7ba79142-4e9f-491f-a7fb-71652c9fc46c` | unknown / usage_unknown | 514,500 |

Two additive release audits exist. Reservations, attempts and financial counters
were not refunded, deleted or rewritten. The 1,029,000-token unknown liability
remains. Consumed request/token counters remain 4 / 1,035,812; remaining allowance
is 26 requests / 964,188 tokens. Cost counter remains zero microUSD. Existing caps
remain 30 requests, 2,000,000 tokens, zero microUSD, and concurrency 2. Local
occupied slots are zero, available slots **2**. Remote completion of the two old
requests is still unknown; the approved bounded recovery risk remains.

Only these runtime settings changed: slot recovery enabled, quarantine 900
seconds, unresolved release limit 2. Existing models, keys, spending caps,
concurrency and source environment files were preserved. Original non-version
table hashes still matched after migration, restart, HTTP smoke and admission
probes. New receipt/audit tables and the migration version are intentional additions.

## Verification results

PASS below means the stated local or controlled scope, not real model quality.

| Component | Result | Evidence |
|---|---|---|
| Backend running repaired code | PASS | One API; health/readiness and compatible schema |
| Migration 0021 | PASS | Restored-copy trial, then retained migration |
| Historical inference-slot recovery | PASS | Exactly two audited releases; no financial deltas |
| Available inference slots | PASS | Zero occupied; two available |
| Local AI request admission | PASS | All five actual-database probes passed and rolled back |
| Frontend | PASS | 95 tests, lint/types/build; desktop/mobile controlled checks |
| Backend APIs | PASS | 511 tests; actual retained HTTP smoke and controlled HTTP journey |
| PostgreSQL and persistence | PASS | 46 isolated PostgreSQL tests; backup restore and retained hashes |
| Authentication and session isolation | PASS | Unauthorized and cross-account denial; regression suites |
| Resume processing | PASS | Controlled HTTP DOCX upload/parse/confirmation/profile path |
| Profile agent | UNVERIFIED real | Local admission PASS; offline contract/failure tests PASS |
| Planner agent | UNVERIFIED real | Local admission PASS; offline contract/failure tests PASS |
| Interviewer agent | UNVERIFIED real | Local admission PASS; offline contract/failure tests PASS |
| Evaluator agent | UNVERIFIED real | Local admission PASS; offline contract/failure tests PASS |
| Report agent | UNVERIFIED real | Local admission PASS; offline contract/failure tests PASS |
| Adaptive questioning | PASS controlled | Evaluation/continuation/idempotency journey and suite |
| Scoring and reporting | PASS controlled | Persisted final report; existing deterministic scoring tests |
| Learning recommendations | PASS controlled | Create/reload HTTP journey; 12 learning browser checks |
| Complete local interview workflow | PASS controlled | Seven HTTP checks; 27 desktop/mobile browser checks |
| Inference accounting and recovery | PASS | Cancellation/startup races and 46 PostgreSQL regressions |
| Security and reliability | PASS tested scope | Ownership, malformed input, budgets and failure-path regressions |
| Real hosted AI inference | UNVERIFIED | Separate authorization required; zero provider requests |

Fresh full backend: **511 passed**, two existing deprecation warnings, 345.18s.
Fresh frontend: **95 passed**, 20 test files. Fresh isolated PostgreSQL suite:
**46 passed**, 25.04s. Ruff lint passed; format check passed for 109 files; mypy
passed for all 100 application modules and the two typed operator CLIs. Frontend
lint, TypeScript and production build passed. Scoped diff whitespace check passed.

Controlled HTTP ran against a temporary SQLite test host on 18081 with explicitly
fake OperationalAgents, not retained candidate records. It exercised resume
processing, ownership, pause/resume/reload, answer evaluation, adaptive
continuation, duplicate submissions, completion, reports and learning persistence.
Browser checks covered 12 routes at 1440 and 390 pixels, answer draft reload,
exactly-once answer persistence and Finish confirmation. There were no page
errors or failed requests in those browser runs. The actual retained frontend
login shell also loaded without page errors or failed requests. The controlled
server was stopped afterward; the normal repaired application remains running.

These checks are not exhaustive accessibility certification, independent
security review, provider semantic evaluation, physical microphone testing or
production load certification. No retained-user interview was modified merely
to demonstrate a successful workflow.

## Work completed and limitations

Before this batch, cancellation-safe database lifecycle handling, startup recovery
fencing, provider receipts, metadata diagnostics, migration 0021 and audited slot
recovery were already implemented. This batch reused those repairs, verified the
backup/migration, performed the authorized live maintenance, restarted the correct
API and completed fresh full and controlled verification. No additional AI,
mathematical or UI features were introduced.

New maintenance/verification files: `scripts/backup_local_repair.py`,
`scripts/apply_local_repair.py`, `scripts/restart_local_repair.py`,
`scripts/verify_repaired_local.py`, `scripts/verify_final_http.py`, and
`frontend/scripts/verify-local-final.mjs`. The PostgreSQL test fixture additionally
allows explicitly isolated port 18098. Evidence and this report are additive;
unrelated existing dirty-tree changes were preserved. The existing frontend dist
was rebuilt. No dependency installation, commit, deployment or model switch occurred.

The known actual runtime blocker is resolved. No new application defect remained
after verification. Test-harness corrections fixed the browser shell selector,
Windows file-URL handling and the security-header assertion to account for both
Nginx and FastAPI emitting `nosniff`; these did not require application changes.

Real credentials, endpoint availability, provider latency, usage/cost receipts,
semantic usefulness and all-five-agent hosted success remain unverified. Existing
saved fallback questions remain unchanged; loading them does not regenerate them.
Production readiness is not claimed.

## Separately authorized hosted verification

The smallest proposed next batch is sequential, one request per agent, at most
five requests, no retries or automatic repair calls, and at most 7,200 combined
completion tokens (2,500 / 1,000 / 300 / 1,800 / 1,600). Use legitimate approved
inputs, the existing account and unchanged free model, with a 45-second per-request
deadline. This is a proposal, not an executed or approved batch. Any adapter path
that cannot enforce this request ceiling must stop before dispatch.

The existing durable admission bounds remain authoritative, including reserved
input tokens and uncertain usage. A first new unknown reservation could leave
insufficient allowance for the next request; stop rather than replenish or bypass.
Record actual response/model identity, schema/evidence validation, latency,
usage/cost and persistence. Do not treat HTTP 200 or fallback as semantic success.
Any provider metadata lookups require inclusion in the separate authorization.

See [handoff](verification/local-final-repair/HANDOFF.md) for commands and evidence.
