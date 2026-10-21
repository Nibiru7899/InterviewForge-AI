# Resumed inference lifecycle verification

Implementation: [INFERENCE_LIFECYCLE_FIX.md](../../INFERENCE_LIFECYCLE_FIX.md).
Previous offline recovery preview remains historical; no live release has been applied.

Evidence files:

- `backend-full.txt`: interrupted batch's 510 passed / 1 outdated migration-head assertion.
- `backend-full-resumed.txt`: 511 passed / 2 existing deprecation warnings on the first resumed run.
- `backend-final.txt`: **511 passed, 2 existing deprecation warnings, 292.59 seconds** against
  the final application-source manifest.
- `postgresql.txt`: first expanded run, 40 passed / 2 mistimed injection tests.
- `races-resumed.txt`: 15 phase-controlled lifecycle tests passed.
- `postgresql-resumed.txt`: 42 passed / 1 old 80 ms timeout test expired before dispatch.
- `postgresql-final.txt`: 43 passed after fault injection was tied to actual transport entry.
- `postgresql-proof.txt`: **46 passed in 24.44 seconds**, full suite plus legacy race
  reproductions and corrected counterparts.
- `frontend-resumed.txt`: 95 passed; `frontend-lint-resumed.txt` and
  `frontend-build-resumed.txt`: passed. No frontend source changes or deployment.
- `source-manifest.json`: SHA-256 hashes of final application/migration/operator files used
  by the final backend run. Tests added afterward do not change application hashes.

Final review: manifest drift zero; scoped `git diff --check` clean (only Git's informational
LF-to-CRLF warning on database.py). Ruff lint/format passed across 108 Python files;
mypy passed all 100 application modules and both operator CLIs. No unresolved test failures
remain in the final executions. Earlier failures above remain recorded, not removed.

All PostgreSQL executions use fresh schemas in synthetic `recovery_disposable`, never the
live candidate database. Final instance: `interviewforge-inference-lifecycle-final-pg`,
localhost:18094, owned label `interviewforge.scope=inference-lifecycle-synthetic`, tmpfs
384 MiB. Earlier instances/schemas are retained, not deleted. Check free space before reruns.

Reproduction, using installed `.venv-checkpoint` only:

```powershell
$env:PYTHONPATH='backend;.'
$env:RECOVERY_DISPOSABLE='approved-synthetic-only'
$env:INTERVIEWFORGE_DATABASE_URL='postgresql+psycopg://recovery_synthetic:recovery-synthetic-only@127.0.0.1:18094/recovery_disposable'
.\.venv-checkpoint\Scripts\python.exe -m pytest scripts/inference_recovery_pg -q -p no:cacheprovider --basetemp=build/inference-pg-rerun
```

For the complete backend suite, use test environment, synthetic secrets and disposable
SQLite bootstrap before invocation (not the PostgreSQL URL above):

```powershell
$env:INTERVIEWFORGE_ENVIRONMENT='test'
$env:INTERVIEWFORGE_FERNET_KEY='lQbDbjIkdiHnODFTe3xfz_WKKlI70OhUo8s1y5v5eWU='
$env:INTERVIEWFORGE_SESSION_SECRET='offline-synthetic-only-secret'
$env:INTERVIEWFORGE_DATABASE_URL='sqlite:///./build/inference-lifecycle-bootstrap.db'
.\.venv-checkpoint\Scripts\python.exe -m pytest -q -p no:cacheprovider --basetemp=build/inference-backend-rerun
```

From frontend: `npm test -- --reporter=dot`, `npm run lint`, `npm run build` using already
installed packages. From repository: `python -m ruff check backend/app` and changed scripts,
`python -m ruff format --check backend/app` and changed scripts, `python -m mypy`, and
`python -m mypy scripts/inference_status.py scripts/recover_inference_slots.py` all passed.
No dependency installation or hosted request is needed. Windows asyncio tests require local
socket-pair permission outside the sandbox; their transports are still explicit fake providers.

Review boundaries: no scoring/rubric, five-agent ownership, candidate UI, model configuration,
budget-cap or retained-record change. Existing unrelated dirty-tree changes are preserved;
the repository's full diff against HEAD contains earlier work and is not this repair alone.
This resumed batch did not access the live database, restart services, release slots or run
migrations against retained data. Approval requirements and residual limits are in the report.
