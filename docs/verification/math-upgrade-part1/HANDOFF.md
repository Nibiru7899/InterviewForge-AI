# Mathematical upgrade Part 1 handoff

20 October 2026. Stop after Part 1. Part 2 and deployment are not authorized by this batch.

Read [the implementation report](../../INTERVIEWFORGE_MATH_UPGRADE_PART1.md),
[frozen fixtures](fixtures.json), [comparison](benchmark.json) and the command manifests here.

## Runtime behavior and rollback

- `INTERVIEWFORGE_MEASUREMENT_SELECTOR_MODE=off` is the default. `shadow` adds internal
  comparison diagnostics and still returns the incumbent objective. There is no live
  D-optimal promotion mode.
- `INTERVIEWFORGE_CRITERION_TARGETED_FOLLOWUPS=false` is the default. Opt-in behavior targets
  a low accepted criterion within existing guarded objectives; unavailable targets fall back.
- Restore both defaults and restart the existing single API process to roll back future
  experimental behavior. Saved question/rubric snapshots, scores, reports and plans remain
  authoritative. No migration or dependency change was made.

## Reproduction

Use the existing `.venv-checkpoint` from the repository root. The ordinary `.venv` is broken.
No package installation is required. The wrapper sets synthetic encryption/signing keys,
`environment=test`, blank hosted credentials and an isolated database URL before imports.
Normal runtime configuration must not be used for synthetic verification.

```powershell
.\.venv-checkpoint\Scripts\python.exe scripts/verify_math_part1.py focused
.\.venv-checkpoint\Scripts\python.exe scripts/verify_math_part1.py postgres
.\.venv-checkpoint\Scripts\python.exe scripts/verify_math_part1.py final
```

The PostgreSQL phase requires the separately owned synthetic container
`interviewforge-math-part1-pg`, loopback port 18090/database `stage8b1_disposable`.
It is backed by tmpfs, limited to one CPU/512 MiB, created with a cached `postgres:16-alpine`
image and no normal data mount. Existing application containers were not modified.
The test container and its synthetic schemas are retained because this batch forbids
destructive cleanup. Stopping it loses its tmpfs data; do not confuse it with any normal
database. No application/API server was launched for this batch.

On this host the sandbox blocks Python's loopback socket pair before TestClient startup.
API/frontend/PG verification used approved sandbox escalation. This is not an application
timeout. There were no new external inference or provider metadata requests.

## Evidence interpretation

- `fixtures.sha256` fixes fixture identity; expectations were not revised after outcomes.
- `benchmark.json` separates identical-state comparisons from eight-question trajectories.
  It contains synthetic design proxies, not real candidate performance or model-quality labels.
- `focused-commands.json`, `postgres-commands.json` and `final-commands.json` give actual
  commands, exit codes, elapsed times and log names. Wall times are host observations.
- Failed verification attempts remain in `initial-final-*`, `focused-initial-*`,
  `postgres-initial-*` and `recheck-initial-*`. The original full wrapper lacked the required
  test environment; a subsequent import required explicit synthetic key isolation.
  These harness failures did not justify changing provider admission or test assertions.
- Repository-wide Ruff checks also found pre-existing historical-copy/unrelated-script issues.
  Active backend/tests/migrations plus new tooling are checked separately without rewriting
  historical evidence or performing unrelated formatting.
- `before.json` captures 460 pre-change source/evidence hashes. Final preservation evidence
  identifies intended modifications and verifies the protected remainder.

## Promotion and remaining work

The D-optimal selector stays shadow-only: the frozen comparison did not meet the 10%
redundancy-reduction target. Criterion targeting stays default-off pending broader independent
quality validation. Structural and numerical tests do not establish technical correctness of
an accepted Evaluator score or calibration of its reliability.

Primary-only vectors cannot distinguish every topic or criterion direction. Do not invent
cross-competency weights to improve the benchmark. Initial matrix-seed scenarios vary
observations around neutral skill priors; they are bounded design experiments rather than
reconstructed production-session replays. Fresh API tests separately cover the actual
accepted-evidence/targeting/persistence path.

Part 2 requires separate authorization and must begin from actual Part 1 evidence, including
the failed promotion gate. Independent semantic review, provider billing certification and
production operational gates remain unresolved. No hosted cost saving, Bayesian confidence,
learning gain, production readiness or aggregate quality score is certified.

Final measured verification and preservation results are appended to the implementation
report; inspect command exit codes before reusing any completion statement.


## Final status

Corrected full backend:486 passed; frontend:95 passed; disposable PostgreSQL:52 passed.
Active-source static/types/build/contracts and both deterministic benchmark commands passed.
Frozen redundancy reduction:0%; no selector promotion. See `results.json` for measured timings
and `preservation.json` for starting-tree hashes. Initial failures and whole-repository
static limitations are retained and explained in the report. Both flags remain off.
