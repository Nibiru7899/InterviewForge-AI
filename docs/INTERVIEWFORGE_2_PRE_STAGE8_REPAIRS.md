# InterviewForge 2.0 — pre–Stage 8 repairs

Completed 20 October 2026. Both authorized repair checkpoints are complete. Stage 8A/B/C were not started. Current migration head remains `0019_voice_operations`; no migration was added or edited. The current dirty working tree, rather than the historical source ZIP, was the repair baseline.

## Findings and repairs

| Issue | Status and root cause | Changed files / functions and safety rationale | Regression evidence / outcome |
|---|---|---|---|
| A1 upload admission and timer | Confirmed and fixed. SecurityBoundary buffered audio before authentication/admission; Nginx independently buffered chunked uploads. | `api/security_boundary.py:SecurityBoundary.__call__` streams only transcription POSTs through byte/time-limited receive. `application/voice.py:_admit,transcribe_request` checks exhausted budget and limits before accumulation. `frontend/nginx.conf` disables request buffering on the transcription path. Existing owner, consent, operation, retry, host, header and general request protections remain. | Pre-fix regression consumed every chunk before pause and consumed unauthenticated bodies. Final direct/proxy test used 369,074 bytes: original proxy charged 1 second; repaired proxy/direct charged 0. During first chunk the original proxy returned operation 404; repaired proxy/direct returned 200. Slow/oversize/timeout/disconnect/exhausted-budget tests pass; clock restoration remains exactly once. |
| A2 lost-response / unmount recovery | Confirmed and fixed. VoiceAnswer unmount sent DELETE while active even after server publication. | `VoiceAnswer.tsx` unmount aborts local transport, stops tracks and clears timers/polling without server cancellation. Explicit Cancel/revocation still cancels. Generation and edit counters fence late results. | The pre-fix frontend test observed an unwanted DELETE. Final unit recovery and browser withholding of a completed POST across refresh pass. Recovery does not submit; final browser export contained exactly one explicitly submitted matching answer. |
| A3 browser retention | Confirmed and fixed. Review text and request keys lacked expiry/account/consent metadata; revocation only cancelled active work. | `voiceDrafts.ts`, `VoiceAnswer.tsx`, `App.tsx`, `LiveInterview.tsx` bind reviews to account/session/turn/revision with absolute expiry, and scope ordinary answer keys. Server POST/GET expose additive `expires_at`; schema/client/generated contract updated. Review restoration and Use transcript check consent; read/use and mounted timers enforce expiry. Logout/deletion/account change/local revocation clear voice records. Legacy reviews without expiry are discarded. | Tests cover expiry, edits not extending retention, empty edits surviving refresh, revocation including recheck at Use, malformed/foreign/old revisions and typed-work preservation. Original server expiry/revocation/deletion tests remain passing. |
| A4 ASR errors | Confirmed and fixed. A broad child exception handler labelled inference failures invalid audio and discarded format/silence codes. | `asr_worker.py:failure_code,child` classifies decode/load/inference phases. `transcription.py:FAILURES,failure` exposes only fixed safe messages/statuses. `voice.py:transcribe_request,_cleanup` retains fixed failure codes for recovery. | Tests distinguish bad/unsupported audio, silence, missing model, busy, runtime failure, timeout and cancellation. Unknown exception text is never interpolated into candidate responses. Successful real cached ASR passes. |
| B1 obsolete learning instructions | Confirmed and fixed. New plans still claimed execution/replanning unavailable and diagnostics unscored. | `learning/planner.py:plan` now distinguishes practice/self-report from diagnostics/reassessment and accepted-evidence replanning, conditional on reviewed assessment availability. Policy `weekly-bundles.v2`, execution `weekly-execution.v3`, catalog `learning.2026-10-20.v2`. `application/learning.py:register_catalog` reuses existing savepoint registration; execution publication registers the new snapshot for old journeys. | Planner/execution regressions pass. Old encrypted plan remains byte-identical/readable while a new policy plan and successor are produced. Historical catalog rows are retained. |
| B2 resource-independent application | Confirmed and fixed. The resource selector rejected demonstrated-topic advanced exercises before constructing them. | `learning/planner.py:bundle` keeps hard prerequisites first, then requires resources only for foundation/remediation. Advanced application does not inherit an unrelated reading resource's prerequisites. No resource was invented. | AI/ML, Backend and DevOps/SRE tests pass with empty resource catalogs: advanced/reassessment bundles remain feasible; unsupported weakness remediation is deferred. Existing prerequisite, budget, independence and deterministic selection tests pass. Partial reassessment catalogs remain unavailable honestly. |
| B3 deployment defaults | Confirmed and fixed. Compose retained older Qwen defaults and the example disabled extras while enabling ASR. | `compose.yaml`, `.env.example`, new `compose.text-only.yaml` / `compose.voice-demo.yaml` align defaults and explicit overrides. `transcription.py:local_voice_capabilities`, API voice capabilities and readiness consistently distinguish disabled/dependency missing/cache missing/cache present but inference unverified. | Default/text/voice Compose resolution and explicit model overrides pass. Fresh text-only build omits av/faster-whisper and submits a typed answer (200). Fresh voice build performs network-disabled cached inference. Model availability was not queried or guaranteed. |
| B4 auth limiter | Confirmed and fixed. Nginx's `/api/auth/` limiter included `/auth/me`. | `frontend/nginx.conf` applies its strict limiter to login/register only; existing backend authentication limiter and other protections remain. | `nginx -t` passed. Twelve consecutive authenticated `/auth/me` requests returned 200; repeated login attempts reached 429; subsequent `/auth/me` remained 200. |
| B5 measured cleanup | Confirmed and fixed narrowly. Recovery scanned cleared historical rows and refreshed consent for each row. A container run also exposed an idle-worker semaphore warning after forced termination. | `voice.py:recover` filters to retained ciphertext/unrestored clocks and reads consent once. No index/migration/extra worker added. `asr_worker.py:Supervisor.close` gives idle EOF shutdown one second before bounded terminate/kill fallback; active cancel/timeout still terminates immediately. | For 1,000 synthetic cleared operations: 1,001 queries / 2,002 objects / 218.325 ms before; 2 queries / 1 object / 2.613 ms in final full suite. Final offline Docker runs emitted no semaphore warning. Existing timeout/cancel tests pass. Polling remains 750 ms only during upload/processing, cleared on completion/unmount; no speculative frequency or scaling change. |

## Final verification

Fresh results are in [verification/pre-stage8](verification/pre-stage8). They do not replace or overwrite Stage 6/7 evidence.

| Check | Actual result |
|---|---|
| Full backend pytest | **376 passed**, 2 existing deprecation warnings, 185.45 seconds pytest time. |
| Full frontend Vitest | **88 passed**, 18 files, 8.81 seconds reported duration. |
| OpenAPI | Regenerated 57 schema types; optional transcription expiry is additive. |
| TypeScript / ESLint / production build | Passed. ESLint initially rejected the handler name `useTranscript` as a hook; renamed to `acceptTranscript`, then lint/build passed. Initial failure is retained. |
| Ruff / formatting / mypy | Passed; 167 Python files formatted at full check, 92 application source files type-checked. |
| Assessment benchmark | `python -m app.evals.runner` completed, exit 0, deterministic fixture results. These are synthetic technical checks, not human semantic quality validation. |
| SQLite migrations | Online fresh upgrade through head; metadata differences `[]`. |
| PostgreSQL migrations/concurrency | Disposable tmpfs instance: upgraded through 0018, retained synthetic legacy user, upgraded to 0019; metadata differences `[]`. Four concurrent requests produced one operation: one 200, three 409; encrypted recovery passed. |
| Offline migrations | `alembic heads` exit 0, head 0019. Full `upgrade head --sql` stops at historical 0012's online encrypted-backfill guard (exit 1), not a passing check. `upgrade 0018_learning_execution:head --sql` passes (exit 0). Initial configuration-only failure was corrected with explicit synthetic environment values and retained separately. |
| Browser | Final-source controlled Chrome: six checks, zero page errors; desktop 1440/1920 and mobile 390 widths in both themes. Fake microphone carried synthesized speech through real MediaRecorder and real cached ASR; fake assessment agents. No physical-device or audible-TTS claim. |
| Real host ASR | Synthetic 8.368-second fixture: cold processing1,429ms, warm481ms; configured30-second/1,024MiB limits. |
| Fresh packaged voice image | Network disabled, cache read-only, no source overlay: cold processing1,681ms / total1,763ms; warm408ms / total409ms; peak sampled RSS412,733,440bytes. No representative accuracy, p95 or production-load claim. |
| Text-only Docker | Voice dependencies absent; voice capability disabled; actual typed answer200 in temporary SQLite, networking disabled. |

`backend-checks.json` / `frontend-checks.json` retain commands, exit codes and durations. Additional raw evidence includes `proxy-upload.json`, `nginx-limits.json`, `compose.json`, `postgresql.json`, `sqlite.json`, `real-asr.json`, `docker-packaged-voice.txt`, and `browser/final/results.json`. Focused A/B results and the initial reproduced failures are retained. No hosted-model requests or quality experiments were run.

## Preservation and privacy policy

[Preservation evidence](verification/pre-stage8/preservation-final.json) verifies all 28 baseline assessment-math/report-construction/migration source files byte-identical. Existing five-agent contracts and scoring/report semantics were not changed. Historical plan ciphertext preservation and report-fact preservation were tested with synthetic fixtures. No normal candidate database was opened, queried, migrated or compared; preservation of real records follows from not accessing that persistence, not from an unauthorized data audit.

Encrypted server recovery expires ten minutes after successful publication and is cleared by cancellation, applicable revocation, consumption or account deletion. A separate browser review uses the server's absolute deadline; refresh/edit does not renew it. Pending request identity has a bounded local deadline and carries no raw audio. Before the server supplies expiry, the browser uses a ten-minute cap from the request start.

As explicitly selected, **Use transcript** converts reviewed text into an ordinary answer draft. That mixed draft is preserved across refresh and failed submission and is isolated by authenticated account/session/turn. It does not receive the separate voice-review TTL. Legacy answer drafts are adopted only after the owner-scoped live-session load; expired/unknown legacy voice reviews are discarded. Consent errors or expiry never remove unrelated typed work. No raw recording or transcript is sent to telemetry.

## Verified commands and local configurations

From the repository root in PowerShell, the existing verified Python is `.venv-checkpoint/Scripts/python.exe` (3.12.14). The synthetic browser host sets its own disposable database, credentials and fake providers:

```powershell
npm --prefix frontend run build
$env:HF_HUB_OFFLINE='1'
.\.venv-checkpoint\Scripts\python.exe scripts/serve_stage7_browser.py
```

Open `http://127.0.0.1:18083`, using `stage7-browser@example.com` / `synthetic-browser-only-password`. This is the verified local demo startup, not a production deployment. The host was restarted against final source and stopped after verification.

Build commands actually executed successfully:

```powershell
docker build --build-arg INSTALL_VOICE=false -f backend/Dockerfile -t interviewforge-prestage8-text .
docker build --build-arg INSTALL_VOICE=true -f backend/Dockerfile -t interviewforge-prestage8-voice .
```

The network-disabled voice smoke actually ran with the script, fixture and existing cache mounted read-only:

```powershell
$repoPath=(Get-Location).Path
$cachePath=Join-Path $env:USERPROFILE '.cache\huggingface'
docker run --rm --network none -e PYTHONPATH=/app/backend -e PRE_STAGE8_AUDIO=/fixture.wav -e INTERVIEWFORGE_ASR_ENGINE=faster-whisper --mount "type=bind,source=$repoPath\scripts\verify_pre_stage8_asr.py,target=/validation.py,readonly" --mount "type=bind,source=$repoPath\docs\verification\stage7\controlled.wav,target=/fixture.wav,readonly" --mount "type=bind,source=$cachePath,target=/home/interviewforge/.cache/huggingface,readonly" interviewforge-prestage8-voice python /validation.py
```

For persistent deployment configuration, use `compose.yaml` plus `compose.text-only.yaml` (extras omitted/ASR disabled) or `compose.voice-demo.yaml` (extras installed, offline cached base.en, read-only bind). The latter requires `INTERVIEWFORGE_ASR_CACHE_DIR` to reference the directory containing `hub/`. Default voice operation remains enabled. Explicit configured model IDs are preserved; the dated free defaults are not availability guarantees. One API process and one supervised ASR slot remain required.

`verify_pre_stage8_compose.py` resolved all three modes using generated disposable settings; the normal Compose stack and its persistent volumes were never started. Configuration resolution, actual standalone Docker smoke, and full production-stack startup are distinct evidence. Production startup/backup/restore/load validation remains a Stage 8 gate.

## Changes, limitations and stopping point

Runtime changes are limited to voice admission/recovery/errors/capabilities, browser draft lifecycle/account binding, planner wording/resource eligibility/catalog registration and policy versions. Deployment changes add two small Compose overrides and narrow Nginx rules. Tests add `test_pre_stage8_repairs.py` and `VoiceRepairs.test.tsx`, with the existing Phase3 tests adjusted for scoped drafts and explicit asynchronous consent checking. New `verify_pre_stage8_*` scripts, report, handoff, generated contract and evidence are the repair artifacts. README and repository status now point here. No files were deleted, no migrations changed, no commits/pushes/resets performed, and unrelated dirty work was retained.

The environment initially blocked temporary-directory/socket/Docker access; authorized local execution with fresh scratch directories resolved it. These failures remain in logs. No verification remains blocked for the bounded repair scope. Physical microphones, real mobile browsers, accents/noisy rooms, audible TTS, independent human scoring/learning quality, hosted reliability/costs, sustained production load, multi-process recovery, backup/restore, and abrupt parent-OS-crash cleanup remain unverified. Sampled memory is not an OS hard memory reservation. Old warnings are not suppressed.

Stage 8A/B/C remain unstarted and require separate approval. The existing roadmap groups Stage 8 production gates rather than defining detailed A/B/C scopes: security/deployment and migration hardening; broader concurrency/restart/deletion/backup/load/rollback checks (including the deferred Stage 8B scaling work); and independent semantic/human learning-quality evaluation. These repairs do not resolve those release gates or authorize model experiments. Stop here.
