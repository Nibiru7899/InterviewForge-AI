# InterviewForge — Repair Phase 3A

Phase 3A is complete locally. **Full backend: 660 passed, 0 failed, 0 skipped. Frontend: 103 passed.** No hosted requests, real interview creation, live-service restart/replacement, ledger policy change, unknown-liability refund, database wiping, new infrastructure, commit, push or deployment was performed.

## 1. Full-suite result

The saved Phase 2 baseline was 630 passed / 20 failed. Its exact failure audit was inspected against current transport/admission source. All five affected files subsequently passed together: 76 tests. The final complete current backend run passed **660 tests in 309.82 seconds** with two existing dependency deprecation warnings. No coroutine cleanup exception appeared in the final log.

- Final evidence: `verification/repair-phase3a/full.txt`, `full.xml`.
- New coverage: seven integrated workflow cases and three warning-category cases.
- Full mypy: 100 source files passed. Ruff and formatting passed for changed source/tests. Frontend types, lint and separate production build passed.
- Backend uses `.venv-checkpoint/Scripts/python.exe`; the ordinary `.venv` remains unusable because its configured base interpreter is absent.

One intermediate backend attempt was interrupted after the disposable PostgreSQL instance exhausted its tmpfs storage. That attempt is retained as `full-storage-interrupted.txt` and is not reported as a completed regression result. One early test invocation failed because the scratch parent directory had not been created; that setup mistake was corrected before meaningful test execution.

## 2. The 20 original failures

| File | Cases | Classification and repair |
| --- | ---: | --- |
| test_local_live_price_guard.py | 5 | A: raw fake HTTP had no durable owner/consent, policy or PG ledger. Real admission now reaches both requests and preserves zero-price/no-provider-fallback assertions across response-format repair. |
| test_local_live_recovery.py | 1 | A: denied before the timeout handler. A fake ReadTimeout now checks the actual HTTP timeout extension; an outer deadline includes PG overhead and still bounds the operation. |
| test_phase2_operations.py | 7 | A for all seven. Three null-usage cases also had C: their unrelated returned model ID conflicted with identity/settlement policy. They now echo the requested model. Connection reuse, repairs, invalid content, null usage, reasoning options and total-deadline assertions remain. |
| test_phase5.py | 2 | A: no admission setup. Both 429/503 paths retain two initial attempts and zero new requests during provider suppression. |
| test_stage4_quality.py | 5 | A for all five. The usage-reporting case also had C: known usage without a matching returned model cannot settle. The fixture now echoes the requested ID while retaining exact reported usage. Five-request smoke ceiling, first-429 stop, one-attempt timeout, accounting cascade/privacy checks remain. |

A = outdated fixture; B = backend regression; C = security/accounting policy mismatch; D = unsupported behavior. None of the original 20 requires weakening production policy or restoring unmetered development calls. All have primary A causes; four also have C fixture conflicts. No original failure was classified as B or D after the corrected durable setup reached the fake HTTP boundary.

`tests/metered_transport.py` uses an explicitly guarded existing disposable PG endpoint (`recovery_disposable`, localhost port 18094 or 18098), fresh retained schemas, consenting synthetic users, current configured model IDs, certified **mock-only** zero-price policies and the real `owned_adapter`, reserve/dispatch/finalize path. It asserts `_unmetered_test` is false. The adapter factory accepts only MockTransport. There are no real provider requests and no admission/accounting monkeypatches; only the ledger SessionLocal points to disposable PG.

After every affected test, assertions reconcile ledger request/token/money totals with durable reservations, preserve full unknown holds and reject abandoned dispatched/reserved states. The compact schema contains only the six real tables needed by admission; application orchestration separately runs on full PG schemas. These synthetic certified bounds are test fixtures, not provider certification evidence.

Deadline fixtures were adjusted to include durable PG overhead instead of requiring admission, network simulation, retries and settlement inside 15–40 milliseconds. The configured 5ms HTTP timeout is still checked directly. The slow-retry test still makes exactly one HTTP attempt before the shared deadline; smoke timeout still permits one attempt only.

Per-case classification is retained in `failure-classification.json`.

## 3. Integrated offline workflow

`tests/test_repair_phase3a.py` drives real application operations and LangGraph dispatch through fake deterministic adapters:

Confirmed synthetic resume/project → Profile → initial Planner blueprint → initial Interviewer → answer operation → Evaluator → deterministic action → adaptive Interviewer → Report attempt/final report → deterministic learning plan.

Seven end-to-end cases cover complete evidence, partial evidence, explicit misconception, missing evidence, ambiguous evidence, rejected question/fallback and evidence-validation retry exhaustion. They assert idempotent operation IDs/no new fake requests, frozen rubric/objective/question/answer snapshots, no aggregate for incomplete/unavailable evidence, saved report/plan reload equality, unchanged report facts after planning, no unsupported remediation/gap promotion, Atlas project context and previous-answer continuity. Rejected questions stay explicitly labeled standard fallback. The retry-exhaustion case performs exactly two authored Evaluator attempts, rejects the fabricated quotation and exposes the evidence-rejection warning.

The Report attempt in this new workflow uses the existing OperationalAgents free-form report fixture, so candidate narrative may safely fall back; this is not claimed as acceptance of arbitrary Report output. The separate existing `test_valid_extractive_report_is_accepted_once` passes in the complete backend suite and verifies grounded model Report acceptance/reload without repeat work. Existing dynamic question, project-grounding, fabricated-claim, rubric disclosure, novelty and deterministic fallback regressions also pass.

Profile, initial Planner, Interviewer, Evaluator and Report are the five logical model-request roles. Profile can be cached; the initial Planner runs once per session. Adaptive next-action/objective selection, validation, weighted aggregation/mastery, stopping, persistence and learning-plan generation remain deterministic. A normal answer turn does not require five hosted calls. Fake adapter request counts are orchestration evidence, not hosted traffic or semantic quality measurements.

## 4. PostgreSQL

Only existing disposable databases were written. The normal candidate database was queried solely for read-only aggregate budget availability. No test schema/database was dropped.

- Initial combined PG run: **72 passed / 1 setup error**. The error was PostgreSQL `DiskFull` while creating a fresh test table; the pre-existing 384MiB tmpfs test container then stopped. No reset/restart was attempted.
- The one storage-blocked workflow case passed on another existing disposable instance: **1 passed**.
- After the shutdown repair, final affected lifecycle suite: **19 passed**.
- Final repaired Evaluator/workflow/ownership/idempotency/concurrent admission suite: **27 passed**.

Thus all 73 cases selected in the initial PG batch have passing execution evidence across runs. There is **no claim of one uninterrupted green 73-test PG run**. Final affected reruns use the final repaired source. Artifacts: `postgres*.txt/xml`.

Migration verification upgraded a fresh empty synthetic schema to **0021_inference_slot_releases**. Tests cover concurrent last-request admission, duplicate reservation/dispatch, settlement/idempotent finalization, unknown liability retention, cancellation during reserve/dispatch/finalize, recovery fencing, operation ownership/leases, simultaneous identical answers, competing identities, no duplicate scoring and repaired evaluation persistence. Existing unknown reservations were never reconciled or refunded.

## 5. Frontend and warnings

All **103 tests in 21 files** pass. TypeScript, ESLint and a Vite production build pass. The build output is `verification/repair-phase3a/frontend-build`, deliberately outside the served `frontend/dist`.

A real warning defect was repaired locally in application/interviews.py: provider model/output failures now identify provider unavailability, budget-policy denials identify admission, and rejected Evaluator evidence is distinguished from accepted incomplete evidence. A content-free failure code is stored inside the existing encrypted provenance metadata; no new column or migration was added. Accepted incomplete evidence still states that no gap was inferred. Objective rejection still identifies the saved offline question as not a validated AI follow-up. Legacy unavailable evaluations without this provenance keep their safe generic message.

Server tests and frontend rendering tests cover the five requested categories. Existing LiveInterview uses generation_state=standard_fallback for the explicit offline-choice gate, and GenerationNotice states that offline questions are not validated AI follow-ups. No styling or live build changed.

## 6. Runtime provenance

Read-only Docker inventory, process command, image/mounted source hashes and served web hashes are retained in `runtime-*` and `frontend-provenance.json`.

- localhost:5174 serves a read-only bind mount of this checkout's frontend/dist. Served JS `index-6oZCPvlY.js` and CSS `index-Gf41opJF.css` match both the host dist and the separate current-source build byte-for-byte. Before/after served hashes agree.
- API container image: b379e9cad98dd257da799742763cad7d588dd523c8ccc2d06ab3d9809e05e2da. The process started **2026-10-20 18:16:25 UTC**, one worker, no reload. The repaired source files have later modification times. Image-installed source hashes also differ from the mounted checkout.
- Uvicorn uses `--app-dir backend`; a plain docker-exec Python import resolves image-installed modules, so that import alone is not evidence of the running API's loaded code. Both import paths were examined separately. No in-process attachment or reload was attempted.

Treat the API as **stale/not verified to contain Phase 1/2/3A repairs**. Current source on a mounted filesystem does not hot-update already imported functions. Exact loaded bytecode identity cannot be established from these non-invasive checks. Restart/replacement is separately approval-gated. The renderer is current; new backend warning behavior is not claimed live.

## 7. Genuine repairs and remaining critical limits

A second real defect surfaced during verification: graph timeout can return while an adapter is still completing ledger/journal cleanup. Old close() stopped the event loop immediately, producing a coroutine/ContextVar cleanup exception. The bounded local repair tracks active invocations and awaits them before closing the HTTP client/stopping the loop. It does not cancel committing ledger work, modify accounting rules, change inference limits or accept late payloads. Existing five-second close wait remains; slow cleanup can still raise rather than certify graceful shutdown. The final full log has no cleanup exception and all 19 PG lifecycle tests pass.

The ten-case authored adversarial set in `semantic-decisions.json` distinguishes structure from technical truth. Known unresolved outcomes remain:

1. A mechanism quotation assigned to the verification criterion passes exact-span/schema checks despite lacking verification evidence.
2. A technically correct exact quotation can be assigned a low contradicted score and still pass structural checks.
3. A deliberately keyword-stuffed question about naming restaurant dishes passes the ML comparison validator.
4. Relevant extreme class imbalance expressed in words can fail the selected edge-case scenario check.

No semantic engine, calibration claim or independent expert labels were added. These are known false-decision examples, not measured population error rates. Keep the presentation bounded: explain abstention/source checks and show limitations. Technical judgments need separate human review and later focused semantic work. Do not promote heuristic/scoring reliability from a green suite.

## 8. Live smoke proposal — not run

See `verification/repair-phase3a/LIVE_SMOKE_PROPOSAL.md` for the exact separate approval text and stop policy.

Current read-only balance: **932,381 tokens / 7 requests available**, with **1,029,000 tokens** still held for two old unknown outcomes. Configured exact model: dots-studio/dots-3-note-preview:free for both proposed requests. Policy input cap 512000/output cap 2500/rates and fee zero, certified flag true; source policy hash matches ledger. Independent provider bound certification was not refreshed.

Proposal: at most one Evaluator request (1800 output, 15s) and one Interviewer request (300 output, 10s), zero retries/repair requests, 45 seconds overall, sequential, existing real admission. Conservative cumulative reservation is **1,026,100 tokens**, exceeding current availability by **93,719**. The first request fits; the second is conditional on known first settlement and sufficient fresh allowance. Stop on first unknown/rejection/rate limit/admission denial. Maximum one new unknown hold, **513,800 tokens**, under this policy. No reset, reconciliation, policy change or real interview is proposed.

## 9. October 23 presentation verdict

**GO for a clearly labeled offline demonstration and source-backed engineering results. NO-GO for presenting localhost:5174 as the repaired live AI pipeline or claiming semantic Evaluator reliability.** The running API needs separately approved refresh/verification; provider compatibility remains untested; known semantic false decisions remain. A guaranteed two-request live smoke is not fully funded at current worst-case reservations. This phase ends here.
