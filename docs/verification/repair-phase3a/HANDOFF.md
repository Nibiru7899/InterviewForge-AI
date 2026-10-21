# Phase 3A handoff

STOP: no inference, restart/replacement, policy change or further phase is authorized.

Read [the report](../../INTERVIEWFORGE_REPAIR_PHASE3A.md) and [the unexecuted smoke proposal](LIVE_SMOKE_PROPOSAL.md).

Final backend: 660 passed, 0 failed, 0 skipped. Frontend: 103 passed. Final affected PostgreSQL runs: 27 pipeline + 19 lifecycle passed. Earlier combined PG batch: 72 passed / one storage setup error; the missing case then passed separately. Migration head 0021 verified on a fresh synthetic schema. No single green 73-case PG run is claimed.

Runtime code changes in this phase:
- application/interviews.py: distinct generation admission/provider/evidence/incomplete warnings; content-free failure code in existing encrypted provenance.
- agents/openrouter.py: drain active invocation cleanup before closing the HTTP client/event loop.

Other changes are test fixtures, tests and verification/report artifacts. Preserve unrelated dirty working-tree files and all historical records.

The normal application remains running unchanged as a process. Its API predates repaired source, uses one worker and no reload; do not claim the repairs are live. Served frontend JS/CSS match the isolated current-source build. Never build into frontend/dist while it is served by the live bind mount without separate approval.

The existing disposable port 18098 instance exhausted its tmpfs and stopped during verification. It was not reset/restarted and its old schemas were not deleted. Other existing disposable instances supplied final checks. No new container/database infrastructure was created. The compact transport fixture avoids creating unrelated application tables.

Reproduction (PowerShell, repository root; existing healthy disposable port 18094 required):

```powershell
$env:INTERVIEWFORGE_DATABASE_URL='sqlite://'
$env:INTERVIEWFORGE_OPENROUTER_API_KEY=''
$env:INTERVIEWFORGE_TEST_BUDGET_DATABASE_URL='postgresql+psycopg://recovery_synthetic:recovery-synthetic-only@127.0.0.1:18094/recovery_disposable'
$env:RECOVERY_DISPOSABLE='approved-synthetic-only'
# Use a new workspace-local basetemp with an existing parent.
.\.venv-checkpoint\Scripts\python.exe -m pytest tests -q -p no:cacheprovider --basetemp .scratch/phase3a-reproduction
```

The transport fixture fails closed when the explicit disposable DB environment is absent; it never falls back to unmetered mode or SQLite accounting. Watch existing disposable storage before any new run; schemas are retained. Do not reset/wipe to make room.

For dedicated PG scripts, use an existing guarded recovery_disposable instance on one of the allowed test ports, set INTERVIEWFORGE_DATABASE_URL accordingly, RECOVERY_DISPOSABLE=approved-synthetic-only, PYTHONPATH=backend;tests, and synthetic encryption/session keys. Run scripts/repair_phase3a_pg and scripts/inference_recovery_pg/test_lifecycle.py separately. Do not point these at normal port 18095.

Known unresolved semantic cases and the exact conditional two-request smoke approval are in the report/proposal. Current read-only balance permits the first request; guaranteed worst-case funding for both is short by 93,719 tokens. No inference or ledger adjustment was performed.
