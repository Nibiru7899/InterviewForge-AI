# ADR 001 — Improve native extraction before adding a heavy parser

Status: accepted for Stage 1, qualified by the frozen synthetic results.

Problem: the incumbent nine synthetic tests pass, while a broader development corpus reproduces reading-order, negation and ownership defects. Sensitive source references and historical confirmations must survive any repair.

Decision: keep existing pypdf/python-docx and encrypted canonical blocks. Add bounded native layout/claim repairs, version the parser identifier and preserve historical stored structures. PostgreSQL remains authoritative; no graph checkpointer, new gateway, database migration or frontend redesign is needed.

Alternatives: replace the parser globally with Docling/OCR, add a hosted document model, or keep the incumbent unchanged. Global replacement is unsupported by measured real-resume benefit and adds dependencies/models/resources; hosted processing adds disclosure/cost and needs separate evaluation; doing nothing retains reproduced defects. A frozen A/B comparison is lower-risk and reviewable.

Trade-offs: native heuristics remain limited; one project-title holdout and both image-only files still fail. Parse time increases modestly in this small benchmark. No semantic/OCR/production guarantees are claimed. User review remains required.

Failure/recovery: preserve exact source text and provenance, reject unsupported image-only files explicitly, require immutable confirmation and retain historical reports. Do not tune against the six holdouts. If a critical integrity failure appears, reopen the Stage 0 gate.

Validation: frozen source/corpus hashes, separate development/holdout results, per-axis provenance/attribution/negation/order measurements, backend/frontend tests, isolated browser journey and no hosted calls. See the parser evaluation report and its machine-readable artifacts.

Revisit when consented real-resume failures justify another strategy, local OCR is feasible with reviewed licenses/resources, or a new independently held-out corpus supports a better default. Heavy-parser promotion requires measured quality and operating-cost evidence, not library marketing or synthetic perfect scores.
