# Existing local five-agent AI — current runtime preflight

Historical pre-maintenance snapshot. The authorized retained migration, audited
slot recovery and repaired API restart are now complete; see
[final local repair results](LOCAL_FINAL_REPAIR.md). Real hosted inference remains
unverified. The preflight findings below describe the earlier state.

20 October 2026. Scope is existing real-model operation only. No new AI/mathematics/UI work,
hosted request, model discovery request, service restart, migration, ledger update or model
change was performed. The retained database was inspected using enforced read-only
transactions; no candidate text or credentials were printed. No fake-provider result is
classified as real inference evidence.

## Actual runtime, freshly inspected

- `http://localhost:5174`: Docker Nginx `interviewforge-local-live-web`, port 8080 inside.
  `/api/` proxies to `backend-live-repaired:8000`, the alias of
  `interviewforge-local-live-api-repaired`.
- API: one Uvicorn process, started `2026-10-20T08:56:32.043863797Z`, no `--reload`.
  The backend directory is mounted read-only. Current source mtimes are after 16:44 UTC;
  this long-running process predates the lifecycle repair. Mounting changed Python files
  does not reload already imported modules. No restart or repair activation occurred.
- Database: PostgreSQL `interviewforge-local-live-db:5432`, `interviewforge_local`, head
  **0020_inference_budgets**. Host publication is 127.0.0.1:18095. The separate review frontend
  at 5173 and synthetic PostgreSQL containers are not the 5174 application's database.
- All five model environment values: `dots-studio/dots-3-note-preview:free`.
  OpenRouter base URL: `https://openrouter.ai/api/v1`; credential is present. Timeout 45 seconds.
  Current credential validity, endpoint availability and returned provider are **unverified**:
  checking them requires an explicitly authorized external request.
- Request/token/money limits: 30 / 2,000,000 / 0 micro-USD; candidate requests 30;
  candidate/global concurrency both two. Recovery enable flag is unset (defaults off).

Fresh operator evidence: [admission-preflight.json](verification/local-real-ai/admission-preflight.json).
The diagnostic ran in a separate Python process; it does not prove the API loaded new code.

## Agent status

| Agent | Current status | Latest persisted result |
|---|---|---|
| Profile | **BLOCKED** | candidate_limit, zero HTTP attempts; earlier calls timed out |
| Planner | **BLOCKED** | candidate_limit, zero HTTP attempts |
| Interviewer | **BLOCKED** | candidate_limit, zero HTTP attempts |
| Evaluator | **BLOCKED** | candidate_limit, zero HTTP attempts |
| Report | **BLOCKED** | candidate_limit, zero HTTP attempts |

For these denied attempts, `schema_valid=false` is not evidence of malformed provider output:
there was no provider response to validate. Admission was denied first.

Historical real evidence exists for one candidate-free Interviewer check: HTTP 200,
matching Dots model ID, 40 input/39 output tokens, 1553 ms, accepted wording. That is not a
current five-agent or candidate-workflow verification. One earlier Profile attempt also
returned HTTP 200 but invalid structured output; its known usage was settled separately.

## Confirmed blockers

The original holds are unchanged:

- `344b2364-f609-4a20-aac2-36ff7bfb8114`: unknown/usage_unknown, 514,500 tokens, zero reserved cost.
- `7ba79142-4e9f-491f-a7fb-71652c9fc46c`: unknown/usage_unknown, 514,500 tokens, zero reserved cost.

Together they occupy both slots. Ledger initialized, policy matches, not frozen. Counters
remain four requests / 1,035,812 tokens / zero micro-USD; remaining 26 requests / 964,188 tokens.
Relevant hosted consent is enabled at revision two. There are no active operation slots or
unexpired active leases. Concurrency holds, rather than current leases or total request count,
are the immediate denial cause. Missing 0021 also prevents durable receipt capture/recovery
audit activation. No new code/configuration defect beyond these already-repaired-but-inactive
paths was demonstrated by this preflight; model-level behavior still needs real responses.

Source defaults to the real OpenRouter adapter, and no application caller installs the test
adapter factory. Deterministic fallback is deliberately used when calls fail. Live questions
expose `standard_fallback` and a generation notice; AgentCall metadata records fallback for
other roles. A completed session/report therefore does not prove successful AI execution.

## Exact local maintenance requiring approval

Reuse the implemented `offline-quarantine.v1` path: stop the intended local API, verify it
has exited, record the actual UTC stop time, wait the full 15-minute offline quarantine,
apply the draft additive 0021 migration, enable the recovery flag with the existing release
limit two, recheck the fingerprint-bound preview, add the two audited slot-release records,
and restart one API with the repaired source. Preserve all reservation states, liabilities,
financial counters, model IDs and budget/concurrency caps. Recheck schema, code activation,
routing, database identity, consent and available slots before any hosted request.

These are not financial settlements. Remote completion remains unknown; two released unknowns
plus local concurrency two permit up to four potentially outstanding remote requests. That
residual risk requires explicit approval. Without trusted provider completion/usage evidence
or acceptance of that bounded policy, strict remote concurrency cannot safely be guaranteed
while also freeing these slots. No maintenance or restart was executed here.

## Smallest proposed individual real-provider sequence — not authorized

Use the same retained account with valid hosted consent and approved existing inputs, not a
fresh database or fabricated interview. Select the exact existing inputs before execution;
do not print them in the evidence. Execute one role at a time and stop at the first failed
transport, rejected schema/application output, missing usage, nonzero cost, model mismatch,
unexpected fallback or failed persistence. Disable retries/repair HTTP calls with the existing
one-request bounded-smoke control; preserve normal durable admission for every request.

| Order | Agent / existing input | Existing acceptance checks | Output cap | Worst-case reservation |
|---:|---|---|---:|---:|
| 1 | Profile / confirmed redacted resume and source spans | Schema; grounded nonempty facts/projects | 2,500 | 514,500 |
| 2 | Planner / actual role competencies and accepted profile | Schema; complete valid competency order; valid references | 1,000 | 513,000 |
| 3 | Interviewer / approved deterministic objective/context | Schema; wording, grounding, novelty | 300 | 512,300 |
| 4 | Evaluator / existing owned answered turn and immutable rubric | Schema; criterion IDs, exact spans, support, weighted totals | 1,800 | 513,800 |
| 5 | Report / existing finalized deterministic facts | Schema; factual narrative/section validation | 1,600 | 513,600 |

Proposed ceiling: **five generation HTTP requests total**, one per agent, no automatic
retries; at most 45 seconds each and 225 seconds aggregate; 7,200 completion tokens total;
zero paid-provider permission; existing zero-price routing and budget remain enforced.
No extra metadata GET is included. Actual provider identity/actual cost may be absent from
the completion response; if so, report those fields unverified and request separate permission
for exact-generation-ID metadata GETs rather than inventing them.

The five worst-case reservations total 2,567,200 tokens, exceeding current remaining allowance.
They are **not all pre-approved or guaranteed to fit**. Sequential exact settlement of small
successful responses can make later requests admissible. Each request must pass remaining
allowance checks. If the first Profile becomes unknown, the remaining 449,688 tokens cannot
admit another normally sized reservation: stop immediately without replenishing the ledger.
Total additional cumulative liability must never exceed the existing 964,188-token headroom.

For each request retain metadata linking model, generation/request IDs, HTTP outcome,
schema and application acceptance, fallback flag, usage, reported cost and latency to its
reservation, AgentCall/AgentAttempt and receipt. Persist using existing accounting/encryption
boundaries without rewriting existing candidate answers or assessment results. Review actual
output usefulness against its stated task separately from schema/transport success. Do not
count a cache hit, deterministic fallback or mock response as a model success.

Only after all five are independently verified should a separately bounded candidate journey
run through the real frontend: resume confirmation/processing, planning, dynamic question,
candidate answer, evaluation, eligible follow-up and final report. Check every turn/agent's
stored source, failure code and acceptance flag, then reload to verify persistence. Neither
this end-to-end journey nor any individual generation was executed in this preflight.
