# InterviewForge Phase 3B — safe local refresh prepared

**Status: preflight and planning complete; STOPPED before image build, API restart or database change.** Commands and prepared helpers are in [the approval-gated runbook](verification/repair-phase3b/RUNBOOK.md). No application source/configuration, candidate records, consent, budget, model, Docker image/container/network/volume or migration state was changed.

## 1. Required operations

The real database is already **0021_inference_slot_releases**. **No migration is required or proposed.** The current image's packaged Alembic head is0020; that is an image/source mismatch, not the actual DB revision. Current checkout head is0021. Migration0021 adds receipts and slot-release audit tables without modifying existing records or counters; it is deliberately forward-only and refuses downgrade.

The current API is the manually managed `interviewforge-local-live-api-repaired`, image `sha256:b379e9cad98dd257da799742763cad7d588dd523c8ccc2d06ab3d9809e05e2da`. It is not a Compose service. Only `interviewforge-local-live-web` carries project `interviewforge-phase3-validation` / service `frontend`. Do not run generic Compose replacement commands.

Proposed minimal source-overlay image: `interviewforge-phase3b-repaired:20261021`, built offline FROM the exact current image retained under a local base tag. Its dependencies remain unchanged. The repository Dockerfile's pinned Python base is not cached, so a full dependency rebuild would add an unnecessary retrieval prerequisite. An allowlisted context excludes runtime env files, backups and candidate DB files. The overlay updates both backend and installed Python app imports plus migrations, then verifies source manifests and repaired contracts without network/database access. The image has not been built; its resulting ID must be recorded and matched before activation.

Only after that check passes and a quiet-window preflight confirms no work to recover: gracefully stop this one API, take a fresh encrypted consistent backup, retain/rename the old container, create/start one replacement with the same environment, restrictions, networks, alias and **172.24.0.4** edge IP. Keep the read-only Hugging Face cache; intentionally omit the mutable backend source mount because source is now baked into the image. Keep one uvicorn worker. Rebuilding alone does not reload Python; the new API process is a separate explicit step.

Do not touch the DB container `interviewforge-local-live-db`, volume `interviewforge-local-live-data`, PostgreSQL database/user `interviewforge_local`, loopback DB port18095, or frontend's localhost5174 route/mounts. The proxy resolves backend-live-repaired:8000 to172.24.0.4; preserving that IP avoids stale nginx upstream resolution without a frontend reload.

## 2. Expected data and budget impact

Refresh target: **no persistent row changes**, including all saved questions, answers, evidence/rubric snapshots, reports, consent, keys, reservations and audit records. Full-table fingerprints are captured and compared with the stopped-API backup before and after replacement. No historical endpoints that could recover/regenerate records are used.

Fresh read-only snapshot:6 users,20 sessions,87 turns,52 competency evidence rows. Eleven sessions remain status active; they will not be paused/finished on the user's behalf. Their timers may include maintenance downtime. Active operations, voice-recovery candidates, pending learning replans and reserved/dispatched inference are all zero. These are rechecked immediately before the stop; any nonzero work aborts this plan rather than silently invoking recovery.

Budget remains23/30 requests,1,067,619/2,000,000 tokens and0/0 micro-USD. Available **7 requests / 932,381 tokens / 2 concurrency slots**. Both historical unknown holds remain unknown, totaling **1,029,000 tokens**; their two existing slot-release audits remain intact. Ledger is initialized, unfrozen and current-source policy-hash matched. All roles remain `dots-studio/dots-3-note-preview:free`; timeout remains45s. The private approved runtime env matches current container INTERVIEWFORGE_* values exactly. OpenRouter/encryption/session keys were not printed or changed; five hosted consents remain present.

## 3. Backup and rollback

The existing Oct20 encrypted backup was freshly checked for decryption, matching SHA256 and readable archive listing. Its prior restore verification is historical. It is stale and must not erase later activity. The prepared new helper takes a **fresh read-only snapshot dump after the API is stopped**, encrypts it with the existing retained key, saves an encrypted container configuration, validates decryption/archive listing and records table fingerprints. It has not been executed. A fresh restore rehearsal is not claimed or included; no fresh application database is created.

Keep old image/container, existing volume/backups and keys. Container fallback is stop/retain the replacement and restart the retained API at its original address, with no DB restore/downgrade. This restores old packaging/configuration, not the old in-memory Python code: the old backend bind loads current source on restart. Exact code rollback requires a separately verified known-good source bundle. If fingerprints change, stop and investigate; do not reset data or automatically restore the stale backup.

## 4. Commands and post-authorization verification

[RUNBOOK.md](verification/repair-phase3b/RUNBOOK.md) contains exact guarded PowerShell commands for staging, offline build/image probe, graceful stop, encrypted backup, container retention/recreation and read-only verification. Prepared helpers compile; only the read-only preflight has been executed. The quiescence gate was executed successfully without mutation. No full tests were rerun because runtime source remains unchanged from Phase3A; the two Phase3A runtime repair file hashes still match its verified manifest.

Required acceptance checks after authorization:

- New process start/image ID, one-worker command, immutable image source hashes and both Python import paths match the prepared source manifest.
- Packaged migration head and actual database revision both0021; health/readiness pass. Readiness alone does not prove schema/source identity or provider availability.
- Certification flag, initialized unfrozen budget, policy hash, model IDs/key presence, limits, remaining allowance and available slots stay correct.
- Unknown fingerprint, states, charges, receipt/release rows and **every original table count/hash** match the fresh baseline. No candidate login/start/answer/finish/regeneration is used.
- Existing nginx IP/alias reaches that exact backend; localhost5174 assets stay unchanged and unauthenticated /api/roles returns401.
- Offline image probe exercises nullable abstentions, exact structural normalization, Phase1 baseline controls, distinct warnings and Phase3A shutdown cleanup source. It never starts FastAPI lifespan or a provider call. Runtime startup is tested only after approval, with recovery candidates required to be zero.

## 5. Unresolved risks

The overlay build/image probe, fresh backup and new startup are prepared but unexecuted. Dependency rebuilding is intentionally avoided; existing dependencies are reused. A fresh complete restore rehearsal is not claimed. Eleven saved active sessions require a quiet window and have timer implications. Startup includes recovery hooks, hence the strict zero-work gates and fingerprint checks. Container rollback does not recover old in-memory code. Known Phase3A semantic false judgments/question-validation edge cases remain; a refresh and one hosted request cannot certify grading accuracy. Configured certification flags are present, but independent provider token/billing certification was not refreshed.

## 6. Exact approval needed

“Approve the Phase3B runbook: offline source-overlay image build/check, quiet-window API-only graceful stop, fresh encrypted read-only backup, retention of the old API container, creation/start of one replacement at172.24.0.4 with unchanged environment and budget policies, and read-only source/health/data/proxy verification. No migration, DB/container/volume deletion, candidate actions, model change, slot release, ledger reset or hosted inference. If the new container fails, use only the documented non-destructive container fallback and report any unresolved discrepancy.”

This approval is required by the user's Step2. No operation above has been treated as authorized merely because the plan is ready. Legacy apply/recover/start helper scripts are historical and must not be reused: some change budget/slot policy or assume0020.

## 7. First hosted test — separately approval-gated

After the refresh passes, propose **one synthetic Evaluator request**, using [first-evaluator-input.json](verification/repair-phase3b/first-evaluator-input.json), an existing explicitly designated consenting owner and current real durable admission. It sends only a catalog API-design question/rubric and synthetic partial answer; no candidate content/session/evaluation is created.

Exact model: **dots-studio/dots-3-note-preview:free**. One physical HTTP attempt, zero transport/application repair retries. Use bounded_smoke with requests=1/seconds=30, a15-second shared Evaluator deadline, completion cap1800, and existing certified policy input cap512000/output policy cap2500/zero prices/fee. Do not call the application's two-attempt validation loop. Normalize once, require exact spans/criterion statuses and separately review technical correctness. Any invalid/unknown/rate-limited outcome stops the test.

**Maximum new liability:513,800 tokens, one consumed request and one occupied slot,0 micro-USD under the configured certified free-policy assumptions.** Current932381-token availability covers this reservation. If unknown, retain the entire new hold; remaining allowance would be418581 tokens and6 requests, with both old unknowns unchanged. Fresh admission must still check actual balance, consent and slot availability immediately before dispatch; abort with zero HTTP if insufficient. The eventual approved test would change only durable inference accounting/receipt metadata, not candidate assessment records. It is not part of refresh approval and has not run.

Only after known successful settlement and technical review should one Interviewer request be proposed separately, with a fresh check for at least512300 tokens (512000+300), owner quota and a slot. No MiniMax, model switch or second request is currently authorized.

**Stopped before all live changes and hosted generation.**
