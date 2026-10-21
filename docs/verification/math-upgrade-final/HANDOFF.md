# Mathematical upgrade final handoff

20 October 2026. Authorized Part 2 batch only. Stop after verification/reporting; no Stage 8C,
deployment, hosted inference or automatic additional development.

Read [the final engineering report](../../INTERVIEWFORGE_MATH_UPGRADE_FINAL.md),
[human evaluation protocol](HUMAN_EVALUATION.md), `benchmark.json`, `human-results.json`,
command manifests and the final preservation certificate in this directory.

## Defaults and authority

```text
INTERVIEWFORGE_MEASUREMENT_SELECTOR_MODE=off
INTERVIEWFORGE_CRITERION_TARGETED_FOLLOWUPS=false
INTERVIEWFORGE_ASSESSMENT_SHADOW_MODE=off
```

- D-optimal selection remains shadow-only; Part 1's 18 changed choices all tied on gain.
  Its 0% redundancy reduction and unchanged coverage/rank remain the accepted outcome.
- Criterion targeting remains opt-in. Assessment shadow cannot alter candidate scores,
  uncertainty, classification, reports, objective selection or learning evidence.
- The optimizer is an explicit offline comparison, with no publication integration or
  live-enable flag. The incumbent greedy scheduler remains authoritative.
- Exact source identity, finite/nonempty reference checks and content-free provenance
  are active application safeguards. They do not establish technical truth or calibration.
- No schema/API migration or dependency installation occurred. Keep one API process.

Restoring these defaults and restarting the existing API process disables optional runtime
experiments for subsequent requests. Existing question/report/plan snapshots are immutable.

## Verification reproduction

Use `.venv-checkpoint`; the ordinary `.venv` points to a missing executable. The wrapper
sets `environment=test`, synthetic encryption/signing keys, blank provider credentials,
offline model-cache settings and disposable database configuration before imports.

```powershell
.\.venv-checkpoint\Scripts\python.exe scripts/verify_math_final.py focused
.\.venv-checkpoint\Scripts\python.exe scripts/verify_math_final.py postgres
.\.venv-checkpoint\Scripts\python.exe scripts/verify_math_final.py final
```

Local TestClient/asyncio sockets and Docker required approved sandbox escalation on this
host. The PostgreSQL phase reuses `interviewforge-math-part1-pg`, label
`interviewforge.scope=math-part1-synthetic`, loopback port 18090, owned synthetic database
`stage8b1_disposable`. No new service/container/network was created in Part 2.

Only about 50 MiB was free before Part 2 PG verification. The bounded selection ran 10
affected concurrency, learning, privacy, budget-exhaustion and liability tests with
assessment shadow enabled:10 passed/42 deselected. Do not run the full suite repeatedly
against this retained tmpfs or delete old schemas to make room. A future run must inspect
capacity and obtain any separately needed resource/cleanup authorization. The historical
Part 1 full 52-test result is separate from these fresh checks.

The wrapper captures fresh outputs from older tests under `fresh-test-outputs` and restores
the original Stage 6/Stage 4.1/pre-Stage 8 historical artifact bytes. It never resets Git or
touches normal candidate databases. Normal app containers and settings remain unchanged.

The one complete Part 2 regression attempt exposed two older-tooling compatibility issues:
a test assertion pinned the previously smaller signal dictionary, and a synthetic Stage 8A
control omitted the immutable question snapshot. The updated assertion checks encrypted,
content-free metadata and preserved plaintext exclusions. The control now stores its actual
question snapshot; application source validation was not relaxed. `final-backend.log` retains
the full attempt, and `recheck-compatibility.log` records affected-module rechecks.
Do not describe a failed full command as a single green full-suite execution.

## Metrics and promotion

- Frozen learning comparison:27 cases; all experimental selections feasible;24 comparable
  baselines;8 higher planning-proxy values. Gains are small and often diagnostic reallocation,
  with a 12-bundle search cap. No measured educational improvement or live promotion.
- Reliability sensitivity:72 authored fault scenarios, actual role thresholds, assumed
  independent/dependent families. Positive incumbent classifications illustrate risk, not
  independently measured model false-mastery rates. Shadow semantic certifications:0.
- Four fake-provider application arms run resume/JD through report, learning actions,
  independent reassessment and automatic replan. Each initially recorded18 fake invocations
  and8 accepted evaluations. Final artifacts contain actual final-run timings and counts.
  These are synthetic application-path results, not human/model-quality evidence.
- Independent reviews completed in the inspected packet:0. All real semantic truth,
  false-mastery/false-weakness, entailment and calibration metrics remain unavailable.
  `adjudication-template.json` is blank. Read `HUMAN_EVALUATION.md` before future use.

Structural safeguards are eligible as deterministic default behavior. D-optimal and
assessment recommendations remain shadow-only; criterion targeting stays behind its flag;
the optimizer stays offline. Bayesian/IRT/conformal confidence is not implemented or
promoted. The five agents, scoring formulas, durable admission and fallbacks are preserved.

## Outstanding release gates

Independent criterion labels/adjudication, reliability calibration, question/report/Profile
semantic quality, exact-provider billing certification, unknown liabilities, encrypted
backup/key custody and production recovery remain unresolved. No aggregate quality rating,
real inference-cost saving, production readiness or Stage 8C approval is implied.

Final measured verification/preservation results are appended to the report and summarized
in `results.json`. Original Part 1 and frozen Stage 8A packets remain available unchanged.


## Recorded final counts

- Full backend attempt:509 passed/2 failed out of511.
- Corrective module check:131 passed/1 remaining fixture failure; final Stage 8A recheck:30 passed.
  All511 cases have passing observations across the cycle; there was no second complete run.
- Focused151; frontend95; affected PostgreSQL10 (42 deselected).
- Active-source static/types/build/contracts and frozen benchmarks pass; final-tail checks pass.
- Human reviews0; semantic/calibration metrics unavailable; no new external requests.

The initial compatibility failure and last Stage 8A constructor fix are retained separately.
See `results.json`, original command manifests, `stage8a-recheck.log` and the final report.
