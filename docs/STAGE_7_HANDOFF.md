# Stage 7 progress / recovery handoff

Status: implementation started; acceptance gates not yet passed.

Approved scope: cached base.en CPU/int8, supervised cancellable process, separate local consent,
idempotency, encrypted ten-minute transcript recovery, integrated review/confirmation and local TTS.
No downloads/GPU installations, hosted calls, normal candidate database access or Stage 6 planner edits.

Environment: repo root; `.venv-checkpoint/Scripts/python.exe`, Python 3.12.14;
faster-whisper 1.2.1, CTranslate2 4.8.2, PyAV 16.1.0. base.en cache present.
Stage 6 historical results: 355 backend / 80 frontend, not yet rerun for Stage 7.

Checkpoints:
1. Implement process supervisor and single decode; run actual cached-model inference and measure RSS/latency.
2. Add consent, durable operation/result recovery, cancellation and privacy integration; focused tests.
3. Complete browser recording/review/use/submit and local TTS; actual ASR browser/API journey.
4. Critical failure/concurrency tests, Docker availability check, final regressions, screenshots and report.

Checkpoint 1: added `application/asr_worker.py`, replaced transcription service, configuration,
and `scripts/benchmark_stage7.py`. One decode to bounded waveform, one warm spawn-process model.
Actual synthesized 8.368-second WAV: cold 2372 ms total, warm 451/431 ms, peak RSS 347746304 bytes.
Evidence: `docs/verification/stage7/real-inference.json`, controlled.wav and reference.txt.
Command: `$env:PYTHONPATH='backend'; .\.venv-checkpoint\Scripts\python.exe scripts/benchmark_stage7.py`.
Default deadline remains 30 seconds; RSS ceiling 1024 MiB provides measured headroom.
One repeated synthesized clip is not microphone or representative accuracy evidence.

Checkpoint 2 code added: `application/voice.py`, `api/voice.py`, models and migration
`0019_voice_operations`; existing POST delegates to the new use case. Separate voice consent,
operation idempotency/cancellation, bound-encrypted ten-minute cache, bounded clock restoration,
startup/sweeper recovery and privacy hooks are implemented but still undergoing focused verification.
Focused `tests/test_stage7_voice.py`: 5 passed after fixing cancellation tombstone SQL NULL.
Windows restricted asyncio socketpair blocked TestClient: use escalated test commands, not sandbox.
Checkpoint 3: VoiceAnswer/LiveInterview/API/App integration built successfully.
Actual browser/API journey completed: Chrome real MediaRecorder with synthesized WAV as fake microphone,
real cached faster-whisper, explicit review/edit/use, typed draft preserved across refresh,
existing answer/evaluator persistence and report completion. Five checks, zero page errors.
Evidence: `docs/verification/stage7/browser/review1/results.json` and desktop/mobile both-theme screenshots.
Three local browser English voices available; physical microphone/audible playback not claimed.
Fake evaluator only, no hosted inference. Docker voice-enabled build is running (exec session 5805).

Next: adapt existing voice tests to explicit consent/review; add critical cache-expiry/restart,
concurrency/cancellation/deletion cases; inspect/fix screenshots and run one confirmation pass.
Finish Docker cache-mounted offline inference, migration checks, then one full backend/frontend
acceptance run and static checks. No full regressions run yet. Host: session 7633, localhost18083,
synthetic temporary database; stop only this owned host after verification. No candidate DB access.

Checkpoint 4 update (20 October 2026):
- Docker voice-enabled build passed; actual base.en CPU transcription passed with networking disabled,
  cached weights read-only and final worker source mounted read-only. Final total2228ms, RSS391716864bytes.
- Full backend run before final concurrency change:365 passed/189.74s; post-fix focused56 passed.
  Final full rerun is session9281; inspect docs/verification/stage7/backend-tests-final.txt for outcome.
- Frontend current tests82 passed, TypeScript/lint/build passed. Types regenerated57 schemas using
  PYTHON=.venv-checkpoint/Scripts/python.exe (old .venv interpreter is invalid).
- Disposable PostgreSQL reproduced event-loop row-lock blocking. Fixed voice.py admission/execute/cleanup
  into synchronous threadpool phases, no transaction spans upload/inference. Fresh PostgreSQL upgrade,
  preserved synthetic legacy user, metadata_diff=[] and4 parallel requests→1 operation all passed.
- Restart review found completed-cache purge was too broad; recovery now distinguishes restart from
  account-deletion force purge. Targeted10 tests run session98171, recovery-final.txt.
- Two review passes found narrow sidebar placement and residual flex rule. Voice moved into writing pane,
  editor made full-width. Final current-code browser journey5 checks/0 errors plus6 theme/viewport captures.
- Eight Stage6 preservation hashes all match, including planner/execution/reports/objectives.
- Report: docs/INTERVIEWFORGE_2_STAGE_7.md; ADR005; remaining physical-microphone/audible-TTS,
  representative-quality, production load/multi-process/OS-crash limitations are explicit.
Next: read final test outcomes; final static check; update report/status notices and command inventory;
stop owned host session59151 and verified disposable PG container
bef549449e844336eb333a0e54fa394963c329690aa612362cdfd63161b8c27e (tmpfs,stage7=disposable).
No normal persistence, hosted calls, commits, pushes or resets.

Final acceptance (20 October 2026):
- Post-concurrency-fix full backend:365 passed in182.85s,2 existing deprecation warnings.
- Subsequent restart-cache correction:all10 voice tests passed in7.79s. Ready cache survives restart;
  unfinished operations fail and restore bounded clock. No repeated full suite for this isolated fix.
- Frontend82 passed,lint/build/TypeScript passed; final CSS correction built and browser verified.
- Final static recheck recorded below/report; no implementation remains pending for the bounded local demo.
- Physical microphone/audible playback/real mobile/production load and OS-crash orphan cleanup remain
  unverified, not claimed complete. Stage4.1 semantics and Stage6 planner limitations remain release gates.
- Cleanup only the owned host/container; leave artifacts and unrelated dirty checkout intact.
- Stop after Stage7; no Stage8 or normal database operations authorized/performed.

Verification services stopped: host59151 exited; ports18083/18084 have no listeners.
Owned tmpfs PostgreSQL container stopped after exact-ID/label/mount checks. Docker image retained.
Final static checks: Ruff passed,159 files formatted,mypy92 passed.
Evidence source-inventory.json and command-outcomes.json capture current files and actual outcomes.
No next implementation step is authorized: stop after Stage7. Optional physical-device/production gates
are limitations, not silent completion claims. Existing release blockers remain in the Stage7 report.
