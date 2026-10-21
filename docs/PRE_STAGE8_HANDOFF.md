# Pre-Stage 8 repair handoff

Completed 20 October 2026. Authorized Checkpoints A then B only. STOP: Stage 8A/B/C were not started. No normal candidate database access, hosted inference, new agents, scoring changes, destructive reset, commit or push.

## Baseline

Current dirty tree was authoritative. Initial git status and 28 assessment/report/migration hashes were captured under verification/pre-stage8/. Verified interpreter: .venv-checkpoint/Scripts/python.exe (Python 3.12.14). All tests use disposable data and empty hosted credentials. Preserve unrelated existing work.

## Checkpoint A - completed before B

Reproduced middleware buffering before admission/clock pause and unauthenticated body consumption. Reproduced unmount cancelling a pending-response server operation. Repaired bounded transcription receive/proxy streaming, admission budgets, recovery lifecycle, account/turn/consent-bound review TTL and safe ASR errors. Separate reviews expire after ten minutes; explicitly accepted text follows the ordinary answer draft policy.

Focused verification: 31 backend and 11 frontend tests passed; TypeScript/build and 57-schema contract generation passed. Controlled browser: 6 checks/0 page errors, fake microphone with real cached ASR, withheld completed POST response across refresh, review/use/submit/report. Original proxy delayed admission during upload; corrected proxy/direct admitted during upload. Results were saved before B. See checkpoint-a-* logs, upload-before-elevated.txt, upload-timing-before.json, recovery-before.txt and browser/checkpoint-a/results.json.

## Checkpoint B - completed

New plan wording/resource eligibility repaired. Policies weekly-bundles.v2 and weekly-execution.v3, catalog learning.2026-10-20.v2. Registration supports new successors from old journeys; old ciphertext stays readable/unchanged. Default/Compose overrides aligned; voice remains default, explicit text-only and cached voice-demo overrides added. Nginx login/register limiter no longer affects me. Cleanup filtered to retained/unrestored records and reads consent once. Idle ASR shutdown now permits bounded graceful EOF before terminate/kill fallback.

Focused verification: 65 planner/execution/voice tests; 2 compatibility/capability tests; 21 final repair/voice tests passed. For 1,000 cleared operations: 1001 queries/2002 loaded objects/218.325ms before; final 2 queries/1 loaded object/2.613ms. No index or migration. Twelve me requests200, login limiter429, subsequent me200. Three Compose modes and explicit model overrides resolved using synthetic settings. Text Docker omitted av/faster-whisper and submitted typed answer200. Offline voice Docker passed; final graceful shutdown had no semaphore warning.

## Final verification

- Full backend: 376 passed, 2 existing warnings, 185.45 seconds pytest time.
- Full frontend: 88 passed, 18 files; TypeScript, ESLint, build passed. ESLint handler-name failure was corrected by renaming acceptTranscript; initial failure retained.
- OpenAPI: 57 schemas regenerated; additive expires_at.
- Ruff/format passed (167 files); mypy passed (92 application files); deterministic assessment benchmark exit0.
- Online fresh SQLite and disposable tmpfs PostgreSQL metadata differences empty. PG preserved synthetic legacy user; 4 concurrent requests yielded one operation (one200/three409) and encrypted recovery.
- Head0019_voice_operations unchanged. Full offline SQL stops at historical0012 online encrypted-backfill guard (exit1); Stage7 range SQL passes (exit0). Initial missing synthetic configuration failure retained separately and corrected.
- Final-source browser: 6 checks/0 page errors, desktop1440/1920 and mobile390 in both themes. Lost-response refresh recovery and exactly one explicitly submitted matching answer verified. Physical microphone/audible TTS not claimed.
- Final slow HTTP uploads: direct0 charged seconds, old buffered proxy1, repaired proxy0. Each used 369074 bytes and real cached ASR.
- Real host ASR: cold1429ms processing, warm481ms on synthetic8.368s fixture.
- Fresh packaged voice image, network disabled/cache read-only/no source overlay: cold1681ms processing, warm408ms, peak sampledRSS412733440bytes. No semaphore warning.
- 28 preservation hashes match. Historical ciphertext/report facts verified in synthetic fixtures; no normal persistence was opened or scanned.

## Cleanup and remaining gates

Exactly 3 label-verified owned validation containers and the owned synthetic browser host were stopped. Ports18083/18086/18087/18088 have no listeners. Images/evidence retained. Initial sandbox-blocked test processes stopped; generated scratch retained under ignored evidence tmp directory. No unrelated service or work was reset/deleted.

Report: INTERVIEWFORGE_2_PRE_STAGE8_REPAIRS.md. Evidence: verification/pre-stage8/. Actual command exits/durations: backend-checks.json, frontend-checks.json, migration-commands.json. Source inventory and preservation evidence are in the same directory.

Remaining gates: physical microphones/real mobile/audible TTS, independent human scoring and learning quality, hosted reliability/cost, sustained production and multi-process recovery, abrupt parent-OS-crash cleanup, backup/restore/load/rollback. Keep one API process. Stage 8A/B/C require separate approval. No further implementation is authorized. STOP.
