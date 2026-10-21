# ADR 005 — supervised local ASR and independent voice consent

Status: implemented locally, 20 October 2026; production deployment remains gated.

The incumbent thread timeout did not guarantee termination of native decode/inference. A spawned supervised child provides a process boundary, one warm model and one bounded admission slot without an external queue or new service. Audio is decoded once to a bounded waveform; the child has no database authority. Timeout/cancellation/resource failure kills and reaps it. This adds a cold load after failure, accepted for reliable bounded recovery.

Use the existing cached base.en CPU/int8 model. Measured synthetic inference and Docker verification fit a 30-second configurable processing deadline and 1,024 MiB sampled child-memory ceiling. These are safety defaults, not latency/accuracy SLOs. GPU, small.en and managed ASR are deferred; no model download at startup. Default Docker voice extras make the chosen implementation available, but an explicitly provisioned persistent/read-only model cache is still required.

Reuse InterviewOperation identities/leases and existing encrypted persistence. Add separate VoiceConsent and short-lived TranscriptionResult records via 0019. Consent epochs fence publication; server recovery retains ready encrypted text for ten minutes across restart, while unfinished in-memory audio fails truthfully. Expiry/revocation/submission/deletion remove recovery ciphertext. Separate browser draft storage follows existing candidate editing semantics and is cleared on logout/deletion.

Candidate-row locks serialize admission/cancellation/publication, with short transactions and inference outside them. Synchronous database phases run in worker threads because blocking PostgreSQL locks on an async event loop caused a reproduced concurrent-request stall. A fresh disposable PostgreSQL check after the correction produced one operation from four parallel requests.

Voice is text input only: review/edit, explicit use, then existing Submit/Evaluator. Local-only browser TTS speaks the displayed question. No polishing model, second evaluator, inferred voice traits, new agent or inference ledger. AgentCall remains authoritative for assessment model calls.

Keep one API process until multi-process recovery, sustained load and abrupt parent-crash cleanup are verified. CPU self-hosting is the measured path; GPU needs hardware/runtime benchmarks, and managed providers need explicit privacy/billing authorization. None of these future alternatives constitutes Stage 8 implementation.
