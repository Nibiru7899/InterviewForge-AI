# Phase 1 — F01 progress integrity and F05 route/session identity

Verified locally on 13 October 2026. This phase implements **only F01 and F05** from `INTERVIEWFORGE_POLISH_AUDIT.md`. It does not certify the other audit findings or production readiness.

## Scope and preservation

Git status was inspected before editing. The working tree already contained 44 tracked modified files and substantial untracked work; those changes were preserved. The changes attributable to this phase are:

| File | Phase-specific change |
|---|---|
| `backend/app/application/reports.py` | Supported-evidence admission guard in `_merge_memory` only. |
| `frontend/src/App.tsx` | URL-owned session loading, navigation epochs, guarded actions, cleared/loading/error context and retry. |
| `frontend/src/api.ts` | Client for the existing owned session-detail endpoint; ignore an old token's 401 after a different token becomes active. |
| `tests/test_phase1_progress.py` | 14 isolated progress regressions. |
| `frontend/src/Navigation.test.tsx` | 11 offline navigation, identity, recovery and asynchronous-response regressions. |
| `docs/PHASE1_F01_F05_VERIFICATION.md` | This verification record. |
| `docs/verification/phase1-back-atlas.png` | Synthetic browser evidence of the original Back-navigation reproduction after repair. |

No routes, response schemas, migrations, model IDs, scoring formulas or unrelated styles were changed. OpenAPI regeneration was unnecessary: the new frontend client uses an existing API and generated `SessionResponse` type. No commit, push, deployment or Git reset was performed. No hosted inference ran. The normal candidate database was not used, migrated or mutated.

## F01 — exact cause and repair

The report facts correctly represented an unavailable evaluation as `answered_evaluation_unavailable`, with the neutral session mastery prior of `0.50` and no observed score. However, `_merge_memory` excluded only `not_assessed` and `insufficient_evidence`. It therefore treated that neutral prior as new measured progress:

```text
0.25 × historical 0.90 + 0.75 × neutral prior 0.50 = 0.60
```

It also overwrote the supported historical status and incremented `evidence_sessions`. The defect was in admission to long-term progress memory, not a punitive evaluator or a need to change the assessment formula.

The merge now admits only application-finalized `strong_evidence`, `meets_target` and `improvement_needed` classifications **with a non-null observed score**. Those classifications already depend on the existing evidence/independence/uncertainty rules. Missing evidence, unavailable evaluation, provisional below-target estimates, unresolved contradictions and unknown future statuses cannot create or overwrite memory. A supported label without an observed score is also rejected.

The existing 25/75 merge remains unchanged for admitted evidence. Legitimate weaker new evidence can still reduce a historical summary; the valid-new-evidence regression proves this rather than merely freezing progress. Report creation remains the merge boundary. Existing immutable reports return without merging again.

### Reproductions and regression coverage

Before repair, the initial progress test run had **7 failures and 4 passes**. Timeout, invalid evaluator output and consent-disabled completion each reproduced the exact **0.90 → 0.60** change. Other failures demonstrated creation of unsupported memory for unavailable, provisional, contradictory and unknown statuses. The valid-evidence update test already passed before repair.

After repair, all 14 new cases pass:

- Strong historical memory followed by fake provider timeout: mastery, status, evidence-session count and update timestamp stay unchanged.
- Invalid evaluator criteria: rejected evaluation cannot alter progress.
- Hosted consent disabled: answer retained, unavailable assessment recorded, historical memory preserved.
- Unanswered completion: no new progress evidence.
- Nine non-evaluable inputs: six unsupported statuses plus three supported-looking labels without an observed score neither overwrite an existing memory nor create a new competency memory.
- Valid distinct evaluated answers: supported new evidence updates the existing summary and increments its session count once.
- Repeated report reads: the valid update is not repeated; unavailable reports also remain non-punitive. The failure cases verify saved report-facts and narrative ciphertext remain byte-identical across repeated reads.

No historical candidate scores, memories or reports were backfilled or silently repaired.

## F05 — exact cause and repair

The old `popstate` handler changed only the screen name. The selected session, live payload and report remained in component state. Thus Atlas report → Overview → Backend report → Back → Back restored the Atlas URL while rendering Backend's cached report. Workspace/session requests and action completions also lacked a navigation ownership fence.

The existing history-based router is retained. Navigation now synchronously invalidates the prior navigation epoch and clears session-specific content. A route-scoped loader reads the ID from the URL, obtains owned session metadata, loads that session's report/live state, and checks returned IDs before rendering. Direct links absent from the workspace cache use the existing authenticated session-detail endpoint.

Loaders and session actions capture the navigation epoch, pathname and active token. Late success, failure and processing updates cannot modify a newer route or sign-in. Actions validate that the current URL ID matches the displayed session before sending requests. Beginning, answering, pausing, resuming, finishing, reconnecting, clarification and gap-practice navigation use the bound identity. Loading and retryable error states render without an old report/question underneath.

Workspace loading is separate from route loading, so Back/Forward does not reload the selected resume or overwrite in-memory edits. Existing session-scoped answer drafts and durable operation/idempotency recovery are preserved. Navigating away does not cancel an already accepted backend operation. An old token's delayed 401 cannot expire a newer sign-in.

### Automated regression coverage

All 11 new frontend cases pass:

1. Original Atlas → Overview → Backend → Back → Back reproduction, then Forward and remount/refresh.
2. Late Atlas report cannot replace Backend's newer report.
3. New-session loading/error screens hide the previous report; retry fetches the same URL session successfully.
4. Back restores the correct live question and separate draft; clarification and pause requests target Atlas, not Backend; remount restores the draft.
5. Late live response cannot replace a newer live session.
6. An old answer operation finishing cannot navigate away from or overwrite the newer session/draft.
7. Failed submission preserves the answer; stale loading errors are ignored after leaving their route.
8. A mismatched report payload ID is rejected before display.
9. A delayed old-token 401 does not expire the new token.
10. An owned directly linked session absent from the cached list loads via its detail endpoint.
11. A foreign/missing session rejection shows no previous report and does not fetch its report after the ownership failure.

Existing protected-route/expiry, hidden live data, resume prerequisites, operation recovery, resume drafts and backend ownership tests also passed in the full suites.

## Browser verification — actual isolated application

Used the available browser's Playwright interface through CUA, with a newly created background tab. This was not a mocked browser API demonstration:

- Loopback FastAPI and Vite preview; a separately created temporary SQLite database.
- Synthetic candidate, confirmed synthetic resume, Atlas project report, Backend role report and an active Backend session.
- Hosted key explicitly blank; hosted consent disabled; no LLM or ASR invocation.
- Original report sequence reproduced after repair: the second Back showed Atlas at its project-report URL and **zero Backend Engineer headings**.
- Forward restored Backend at its role-report URL with zero Atlas headings.
- Refresh retained the Backend report identity.
- Live answer draft survived refresh, pause, refresh while paused, and resume, at the same session URL. Server logs confirmed pause/resume operations targeted that active session ID.

Two browser locator attempts required correction/re-observation: a short selector deadline around refresh and an ambiguous Resume button shared with the sidebar. Subsequent DOM/accessibility observations verified the intended state; these were automation issues, not suppressed application failures.

The browser tab and both temporary servers were closed. The fixture helper and disposable databases were removed. Only the synthetic screenshot below remains; it is not candidate data or a scoring-quality result.

![Correct Atlas report after browser Back](verification/phase1-back-atlas.png)

## Final verification results

| Command | Actual result |
|---|---|
| `.venv-checkpoint\Scripts\python.exe -m pytest --basetemp .phase1-verification/final-backend -p no:cacheprovider -q` | **154 passed**, 2 existing dependency/deprecation warnings, 147.61 seconds. |
| `.venv-checkpoint\Scripts\python.exe -m ruff check .` | Passed after the temporary browser helper was removed. |
| `.venv-checkpoint\Scripts\python.exe -m ruff format --check .` | Passed; final check reported 105 files already formatted. |
| `.venv-checkpoint\Scripts\python.exe -m mypy` | Passed; 59 source files. |
| `npm test` | **46 passed** across 8 files after the last frontend change. |
| `npx tsc --noEmit` | Passed. |
| `npm run lint` | Passed. |
| `npm run build` | Passed; TypeScript and Vite production build. |

The first sandboxed backend attempt stalled and was interrupted; a subsequent permitted run executed the offline tests normally. Initial failures above are preserved as red-test evidence, not counted as final passes. A new test line-length issue was corrected. A retry fixture initially reused an already-consumed `Response`; it was corrected to return a fresh response and the entire frontend suite was rerun successfully. Temporary fixture-helper lint failures disappeared when that disposable helper was removed, without changing repository lint configuration.

## Remaining risks and phase boundary

- F01 and F05 original reproductions and regression gates pass. The remaining 15 audit findings are not implemented by this phase.
- Historically corrupted progress is deliberately untouched. Repairing existing candidate history requires a separately approved, evidence-backed procedure.
- Exactly-once memory behavior is verified for report creation followed by repeated reads. This phase does not newly certify concurrent multi-process report creation or PostgreSQL/Docker recovery.
- Browser verification used one local isolated SQLite/API process, not production infrastructure or multiple browsers/devices. Controlled late-response races were verified in automated tests, not by live network fault injection.
- Existing report/scoring classifications and their calibration limitations are unchanged. No human/model-quality, paid-inference or live-provider evaluation occurred.
- The prior migration/ORM differences and other privacy/agent/UI audit findings remain out of scope. No migration validation or schema repair is claimed here.

**Stop at Phase 1. No later audit phase is authorized or started.**
