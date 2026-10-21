# InterviewForge2.0 — Stage8B hardening and reliability

20 October2026. Current dirty tree was the baseline; no commit, push, reset, deployment, hosted inference, model download, normal candidate database access or new infrastructure. Stop after Stage8B.

## Verdict and evidence boundary

**Controlled local single-process readiness: verified with the limitations below. Public/hosted Stage8C release: BLOCKED.** Stage8A independent human assessment remains open. Authored fixtures and assigned fake scores do not establish technical grading accuracy. No Stage8A prompt promotion, scoring change or model availability claim.

Final backend confirmation: **448passed**,197.81s pytest/202.109s guarded command, exit0. Other final checks:95 frontend tests; TypeScript, ESLint, production build, Ruff, formatting, mypy94sourcefiles, unchanged regenerated contracts and deterministic benchmarks pass. Full logs/exit codes/durations: [command ledger](verification/stage8b/COMMANDS.md), [machine ledger](verification/stage8b/command-ledger.json). Checkpoint summaries and skills are separate evidence files; no historical Stage7 result is substituted for a fresh run.

## Architecture and trust boundaries

React retains bearer authentication and editable answer/review drafts; account identity/navigation fences asynchronous callbacks. FastAPI receives untrusted content through existing authentication/owner/consent/body boundaries. Normalized SQLAlchemy/PostgreSQL rows remain authoritative, encrypted sensitive fields stay context-bound. Deterministic assessment owns eligibility, rubric validation, weighted scores, mastery, uncertainty, stopping and report facts. LangGraph remains stateless coordination (`compile()` without a second checkpointer). Exactly five existing logical model roles and the existing OpenRouter adapter/accounting remain. Supervised local ASR uses one child and explicit review/use/submit; transcript output does not submit or score an answer.

The API inventory records61 declared public operations, their authorization dependencies and source locations: [inventory](verification/stage8b/api-inventory.json). The generated-schema security test enforces bearer protection on protected operations, with login/register exceptions; operational health endpoints remain public. Direct service tests supplement route checks. An inventory and regression suite are bounded evidence, not a penetration-test certification.

## Checkpoint results and severity matrix

| ID / severity | Root cause or finding | Repair / actual evidence | Status and limitation |
|---|---|---|---|
| S1 High | Resume upload, confirmation and project callbacks could complete after logout/account switch, adopting previous-account result/error into new UI state | Seven regressions failed before repair; existing `routeGuard()` now fences five handlers, including intermediate awaits and busy/error cleanup | Fixed;30 focused frontend checks and final95 pass. Local/shared-browser identity boundary; no claim of server-side cross-user bypass |
| S2 Medium | ASR child could survive actual abrupt parent-process termination | Owned OS process experiment reproduced orphan; `supervised_child` watches multiprocessing parent sentinel, exits child when parent dies | Fixed for measured Windows/synthetic blocked work: observed child exit0.016s after death; arbitrary native GIL-holding hangs/other OS not certified |
| S3 Medium | Default raw access URLs and unhandled exception text undermine private operational diagnostics | Allowlisted JSON request observation; generic pre-response500, SQLAlchemy failure category, generated ID; deployment disables Uvicorn raw access logging; Nginx access format excludes URLs | Three regression cases verify synthetic body/header/query/exception marker absent. Background/full proxy error-log privacy and deployed log retention remain limitations |
| S4 Low | Idle voice housekeeping locked every consent owner even with no retained/unfinished work | Measured1000 idle owners:3001queries/4.047s. Candidate selection now joins retained cache/unrestored clock rows and deduplicates user IDs | Same workload1query/below timing resolution; per-user lock/recovery unchanged; two affected PostgreSQL regressions pass |
| S5 Medium boundary | Standalone Docker invocation omitted explicit one-process/admission settings | Docker CMD now explicitly matches Compose:one worker,32concurrent, no proxy-header trust, no raw access log | Config/source overlay checks; no distributed recovery certification |
| R1 High release blocker | AgentCall/Attempt accounting does not reserve/enforce durable aggregate spend | Audited finite attempts/deadlines/queues and offline provider failures; leave hosted key empty | BLOCKED for Stage8C hosted readiness. No large reservation system implemented |
| R2 High release blocker | Independent semantic/human assessment remains open | Stage8A files preserved by hash; no hosted calls/new prompt/scoring behavior | Not resolved by reliability work |
| R3 Medium release blocker | Clean offline release build lacks cached build dependency `setuptools>=75` | Actual backend Dockerfile text build fails at pip build-dependency installation; cached source overlays succeed | Clean release-image pipeline unresolved; voice clean build not repeated because same installer prerequisite fails |

No Critical issue was confirmed by these bounded checks. This does not prove absence of vulnerabilities.

### Checkpoint1 — security/privacy

101 focused backend tests and30 focused frontend tests pass; app TypeScript and changed-file ESLint passed before advancing. Fresh synthetic tests exercise at least two users,21cross-user route attempts plus transcription upload/export and unchanged-owner state; service ownership covers sessions, operations, reports, revision, learning, research, voice and foreign topic anchors. Token expiry/tampering and stale bearer after deletion are rejected; wrong-password deletion401; deleting one account leaves the other accessible. Wrong owner-bound decryption is rejected. Production boundary tests cover explicit hosts, hidden schema routes, headers, hostile CORS origin, auth30/min rejection and no spoofed-forwarded-IP bypass; `/auth/me` remains outside strict auth-attempt limiting.

Existing trust/prompt tests run synthetic attacks against grounded profiles, project claims, question contracts and evidence authority. No model may mutate scores/state or gain tools. Tests use fakes; adversarial tests do not certify semantic model resilience. Upload/voice byte/deadline/disconnect tests are fresh; PDF/DOCX native parser crash/CPU isolation is not separately certified. HTTPS termination, physical-device behavior, broad dependency-advisory review and third-party penetration testing remain operator/release prerequisites. Header bearer authentication is preserved; no cookie migration or speculative CSRF policy introduced.

Changed UI handlers: `App.upload`, `confirm`, `chooseResume`, `extractProjects`, `saveProject`. Seven tests: upload ready/failure, confirmation ready/failure, select/extract/save late replies. No UI redesign.

### Checkpoint2 — PostgreSQL/recovery

Docker initial sandbox socket denial was resolved through authorized existing daemon access, server29.6.1. No service restart/Desktop configuration change. Only a newly named, labeled disposable PostgreSQL16 container was started:127.0.0.1:18088,768MiB,1CPU,128PIDs,tmpfs640MiB,20connections,statement15s/lock5s, no normal volumes. It was stopped after verification; synthetic backups remain.

18 fresh PostgreSQL tests:13 existing durable-answer/lease/voice/privacy/learning cases plus5 explicit two-thread races. Identical answer submissions publish one operation/score; competing keys admit202/conflict409; voice idempotency returns one operation; repeated finalized report reads agree; plan publication/activation/activity remain idempotent. Lease expiry/stale fencing, ready-cache restart/expiry, revocation/deletion and successful retry after evaluated-but-unanswered generation are included. Full synthetic study→independent reassessment→automatic replan runs at fake scores0.2 and1.0. PostgreSQL is not inferred from SQLite.

Concurrency limits: the repeated finalized-report test is concurrent retrieval after completion, not a claim of arbitrary concurrent report construction. Revocation/deletion tests control lifecycle callbacks; they are not exhaustive database fault scheduling at every machine instruction. No host power-loss, disk-loss, network-partition or production multiprocess test. One API process remains mandatory.

Migration head is `0019_voice_operations`; no migration added. Empty online upgrade and representative seeded0017→0019 succeed; metadata diff empty. Encrypted historical report ciphertext remains unchanged across upgrade; reports/plans and all restored rows match backup snapshots. Wrong key rejected. Historical0012 offline-SQL guard intentionally returns exit1 requiring online encrypted backfill; this is separate from successful ONLINE migration.

Backup/restore: public encrypted fixture dump1,933,482bytes, restore/decrypt/validation2.343s. Broader dump2,619,516bytes restored into a second separately named database;723table snapshots over public/test schemas identical,3.891s restore+comparison. These are measured tiny synthetic recovery durations, not production RTO/RPO. Correct existing encryption key is necessary; keys were not rotated or printed. Practical backup-first forward migration and separate-database rollback are documented in [operator runbook](verification/stage8b/OPERATIONS.md); arbitrary destructive downgrade was not tested.

ASR graceful EOF(1test), execution timeout/cancellation/busy(2tests), and actual abrupt-parent OS death were tested separately. The before experiment waited3s, observed the orphan and cleaned up only its held owned child handle; after watcher observed exit0.016s. No real ASR benchmark was needed, so none ran. No normal Python processes were killed. Typed answering and exactly-once clock restoration are covered by voice regressions.

### Checkpoint3 — measured resources and inference safeguards

One local API process, real disposable PostgreSQL, fake existing agents, no browser/build/suite overhead in runtime numbers. Eight workflows per level:register, authentication check, consent, Backend interview create/start, two typed answers, finish/report, learning-plan generate/retrieve.352HTTP requests total. Reassessment/replanning is verified separately by PostgreSQL journeys, not included in this latency matrix.

| Concurrency | Workflows | Requests | Run seconds | p50 ms | p95 ms | HTTP errors |
|---:|---:|---:|---:|---:|---:|---:|
|1|8|88|4.391|25.993|132.398|0|
|2|8|88|2.453|28.289|148.150|0|
|4|8|88|1.968|41.520|239.480|0|
|8|8|88|2.063|71.300|563.883|0|

Per-route query counts and request latency provenance: [performance](verification/stage8b/performance.json). No user SLO is inferred from this small local matrix. No speculative indexes, bigger pools or frontend optimization. Subsequent measured idle sweeps at0/100/1000consent owners exposed and justified S4; [before](verification/stage8b/sweeps-before.json), [after](verification/stage8b/sweeps-after.json). Millisecond-scale Windows clock quantization makes an observed0.0seconds an upper-resolution statement, not zero work. Operation and replan recovery stay1query on these idle histories. Pending-work recovery at scale and expired encrypted-cache workloads are not represented by the idle-consent benchmark.

Continuous Windows native CPU/RAM samples are recorded per guarded command. Thresholds were set before workloads:stop below2GiB free RAM, CPU>85% sustained10s, or command deadline;1/2/4/8levels only continue on healthy prior levels. Resource summary: [52guarded checks](verification/stage8b/resource-summary.json), minimum free RAM6.25GiB, highest sampled host CPU59.94%; no resource-pressure abort. Measured pool defaults:size5+maxoverflow10=15maximum per process, checked-out0 after readiness. Test PG schema pools use5+2. Peak checked-out connections, API/child RSS, individual process/thread time series and a production memory soak were not measured. No load started without telemetry; tests/builds/ASR were serial. The initial restricted TestClient harness timed out at120s and was terminated by its own guard; it is not a resource-pressure result.

Provider controls retain existing finite HTTP retries, shared deadlines, role token caps, process-local bounded transport and operation admission. Operation workers4/pending16; transport workers8/slots16; operation budget60s, Evaluator shared15s. Offline tests cover429/5xx suppression, slow shared deadline, null usage and failed-schema accounting. Existing candidate operation identities fence duplicate successful work. Cancellation/timeout does not imply a remote provider did not process a request. Missing usage metadata remains unknown. These are bounded call/accounting guarantees, **not durable cumulative spend enforcement**; no hosted traffic, pricing assertion or provider substitution occurred. ADR spending proposals remain designs.

### Checkpoint4 — operations and final acceptance

Fresh Compose resolution checks default/text/voice modes, model-default consistency, explicit overrides and read-only voice-cache bind. Voice remains default; text mode omits optional voice extras and disables ASR. Current-source text/voice checks assert imported source `/app/backend/app/main.py` through explicit PYTHONPATH, then run offline/read-only/nonrootUID10001 with512MiB/1CPU for capability checks (not inference). Text disabled, text dependency missing, voice cache missing and voice cache-present-unverified are distinct; cached `base.en` is not misreported as verified inference. No downloads or telemetry. Liveness succeeds with missing schema while readiness is false; positive disposable PostgreSQL readiness is true at0019. Readiness HTTP200 requires inspecting its JSON, and optional voice absence is separate.

Nginx current configuration passes syntax under the cached frontend runtime. Strict limiter routing/body limits/headers/timeouts remain as prior source; no fresh high-volume Nginx limiter stress test was added. Production frontend assets build successfully. Cached runtime overlay builds succeed twice as needed after runtime fixes; exact image IDs are in [provenance](verification/stage8b/image-provenance.txt). Actual clean offline Dockerfile build fails on missing setuptools build prerequisite; this is explicitly unresolved, not presented as successful reproducible release. No network-enabled package build, fresh voice dependency installation, full Compose startup, HTTPS/domain setup or production rollout was attempted.

`RequestObservation.__call__` logs only generated request ID, route template, allowlisted method, status, duration and generic failure category. Unknown paths log `unmatched`. Pre-response unexpected errors produce generic500; SQLAlchemy failures use `database_failure`. `ClientDisconnect` propagates unchanged and logs499/client_disconnected. Partial responses cannot be replaced and raise a generic interruption. Nginx access logs contain method/status/duration, not URLs. Existing private AgentCall/Attempt/operation failure codes provide provider/ASR/recovery distinctions. New request IDs are response-local; full background/provider correlation, automatic alerting, proxy error-log sanitization and log rotation/access policy remain operator tasks. No exporter, metrics stack, external tracing or telemetry introduced.

The first final backend pass completed444passed/4failed in216.05s. One was the newly introduced swallowed disconnect signal; three were logging-test isolation after Alembic `fileConfig` disables existing loggers. Corrected disconnect propagation and test logger fixture; all24affected upload/voice/logging tests then passed. Because the runtime correction touches every route and logging failures depend on order, one failure-specific full backend confirmation was justified. The repeat passes all448tests in197.81s (202.109s guarded), two existing deprecation warnings, exit0. No unaffected frontend/full builds were rerun.

Final command results are linked in the complete ledger, including failures and durations. Ruff/format target executable `backend tests scripts migrations`; historical frozen source under docs is deliberately excluded from autoformat. Generated OpenAPI types were regenerated and their hash is unchanged. Deterministic runner passed5/5adaptive conformance,8/8question safety,18/18fallback grounding,3/3independence checks; all policy comparisons are scripted/offline, not real grading accuracy. Full regression and benchmark files are fresh Stage8B outputs.

## Changed files and preservation

Seven existing baseline files changed: `frontend/src/App.tsx`; `backend/app/application/asr_worker.py`; `backend/app/application/voice.py`; `backend/app/main.py`; `backend/Dockerfile`; `compose.yaml`; `frontend/nginx.conf`. New runtime file: `backend/app/api/observability.py`. No model gateway, agent contract, scoring, assessment/report/learning mathematics, rubric, schema or migration change.

New regressions: `frontend/src/Stage8BSecurity.test.tsx`, `frontend/src/Stage8BResumeActions.test.tsx`, `tests/test_stage8b_security.py`, `tests/test_stage8b_worker.py`, `tests/test_stage8b_observability.py`. New isolated verification tooling: `scripts/run_stage8b_check.py`, `scripts/verify_stage8b_{worker,postgres,postgres_extra,compose,containers,contracts,readiness,sweep_regressions}.py`, `scripts/measure_stage8b.py`, `scripts/measure_stage8b_sweeps.py`, `scripts/stage8b_pg/{conftest,test_runtime}.py`. Evidence/report/handoff/runbook are under docs; previous evidence is untouched. AGENTS.md gains a current Stage8B status paragraph while preserving prior checkpoint history.

A364file starting SHA256manifest compares all captured runtime/assessment/configuration/migrations and Stage8A evidence. Exactly the seven expected existing files differ; no captured file is missing; scoring/report/migration/generated contracts and Stage8A captured artifacts remain byte-identical. [Preservation](verification/stage8b/preservation.json). Synthetic restore comparisons preserve historical encrypted plans/reports; no historical data rewrite. This is source/fixture preservation, not inspection of normal candidate data.

## Skills and rejected expansion

[Skill record](verification/stage8b/skills.json) identifies consulted SKILL.md files, applicable guidance, implementation and rejections per checkpoint. CP1security+FastAPI; CP2PostgreSQL+FastAPI+LangGraph persistence for existing state review; CP3FastAPI+PostgreSQL+observability; CP4Docker+FastAPI+security+observability. No frontend performance skill was needed because no measured frontend performance repair. No skill installation, Supabase service, LangSmith, Redis, Kubernetes, SQLModel/Asyncer migration, new dependency, agent or architecture redesign. Skills are guidance; outcomes above come from tests and measurements.

## Remaining release blockers and next boundary

1. Durable enforced hosted spending admission is absent. Keep hosted key empty; Stage8C hosted readiness BLOCKED pending separately approved minimal safeguard and offline failure tests. Accounting alone is insufficient.
2. Stage8A independent technical correctness/human reliability validation remains open; this reliability batch does not validate model grading accuracy.
3. Clean release-image dependency/build pipeline remains unresolved; offline build fails at setuptools provisioning. Provide a separately verified dependency/wheel cache or approved bounded package build before any release. Cached overlays are insufficient release provenance.
4. Public HTTPS/origin/secret provisioning, private logging/rotation, backup/key custody and production recovery/resource sizing remain untested. One-process boundary remains; no claim of production multiprocess/power-loss/native-hang resilience.
5. Real microphone/device/mobile, fresh real ASR inference, prolonged memory/process/pool soak, exhaustive concurrent failure scheduling and external security review are not newly certified.

No Stage8C work or deployment has begun. Handoff and runbook preserve exact next actions; future release requires explicit approval and resolution of its gates.
