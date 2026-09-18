# InterviewForge Repository Guidelines

## Current implementation status

Checkpoint 3 plus role-free project interviews are implemented. The live source of truth is normalized SQLAlchemy persistence managed by Alembic through `0006_role_free_projects`; the application no longer creates tables at startup. New project deep dives use confirmed project claims and six project dimensions without a role. Candidate reports, consented progress memory, clarification, active-time accounting, privacy export/deletion, five-role LangGraph tracing, OpenAPI-derived frontend types, and production Nginx serving are active. Preserve deterministic offline fallbacks, historical session compatibility, and the candidate-safe live response boundary.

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
→ deterministic question selection
→ interviewer wording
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

The active runtime currently uses encrypted aggregate snapshots. Normalized SQLAlchemy models and migration tables may exist without being used by live application services. Before extending persistence, identify the actual runtime source of truth and document the decision.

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
