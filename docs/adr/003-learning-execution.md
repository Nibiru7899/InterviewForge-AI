# ADR 003: Learning execution beside immutable recommendations

Status: implemented for Stage 6, 19 October 2026.

Use existing learning plans/actions and assessment evidence as authoritative immutable snapshots. Add seven small execution tables rather than changing finalized reports, copying scoring state or introducing another agent/queue.

The candidate row is the shared locking boundary for cycle budgets, target activation, idempotent actions, successor publication and deletion. This serializes writes across role changes and prevents two task starts spending the same allocation. The PostgreSQL test verifies simultaneous starts, revisions and deliveries. SQLite is suitable for deterministic verification; it does not prove PostgreSQL locking behavior.

An append-only activity ledger records signed minute deltas and bound-encrypted notes. Mutable tasks hold reservations and revision numbers. Equivalent recommendation IDs retain execution state within a journey; a selected plan explicitly started in another week links through its originating plan and carries study completion without old-cycle time or assessment credit. Each assessment attempt receives a new session and frozen encrypted context. Different-role evidence never transfers automatically.

The outbox has no provider work and no long-lived running lease: a short transaction locks the candidate, rechecks account/cycle/target, computes native planning and publishes the successor/event completion atomically. A crash rolls back to pending. Startup and existing executor dispatch recover pending work. There is no separate broker or recursive event on ordinary plan/activity writes. A user deleted after the initial event scan is rechecked before publication.

The original assessment session schema remains unchanged. Attempt metadata derives learning purpose/topic through its durable association, avoiding historical migrations selecting runtime ORM columns before they exist. Existing scoring functions, independent reports, immutable rubrics, operation leases and AgentCall telemetry remain in use.

Reviewed deterministic transfer wording is used for AI/ML reassessments in this stage. It makes finite novelty behavior inspectable without implying hosted semantic validation. Existing consented evaluation and exact evidence validation still decide whether accepted evidence exists. Catalog exhaustion is an explicit unavailable outcome.

Consequences: more relational records and candidate-level write serialization; finite transfer coverage; no claim of production-scale recovery or human learning gains. These costs are preferable to dual authoritative scoring state, silent budget resets, repeated studied questions or mutable historical reports.
