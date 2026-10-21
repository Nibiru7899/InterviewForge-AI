# Timeout recovery handoff — stop before live application

Read [implementation and approval report](../../INFERENCE_TIMEOUT_RECOVERY.md).

Live API remains `interviewforge-local-live-api-repaired`, started
2026-10-20T08:56:32.043863797Z. Nginx 5174 still proxies to `backend-live-repaired:8000`.
Live migration remains 0020, with both unknown holds unchanged. The new 0021 audit table
has only been exercised in synthetic databases. No normal candidate content was accessed.

Verification:

- Focused existing backend regressions: **44 passed**, one existing LangGraph deprecation
  warning. See `backend.txt`.
- Final synthetic PostgreSQL results: **27 passed**, see `postgresql.txt`; includes full migration from
  empty schema, normal/invalid output accounting, cancellation, crash/restart, repeated
  recovery, live invocation fencing, release/admission races, retained token/cost liabilities,
  mismatched model/policy, input/output bounds, offline quarantine and exact live-shaped counters.
- Ruff lint/format and mypy: commands below. No frontend changes or frontend rebuild required.
  Final checks passed: 11 edited Python files formatted/linted, all 100 application modules
  type checked, and the maintenance CLI independently type checked.
- Live dry run: `live-dry-run.json`, transaction read-only. No maintenance apply performed.
- Preserved infrastructure failure: `postgresql-capacity-failure.txt`. Original disposable
  recovery PostgreSQL on 18091 filled from retained schemas; final clean instance is
  `interviewforge-timeout-recovery-final-pg`, port 18092, database `recovery_disposable`.

Reproduce focused backend checks in the existing `.venv-checkpoint` environment, with
`INTERVIEWFORGE_ENVIRONMENT=test`, synthetic Fernet/session secrets, and a disposable SQLite
bootstrap URL. No credentials or dependencies need to be installed:

```powershell
.\.venv-checkpoint\Scripts\python.exe -m pytest tests/test_local_live_recovery.py tests/test_local_live_price_guard.py tests/test_phase5.py -q -p no:cacheprovider --basetemp=build/recovery-backend-rerun
```

Reproduce PostgreSQL checks only with the isolated synthetic connection to port 18092:

```powershell
$env:PYTHONPATH='backend;.'
$env:RECOVERY_DISPOSABLE='approved-synthetic-only'
$env:INTERVIEWFORGE_DATABASE_URL='postgresql+psycopg://recovery_synthetic:recovery-synthetic-only@127.0.0.1:18092/recovery_disposable'
.\.venv-checkpoint\Scripts\python.exe -m pytest scripts/inference_recovery_pg -q -p no:cacheprovider --basetemp=build/recovery-pg-rerun
```

Check tmpfs free space first: every test retains its schema. Do not run this against the
normal candidate database or delete schemas to make room without a separate decision.

```powershell
.\.venv-checkpoint\Scripts\python.exe -m mypy
.\.venv-checkpoint\Scripts\python.exe -m mypy scripts/recover_inference_slots.py
.\.venv-checkpoint\Scripts\python.exe -m ruff check backend/app/agents/budget.py backend/app/agents/recovery.py backend/app/agents/openrouter.py backend/app/config.py backend/app/infrastructure/models.py backend/app/main.py scripts/recover_inference_slots.py scripts/inference_recovery_pg migrations/versions/0021_inference_slot_releases.py
```

Dry-run command, using the existing authorized runtime environment and `PYTHONPATH=backend`:

```powershell
python scripts/recover_inference_slots.py 344b2364-f609-4a20-aac2-36ff7bfb8114 7ba79142-4e9f-491f-a7fb-71652c9fc46c
```

Apply is **not authorized yet**. After the report's exact approval, additive migration and
verified offline quarantine, the same command additionally requires:

```text
--apply
--expected-fingerprint dbb6f393e37b748798401826205a9be591f96fddfce93228e5c720a3ebf6cf2a
--approval-reference <recorded-approval-id>
--acknowledge-api-stopped
--api-stopped-at <actual-timezone-aware-UTC-stop-timestamp>
```

Do not invent a stop timestamp or treat elapsed dispatch age as an offline acknowledgement.
If the preview changed, obtain a new reviewed fingerprint. The financial policy hash remains
unchanged with empty request-bound configuration. Any real token-bound certificate and any
subsequent hosted request require separate evidence/approval. Independent model quality,
provider billing certification and production release gates remain unresolved.
