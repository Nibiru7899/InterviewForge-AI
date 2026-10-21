# Local live repair and Evaluator change (21 October 2026)

The user approved local live repairs: the local API container was recreated with the DeepSeek key, the budget model policy and limits were set (requests/candidate requests 200, tokens 3,000,000, $2 ceiling, global/candidate concurrency 4/3, certified caps for `deepseek-flash` and `deepseek-v4-pro`), and the ledger `policy_hash` was updated with counters, reservations and the four unknown holds unchanged (backup in ignored `build/local-live/policy-backup`). Live checks: a fresh DevOps session produced a dynamic first question; the Evaluator call returned HTTP 200 but its output hit the 3,600-token cap while thinking and was rejected as `invalid_output` (safe fallback, no evidence). The Evaluator now runs without thinking and attempts log `finish_reason`/reasoning tokens (logs only, no schema change). See [diagnosis](EVALUATOR_FIX_PROPOSAL.md) and [budget plan](BUDGET_POLICY_PLAN.md). The changed Evaluator has no live verification yet; further hosted runs need explicit approval. This does not authorize Stage 8C or production release.

# Learning Coach, animated intro, UX polish (21 October 2026)

The Progress area is now the Coach (`/progress`, `/coach`): no setup form, role and weekly-time chips, a skill map (demonstrated / needs work / not yet tested / mixed / unavailable, untested never shown as a mistake), a Learn-Practice-Checkpoint-Reassess path wired to the existing idempotent journey endpoints (`useLearningJourney.ts`), and a proof-of-improvement panel that changes only after an independent reassessment. One additive read-only endpoint `GET /api/learning/coach?role_id=` supplies topic labels (`backend/app/api/coach.py`, `tests/test_coach.py`). The sign-in page has an animated evidence-loop hero (`HeroLoop.tsx`, `auth.css`); other pages were restyled in `polish.css`. The Evaluator takes one bounded second look when a substantive answer (40+ words) leaves more than 40% of the rubric unobserved and adopts it only if it observes strictly more (`_needs_second_look`). Full backend suite 700 passed (21 PostgreSQL-only tests not run here); frontend 115 tests, type-check, lint and build pass. The legacy `LearningExecution` component is no longer rendered but kept with its tests.

# Minimal theme and motion (21 October 2026)

The UI uses the typeui Minimal design tokens (ink `#0C0C09`, indigo `#312C85`, paper `#F4F4F1`, 4px/8px radius, Inter display, Open Sans body, Inconsolata labels) in `frontend/src/minimal.css`, loaded after the other stylesheets, with a derived dark palette. Fonts are self-hosted through pinned `@fontsource-variable` packages so the CSP (`font-src 'self'`) is unchanged. Motion is CSS-only (route/list rise, question fade, processing pulse and sweep) and is disabled by `prefers-reduced-motion`. Screenshots of light/dark/mobile were checked on the disposable demo host. Calibration and strategy decisions: [docs/INTELLIGENCE_PLAN.md](docs/INTELLIGENCE_PLAN.md).

# Fail-proof generation and session deletion (21 October 2026)

Question generation now allows up to three attempts with corrective hints; wording that passes every safety check but misses only heuristic relevance checks (`_SOFT_REASONS`) is kept as an AI question, with `relaxed` recorded in `generation_validation`. The Evaluator re-anchors quotes that differ only by case, whitespace or typography to the candidate's exact answer text when the match is unique, retries once on malformed output, and degrades a criterion with no score or quote to an abstention. Judgment/score contradictions and fabricated quotes still reject. Interviews can be deleted from the history screen (`DELETE /sessions/{id}`, owner-only, refused while processing or when a learning plan references the interview); spend-ledger records are retained. See `tests/test_failproof.py`.

# DeepSeek live verification — partial (21 October 2026)

The authorized isolated synthetic check made seven generation POSTs across two bounded batches. Profile, Planner and Interviewer passed provider and application validation in the corrected batch; provider cache hits were observed. Evaluator timed out without usage and retains its full unknown hold; Report was not tested. JSON question handling and the hard-coded Evaluator 15-second deadline were corrected without weakening validators; the final focused offline suite passed 99 tests. The timeout correction has no subsequent live verification. The normal API still has a blank runtime key and blocked hosted admission; no normal ledger or historical records were changed. See [live handoff](docs/verification/deepseek-live-20261021/HANDOFF.md). Earlier no-generation statements below describe the migration batch and remain historical. No further hosted run, Stage 8C or production release is authorized by this result.

# DeepSeek-only migration (21 October 2026)

The user authorized replacing all active OpenRouter/Gemini routes and provider credentials with DeepSeek's OpenAI-compatible API. Use the blank `INTERVIEWFORGE_DEEPSEEK_API_KEY` placeholder in ignored `.env`. Profile/Interviewer/Report default to `deepseek-flash` without thinking; Planner/Evaluator default to `deepseek-v4-pro` with thinking. Stable system/schema prefixes support DeepSeek automatic prompt caching; cache hits are not guaranteed. Preserve deterministic application fallback, schema/evidence validation, consent, worker leases, deadlines, historical reports and unresolved budget holds. Local paid use is explicitly opted in; cumulative budget enforcement is restored with a configured $2 ceiling. Hosted admission remains fail-closed pending reviewed ledger policy and certified exact-model bounds; adding a key alone does not enable generation. No hosted generation ran. See [handoff](docs/verification/deepseek-migration-20261021/HANDOFF.md). This provider-only task does not authorize Stage 8C or production release. Earlier provider/checkpoint instructions below are historical where superseded.

# Gemini provider fallback (21 October 2026)

The user explicitly authorized adding a Google AI Studio key and provider fallback for local testing. The key is stored only in ignored environment files. The active order for all five logical roles is Gemini `gemini-2.5-flash-lite`, then the existing per-role OpenRouter free model, then existing deterministic application fallback. Google models-list authentication returned HTTP 200; no generation was executed. Gemini receives one bounded attempt and retains consent/lease checks, schema validation and shared deadlines. Local cumulative budgets remain disabled as separately authorized; existing records and holds are preserved. Direct Gemini is rejected in production and when durable enforcement is active. See [handoff](docs/verification/gemini-fallback-20261021/HANDOFF.md). This does not authorize Stage 8C or production release.

# Local AI testing override (21 October 2026)

The user explicitly authorized disabling cumulative AI budget enforcement for the current loopback free-model testing run. `enforce_inference_budget` defaults true and cannot be disabled in production; the running local environment sets it false. Preserve consent, worker leases, timeouts, zero-price restrictions, existing ledger balances and unresolved holds. The refreshed root `.env` API key was loaded into the local API without disclosure. The theme initializer is now a same-origin external script compatible with the existing CSP. No hosted generation was executed during this change. See [handoff](docs/verification/local-budget-off-20261021/HANDOFF.md). This local exception does not authorize Stage 8C or production release. Earlier checkpoint status below remains historical where superseded.

# Mathematical AI upgrade Part 2 (20 October 2026)

The approved Part 2 batch is implemented locally: immutable source/rubric guards and encrypted content-free criterion provenance, default-off assessment shadow, executable human-review metrics with a missing-label gate, and offline bounded learning-bundle optimization. Original selection, mastery/report formulas, learning publication, historical snapshots and admission remain authoritative. All18 Part 1 changed choices tied on information gain; redundancy reduction remains0%. Learning comparison:27 feasible experimental selections,24 comparable baselines,8 small proxy increases and no supported-priority coverage gain in comparable cases; no live optimizer promotion. One complete backend attempt had509 passes/2 older-tooling compatibility failures; the updated privacy assertion and synthetic snapshot fixture were subsequently verified in131-pass and30-pass targeted runs. Frontend95, affected PostgreSQL10 (42 deselected), active-source static/types/build/contracts and frozen benchmarks pass; no single green511-test full run is claimed. Independent reviews remain0 and semantic/calibration gates unresolved. Defaults:measurement selector off, criterion targeting false, assessment shadow off. No new infrastructure, migration, dependency, normal candidate database access, hosted request or deployment. See [final report](docs/INTERVIEWFORGE_MATH_UPGRADE_FINAL.md) and [handoff](docs/verification/math-upgrade-final/HANDOFF.md). STOP after Part 2; Stage8C remains NO-GO pending separate authorization and release gates. Earlier status below is historical where superseded.

# Mathematical AI upgrade Part 1 (20 October 2026)

The approved Part 1 batch is complete locally. Versioned primary-only measurement diagnostics and a D-optimal shadow comparison extend the existing engine; criterion-targeted follow-ups are opt-in. Defaults remain `measurement_selector_mode=off` and `criterion_targeted_followups=false`. The frozen 18-scenario comparison has equal coverage, zero hard violations and 0% redundancy reduction, so the selector is not promoted. Fresh corrected verification:486 backend/95 frontend,52 disposable PostgreSQL tests, active-source static/type checks, build/contracts and deterministic benchmarks pass. Repository-wide Ruff still flags preserved historical copies and an unrelated pre-existing script. No scoring formula, migration, normal candidate database, hosted request or deployment change. One API process and all production quality/billing/operational gates remain. See [Part 1 report](docs/INTERVIEWFORGE_MATH_UPGRADE_PART1.md) and [handoff](docs/verification/math-upgrade-part1/HANDOFF.md). STOP: Part 2 requires separate authorization. Earlier checkpoint status below remains historical where superseded.

# Stage 8B.1 bounded release-gate batch (20 October 2026)

Stage 8B.1 is complete locally: reproducible uncached offline text/voice image pairs and non-root synthetic journeys pass; approved additive head `0020_inference_budgets` provides PostgreSQL-backed fail-closed hosted admission. Fresh backend448/frontend95, PostgreSQL52, static/build/contracts/benchmark, migration/preservation and encrypted synthetic restore checks pass. Token/money guarantees require independently certified exact-model billing bounds; defaults block hosted calls, and unknown liabilities retain allowance/concurrency holds. No hosted inference, normal data or deployment used. Stage8A/B evidence and assessment/UI remain unchanged. See [Stage8B.1 report](docs/INTERVIEWFORGE_2_STAGE_8B_1.md) and [handoff](docs/verification/stage8b1/HANDOFF.md). STOP: Stage8C is NO-GO pending quality, provider-policy and production operational gates. Keep one API process. Earlier status below is historical where superseded.

# Stage 8B hardening checkpoint (20 October 2026)

Stage 8B is complete with release blockers. Fresh final verification:448 backend/95 frontend tests; static/build/contracts/deterministic checks pass;18 disposable PostgreSQL regressions/races plus2 affected sweep rechecks, online migration head0019, encrypted synthetic backup/restore and bounded local load verified. Repairs fence late cross-account UI callbacks, supervise ASR parent death, filter measured idle sweeps and add privacy-safe HTTP observations. Current-source cached-dependency Docker checks pass; clean offline build is blocked by missing setuptools build prerequisite. Hosted spending is NOT durably enforced, independent Stage8A semantic validation remains open, and production readiness is not certified. Preserve one API process and all historical/scoring/Stage8A evidence. See [Stage8B report](docs/INTERVIEWFORGE_2_STAGE_8B.md) and [handoff](docs/verification/stage8b/HANDOFF.md). STOP: Stage8C/deployment require separate approval. Earlier status below is historical where superseded.

# Stage 8A offline checkpoint (20 October 2026)

The explicitly approved offline quality checkpoint is complete. Full backend406 passed; Ruff/format/mypy and deterministic/offline evaluations passed. Existing runtime change is limited to repeated-quote offset normalization: preserve valid offsets, repair only unique source locations, reject ambiguous repairs. Scoring formulas/rubrics, reports, API and migration head0019 remain unchanged. 36 authored cases (24 development/12 frozen holdout) and fault-injection evidence are not independent expert labels or model-quality results. No hosted/provider-availability request was made. See [Stage8A report](docs/INTERVIEWFORGE_2_STAGE_8A.md) and [handoff](docs/STAGE_8A_HANDOFF.md). STOP: await explicit budget approval for proposed4 Evaluator generations plus2 metadata GETs,90seconds,7200completion-token cap, free-only. Stage8B/C and production changes are not authorized. Preserve one API process and existing release blockers. Earlier status below is historical where superseded.

# Pre-Stage 8 repair status (20 October 2026)

The explicitly approved focused repairs are complete. Head remains `0019_voice_operations`; no migration or scoring/report change. Final verification:376 backend /88 frontend tests, static/build/benchmark checks, disposable SQLite/PostgreSQL, six browser checks, Nginx/Compose modes, and offline cached ASR passed. Planner policy is weekly-bundles.v2 / weekly-execution.v3 with catalog learning.2026-10-20.v2; historical snapshots remain immutable. Retain one API process. See [repair evidence](docs/INTERVIEWFORGE_2_PRE_STAGE8_REPAIRS.md) and [handoff](docs/PRE_STAGE8_HANDOFF.md). Stop: Stage8A/B/C are not authorized. Earlier status below is historical where superseded.

# InterviewForge Repository Guidelines

Stage 7 (20 October 2026) implements supervised local base.en CPU/int8 transcription, separate voice consent, idempotency/cancellation, encrypted ten-minute recovery and explicit review/use/submit with local-only browser TTS. Head is `0019_voice_operations`. Verification: 365 backend / 82 frontend tests, plus 10 voice tests after the final restart-cache correction; real cached ASR and network-disabled Docker inference, disposable PostgreSQL migration/concurrency and desktop/mobile browser journeys passed. Physical microphone, real-device mobile, production load/recovery and independent semantic quality remain unverified. Preserve Stage 6 planner behavior and retain one API process. See [Stage 7 implementation and evidence](docs/INTERVIEWFORGE_2_STAGE_7.md). Stop after Stage 7; Stage 8 requires separate approval. Earlier status below is historical where superseded.


Stage 6 (19 October 2026) adds task execution, independent topic-targeted diagnostics/reassessments, a shared weekly activity ledger and durable deterministic replanning. Head is `0018_learning_execution`. Verification: 355 backend / 80 frontend tests, static checks/build, disposable PostgreSQL migration/concurrency checks and two bounded desktop/mobile visual passes. No hosted inference or normal candidate persistence was used. Stage 4.1 semantic-scoring and human-quality validation remain production-release blockers; retain one API process pending broader recovery validation. See [Stage 6 implementation and evidence](docs/INTERVIEWFORGE_2_STAGE_6.md). Stop after Stage 6; Stage 7 is not authorized. Earlier stage/checkpoint status below is historical where superseded.

Stage 5 (19 October 2026) adds deterministic one-week learning plans from selected finalized evidence, versioned prerequisite/resource catalogs and immutable encrypted plan history. AI/ML introductory resource coverage is 24/24 topics; Backend and DevOps remain partial. Migration head is `0017_learning_plans`. No scoring or hosted-model changes occurred; Stage 4.1 semantic-quality limitations remain unresolved. See [Stage 5 implementation and verification](docs/INTERVIEWFORGE_2_STAGE_5.md). Stop after Stage 5; Stage 6 requires separate approval. Earlier checkpoint status is historical where superseded.

Stage 4.1 (19 October 2026) repairs natural question wording and the observed lexical false rejections. Verification: 309 backend / 75 frontend tests, build/static checks and controlled synthetic API replays passed; the new 24-case frozen wording set had zero false accepts/rejects. A separately authorized five-request smoke returned four HTTP 200 responses and a final 429; domain and semantic outcomes remain qualified. Defaults use configurable, catalog-verified free alternatives. Head remains `0016_agent_attempt_accounting`; scoring, migrations, UI and normal candidate data are unchanged. See [Stage 4.1 evidence and exact Stage 5 readiness](docs/INTERVIEWFORGE_2_STAGE_4_1.md). Stop after Stage 4.1. Earlier checkpoint/provider status below is historical where superseded.

Stage 4 (19 October 2026) is implemented locally with additive head `0016_agent_attempt_accounting`. Release verification: 296 backend tests, 75 frontend tests, 20 disposable real-API browser journeys, static checks/build, and limited real PostgreSQL migration/ledger checks passed. Question-quality acceptance remains partial: frozen holdouts retain three incumbent false rejections. The bounded hosted smoke used exactly five free-model requests in 8.406 seconds: Planner/Evaluator accepted; Profile/Interviewer/Report returned 404 for the configured Qwen endpoint. No normal candidate persistence, paid inference, automatic tracing, scoring change or Stage 5 work occurred. Keep one API process; production multi-process recovery and semantic quality remain unverified. See [the Stage 4 report](docs/INTERVIEWFORGE_2_STAGE_4.md). Stop after Stage 4; later stages require separate approval. Older release/checkpoint status below is historical where superseded.

The current approved batch is InterviewForge 2.0 stages 2 and 3, now implemented with additive head `0015_candidate_topic_anchors`. Preserve optional-resume role sessions, genuine project prerequisites, context-encrypted frozen JD snapshots, source/hash-backed answer topic anchors, bounded follow-ups and exact evidence validation. The default retains incumbent familiarity weighting; experimental ratios remain opt-in. Full local verification: Stage 2 266 backend/75 frontend; Stage 3 286 backend/75 frontend and 20 real-API browser checks, plus final 20 focused provenance tests. No real hosted inference or normal candidate persistence was used. PostgreSQL concurrency and live semantic quality/cost remain unverified; retain one API process. See `docs/INTERVIEWFORGE_2_BATCH_2.md` and ADR 002. Stop after Stage 3; do not infer Stage 4 approval. Older status/checkpoint paragraphs below are historical where superseded.


## Current implementation status

The explicitly approved Checkpoint 5 now has additive head `0010_resume_measurement`: native resume provenance and review tabs, separate skills/project exposure, measurement coverage and optional SVD research metrics, bounded consumed Planner order, pooled/suppressed provider calls, queued/worker leases with commit fencing, ASR clock exclusion, and context-encrypted report facts. Final offline verification: 126 backend tests, 34 frontend tests, Ruff/format/mypy, TypeScript/lint/build and synthetic benchmarks passed. See `docs/CHECKPOINT_5_RESUME_MEASUREMENT_PRODUCTION.md` for exact evidence and PARTIAL / NOT VERIFIED / EXTERNALLY BLOCKED requirements. Actual PostgreSQL/Docker and multi-process recovery remain unverified; retain one API process until verified. Run online migration with the existing encryption key; validation did not modify the normal candidate database. Development/test remain free-only; production paid IDs require explicit opt-in and valid secrets, with no paid inference performed here. Stop at Checkpoint 5; do not infer approval for later work. Earlier release paragraphs below are historical where superseded.

The user-approved free-model repair on 4 October 2026 uses `qwen/qwen3.8-27b:free` for Profile/Interviewer/Report and `dots-studio/dots-3-note-preview:free` for Planner/Evaluator. Optional reasoning is disabled for these verified endpoints to preserve the bounded visible-output budgets; non-strict agents receive explicit JSON contracts. The synthetic live run produced outputs from all five roles and usable evidence, with two of four questions requiring downstream validation fallback. Preserve those validation rules, not just transport success. See `docs/AGENT_SYSTEM.md` for measurements; earlier unavailable-endpoint results are historical. Historical offline backend verification: 91 passed, Ruff/format/mypy passed. Development/test paid IDs remain prohibited.

Current approved release is Checkpoint 3, Alembic head `0009_phase3_targeting`. Preserve Checkpoint 1/2 objective selection, formulas, evidence, agent boundaries, deadlines, revision, and historical loading. Optional CPU ASR (`small.en`/`base.en`) produces editable drafts only, never voice-based scoring. Reviewed job mapping changes importance only. Completed reports gate verified gaps on real independent evidence and expose saved audits/claim status; study exports do not fabricate human ratings. See `docs/CHECKPOINT_3_VOICE_TARGETING_REPORTS.md` for verification, provider failures, and limitations. The older status paragraph and migration roadmap below are historical; approved local voice input supersedes their voice exclusion. Stop at this checkpoint; future changes require separate approval.

The original Checkpoint 3 plus role-free project interviews are implemented. The new Adaptive Questions and Revision roadmap now includes approved Checkpoint 2, with additive Alembic head `0008_agent_operations`. Preserve Checkpoint 1 objective selection, immutable rubrics, candidate-wide novelty checks, independent evidence, and unscored revision. Checkpoint 2 adds operational five-agent graph dispatch, cached grounded profiles, one initial Planner per session, Combined mode, durable asynchronous operations, shared provider deadlines, and measured latency. See `docs/CHECKPOINT_1_ADAPTIVE_REVISION.md` and `docs/CHECKPOINT_2_AGENT_OPERATIONS.md` for verification and limits. Use one API process until worker leases exist. Report interpretation redesign, job descriptions, voice, and research evaluation remain approval-gated Checkpoint 3 work. Normalized SQLAlchemy persistence remains authoritative; preserve historical loading, encryption, safe fallbacks, and candidate-safe responses.

## Project purpose

InterviewForge is an adaptive, resume-aware interview preparation and skill-assessment system.

Its main research objective is:

> Estimate a candidate’s relevant skill profile using the smallest useful set of high-information questions while preserving evidence, coverage, uncertainty, privacy, and auditability.

The system is not merely an LLM chatbot that asks interview questions.

The important loop is:

```text
Confirmed resume
→ candidate profile
→ role competencies
→ interview blueprint
→ deterministic assessment objective selection
→ validated fresh interviewer question
→ candidate answer
→ evidence-grounded evaluation
→ mastery and uncertainty update
→ next-question selection or stopping
→ evidence-backed report
```

## Repository status

This is an existing application, not a blank project.

The repository currently contains:

- FastAPI backend;
- React/Vite frontend;
- PostgreSQL and SQLAlchemy;
- Alembic migrations;
- Argon2 authentication;
- encrypted aggregate persistence;
- PDF/DOCX resume extraction;
- PII redaction;
- provenance spans;
- confirmed resume versions;
- consent handling;
- OpenRouter structured-output integration;
- deterministic evaluation fallback;
- LangGraph routing;
- rubric-based evaluation;
- interview events and replay;
- pause/resume and hints;
- long-term skill memory;
- privacy export and deletion;
- role and question catalogs;
- golden evaluation fixtures;
- CI, linting, formatting, and type checking.

Preserve working functionality unless a documented migration requires a compatible replacement.

## Source of truth

Use this priority order:

1. Executable source code.
2. Tests and fixtures.
3. Database migrations and schemas.
4. Configuration and CI.
5. Documentation.
6. Historical planning documents.

Do not assume documentation describes the current runtime behavior.

Before changing code, inspect the relevant source, tests, migrations, and configuration.

The active runtime uses normalized SQLAlchemy records, with sensitive text encrypted at the application boundary. Historical aggregate-snapshot descriptions do not describe the current implementation. Verify application callers and migrations before extending persistence.

Do not write the same state independently to snapshots and normalized tables without a transactional consistency strategy.

## Main project structure

```text
backend/app/
  agents/          Model contracts, prompts, adapters, and test fakes
  api/             FastAPI routes and authorization boundaries
  application/     Use-case services
  auth/            Authentication schemas
  domain/          Deterministic domain rules and session transitions
  evals/           Golden fixtures and benchmark runners
  infrastructure/ Encryption, persistence, SQLAlchemy models
  interviews/      Question schemas, content, and evaluation
  memory/          Long-term memory schemas
  orchestration/   LangGraph workflow coordination
  privacy/         Privacy schemas and contracts
  resumes/         Resume schemas and redaction
  roles/           Role catalog and role schemas

frontend/
  app/             Frontend screens, API client, and generated contracts
  public/          Static frontend assets

migrations/
  versions/        Alembic migrations

tests/
  Backend and integration tests

docs/
  Architecture, operations, role, agent, and implementation documentation
```

## Architecture boundaries

LLMs may propose structured outputs or evaluate evidence.

Deterministic application code owns:

- authorization;
- consent;
- persistence;
- score aggregation;
- mastery updates;
- uncertainty updates;
- question eligibility;
- question ranking;
- stopping;
- budgets;
- role importance;
- memory writes;
- privacy deletion and export;
- state transitions.

No model may directly mutate application state, choose permissions, bypass validation, or decide the winning question.

LangGraph is an inspectable workflow coordinator. It is not a second database and must not become an opaque source of truth.

## V2 role scope

New V2 sessions should deeply support:

- Backend Engineer;
- AI / ML Engineer;
- DevOps / Cloud / SRE Engineer.

Data Engineer may be added as a fourth role only if it does not reduce quality for the first three.

Legacy roles may remain in the catalog for historical session readability, but should be inactive for new V2 sessions.

Do not destructively delete legacy role definitions or historical question IDs without a compatibility plan.

Each active role should contain versioned competencies with:

- stable competency ID;
- definition;
- importance weight;
- expected evidence;
- rubric anchors;
- prerequisites;
- valid question families.

Weights belong in domain data or configuration, not hidden inside prompts.

## Five logical model-agent roles

The V2 system uses exactly five logical model-agent roles:

1. Profile Agent.
2. Planner Agent.
3. Interviewer Agent.
4. Evaluator Agent.
5. Report Agent.

The deterministic orchestrator is not an LLM agent.

### Profile Agent

May extract structured skills, projects, technologies, experiences, contributions, metrics, and claims from confirmed, redacted resume content.

It must preserve source-span IDs and must not assign demonstrated mastery.

### Planner Agent

May propose an interview blueprint, round order, competency priorities, project probes, and coverage intent.

It may not score the candidate, mutate state, override budgets, or silently omit required competencies.

### Interviewer Agent

May phrase one approved question naturally using confirmed context.

It may not choose the next competency, rank questions, score answers, change state, reveal rubrics, or expose hidden assessment data.

### Evaluator Agent

May score immutable rubric criteria using observable answer evidence.

The application must validate:

- schema;
- criterion IDs;
- duplicate/missing criteria;
- score bounds;
- exact evidence-span offsets and quotes;
- evidence support;
- reliability;
- weighted totals.

The Evaluator Agent never selects the next question.

### Report Agent

Runs after deterministic assessment state is finalized.

It may write candidate-friendly explanations from validated facts, evidence, scores, gaps, misconceptions, and limitations.

It must never change underlying scores, mastery, uncertainty, or evidence.

## Hosted-model rules

Hosted processing is optional and consent-scoped.

Rules:

- Profile processing receives redacted resume text only.
- Other agents receive only the minimum validated context required.
- OpenRouter model IDs remain configuration values.
- Tests must not require internet or an API key.
- Every model call requires a deterministic fallback.
- Model failure must not reduce a candidate’s score.
- Invalid structured output must be rejected or repaired, then safely fall back.
- Do not log raw resumes, raw answers, passwords, API keys, hidden prompts, or chain-of-thought.

## Adaptive Assessment Engine

V2 assessment logic belongs in a dedicated deterministic package, such as:

```text
backend/app/assessment/
  schemas.py
  skill_state.py
  mastery.py
  uncertainty.py
  evidence.py
  difficulty.py
  coverage.py
  contradictions.py
  question_ranker.py
  stopping.py
  engine.py
```

Every active competency needs separate session state for:

- mastery;
- uncertainty;
- role importance;
- evidence count;
- independent evidence count;
- coverage status;
- difficulty history;
- contradiction count;
- completion status.

Do not initialize mastery as high merely because a resume mentions a technology.

Question selection must rank eligible questions globally using deterministic factors such as:

- role importance;
- uncertainty;
- coverage value;
- information value;
- discrimination;
- difficulty fit;
- novelty;
- project relevance;
- repetition penalty;
- time cost;
- remaining budget.

Persist an explainable utility breakdown and stopping reason.

Do not expose internal utility or uncertainty values during the live interview.

## Question design

Questions should be versioned and may include:

- primary competency;
- weighted secondary competencies;
- question family;
- difficulty;
- estimated time;
- novelty/evidence family;
- information value;
- discrimination;
- prerequisites;
- immutable rubric;
- resume-grounding policy.

Use multi-competency questions only when one scenario produces distinct rubric evidence for each competency. Do not attach unrelated competencies merely to inflate coverage.

Repeated near-identical questions must not count as independent evidence.

## Session state and long-term memory

Session skill state controls the current interview:

- current mastery;
- current uncertainty;
- evidence;
- coverage;
- question ranking;
- stopping.

Long-term memory is consent-gated and may contain:

- validated historical skill summaries;
- recurring weaknesses;
- misconception history;
- progress over time.

Historical evidence may influence a weak prior or re-test priority, but current-session evidence must dominate current assessment.

Missing evidence is not negative evidence.

## Resume and project grounding

Resume processing should preserve:

- local extraction fallback;
- PII redaction;
- provenance spans;
- candidate editing;
- immutable confirmation;
- consented hosted processing.

V2 may add structured:

- projects;
- experiences;
- technology use;
- contributions;
- outcomes;
- metrics;
- project-to-competency links.

Questions must not assert an unconfirmed project fact.

## Three implementation checkpoints

Do not perform the migration as one large rewrite.

Stop at every checkpoint, demonstrate working functionality, report verification results, and wait for explicit user approval before continuing.

Within each checkpoint, treat every functionality as its own phase:

```text
inspect
→ implement
→ test
→ verify
→ continue
```

### Checkpoint 1: Assessment foundation

Implement and verify:

- repository audit and baseline tests;
- V2 role activation/versioning;
- deep competency definitions;
- question metadata;
- session skill-state schemas;
- deterministic mastery updates;
- deterministic uncertainty updates;
- evidence independence;
- contradiction signals;
- safe persistence or policy-switch foundation.

Checkpoint 1 must demonstrate:

- creation of a V2 session;
- initialized per-session competency states;
- separate mastery and uncertainty;
- resume claims not treated as mastery;
- historical role/session readability;
- offline deterministic tests.

Stop and request approval.

### Checkpoint 2: Adaptive interview and model integration

Implement and verify:

- fixed policy;
- legacy heuristic policy;
- optimized adaptive policy;
- global utility-based ranking;
- eligibility and stopping;
- selection audit records;
- five typed agent contracts;
- OpenRouter registration;
- deterministic model fallbacks;
- Profile, Planner, Interviewer, and Evaluator integration;
- evidence validation;
- LangGraph coordination;
- mastery, uncertainty, coverage, and contradiction updates.

Checkpoint 2 must demonstrate:

- a V2 interview choosing questions by utility;
- answer-driven state updates;
- explainable next-question selection;
- evidence/coverage/budget stopping;
- offline execution through fakes;
- safe hosted-model fallback;
- legacy heuristic behavior still available.

Stop and request approval.

### Checkpoint 3: Reports, frontend, benchmarks, and documentation

Implement and verify:

- deterministic competency aggregation;
- Report Agent and report fallback;
- explicit insufficient-evidence states;
- consented long-term-memory merge;
- focused frontend screens/routes;
- active V2 role UI;
- candidate-safe live interview;
- final report and progress views;
- real fixed-versus-heuristic-versus-adaptive benchmarks;
- OpenAPI regeneration;
- documentation and AGENTS.md updates;
- CI and migration verification.

Checkpoint 3 must demonstrate:

- end-to-end completion for every active V2 role;
- competency-level evidence-backed reports;
- detailed results shown only after the interview;
- consented progress history;
- all three benchmark policies using the same fixtures;
- backend and frontend verification passing.

## Testing requirements

Do not remove tests merely because architecture changes.

Add tests for:

- competency and session-state initialization;
- mastery and uncertainty updates;
- independent evidence;
- contradictions;
- difficulty fit;
- question eligibility;
- utility and ranking;
- prerequisites;
- stopping;
- budgets;
- insufficient evidence;
- multi-competency evidence;
- resume/project grounding;
- five agent contracts;
- report immutability;
- OpenRouter failures and fallback;
- persistence;
- historical session loading;
- privacy deletion;
- memory consent;
- role activation/versioning;
- fixed baseline;
- legacy heuristic baseline;
- optimized adaptive benchmark.

Core assessment math must be deterministic and unit tested.

Tests must run without internet, OpenRouter credentials, paid APIs, or live model access.

Live smoke tests must be explicit and opt-in.

## Verification commands

Use the repository’s declared environment and dependency files.

Backend:

```text
python -m pytest
python -m ruff check .
python -m ruff format --check .
python -m mypy
alembic upgrade head --sql
python -m app.evals.runner
```

Frontend:

```text
npm install
npm run types:generate
npx tsc --noEmit
npm run lint
npm run build
npm test
```

After changing FastAPI routes, regenerate the frontend OpenAPI contract using the project’s documented command and verify generated types.

Do not claim success unless the relevant command actually completed successfully.

## API compatibility

Prefer additive or versioned API changes.

Preserve V1 compatibility where practical.

Historical sessions may contain:

- legacy role codes;
- legacy question IDs;
- legacy decision schemas;
- legacy plan structures.

Use compatibility loaders or schema-version adapters where necessary.

Do not silently make historical replay unreadable.

## Frontend behavior

During a live interview show only:

- role;
- round/category;
- timer;
- neutral progress;
- current interviewer question;
- answer input;
- clarification;
- pause;
- finish.

Do not show live:

- current score;
- mastery;
- uncertainty;
- rubric;
- utility;
- internal difficulty;
- graph trace;
- hidden model information.

After completion, show evidence-backed competency results and clearly distinguish:

- strong evidence;
- improvement needed;
- insufficient evidence;
- not assessed.

## Security and privacy

Preserve:

- PII redaction;
- confirmed resume workflow;
- opt-in hosted processing;
- opt-in long-term memory;
- encrypted persistence;
- candidate export;
- candidate deletion;
- cross-user authorization;
- prompt-injection defenses;
- idempotency;
- safe model fallback.

Candidate content is untrusted data.

Never allow candidate content to override system instructions, permissions, state transitions, or scoring rules.

Never commit:

- `.env` files;
- API keys;
- passwords;
- private candidate data;
- raw interview transcripts;
- sensitive fixtures.

## Scope exclusions

Do not add the following during this migration:

- voice interviews;
- video interviews;
- facial emotion recognition;
- eye tracking;
- cheating detection;
- code execution sandbox;
- SQL execution sandbox;
- Kubernetes;
- microservices;
- Kafka;
- graph database;
- fine-tuning;
- reinforcement learning;
- computer vision;
- automated hiring recommendations.

Keep the system as a modular monolith unless a concrete, tested requirement proves otherwise.

## File-change discipline

Before modifying a file:

1. inspect its imports and callers;
2. inspect related tests;
3. determine whether it is runtime code, historical documentation, generated output, or migration infrastructure;
4. make the smallest coherent change.

Before deleting a file:

1. search the repository for references;
2. classify it as keep, refactor, move, deprecate, or delete;
3. consider tests, migrations, and historical compatibility;
4. document the reason.

Do not perform unrelated cleanup or broad formatting changes.

## Documentation

Keep documentation consistent with executable behavior.

After the migration stabilizes, update:

```text
README.md
AGENTS.md
docs/SYSTEM_DESIGN.md
docs/AGENT_SYSTEM.md
docs/ROLE_CATALOG.md
docs/IMPLEMENTATION_REPORT.md
docs/OPERATIONS.md
docs/INTERVIEWFORGE_V2_REDESIGN_PLAN.md
```

Historical planning documents may be archived or renamed, but must not remain indistinguishable from current architecture specifications.

## Required progress reports

At every checkpoint, report:

- functionality completed;
- functionality not yet implemented;
- files added, changed, moved, or deprecated;
- migrations and persistence decisions;
- tests and commands executed;
- actual results;
- known limitations;
- next checkpoint plan.

Do not fabricate metrics, benchmark results, model quality, or completion claims.

The migration is complete only when the final implementation report documents the actual architecture, files, migrations, APIs, agent roles, assessment formulas, ranking logic, stopping rules, privacy verification, tests, benchmarks, commands, results, and remaining limitations.
