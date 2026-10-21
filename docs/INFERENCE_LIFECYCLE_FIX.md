# Inference lifecycle repair — implementation, not production certification

Subsequent authorized local maintenance is complete: migration 0021, two audited
slot releases and repaired API restart. See [final local repair results](LOCAL_FINAL_REPAIR.md).
This implementation checkpoint remains historical; hosted inference is still unverified.

20 October 2026. Continues the existing timeout recovery implementation and draft migration
0021. No competing recovery system, model switch, dependency, or new agent was added.
No deployment, restart, live migration, reservation release, budget replenishment or provider
call was made. During the resumed turn, no live database was accessed.

## Work before and after the interruption

Before interruption: audited offline slot release and exact-request bound enforcement were
already implemented and tested. The next batch introduced cancellation-safe database calls,
startup fencing, receipt metadata, structured fallback logs and the operator CLI. Those edits
were unfinished. The full backend run ended 510 passed / 1 failed because a migration test
still asserted old head 0020. The first expanded PostgreSQL run ended 40 passed / 2 failed:
short wall-clock deadlines sometimes expired before the intended injection phase. Frontend
95 tests, lint and build passed before interruption.

After resumption: inspected current files and saved executions; preserved unrelated dirty
changes; completed cancellation handling for the synchronous Future; made fault injection
phase-specific; corrected the migration-head assertion; finished periodic fenced recovery,
receipt idempotency, cancellation completion metadata and operator diagnostics. Added direct
legacy-race reproductions. Final results are in the evidence handoff. No broad rewrite or
scoring change was made.

Final verification: **511 backend / 95 frontend / 46 PostgreSQL tests passed**, frontend
lint/build passed, Ruff lint/format passed, and application/operator type checks passed.
Two existing backend deprecation warnings remain. Earlier failures are preserved in the
handoff; no final test failure remains. These are offline/synthetic results, not hosted
availability or production-readiness certification.

## Confirmed causes and scope

1. `OpenRouterAdapter._invoke` previously awaited `asyncio.to_thread(reserve/dispatch)`
   directly. Cancelling the await does not cancel the database thread. It could commit a
   reservation after the caller had lost its ID, or finish dispatch after cancellation.
   These are real lifecycle races, separate from an ordinary provider timeout.
2. Startup `budget.recover()` previously recovered every reserved/dispatched row without
   checking whether another worker was still using it. A live reserved request could be
   cancelled, or a live dispatched request reclassified as restart-unknown.
3. A synchronous timeout could snapshot the attempt journal before asynchronous cleanup
   finished. `in_flight` snapshots did not prove remote requests were still running.
4. Unknown usage intentionally retained full financial liability AND a concurrency slot.
   That is fail-closed behavior, not proof of a free-model outage. Two such holds exhausted
   this deployment's two configured slots.
5. Generation/request IDs were not retained in durable accounting, making later exact-ID
   provider metadata reconciliation impossible for the old records.

Previously authorized read-only evidence established **four candidate_limit turns in three
sessions belonging to one account**. The two holds arose in Profile processing during start
operations `02e53e2c-e605-42c9-80ee-2e7018ec0d13` and
`6b157e4d-035c-4035-9cec-86374224d05b`. This was the preserved local account database;
the launch record explicitly says `synthetic_seed=false`. That establishes application-path
origin, not whether the human was testing or using it as a normal candidate. Widespread
multi-user impact is not established. A later candidate-free Interviewer connectivity check
was a separate settled request and did not create either unknown hold. These are historical
diagnostic observations, not a fresh live inspection after resumption.

## Final implementation

### Cancellation and transactions

`backend/app/agents/openrouter.py::_finish_ledger_call` shields each database task and waits
for its outcome even if the coroutine receives repeated cancellation. Cancellation cannot
abandon a possibly committing reservation thread. Cancellation before HTTP entry uses
`budget.cancel_before_send`: only an internal transport proof can cancel a reserved or
dispatched record and release its token/cost reserve. Cumulative request admissions remain
charged. Once HTTP has been entered, uncertain usage remains fully reserved.

The synchronous adapter handles both timeout and cancelled Future outcomes. It waits at most
two extra seconds for the cleanup/journal snapshot; ongoing cleanup keeps its lifecycle
guard and accounting holds. It never assumes cancellation stopped remote work. A bounded
snapshot wait is not a guarantee that an OS/database thread can be forcibly terminated.

Settlement, dispatch, known-unsent cancellation and audited release lock the same budget
row. Duplicate cleanup does not charge or refund twice. Trusted late usage may settle a
previously unknown record; it must match the exact model and stored limits. Unknown calls
with no evidence remain unknown. Model/usage bound violations still freeze admission and
retain/increase liabilities. Nothing thaws or replenishes the budget automatically.

### Recovery and cooperating workers

Real invocations hold a PostgreSQL shared advisory transaction lock for their entire local
lifecycle. Startup and 30-second recovery sweeps require the exclusive lock. If a worker is
active, recovery skips safely; otherwise it cancels proven never-dispatched reserved rows
and marks orphaned dispatched rows unknown. Unknown financial liabilities are not released
by this sweep. It logs an actionable operator warning when liabilities remain.

The existing `offline-quarantine.v1` maintenance policy remains the only slot-release path.
It defaults OFF and requires a verified API shutdown, a full 15-minute offline quarantine,
reservation-age padding, no active operations/dispatches, exact preview fingerprint and an
approval reference. The unique audit row records retained liability and the acknowledged
stop timestamp. At most two unresolved slot releases are supported. No live recovery was
performed. The CLI acknowledgement is an operator attestation, not independent Docker proof.

The shared/exclusive lock coordinates cooperating workers against the same database. It
does not certify the whole application's production multi-process behavior. Continuous live
work may defer recovery until a quiescent interval. A lost database connection can invalidate
an advisory lock; the mandatory verified offline window remains essential for maintenance.

### Receipt metadata and monitoring

Draft migration **0021** now creates `inference_receipts` alongside the existing release
audit table. Dispatch and receipt metadata use the durable accounting transaction, independent
of application-operation lease expiry. Receipts retain bounded, sanitized generation/request
IDs, HTTP status, dispatch/completion timestamps, input/output usage and reported cost.
Neither raw responses nor prompts/answers are retained. Existing 0020 databases continue to
work conservatively without receipt storage; receipt capture requires the approved migration.

The same receipt is not duplicated on callback; existing IDs, usage and status are not erased
by empty cleanup. Invalid JSON with a valid usage envelope can settle financially while
remaining an invalid application response. Missing usage remains unknown.

`scripts/inference_status.py` uses a read-only PostgreSQL transaction and outputs aggregate
reservation states, held tokens/cost, available global slots, oldest unknown time, receipt
completion counts, and last-24-hour counts/timeout rate/mean/max latency by agent and failure.
It contains no candidate identities or text. Structured `inference_fallback` logs contain
an opaque correlation hash, agent, failure code, HTTP attempt count, wall-clock duration and
operator action. `inference_recovery` warnings report held liabilities and available slots.
These diagnostics are operator-facing, not part of the candidate UI.

Development/test PostgreSQL connections now have the existing production connection,
statement and lock timeouts too. Connection acquisition and database failure can still add
latency; no production latency SLA is certified here.

## Token accounting and comparison

An Interviewer reserves **512,000 input + 300 output = 512,300 tokens** because its model's
approved billing snapshot declares that input ceiling. This is worst-case liability, not
measured token consumption. The historical candidate-free response used 40 input/39 output
tokens. The original unknown holds were Profile calls: each reserved 512,000+2,500.

The existing per-agent serialized-request byte limits are enforced before each attempt,
including retries and schemas. Output `max_tokens` remains role-specific. A smaller input
reservation requires a separately certified exact-model byte/token/framing bound; estimates
or a small observed prompt do not qualify. No real certificate was available, so no smaller
live reservation was enabled. Financial limits and live model settings are unchanged.

| Behavior | Before | After implementation |
|---|---|---|
| Cancellation during a committing reserve | Can strand an unsent reserved row | Waits for commit, then cancels proven unsent work |
| Another worker starts during a request | Can rewrite live reservation state | Recovery skips while lifecycle lock is held |
| Crash with no surviving worker | Startup recovery only | Startup plus 30-second safe retries |
| Missing remote usage | Full charge and occupied slot | Same charge; explicit, bounded audited slot recovery only |
| One candidate's unknown, global capacity available | Account may remain blocked | Another candidate remains eligible; regression verified |
| Global capacity completely unknown | New calls denied | Still denied until authorized reconciliation/quarantine |
| Invalid model JSON with valid usage | Must not be treated as free | Usage settles; semantic/application rejection remains separate |
| Provider timeout budget | Configured deadline | Unchanged deadline; up to two seconds bounded snapshot drain |
| Actual request/token financial counters | Conservative cumulative accounting | Same semantics; safe exact-evidence settlement and no double refund |

No paired hosted-latency or semantic-quality benchmark was authorized. Aggregate diagnostic
latency is local invocation duration, not a provider-only latency estimate. PostgreSQL
receipt/guard queries add overhead; suite elapsed times are test execution evidence, not
production response-time claims.

## Remaining operational requirement

Strict remote concurrency, unknown remote completion, and guaranteed unlimited automatic
recovery cannot all be promised together. Existing financial/request caps also intentionally
stop admission when exhausted. This implementation makes the blocked condition visible,
recovers locally provable failures safely, and supplies a bounded audited path for unknowns.
It does not automatically invent completion or usage to improve availability.

Applying migration 0021, stopping/restarting the live API, enabling quarantine policy,
accepting the possible remote-outstanding bound, releasing the two existing slots, and any
hosted verification still require explicit approval. With two unreconciled releases and
unchanged local concurrency two, conservatively possible remote work can reach four requests.
No further release is permitted while both released liabilities remain unknown.

0021 is an unshipped draft in this work. If any retained environment has already applied an
earlier draft of 0021, do not pretend Alembic will re-run it: stop and prepare an explicitly
reviewed additive upgrade for that environment. Synthetic schemas created during tests are
not production deployment evidence. Independent billing certification, semantic quality and
broader production operational/recovery validation remain unresolved.
