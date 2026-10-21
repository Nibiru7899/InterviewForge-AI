# ADR 004 — Immutable deterministic learning plans

Status: implemented in Stage 5, 19 October 2026.

Use a read-only accepted-evidence projection and a versioned directed acyclic topic graph. A topological ordering places prerequisites before dependents; hard edges constrain eligibility, soft edges influence priority. Unknown foundations prompt diagnosis rather than an invented deficit. Existing assessment mathematics remain authoritative.

Choose deterministic greedy selection of coherent bundles under a weekly budget. Compared with duration-normalized ranking, this avoids automatically favoring short fragments. Compared with an exact knapsack/dependency solver, it adds no optimization dependency and keeps recommendation reasons inspectable. It can miss feasible higher-value combinations and offers no calibrated learning-gain guarantee. The benchmark reports that cost rather than hiding omitted priorities.

Persist immutable catalog versions, plan inputs and ordered actions, with context-bound encryption for candidate-specific content. A canonical input fingerprint is both the result-cache identity and the database uniqueness boundary. Changes in evidence, targets, practice, policy or catalog invalidate reuse. Request-key records provide safe retry/conflict semantics. Candidate-row locking serializes generation and deletion; uniqueness remains the final duplicate guard.

Prefer synchronous generation within the existing transaction: native computation is small and requires no external provider. Reusing asynchronous inference operations would add queue/lease machinery without a blocking external task. No sixth logical agent, model gateway or candidate-wide retrieval service is warranted.

Availability checks are explicit maintenance, never runtime network calls. Failures produce a versioned review candidate requiring deliberate publication. Historical plans retain the resource and recommendation context that produced them. Account export/deletion include the new records.

Stage 6 may execute independent verification and replan; Stage 5 only reserves and explains those tasks. Upstream semantic assessment validation remains a separate release gate.
