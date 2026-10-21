# Inference timeout recovery — prepared, not applied

Superseded operational status: the separately authorized local maintenance has
now been applied and verified. See [final local repair results](LOCAL_FINAL_REPAIR.md).
The preparation checkpoint below is retained as historical evidence.

Historical checkpoint. The continuation is [INFERENCE_LIFECYCLE_FIX.md](INFERENCE_LIFECYCLE_FIX.md),
which completes the cancellation races, receipt metadata and operator diagnostics. Live
recovery remains unapplied; retain this checkpoint's original evidence and preview.

20 October 2026. No OpenRouter calls, live migrations, live ledger updates, model changes,
budget-cap changes, concurrency increases, deployments or Git operations were performed.
Existing dirty-tree changes are preserved. This report describes this batch's incremental
changes, not the complete Git diff against HEAD.

## Implementation

- `backend/app/agents/budget.py`: shared PostgreSQL lifecycle advisory lock for real local
  invocations; optional exclusion of explicitly audited slot releases from active counts;
  exact-model/agent certified request bounds. Unknown liabilities still count in all
  cumulative request, token and money checks. Empty request-bound configuration preserves
  the existing policy hash.
- `backend/app/agents/openrouter.py`: holds the lifecycle guard through cancellation and
  cleanup. On synchronous timeout, waits at most two additional seconds for cleanup before
  snapshotting attempts. Every retry rechecks its complete serialized request. Incomplete
  cleanup still fails conservatively; this does not claim remote cancellation.
- `backend/app/agents/recovery.py`: `offline-quarantine.v1`, maintenance only. Budget-row
  locking serializes release/admission, while an exclusive advisory lock rejects release
  during a new-code local invocation. All requested releases are atomic. Unique audit keys
  make repeated execution a no-op. No counters or reservation states are changed.
- `backend/app/infrastructure/models.py` and additive migration
  `0021_inference_slot_releases.py`: one audit row per released reservation, with policy,
  operator approval reference, acknowledged offline timestamp, quarantine, retained tokens,
  retained cost, reason and release timestamp. No historical reservation is rewritten.
- `backend/app/config.py`: recovery defaults OFF, quarantine 900 seconds (minimum), maximum
  two unresolved audited releases. `backend/app/main.py` recognizes both migration heads.
- `scripts/recover_inference_slots.py`: default dry run uses an enforced read-only
  transaction and works before migration 0021. Apply requires the exact reviewed fingerprint,
  approval reference, explicit API-stopped acknowledgement, and timezone-aware stop timestamp.
- `scripts/inference_recovery_pg/`: focused fake-provider, lifecycle, accounting, race and
  full forward-migration tests against an explicitly isolated synthetic database.

Scoring, candidate questions, answers, rubrics and frontend code were not changed.

## Quarantine and residual risk requiring approval

The API must be stopped and kept stopped throughout maintenance. Verify its process has
exited, record that actual timestamp, and wait **15 minutes after that stop**. Independently,
each reservation must be at least 17 minutes old (15-minute quarantine plus two-minute
original dispatch/deadline padding). Active interview operations and reserved/dispatched
records prohibit maintenance. Legacy requests did not hold the new advisory lock, so the
operator's verified offline acknowledgement is essential, not merely a lock substitution.
The audit records this acknowledgement; the CLI does not independently inspect Docker.

Remote completion remains unknowable. Quarantine is an availability-risk policy, not
provider settlement evidence. The hard limit of **two unresolved slot releases**, together
with unchanged local concurrency two, bounds conservatively possible remote work to four
requests in this deployment. This requires explicit user acceptance. A third unknown cannot
be released under this policy. No automatic sweep, replenishment, thaw or financial write-off
is implemented. If another pair becomes unknown, admission can stop again. Existing token
and monetary caps continue to constrain all attempts.

## Request bounds and observations

Every durable request is bounded before dispatch using its UTF-8 serialized JSON size,
including response schemas, provider preferences and repair instructions. Oversized requests
fail with `budget_context_limit`; evidence is never silently truncated here.

| Agent | Maximum request bytes | Existing output max_tokens | Retained live usage today |
|---|---:|---:|---|
| Profile | 32,000 | 2,500 | One known response: 4,233 input / 2,500 output; maximum recorded request 12,498 bytes |
| Planner | 24,000 | 1,000 | No retained input-token observation |
| Interviewer | 16,000 | 300 | Candidate-free historical check: 40 input / 39 output; 382 request bytes |
| Evaluator | 32,000 | 1,800 | No retained input-token observation |
| Report | 32,000 | 1,600 | No retained input-token observation |

These limited historical observations do not certify future token maxima or semantic quality.
The old reservation uses its configured model input ceiling, not the actual request size.

An optional `inference_request_bounds` entry keyed by `<exact-model-id>:<agent>` requires
`certified=true`, `input_cap`, integer `tokens_per_byte>=1`, and `framing_tokens>=0`.
Before each dispatch, `request_bytes*tokens_per_byte+framing_tokens <= input_cap` must hold.
Only then may that cap replace the larger model-wide input ceiling. The cap cannot exceed
the model billing policy. Actual returned input/output overruns freeze admission and retain
or increase liability; output limits are sent as `max_tokens` and checked on settlement.
Any such certificate must cover the exact tokenizer, provider-side framing and injected
overhead. No heuristic estimate is treated as a guarantee.

**No exact-model byte/token certificate is available here. Therefore no smaller live
reservation policy has been enabled.** Missing bounds keep the original worst-case reserve;
unverified configured bounds fail closed. The implemented optimization was verified with
synthetic certificates, not promoted to a real provider guarantee. Activating bounds would
change the billing-policy hash and requires separate reviewed certification/authorization.

## Live read-only preview

Full output: [live-dry-run.json](verification/inference-timeout-recovery/live-dry-run.json).
Fingerprint: `dbb6f393e37b748798401826205a9be591f96fddfce93228e5c720a3ebf6cf2a`.

| Reservation | Before | Proposed after approval | Retained tokens / micro-USD | New audit rows |
|---|---|---|---:|---:|
| `344b2364-f609-4a20-aac2-36ff7bfb8114` | unknown, slot held | unknown, slot released | 514,500 / 0 | 1 |
| `7ba79142-4e9f-491f-a7fb-71652c9fc46c` | unknown, slot held | unknown, slot released | 514,500 / 0 | 1 |

Both original reasons remain `usage_unknown`. Audit reason becomes
`offline_quarantine_liability_retained`; this is not a settlement classification.
Both meet dispatch-age requirements, but the API has **not** been stopped for the required
offline quarantine. Live database remains at 0020, and recovery remains disabled.

| Quantity | Before | Projected after |
|---|---:|---:|
| Global occupied / available local slots | 2 / 0 | 0 / 2 |
| Affected candidate occupied / available slots | 2 / 0 | 0 / 2 |
| Requests consumed / remaining | 4 / 26 | 4 / 26 |
| Tokens consumed/reserved / remaining | 1,035,812 / 964,188 | 1,035,812 / 964,188 |
| Unknown token liabilities | 1,029,000 | 1,029,000 |
| Cost counter, micro-USD | 0 | 0 |

A fresh eligible Interviewer request reserves 512,000+300 = **512,300 tokens**. With
unchanged policy, valid consent/lease, fresh idempotency key, acceptable prompt size and no
intervening usage, it passes local admission after recovery; worst-case remaining tokens
then equal **451,888**, requests remaining 25. A synthetic live-shaped counter test verifies
this exact arithmetic. This is not a hosted generation or semantic-quality result.

## Verification

Final results and rerun commands are in the [handoff](verification/inference-timeout-recovery/HANDOFF.md).
Final focused verification: **44 backend / 27 PostgreSQL tests passed**; Ruff lint/format,
all 100 application modules and the maintenance CLI type checks passed.
An earlier 22-test pass was followed by an added exact-counter test. The repeated run hit
the first disposable container's full 256 MiB tmpfs (18 passed / 5 setup errors), preserved
in `postgresql-capacity-failure.txt`. A fresh isolated container was used without deleting
schemas or evidence. Initial sandboxed asyncio tests hung creating a Windows loopback socket
pair; the offline rerun outside that sandbox passed. No external provider request resulted.
One initial test invocation also lacked required synthetic environment secrets and stopped
at configuration validation; no normal database was queried by that invocation.

## Exact next approval and verification

Approval must authorize: stop the intended API for the full offline quarantine; apply the
additive 0021 migration; enable `hosted_slot_recovery_enabled=true` with quarantine 900 and
release limit two; execute the fingerprint-bound release of exactly the two listed IDs;
and restart one API with the repaired source. No model, budget cap or financial counter
changes are included. Deployment/restart/migration have not been performed in this batch.

After approval, first recheck the read-only preview and retain metadata hashes of saved
fallback questions. Verify the API is stopped; record its UTC stop timestamp and wait the
full quarantine. Run the reviewed command with that timestamp and approval reference.
Then verify two audit rows, unchanged reservation state/reason/liability/counters, no
remaining local active slots, and an identical second execution returning zero releases.
Compare saved fallback metadata hashes; restart one API and verify frontend 5174 still
proxies to `backend-live-repaired:8000` and uses `interviewforge_local`.

Separately propose a synthetic new-interview test with a confirmed cached profile and
**one HTTP request maximum**, including retries, stopping if Planner consumes that request.
Use a 45-second deadline, 512,000 input liability ceiling and at most 1,000 output tokens:
maximum **513,000 tokens reserved**, no cap replenishment, no second generation or repair.
A full new-interview question may require a second separately approved request after the
first is authoritatively settled and sufficient allowance is confirmed. This one-request
ceiling deliberately does not promise end-to-end generation. No hosted test is authorized now.
