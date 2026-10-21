# Stage 7 — local voice implementation and acceptance

Implemented 19–20 October 2026. Stage 7 only. The default is the already cached **base.en, CPU/int8**, with one warm supervised child process. Speech remains an optional text-input mechanism. It introduces no scoring agent, model-polishing call, accent/emotion assessment or automatic answer submission.

## Architecture and decisions

The incumbent thread-based ASR timeout could stop waiting without stopping native inference. `application/asr_worker.py` now owns one spawn child and a bounded admission slot. Parent-side timeout, cancellation, worker death or sampled resident-memory excess terminates and reaps the child; the next accepted recording lazily creates a new one. Model construction uses `local_files_only=True`; startup never downloads weights. A daemon sender prevents IPC backpressure from defeating the processing deadline. IPC contains bounded audio and transcription results, never a database session or assessment authority.

PyAV validates and decodes once into a bounded 16 kHz mono waveform. Whisper receives the waveform, rather than reopening the encoded upload. Limits: 8 MiB, one audio stream, no video, at most two channels and 90 decoded seconds; the browser records at most 60 seconds. Actual container format is checked independently of the Content-Type allowlist. Malformed input fails before model execution. Audio stays in browser/server/child memory, with no audio file or database storage. Native decode/model work remains inside the killable child.

Measured inference preceded the default safety decision: 30 seconds processing, 1,024 MiB sampled child resident-memory ceiling, 15 seconds upload. These remain configurable safety limits, not measured p95 or production SLOs. Linux RSS is sampled; Windows exposes peak working set. This is not an OS hard memory reservation. No 2 GiB limit, GPU dependency or small.en download was introduced. See ADR 005.

The existing `transcribe` function is the small provider boundary: faster-whisper or explicitly disabled. A future managed provider would implement its normalized result/errors, retaining the same authorization and operation fences; none is implemented or called now.

## Operation, privacy and timing lifecycle

Existing `InterviewOperation` rows provide request identity, active-slot uniqueness and lease fencing. Local recording consent lives separately from hosted-processing and long-term-memory consent. Candidate ownership is checked on every interface. New result rows contain bound-encrypted JSON, consent revision, immutable processing deadline, ten-minute result expiry and exactly-once clock restoration.

POST admission locks the candidate, checks consent/current question/budgets, reserves the existing session operation slot, stops the active interview clock and commits. Upload occurs without a database transaction. Synchronous claim/publish/cleanup phases run in worker threads: PostgreSQL row locks never block the async event loop. An initial real PostgreSQL test reproduced a concurrent-request stall; this phase split corrected it, and four simultaneous requests then produced one operation (one 200, three 409). Inference runs outside transactions. Publication rechecks ownership, lease, consent epoch, question and active-session state. Stale/deleted/revoked work cannot publish.

Recording/thinking time counts normally. Upload and processing exclude only their bounded interval. Immutable deadlines prevent restart recovery from gifting unlimited excluded time. Three attempts per turn, six per candidate per minute and a 90-second turn exclusion allowance bound repeated requests. Typed answering remains available after failure.

Identical ready request + audio hash replays the encrypted cache. Different audio under the same identity conflicts; in-progress/failed identities return 409 and clients recover status or explicitly request a new attempt. Keys used by other operation kinds conflict. DELETE also creates a cancellation tombstone before a late POST can arrive. Cancel kills an active native process and clears recoverable text. No failed/cancelled ASR creates an answer or evaluation.

Startup marks interrupted work failed instead of claiming to resume in-memory audio. A 30-second sweep and read-time checks expire/revoke drafts. Shutdown closes the child. A completed result can be recovered for ten minutes after a lost response; expiry, revocation, answer submission and account deletion remove its server ciphertext. Export includes currently available owner-scoped drafts and local consent; deletion removes new records while preserving existing unrelated-operation safeguards. The browser retains editable text in tab-scoped sessionStorage as a candidate draft, cleared on logout/deletion; this browser draft is not the encrypted server recovery cache.

## Frontend state transitions

| State | Entry and allowed next step |
|---|---|
| Idle | Explicit local consent, then Record; typed answer always visible |
| Requesting permission | Grant → Recording; deny/unavailable → Unavailable; cancel invalidates late permission |
| Recording | Stop or 60-second cap → Stopping; cancel stops tracks without upload |
| Stopping | One recorder stop callback → Uploading |
| Uploading | Server phase confirms Transcribing; errors → Failed |
| Transcribing | Ready → Transcript ready; cancel → Cancelled; timeout/unavailable → Failed |
| Transcript ready / Editing | Review/edit; Use transcript explicitly appends to typed draft; no evaluation |
| Cancelled / Failed / Unavailable | Typed fallback; explicit fresh retry or owner-scoped recovery |

Generation counters ignore late results after cancellation/navigation. Editing during a retry is retained. Busy recording/upload/ASR disables conflicting Submit/Pause/Finish actions. Review text is separate from the answer; Use transcript never submits. The existing text submit/Evaluator/report pipeline handles the confirmed answer. Local browser TTS selects only `localService` English voices and speaks exactly the visible question, with Play/Stop, no autoplay and cancellation on recording/turn changes. No local voice means readable text and an explanation.

## Real inference measurements

`verification/stage7/real-inference.json` contains five actual runs over three unique Windows SAPI synthesized clips, not five independent human recordings. The controlled clip is 8.368 seconds. Current CPU run: cold end-to-end 1,843 ms (processing 1,707 ms, model load 592 ms), warm processing 443–446 ms, real-time factor about 0.053, peak working set 347,828,224 bytes. The earlier checkpoint cold run was 2,372 ms; it is historical evidence, not a hidden replacement. No claim of representative accuracy, p95 or hardware utilization is made.

Two technical clips produced lexical WER 0.2143 and 0.2381; punctuation/case normalization still counts split terms and number formatting as word errors. Deterministic case/spacing/punctuation-normalized term presence found 11/13 requested terms across the three clips. **LoRA became “Laura”; Kubernetes became “Cuba are Netz”.** FastAPI was split as “Fast API”. These are synthetic vocabulary probes, not independent expert ratings or real-candidate accuracy. No prompts/hints were tuned to hide them; explicit candidate correction remains necessary. `technical-terms.json` retains the method and observations. CPU/GPU utilization was not instrumented; GPU comparison is intentionally deferred.

The voice-enabled Docker image built successfully with Python 3.13 and declared voice extras. Final source mounted read-only into that image transcribed the controlled clip with **network disabled**, cached model mounted read-only: total 2,228 ms, processing 2,116 ms, load 1,113 ms, peak sampled RSS 391,716,864 bytes. `docker-asr-final.json` records it. ONNX Runtime emitted a device-ID persistence warning during import; runtime telemetry is explicitly disabled and the test had no network. This proves cached CPU dependency/model usability, not full production deployment readiness.

ASR and TTS make zero hosted model requests and consume zero hosted tokens. Evaluator calls remain on authoritative AgentCall accounting; controlled browser evaluation used a fake provider. There is no duplicate inference gateway or cost ledger. Local hardware/electricity costs and managed-provider pricing were not measured.

## Migration and API inventory

Forward-only head: `0019_voice_operations`, following `0018_learning_execution`.

- `voice_consents`: independent candidate-owned consent/revision.
- `transcription_results`: operation-owned encrypted cache, phase, deadlines/expiry and clock-restoration fields.
- Existing operation/session/evidence tables remain authoritative. No old recommendation/report rewrite.

Existing POST `/api/sessions/{sid}/transcriptions` retains text/audio_seconds/processing_ms/real_time_factor and adds optional operation_id/request_id/status. `Idempotency-Key` is accepted in CORS. Additive GET/DELETE `/api/sessions/{sid}/transcriptions/{request_id}` support recovery/cancellation. GET/PUT `/api/voice/consent` uses revision checking; GET `/api/voice/capabilities` reports dependency/cache/busy state. Generated frontend contract has 57 schemas.

Full offline migration SQL from revision zero intentionally stops at historical 0012, which requires online encrypted preflight/backfill. Stage 7 range SQL succeeds. Disposable PostgreSQL upgraded through 0018, retained a synthetic legacy user, upgraded to 0019 and had zero metadata differences. No normal database was opened or upgraded.

## Verification and browser evidence

- Full backend before final concurrency refactor: **365 passed** in 189.74 seconds. Post-concurrency-fix full rerun: **365 passed** in 182.85 seconds (`backend-tests-final.txt`). The subsequent restart-cache correction passed all **10 voice tests** in 7.79 seconds (`recovery-final.txt`); the full suite was not repeated for that isolated correction.
- Focused post-fix voice/Phase3/Phase5: **56 passed** in 26.29 seconds.
- Frontend: **82 passed**, 17 files; TypeScript, ESLint and production build passed. OpenAPI regeneration passed using the confirmed `.venv-checkpoint` interpreter.
- Ruff check: passed; format check: 159 files already formatted; mypy: 92 source files passed.
- Existing deterministic assessment benchmark runner completed. Its fixture metrics are not voice/human-quality measurements.
- Disposable PostgreSQL: migration preservation, empty metadata diff, four simultaneous request identities → one ASR operation, recoverable encrypted result.
- Real child-process timeout, cancellation, busy admission and decode limits tested. Additional cases cover consent epochs/revocation, precancellation, conflicting audio, cross-owner recovery, expiry, restart clock bound, deletion, answer consuming cache and learning diagnostic/reassessment compatibility.
- Frontend tests cover delayed-result cancellation, explicit review/use and exact-question local TTS alongside existing typed interview tests.

Commands use repo root and `.venv-checkpoint/Scripts/python.exe` for Python; frontend commands use `frontend/`. Backend imports run with test environment, disposable database and empty OpenRouter key. Windows TestClient required local-socket permission; restricted socketpair execution was not interpreted as a product failure. The default `.venv` points to a missing historical Anaconda interpreter, so unconfigured types generation failed once; setting `PYTHON` to `.venv-checkpoint` succeeded. Broad Ruff over `.` also visits preserved historical source snapshots in docs; declared runtime/test/migration/script paths pass. Historical snapshots were not reformatted. Actual outputs are under `verification/stage7/`.

Two bounded visual review passes at 1440×900, 1920×1080 and 390×844 in light/dark inspected the real built app. They found the narrow utility-column placement and a residual flex rule constraining the review editor. The corrections moved voice into the writing pane and made review full-width. A final targeted confirmation journey captured corrected screens, five assertions and zero page errors. This extra confirmation verifies a found defect; it is not an open-ended redesign loop. The final journey ran current backend/migration code.

[Desktop dark](verification/stage7/browser/final/voice-dark-1440.png), [desktop light](verification/stage7/browser/final/voice-light-1920.png), [mobile light](verification/stage7/browser/final/voice-light-390.png), [journey transcript](verification/stage7/browser/final/results.json). Chrome used real MediaRecorder with a synthesized WAV as its fake microphone device; ASR was actual faster-whisper. The nine-second capture looped a partial extra phrase (“I use Py”), retained in evidence. The candidate edited PostgreSQL, used the transcript explicitly, refreshed the draft, submitted through the existing evaluator and finished the report. This is not a physical microphone, audible playback or real-device mobile test. Three local TTS voices were enumerated; utterance selection/content was unit-tested.

FastAPI guidance informed synchronous work isolation and typed owner interfaces; PostgreSQL guidance informed short transactions, row locks and uniqueness. Impeccable guidance informed existing compact tokens, readable full-width review, status announcements and bounded render/review corrections. No new visual system was introduced.

## Source inventory and preservation

Added runtime: `backend/app/application/asr_worker.py`, `application/voice.py`, `api/voice.py`, migration `0019_voice_operations.py`. Updated runtime: `application/transcription.py`, `operations.py`, `interviews.py` (consume draft only), `privacy.py`, `api/routes.py`, `api/security_boundary.py`, `config.py`, `main.py`, `infrastructure/models.py`, `api/schemas.py` transcription response schema. Frontend: `VoiceAnswer.tsx`, `LiveInterview.tsx`, `App.tsx`, `api.ts`, `styles.css`, generated contracts. Deployment: backend Dockerfile, compose and environment example. Tests: new `test_stage7_voice.py`, existing voice tests in Phase3/Phase5, migration-head assertion, frontend Phase3 tests. Added three Python Stage 7 verification scripts and one browser verification script, screenshots/measurements, report, ADR and handoff. Documentation status notices identify this stage as current without deleting historical evidence.

`preservation.json` verifies Stage 6 planner, execution/context/privacy services, objective selection, reports, contradiction handling and session creation byte-identical to the Stage 6 final manifest. Scoring math, five agent contracts, usage accounting and historical learning plans were not redesigned. The two unrelated Stage 6 planner findings remain outside this implementation.

## Demonstration and deployment path

For an isolated demo, build frontend with `npm run build` from `frontend`, then run `PYTHONPATH=backend .venv-checkpoint/Scripts/python.exe scripts/serve_stage7_browser.py` from root. This creates temporary SQLite, synthetic credentials and fake assessment providers, but uses actual local ASR. Open localhost:18083, log in with `stage7-browser@example.com` / `synthetic-browser-only-password`, open an interview, enable local voice consent, Record → Stop → Review/Edit → Use transcript → Submit. It must not be pointed at candidate persistence.

Docker build: `docker build --build-arg INSTALL_VOICE=true -f backend/Dockerfile -t interviewforge-stage7-validation .`. The default compose voice extras are enabled; `INSTALL_VOICE=false` can omit them and requires disabled ASR. Provision the existing Hugging Face model cache into the named `asr_cache` volume or mount the existing model directory read-only at the container user's cache path. Weights are deliberately not bundled/downloaded on each startup. Empty/unreadable cache yields an explicit unavailable result; readiness capabilities expose cache presence, not a fabricated successful inference. Run one API process initially; it owns one supervised model child. Scale only after multi-process recovery/resource/load validation.

Self-hosted CPU is the measured local default. A separate GPU worker may offer throughput at driver/VRAM/operating complexity and needs its own measured gate. Managed ASR may simplify scaling but adds consent, network, vendor and billing obligations; it remains design-only. No Stage 8 deployment was performed.

## Limitations and stopping point

Local workflow acceptance is bounded to the evidence above. Physical microphones, accents/noisy rooms, real mobile Safari/Android audio capture, audible TTS, production load, abrupt parent-OS crash orphan-process cleanup and multi-process recovery remain unverified. A hard-killed parent cannot resume in-memory audio; the next start truthfully fails unfinished work. Memory sampling bounds supervised execution but is not a cgroup/Windows Job Object hard allocation. Warm latency on three synthetic clips does not establish an SLO or representative quality.

Stage 4.1 independent semantic-scoring validation, broader five-agent and human learning-quality review, Stage 6 planner coverage/unused-budget trade-offs, partial Backend/DevOps resources, hosted reliability/costs and production security/deployment remain release blockers. Stage 7 adds no evidence that resolves them. Stage 8 requires separate approval; stop here. No normal candidate database access, hosted inference, paid API, commit, push or reset occurred.
