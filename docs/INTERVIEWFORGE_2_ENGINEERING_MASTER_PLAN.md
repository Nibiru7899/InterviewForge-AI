# InterviewForge 2.0 engineering master plan

Stage 5 (19 October 2026) adds deterministic one-week learning plans from selected finalized evidence, versioned prerequisite/resource catalogs and immutable encrypted plan history. AI/ML introductory resource coverage is 24/24 topics; Backend and DevOps remain partial. Migration head is `0017_learning_plans`. No scoring or hosted-model changes occurred; Stage 4.1 semantic-quality limitations remain unresolved. See [Stage 5 implementation and verification](INTERVIEWFORGE_2_STAGE_5.md). Stop after Stage 5; Stage 6 requires separate approval. Earlier checkpoint status is historical where superseded.

Current status: Batch 2 (stages 2 and 3) was separately approved and implemented sequentially. Stage 2 passed its acceptance gate before Stage 3 implementation. See [Stage 2](INTERVIEWFORGE_2_STAGE_2.md) and [Batch 2 actual results](INTERVIEWFORGE_2_BATCH_2.md). Stop after Stage 3; stages 4-8 remain proposals requiring approval. The original first-batch specification below is historical and was preserved.


Approved scope: Stage 0 audit and Stage 1 resume intelligence only. The owner's twelve amendments are acceptance requirements. No DSA, role expansion, dynamic anchors/70:30 policy, learning optimization, voice expansion, paid inference or frontend redesign in this batch. Preserve the dirty checkout and normal candidate database. Stop after Stage 1.

## Authoritative architecture

Retain the React/Vite frontend, FastAPI modular monolith, normalized SQLAlchemy/PostgreSQL state and additive Alembic history. LangGraph is bounded orchestration, not another database. Profile extracts claims; Planner proposes a bounded initial blueprint; Interviewer phrases approved objectives; Evaluator proposes rubric evidence; Report explains finalized facts. Deterministic services own authorization, evidence acceptance, scoring, novelty, selection, stopping, persistence and learning decisions. No sixth agent or duplicate inference gateway.

Target flow: confirmed target and optional profile → diagnostic objective → approved question → durable submitted answer → validated evaluation/context proposals → deterministic evidence update → next objective or stop → immutable report → learning plan → practice → independent reassessment → revised plan. Later features must share candidate identity, competency references and evidence provenance.

## Stages and gates

| Batch / stage | Reuse and additions | Contracts, storage and evidence required |
|---|---|---|
| 1 / 0 Audit | Existing tests, audits, security, operations, provider accounting, roles, reports | Cross-reference D01–D17, map the twelve priorities separately, establish actual isolated baseline. An unresolved critical scoring/authorization/data-loss/recovery defect blocks the gate. |
| 1 / 1 Resume | `resumes/service.py`, `structured.py`, `projects.py`, `application/profiles.py`, `agents/grounding.py`, `evals/resume_quality.py` | Freeze incumbent sources/results/times; add 12 development + 6 frozen challenge documents; compare native and improved native on identical inputs. Local OCR/layout experiment only if justified. Exact provenance and immutable confirmation required. No migration or public-contract change planned. |
| 2 / 2 Role/JD | `roles/catalog.py`, `roles/topics.py`, `application/job_targeting.py`, `sessions.py` | Reviewed shared-concept crosswalk preserving old IDs; versioned confirmed target snapshots. Required/preferred/contextual/ambiguous/unmapped requirements. Nullable resume support only for compatible role modes, with migration/API tests; never dummy resumes. New roles deferred. |
| 2 / 3 Adaptation | `assessment/objectives.py`, `ranker.py`, `application/interviews.py`, contradictions, agent contracts | Validated candidate-introduced anchors with exact spans, affirmation/denial, source/version and relevance. Hard eligibility/breadth/prerequisites/budgets precede familiarity. Compare incumbent, fixed, no-familiarity, 50/50, 70/30, 80/20. Promote only with evidence. |
| 3 / 4 Agent/cost | Existing adapters, services, graph, profile cache, blueprint and `AgentCall` | Prompt/task versions, per-attempt usage, atomic budget reservations/reconciliation, bounded failure controls. Compare Planner against no-Planner baseline. Distinguish transport, schema and domain acceptance; estimates are not bills. |
| 4 / 5 Learning | Competency prerequisites, reports, progress | Versioned hard/soft edges, cycle/reference checks, curated resources and immutable plans. Deterministic prerequisite eligibility and complete action bundles under weekly time budget. Unknown prerequisites may require diagnosis. No LLM needed for resource ranking. |
| 4 / 6 Reassessment | Revision, practice, evidence and durable operations | Separate resource/activity records from assessed mastery. Independent unseen scenarios, evidence-linked before/after comparisons and idempotent plan versions. Practice alone never raises mastery. |
| 5 / 7 Voice | Existing transcription, recording, live shell, drafts | Optional browser TTS, transcript review, explicit submission, cancellation and typed fallback. No emotion/accent assessment. Hardware/browser evidence required for voice claims. |
| 6 / 8 Production | Security boundaries, leases, deployment and migrations | Real PostgreSQL concurrency, restart/fencing, deletion races, backup/restore, load/cost, rollback and human quality evaluation. Local/demo/production profiles accurately disable unsupported capabilities. |

Stages within a batch execute sequentially with independent gates. Stages 2–8 are roadmap only and require subsequent approval. Complexity is medium-high for resume/voice and high for targeting/adaptation, governance, learning and production. Optional local extras are isolated and pinned; no new infrastructure service without measured need. Separately executable workers remain part of the monolith's codebase and state model.

## First-batch execution specification

1. Record interpreter, dependency versions, working directories, initial source hashes and frozen incumbent sources. Run full baseline backend/frontend tests and static checks against disposable synthetic persistence.
2. Resolve dispositions for all seventeen historical candidate findings. The prioritized twelve are P01 gap=D01; P02 unevaluated=D05; P03 contradiction=D02; P04 novelty=D03; P05 fallback=D04; P06 difficulty=D10; P07 resume=D07+D11; P08 rejected evidence=D14; P09 JD=D08+D09; P10 provider=D16; P11 Report acceptance (additional focus); P12 operation consistency (additional focus). Remaining original findings D06/D12/D13/D15/D17 remain individually tracked. A passing test does not establish subjective model quality or environment availability.
3. Freeze the existing nine native fixtures and measured outputs. Add eighteen quality documents, split twelve development/six holdout. Write the holdout manifest and hashes before improvements; seal baseline holdout results and do not inspect/tune against them until final evaluation. Security/malformed cases are a separate test suite and denominator.
4. Reproduce source/order/attribution/negation defects on development cases. Fix only demonstrated causes; preserve positive/negative/exposure/ambiguous distinctions and existing literal unknown skills. Reuse native libraries before considering heavy dependencies.
5. Verify references through redaction, candidate correction, encrypted serialization, profile cache and historical loading. Confirmations remain candidate-controlled. Existing session snapshots/reports are not rewritten.
6. Compare frozen incumbent and improved code on development data, then run the holdouts once after freezing the implementation. Six holdouts are preliminary regression evidence, not population accuracy. Record per-axis outcomes, processing times, allocations/process memory, calls/tokens/retries and unsupported capabilities.
7. Run focused tests per repair, then full final backend/frontend checks and isolated API/browser journeys. Preserve frontend, generated contracts and migration hashes. Publish actual outcomes and stop.

## Acceptance and failure behavior

No covered critical integrity/authorization/recovery failure may remain while claiming success. Reject invalid source offsets and unsupported ownership; unknown evidence is never weakness. Promotion requires useful development improvements without safety regression and an honest frozen-holdout report. If a candidate strategy fails, retain incumbent behavior for that class and disclose the limit. Missing OCR remains a recoverable explicit unsupported-input outcome, never fabricated text. Raw binaries are not retained by this batch.

Hosted processing is off by default. Deterministic parser improvements do not verify live Profile semantic quality. Optional explicitly enabled free-provider acceptance is capped at five HTTP requests and 90 seconds, stops at first 429 and never uses candidate data. No paid calls or automatic external tracing. Existing `AgentCall` is the usage source; no duplicate gateway.

When PostgreSQL is unavailable, finish available isolated checks with an explicit qualification and keep production/concurrency readiness blocked, as selected by the owner. Never start/reset/migrate/delete the normal candidate database. Offline SQL generation is not a substitute for online data migrations.

## Verification commands and documentation

Use the verified `.venv-checkpoint/Scripts/python.exe`, root cwd, explicit test settings before imports, hosted key cleared and disposable test directories. Run pytest with cache disabled, Ruff check/format-check, mypy, native quality benchmark and fresh/historical migration tests. In `frontend/`, run Vitest, app TypeScript checking, lint and build. Regenerate OpenAPI only for an actual public-contract change.

Maintain the completed stage record and parser evaluation, including baseline/final logs and manifests under `docs/verification/resume-intelligence/`. System-design documentation should explain ownership, ACID, optimistic revisions, idempotency, leases, at-least-once processing with at-most-once committed effects, backpressure, caching and rollback using actual code. Assessment-policy, agent/cost and learning-design documents mature with their stages; no empty placeholders. ADRs cover real decisions, alternatives, trade-offs, failure modes, cost, tests and revisit conditions.

## Skills and constraints

Inspected installed ecosystem-primer, FastAPI, security-best-practices (FastAPI/React/web references), PostgreSQL, LangGraph fundamentals/persistence, LangSmith tracing, frontend-design and design-system instructions. Applied deterministic graph/state ownership, isolated test configuration, encrypted provenance, explicit authorization and compatibility; no new graph checkpointer, telemetry service or frontend system is warranted. LangSmith is not configured as a requirement and no trace contents are exported. PostgreSQL guidance is generic, not an assumption of Supabase hosting.

This plan is an approved implementation contract, not evidence that future stages are implemented or production-ready. No commit/push/reset is authorized.
