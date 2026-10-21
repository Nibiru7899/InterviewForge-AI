# Final local repair handoff

The actual retained local repair is complete; see
[the status report](../../LOCAL_FINAL_REPAIR.md). No hosted request was executed.
Do not rerun maintenance scripts against the already repaired application.
Do not start the preserved old API or release further unknown liabilities.

## Evidence

- `backup.json`: encrypted backup, successful full restore, 41 tables / 1,079 rows.
- `migration-trial.json`, `migration-trial.txt`: restored-copy compatibility trial.
- `offline-quarantine.json`: actual stopped API PID 0, required 900 seconds.
- `approved-preview.json`: audited recovery preview/fingerprint.
- `migration-applied.txt`, `recovery-applied.json`: retained migration and exactly
  two releases, counters/reservations unchanged, 40 original data tables unchanged.
- `restarted-api.json`: correct API identity, original upstream IP, all-five-agent
  readiness and schema compatibility. Availability explicitly unverified.
- `live-verification.json`: actual localhost:5174 smoke and all-five-agent admission
  probes, rolled back without dispatch; original hashes and counters unchanged.
- `live-browser-shell.json`: actual retained frontend login shell check.
- `backend.txt`: 511 passed, two deprecation warnings.
- `postgresql.txt`: 46 passed against isolated synthetic database on port 18098.
- `frontend.txt`, `frontend-lint.txt`, `frontend-types.txt`, `frontend-build.txt`:
  95 passed; lint/types/build exit zero. Empty types log is normal success.
- `controlled-http-workflow.json`: seven actual HTTP controlled workflow checks.
- `browser/results.json`: 27 controlled UI checks, errors/failed requests empty.
- `learning-browser.txt` and `../stage6/browser/local-final-repair/results.json`:
  12 controlled learning browser checks, no errors.

All controlled workflow data and screenshots are synthetic. Fake agents on 18081
are never evidence of real hosted AI. The actual retained API uses the real adapter.
Private backup/configuration/token artifacts remain in ignored
`build/local-live/repair-0021/`; preserve them and the original encryption key.

## Reproducible checks

Use the installed `.venv-checkpoint` runtime; the other `.venv` is not the verified
runtime. Run backend tests in a fresh shell with test settings and a disposable
SQLite URL, empty OpenRouter key and tracing disabled. Never point tests at 18095
or `interviewforge_local`.

```powershell
$env:PYTHONPATH = 'backend;.'
$env:INTERVIEWFORGE_ENVIRONMENT = 'test'
$env:INTERVIEWFORGE_DATABASE_URL = 'sqlite:///./build/local-final-isolated-bootstrap.db'
$env:INTERVIEWFORGE_OPENROUTER_API_KEY = ''
$env:INTERVIEWFORGE_FERNET_KEY = 'lQbDbjIkdiHnODFTe3xfz_WKKlI70OhUo8s1y5v5eWU='
$env:INTERVIEWFORGE_SESSION_SECRET = 'isolated-final-verification-only'
$env:LANGCHAIN_TRACING_V2 = 'false'
$env:LANGSMITH_TRACING = 'false'
.venv-checkpoint/Scripts/python.exe -m pytest -q
.venv-checkpoint/Scripts/python.exe -m ruff check backend/app scripts/backup_local_repair.py scripts/apply_local_repair.py scripts/restart_local_repair.py scripts/verify_repaired_local.py scripts/verify_final_http.py scripts/inference_recovery_pg
.venv-checkpoint/Scripts/python.exe -m ruff format --check backend/app scripts/backup_local_repair.py scripts/apply_local_repair.py scripts/restart_local_repair.py scripts/verify_repaired_local.py scripts/verify_final_http.py scripts/inference_recovery_pg
.venv-checkpoint/Scripts/python.exe -m mypy
.venv-checkpoint/Scripts/python.exe -m mypy scripts/inference_status.py scripts/recover_inference_slots.py
```

For PostgreSQL, use a separate shell with the same synthetic settings plus
`RECOVERY_DISPOSABLE=approved-synthetic-only` and a credentialed URL targeting
database `recovery_disposable` on explicitly isolated localhost port 18098.
The fixture creates unique disposable schemas and retains them as evidence.
Do not copy retained database credentials into public command output.

```powershell
.venv-checkpoint/Scripts/python.exe -m pytest scripts/inference_recovery_pg -q
cd frontend
npm test -- --run
npm run lint
npx --no-install tsc --noEmit
npm run build
```

For controlled HTTP/browser replay, run `python scripts/serve_stage6_browser.py`
with the verified Python runtime; it creates a temporary SQLite database and
explicit fake adapters on 18081. In another shell run
`python scripts/verify_final_http.py`, then
`node frontend/scripts/verify-local-final.mjs` and
`node frontend/scripts/verify-stage6.mjs local-final-repair`.
The browser scripts use the installed bundled Playwright and Chrome; no download
or installation is required. Stop only this temporary test host afterward.

The historical maintenance invocation sequence was backup/restore verification,
stop/PID verification, full offline quarantine, restored-copy migration trial,
guarded retained migration/recovery, then guarded API restart. The scripts enforce
specific evidence and state; this sequence is recorded for audit, not permission
to perform additional retained maintenance or restore over current data.

The next external action requires separate explicit hosted-inference approval.
Keep existing caps, concurrency, unknown liabilities and release limit intact.
