# Answer adaptation repair: evidence and handoff

Implemented and loaded into the actual local application, 20 October 2026.
See [diagnosis and behavior report](../../ANSWER_ADAPTATION_REPAIR.md).

## Runtime and preservation

`interviewforge-local-live-api-repaired` restarted once under explicit user approval
at `2026-10-20T18:16:25.86040129Z`; PID 19009 at verification. One worker, same
container, database, environment, model IDs, financial caps and concurrency.
The existing follow-up flag now defaults on; no environment override is present.
Explicit `false` remains supported and tested. No migration or retained record
edits were performed.

- `runtime-before.json`: metadata-only provenance of exact Q1–Q4, linked calls,
  operation IDs, evaluation span status, selection and planner actions. Initial
  flag false; counters 15 requests / 1,055,763 tokens / zero microUSD.
- `preservation-before.json`: immediately pre-restart read-only 43-table hashes.
- `runtime-after.json`: all 43 tables identical, unchanged environment, exact
  mounted source hashes, flag enabled, healthy/ready API. Budget/AgentCall rows unchanged.
- `live-http.json`: actual localhost:5174 HTTP 200; rebuilt JS includes offline
  choice; protected endpoints reject unauthenticated access. Q1–Q4 hashes still
  match the initial snapshot.

Read-only subprocess diagnostics prepend `/app/backend`, matching Uvicorn's
`--app-dir backend`. A plain `docker exec python` without that path resolves an
older installed package and is not evidence of the API's actual imported source.

## Verification actually executed

- New adaptive integration cases: **16 passed**. Correct, wrong, partial, vague,
  contradictory and unavailable evaluations; three active roles; target persistence;
  timeout; idempotency; novelty; bounded clarifications; targeting explicitly off.
- Focused existing/new compatibility run before the final extra cases:
  **67 passed**, including mathematical checkpoint, objective and wording tests.
- Full backend: **526 passed, one failed**, two existing deprecation warnings,
  329.84 seconds. `backend.txt` retains this actual result. The sole failure was
  an older exact-key assertion excluding the now-enabled encrypted
  `criterion_target`. It was updated to require that metadata and to assert it
  contains neither the candidate answer nor a score.
- Complete affected privacy/trust/grounding suite rerun: **50 passed**, 23.20 seconds
  (`trust-recheck.txt`). The full suite was not rerun redundantly after this
  test-only correction. No unresolved failure remains.
- Full frontend: **98 passed**, 21 files. New tests verify explicit choice per
  question, account separation, reload, pause action and unavailable-evaluation
  disclosure. Lint, TypeScript and production build passed (`frontend-lint.txt`,
  `frontend-types.txt`, `frontend-build.txt`).
- Browser on isolated HTTP host: **eight checks passed** at 1440 and 390 pixels,
  no page errors/failed requests. Explicit choice, persisted pause/resume, draft
  reload and renewed gate for the next fallback. Hosted consent disabled;
  temporary SQLite and explicit fake agents. Results/screenshots: `browser/`.
  The temporary host was stopped afterward.
- Ruff lint/format and mypy for all 100 application modules passed. Scoped diff
  whitespace check passed. No public API shape or generated contract changed.

Initial test launch encountered Windows sandbox socket-pair restrictions; it was
stopped and isolated tests rerun with local socket permission. Early fixture keys
shorter than the API's eight-character minimum were corrected. Neither was an
application defect or hosted execution result.

## Reproduce safely

Use installed `.venv-checkpoint/Scripts/python.exe` from the repository root.
Set `PYTHONPATH=backend;.`, environment `test`, a disposable SQLite URL under
`build/`, the public synthetic Fernet key from `tests/conftest.py`, a synthetic
session secret, empty OpenRouter key, and `LANGCHAIN_TRACING_V2=false`,
`LANGSMITH_TRACING=false`. Never use retained DB credentials for tests.

```powershell
.venv-checkpoint/Scripts/python.exe -m pytest tests/test_answer_adaptation_repair.py -q --basetemp=build/adaptive-targeted-new -o cache_dir=build/adaptive-cache-new
.venv-checkpoint/Scripts/python.exe -m pytest -q --basetemp=build/adaptive-full-new -o cache_dir=build/adaptive-cache-new
.venv-checkpoint/Scripts/python.exe -m pytest tests/test_phase2_trust.py -q --basetemp=build/adaptive-trust-new -o cache_dir=build/adaptive-cache-new
.venv-checkpoint/Scripts/python.exe scripts/demo_answer_adaptation.py
.venv-checkpoint/Scripts/python.exe -m ruff check backend/app
.venv-checkpoint/Scripts/python.exe -m ruff format --check backend/app
.venv-checkpoint/Scripts/python.exe -m mypy
```

From `frontend/`: `npm test -- --run`, `npm run lint`,
`npx --no-install tsc --noEmit`, `npm run build`. Refresh the already-open page
to load the rebuilt dist.

For controlled browser replay, start `scripts/serve_stage6_browser.py` using the
verified Python runtime, then `node frontend/scripts/verify-answer-adaptation.mjs`.
It creates temporary synthetic data on 18081 with fake agents. Stop only that
test host afterward. No provider requests are part of this replay.

`answer-examples.json` and `demo-console.txt` contain concrete synthetic ML inputs
and resulting questions. Evaluations and Interviewer outputs are scripted to
isolate application decisions, not independent semantic labels or real AI results.

Do not rerun `restart_adaptive_repair.py`: it records the single approved restart
and refuses repetition. Preserve the initial diagnostic snapshot rather than
overwriting it by rerunning `inspect_adaptive_turns.py` after this handoff.

## Files in this repair

Runtime: `backend/app/application/interviews.py`, `backend/app/assessment/objectives.py`,
`backend/app/agents/services.py`, `backend/app/interviews/fallbacks.py`,
`backend/app/config.py`, `.env.example`, `frontend/src/LiveInterview.tsx`,
`frontend/src/GenerationNotice.tsx`.

Tests: new `tests/test_answer_adaptation_repair.py` and
`frontend/src/OfflineInterviewChoice.test.tsx`; adjusted existing
`tests/test_dynamic_interviews.py`, `tests/test_objectives_revision.py`,
`tests/test_math_upgrade.py`, `tests/test_phase2_trust.py` for new defaults,
warnings and permitted encrypted targeting metadata. Privacy assertions retained.

New evidence tools: `scripts/inspect_adaptive_turns.py`,
`scripts/demo_answer_adaptation.py`, `scripts/restart_adaptive_repair.py`,
`frontend/scripts/verify-answer-adaptation.mjs`. All unrelated dirty work retained;
no commit/reset/deployment or dependency installation occurred.

## Remaining verification boundary

Saved records establish prior OpenRouter HTTP 200 responses and an accepted Q2.
New hosted requests during this repair: **zero**. Real follow-up usefulness,
new rejection rate, Evaluator semantic correctness and a new real interview
trajectory remain unverified pending separate approval. Missing rejected raw
wording prevents determining whether historical lexical rejections were false positives.
