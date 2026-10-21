# ADR 003 — Inference spending reservations (design only)

Status: proposed for a later, separately approved stage. Stage 4 creates no spending reservation table, budget enforcement feature, payment integration or second inference gateway.

The existing `AgentCall` remains the authoritative operation ledger. Its Stage 4 `agent_attempts` children describe observed HTTP attempts. Provider-reported usage stays nullable when absent. A transport timeout does not prove that a provider performed no work. Application rejection does not erase transport consumption.

If spending controls are later approved, use a small reservation record linked to the existing durable operation, user and budget window. A unique operation/task/idempotency key prevents duplicate reservations. A unique window key identifies the row that owns the remaining allowance. Do not keep an independently authoritative usage total in another gateway.

1. In a short database transaction, atomically reserve an upper bound using a conditional update (`remaining >= requested`), create the idempotent reservation, and commit. Freeze model/pricing version and account for the permitted attempts and output cap. Unknown pricing must not silently become zero.
2. Check consent, cancellation and the existing worker lease/fencing token before dispatch. Perform HTTP outside database locks. Persist observed attempts through `AgentCall` on the application thread.
3. Settle known usage once, under a row lock and unique settlement key. Release the unused bound. A duplicate worker cannot settle twice or apply a late assessment result.
4. For timeouts and crashes, distinguish reserved, dispatched, settled, cancelled and reconciliation-required states. Expiration alone must not release an already-dispatched unknown charge. Reconciliation needs provider evidence or a conservative bounded policy.
5. Preserve privacy deletion, historical nullable accounting, export policy and operational retention. Reserve no candidate content. Rate limits, retries and schema repairs consume the same operation allowance.

Required future tests: concurrent reservations against one window, duplicate dispatch/settlement, lease takeover, crash before/after HTTP, uncertain provider usage, cancellation/consent revocation, midnight window changes, pricing changes, and account deletion. Test on disposable PostgreSQL with multiple processes before changing the current single API-process operating guidance.

Stage 4's in-memory `SmokeBudget` is only an explicit experiment limit: five requests, 90 seconds, one HTTP attempt per role, stop on first 429. It is not a production spending reservation implementation.
