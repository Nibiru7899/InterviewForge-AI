# InterviewForge: Complete Project Case Study Notes

> This document is the detailed technical and presentation reference for InterviewForge. It separates implemented behavior from future scope. The executable application, tests, migrations, and configuration are the source of truth when this document and an older plan differ.

## 1. Project identity

InterviewForge is a privacy-conscious, evidence-led interview preparation and skill-assessment platform. It combines a candidate's confirmed résumé and project context with adaptive AI-generated questions, evidence-grounded evaluation, deterministic assessment logic, and candidate-friendly reports.

The platform is intentionally not a generic chatbot. The model may propose text, extract claims, evaluate observable evidence, or write an explanation. Deterministic application code remains responsible for authorization, consent, persistence, question eligibility, scoring updates, budgets, stopping, privacy, and final report facts.

## 2. The problem

Traditional interview-preparation systems usually have one or more of these problems:

- fixed question banks that become repetitive;
- generic questions unrelated to the candidate's real projects;
- feedback that says a skill is weak without showing supporting evidence;
- no distinction between missing evidence and poor performance;
- opaque scoring that cannot be reproduced;
- insufficient handling of contradictions in answers;
- unclear processing of sensitive résumé data;
- fragile behavior when a hosted AI model is slow or unavailable.

InterviewForge addresses these problems by combining grounded generation with deterministic assessment control.

## 3. Main research and engineering objective

The main objective is to estimate a candidate's relevant technical understanding using the smallest useful set of high-information questions while preserving:

- evidence;
- coverage;
- uncertainty;
- privacy;
- auditability;
- candidate control;
- safe behavior when AI is unavailable.

## 4. Scope

### Implemented scope

- secure account creation and sign-in;
- consent-gated hosted AI processing;
- PDF/DOCX résumé upload and extraction;
- PII redaction;
- candidate review and immutable résumé confirmation;
- AI-assisted and deterministic project extraction;
- project editing and confirmation;
- adaptive role interviews;
- role-free project deep dives;
- free OpenRouter agent integration;
- deterministic fallbacks;
- evidence-based answer evaluation;
- role and project reports;
- skill-gap practice sessions;
- progress history;
- privacy export and account deletion;
- pause, resume, clarification, retry, and recovery;
- OpenAPI-derived frontend contracts;
- Docker/Nginx production configuration;
- LangGraph tracing for the five logical agents.

### Current active roles

1. Backend Engineer
2. AI / ML Engineer
3. DevOps / Cloud / SRE Engineer

### Explicit exclusions

Voice interviews, video interviews, facial analysis, eye tracking, cheating detection, code execution sandboxes, SQL sandboxes, automated hiring recommendations, microservices, Kafka, graph databases, and fine-tuning are not part of the current runtime.

## 5. Candidate journey

```text
Register
  -> Sign in
  -> Give consent
  -> Upload résumé
  -> Extract and redact text
  -> Review and confirm résumé
  -> Review and confirm projects
  -> Select Role Interview or Project Deep Dive
  -> Start session
  -> Receive adaptive question
  -> Submit answer
  -> Validate evidence and update state
  -> Continue, pause, or finish
  -> View report and skill gaps
  -> Review progress, export, or delete account
```

## 6. High-level architecture

```text
Candidate
    |
React + TypeScript frontend
    |
Nginx in production / Vite in development
    |
FastAPI API and application services
    |--------------------|---------------------|
Authentication       Resume/project       Interview/report/privacy
and consent          processing           workflows
    |--------------------|---------------------|
Deterministic assessment supervisor
    |
Eligibility -> ranking -> approved question -> evaluation -> state update -> stopping
    |
SQLAlchemy normalized persistence + PostgreSQL + Alembic
    |
Optional OpenRouter agents with deterministic fallbacks
```

### Runtime source of truth

Normalized SQLAlchemy records backed by PostgreSQL are the runtime source of truth. Alembic migrations define the schema. Sensitive content is encrypted before persistence at the application boundary.

### Modular monolith choice

The application is a modular monolith rather than a group of microservices. This keeps authorization, scoring, transactions, and candidate ownership easier to reason about while the product is still evolving.

## 7. Backend modules

### `backend/app/api`

Contains FastAPI routes, request schemas, response schemas, authentication dependencies, and candidate-safe response boundaries.

Important route groups include:

```text
/auth/register
/auth/login
/auth/me
/consent
/resumes
/resumes/{id}/confirm
/resumes/{id}/projects
/resumes/{id}/projects/extract
/resumes/{id}/projects/{project_id}
/roles
/sessions
/sessions/{id}/start
/sessions/{id}/live
/sessions/{id}/answers
/sessions/{id}/pause
/sessions/{id}/resume
/sessions/{id}/finish
/sessions/{id}/clarifications
/sessions/{id}/report
/sessions/{id}/skill-gaps
/progress
/privacy/export
/privacy/account
/models/readiness
```

The live response deliberately excludes mastery, uncertainty, rubrics, utility, prompts, model names, and diagnostics.

### `backend/app/auth`

Handles password hashing and authentication helpers. Passwords are never stored as plain text. Authenticated dependencies attach a user to each protected request.

### `backend/app/resumes`

Handles file validation, extraction, redaction, résumé versions, source spans, project extraction, project editing, and project confirmation.

### `backend/app/assessment`

Contains deterministic assessment behavior:

- skill state;
- mastery update;
- uncertainty update;
- evidence independence;
- contradiction handling;
- question definitions;
- project dimensions;
- ranking;
- prerequisites;
- policies;
- stopping.

### `backend/app/application`

Contains use-case services for interviews, sessions, reports, privacy, and progress. These services coordinate models and domain rules without giving model output direct authority.

### `backend/app/agents`

Defines typed contracts, OpenRouter transport, provider configuration, structured-output handling, repair paths, and deterministic fallback services.

### `backend/app/orchestration`

Contains the inspectable LangGraph workflow. LangGraph coordinates the five logical stages but does not become a second database or source of truth.

### `backend/app/infrastructure`

Contains SQLAlchemy models, database session configuration, migrations integration, and encryption utilities.

### `backend/app/evals`

Contains deterministic golden fixtures and the benchmark runner for comparing fixed, documented-heuristic, and optimized-adaptive policies.

## 8. Frontend architecture

The frontend uses React, TypeScript, Vite, and generated OpenAPI types.

Major responsibilities include:

- protected route handling;
- account and consent screens;
- résumé upload and confirmation;
- project review and confirmation;
- mode selection;
- role selection;
- live interview screen;
- pause/resume/recovery states;
- report and skill-gap views;
- progress history;
- export and account deletion;
- preserving typed answer drafts during failures.

The production build is served by Nginx. During development, Vite provides the development server.

## 9. The five AI agents

The system has exactly five logical model-agent roles.

| Agent | What it may do | What it may not do | Model |
|---|---|---|---|
| Profile | Extract skills, projects, technologies, contributions, outcomes, and source spans | Assign mastery or use ungrounded claims | `google/gemma-4-26b-a4b-it:free` |
| Planner | Propose a bounded next intent or interview blueprint | Select permissions, score the candidate, or bypass budgets | `nex-agi/nex-n2.5-mini:free` |
| Interviewer | Phrase one approved, grounded question | Choose the winning competency, score, or mutate state | `inclusionai/ling-3.0-flash-vl:free` |
| Evaluator | Score immutable criteria using answer evidence | Change the rubric, choose the next question, or modify persistence | `nex-agi/nex-n2.5-mini:free` |
| Report | Write prose from finalized facts | Change classifications, scores, mastery, or gaps | `google/gemma-4-26b-a4b-it:free` |

The OpenRouter key is backend-only configuration. It is never returned to the frontend, persisted as candidate data, logged, or committed.

## 10. How agents communicate

Agents do not directly call one another in an uncontrolled conversation. The deterministic application passes a minimum typed context from one stage to the next.

```text
Confirmed redacted résumé
    -> Profile Agent
    -> validated profile and project candidates
    -> candidate confirms facts
    -> deterministic session state
    -> Planner proposal
    -> supervisor validation
    -> DynamicQuestionRequest
    -> Interviewer question
    -> candidate answer
    -> Evaluator result
    -> evidence validation
    -> deterministic state update
    -> next Planner call or stopping
    -> finalized facts
    -> Report Agent narrative
```

### Profile input boundary

The Profile Agent receives confirmed redacted résumé text and valid source-span identifiers. It does not receive unnecessary account secrets.

### Planner input boundary

The Planner receives bounded session facts, relevant current state, prior question summaries, allowed actions, and remaining budget. It does not receive permission to mutate state.

### Interviewer input boundary

The Interviewer receives a `DynamicQuestionRequest` containing the approved competency or project dimension, immutable rubric identifiers, mode, approved intent, target difficulty, confirmed project facts, relevant prior evidence, and prior question summaries.

### Evaluator input boundary

The Evaluator receives the selected question, answer text, immutable criteria, and only the evidence context needed for evaluation. Its output must be validated before use.

### Report input boundary

The Report Agent receives finalized facts: classifications, validated evidence summaries, limitations, strengths, gaps, and next-practice suggestions. It cannot create new assessment facts.

## 11. Deterministic supervisor

The supervisor is the most important control layer. It is application code, not another model.

It owns:

- authentication and authorization;
- consent checks;
- résumé/project confirmation requirements;
- ownership checks;
- prerequisite validation;
- question eligibility;
- global ranking;
- difficulty limits;
- novelty and repetition checks;
- evidence quote and offset validation;
- mastery updates;
- uncertainty updates;
- contradiction updates;
- time and question budgets;
- stopping rules;
- idempotency;
- report fact finalization;
- privacy export and deletion;
- deterministic fallbacks.

This design prevents prompt injection or malformed model output from becoming a permission or scoring decision.

## 12. Resume and project processing

### Upload

The candidate uploads a PDF or DOCX résumé. The backend validates the file type and processes it through local extraction.

### Redaction

PII such as contact details and other sensitive identifiers are redacted before optional hosted processing.

### Source spans

Extracted facts retain source-span identifiers. A source span ties a claim back to a location in the confirmed résumé text.

### Confirmation

The candidate reviews the extracted résumé and confirms a version. Confirmed versions are immutable so later edits do not silently change an already-assessed document.

### Project extraction

The Profile Agent or deterministic parser may identify:

- project name;
- description;
- technologies;
- candidate contribution;
- architecture;
- outcomes;
- metrics;
- uncertainties;
- source spans.

Every AI claim must be supported by valid source spans. Education, skills, employment headings, and unrelated résumé fragments should not become projects.

The candidate can edit and confirm projects. A re-scan presents new candidates; it does not automatically replace already confirmed projects.

## 13. Role interview

A role interview requires a selected active role. The role catalog contains versioned competencies with definitions, weights, expected evidence, rubric anchors, prerequisites, and question families.

The default role interview budget is 12 questions or 45 active minutes.

The résumé affects relevance only. A technology appearing in the résumé initializes relevance, not mastery.

## 14. Project Deep Dive

Project Deep Dive is role-free. It requires one candidate-owned, confirmed project from a confirmed résumé. A role is neither required nor displayed as a placeholder.

The project dimensions are:

1. Ownership
2. Architecture
3. Technical depth
4. Decision-making
5. Debugging and failure handling
6. Validation and outcomes

The default project budget is 4–7 questions or 25 active minutes.

The project interview starts with a broad ownership or system-flow question, then uses answer-driven dimension selection. It is not a fixed scripted sequence.

## 15. Question selection and ranking

For role sessions, questions are globally ranked using factors including:

- role importance;
- uncertainty;
- coverage value;
- information value;
- discrimination;
- difficulty fit;
- novelty;
- résumé relevance;
- repetition penalty;
- time cost;
- remaining budget.

For project sessions, the same principle is applied to the six project dimensions, with additional emphasis on missing independent evidence, contradictions, unverified claims, and project grounding.

### Prerequisites

Questions with prerequisites are ineligible until the required competency has evidence. This prevents advanced questions from appearing before foundational evidence is available.

### Novelty

Evidence families and prior question summaries are tracked. Rewording the same scenario should not count as independent evidence.

## 16. Adaptive follow-up logic

After every valid evaluation, the system calculates a deterministic next action.

Typical actions include:

- deepen;
- increase difficulty;
- verify gap;
- resolve contradiction;
- switch competency;
- project probe;
- verify claim;
- probe trade-off;
- debug failure;
- validate outcome;
- finish.

The Planner may propose an action, but the supervisor validates it against session mode, state, budgets, prerequisites, and grounding.

Examples:

```text
Strong and complete answer
    -> increase difficulty or switch to uncovered area

Weak or vague answer
    -> one targeted verification probe

Contradictory answer
    -> grounded resolution question

Unverified technology claim
    -> ask for implementation evidence

Repeated answer family
    -> reduced uncertainty benefit, not new independent evidence
```

## 17. Dynamic question generation

Hosted interviews use fresh generation rather than replaying a fixed pool. The catalog remains the reference and outage fallback.

The Interviewer receives:

- selected competency or project dimension;
- immutable rubric identifiers;
- interview mode;
- approved intent;
- target difficulty;
- confirmed project facts where relevant;
- immediate previous answer evidence;
- prior question summaries.

The generated question is rejected if it:

- invents a project fact;
- leaves the selected competency or dimension;
- repeats a previous question;
- asks multiple unrelated questions;
- reveals hidden rubric criteria;
- uses unconfirmed claims.

The service retries transient failures once and falls back to the best deterministic reference question if required.

## 18. Answer evaluation

Each question has immutable rubric criteria. Typical criteria cover:

- conceptual correctness;
- reasoning and trade-offs;
- concrete implementation evidence;
- verification or validation.

The Evaluator must return each criterion exactly once with:

- bounded score;
- exact answer quote;
- valid offset bounds;
- reliability;
- completeness;
- gap and misconception signals;
- contradiction signals;
- safe follow-up intent.

Application validation repairs safe formatting problems where possible and rejects unsupported evidence.

Evaluator failure is non-punitive. The answer is preserved, the evaluation is marked pending or insufficient, and mastery is not lowered.

## 19. Scoring mathematics

### Initial state

```text
Mastery = 0.50
Uncertainty = 1.00
Evidence count = 0
Independent evidence count = 0
Contradiction count = 0
```

### Question score

```text
Question score =
sum(criterion score × criterion weight) / sum(criterion weights)
```

### Mastery update

```text
new mastery = old mastery + (answer score - old mastery) × (0.30 × reliability)
```

The update is gradual so one answer cannot create an unrealistic jump.

### Uncertainty update

For independent evidence:

```text
new uncertainty = old uncertainty × (1 - 0.50 × reliability)
```

For repeated evidence:

```text
new uncertainty = old uncertainty × (1 - 0.12 × reliability)
```

For contradiction:

```text
new uncertainty = clamp(old uncertainty + 0.15, 0, 1)
```

### Completion

A competency or project dimension is complete when it has sufficient independent evidence, low enough uncertainty, and no unresolved contradiction. Missing evidence is not treated as negative evidence.

## 20. Report classifications

### Role report

Role competencies may be classified as:

- strong evidence;
- improvement needed;
- insufficient evidence;
- not assessed.

Role gap priority uses importance, distance from target mastery, and confidence.

### Project report

Project dimensions may be classified as:

- demonstrated strength;
- improvement needed;
- unresolved contradiction;
- insufficient evidence;
- not assessed.

Project reports remain separate from role-readiness reports. A project gap is not automatically a job-role skill gap.

Reports show evidence summaries, confirmed technologies, ownership, technical depth, decisions, debugging, validation, limitations, and next-practice suggestions.

## 21. Persistence and migrations

The migration history is additive:

```text
0001_initial_foundation
0002_adaptive_interview
0003_completion
0004_dynamic_project_interviews
0005_skill_gap_practice
0006_role_free_projects
```

The schema supports users, consent, résumé versions, redacted content, source spans, projects, sessions, turns, evaluation evidence, planner actions, reports, progress memory, and privacy operations.

Historical role-grounded sessions remain readable. New project sessions can be role-free.

Sensitive text is encrypted before persistence. Normalized database records remain authoritative rather than maintaining an unrelated snapshot store.

## 22. Privacy and security model

- Argon2 hashes passwords.
- Authentication protects candidate data.
- Ownership checks prevent cross-user access.
- Hosted processing is consent-gated.
- Profile processing receives redacted résumé text.
- Sensitive résumé, question, answer, clarification, profile, blueprint, and report narrative data is encrypted.
- API keys are backend-only environment variables.
- Secrets are excluded from Git.
- Raw answers are not written to long-term memory.
- Long-term memory is consent-gated.
- Candidate export returns owned data.
- Password-confirmed deletion removes the candidate account and dependent data safely.
- Logs do not contain passwords, API keys, raw résumés, raw answers, or hidden prompts.

## 23. Failure handling

The application assumes hosted AI can fail.

Failure categories include:

- missing API key;
- consent denied;
- timeout;
- rate limit;
- unavailable provider;
- malformed JSON;
- invalid schema;
- unsupported structured-output mode;
- duplicate evaluator criteria;
- invalid quote offsets;
- invented project claim;
- repeated or invalid question.

The response is deterministic for each class:

| Failure | Safe behavior |
|---|---|
| Profile failure | deterministic extraction fallback |
| Planner failure | deterministic next action |
| Interviewer failure | grounded catalog/reference fallback |
| Evaluator failure | preserve answer, mark insufficient, do not lower mastery |
| Report failure | deterministic evidence-backed report |
| Network timeout | retry where safe, then fallback |
| Invalid candidate ownership | reject request |

## 24. Testing strategy

Automated tests do not require network access or a live model key. Fake transports simulate valid, malformed, delayed, rate-limited, unavailable, and consent-denied agent behavior.

Test areas include:

- account authentication;
- user isolation;
- résumé upload validation;
- PII redaction;
- immutable confirmation;
- project extraction and grounding;
- project editing and confirmation;
- role and project session validation;
- question prerequisites;
- question ranking;
- evidence independence;
- mastery and uncertainty separation;
- contradiction signals;
- exact evidence quotes and offsets;
- idempotent answer submission;
- active-time accounting;
- pause and resume;
- report immutability;
- privacy export and deletion;
- agent fallbacks;
- frontend protected routes and hidden assessment data.

## 25. Verification snapshot

The current documented verification includes:

- 28 backend tests passed;
- 9 frontend tests passed;
- Ruff check passed;
- Ruff format check passed;
- strict MyPy passed;
- TypeScript check passed;
- ESLint passed;
- Vite production build passed;
- OpenAPI contract generation passed;
- Alembic SQL generation through migration `0006` passed;
- deterministic benchmark completed.

The deterministic benchmark compares fixed, documented-heuristic, and optimized-adaptive policies using the same fixture. It is a reproducibility tool, not evidence of universal model or policy superiority.

## 26. Current limitations

- Free hosted models may be slow, queued, rate-limited, or unavailable.
- Résumé formats vary and can challenge extraction.
- Short interviews cannot fully measure real-world engineering ability.
- Automated evaluation is not a substitute for large-scale human review.
- The active role catalog is limited to three roles.
- A candidate may understand a concept but fail to demonstrate it in one short answer.
- Docker startup depends on the local Docker Desktop engine.
- Large-scale production monitoring and deployment automation remain future work.

## 27. Future roadmap

### Phase 4: reliability and deployment

- provider health and latency monitoring;
- safer startup validation;
- deployment automation;
- backups and recovery;
- operational dashboards that exclude candidate content;
- stronger provider failover.

### Phase 5: assessment research

- larger anonymized fixtures;
- expert-reviewed evaluation labels;
- human-agreement measurements;
- candidate learning studies;
- stronger semantic repetition tests;
- more roles and competency catalogs.

### Phase 6: model adaptation and fine-tuning

- collect consented, anonymized examples;
- remove PII and résumé identifiers;
- create human-reviewed question/evaluation pairs;
- experiment with LoRA or QLoRA;
- fine-tune Interviewer and Evaluator first;
- compare against current free models;
- run shadow-mode evaluation;
- keep deterministic validation and rollback controls.

Fine-tuning would improve a model behind the existing agent interface. It would not replace the deterministic supervisor.

## 28. Fine-tuning data design

A future training example may contain:

- interview mode;
- role or project dimension;
- confirmed context;
- previous answer evidence;
- intended follow-up action;
- generated question;
- validated evaluation;
- human quality label.

Raw personal data should not be used by default. The training pipeline must be consented, anonymized, auditable, and versioned.

## 29. Presentation explanation

The most important project statement is:

> InterviewForge uses AI for grounded generation and interpretation, while deterministic application code controls assessment correctness, privacy, persistence, and progression.

The project is therefore an adaptive assessment workflow, not only an LLM question generator.

## 30. Viva-style explanation of one complete turn

1. The candidate opens the live session.
2. The backend loads the owned session and checks status.
3. The supervisor identifies eligible competencies or project dimensions.
4. The supervisor considers evidence, uncertainty, prerequisites, novelty, and budget.
5. The Planner proposes an intent.
6. The supervisor validates that intent.
7. The Interviewer generates one grounded question.
8. The backend validates the question.
9. The candidate submits an answer.
10. The answer is encrypted for persistence.
11. The Evaluator returns criterion evidence and scores.
12. The backend verifies exact quotes and offsets.
13. The assessment engine updates mastery, uncertainty, evidence, and contradictions.
14. The supervisor decides whether to ask another question or stop.
15. At completion, facts are finalized.
16. The Report Agent writes an explanation from those facts.
17. The candidate sees a safe report without internal rubrics, utilities, model IDs, or hidden state.

## 31. Final one-paragraph summary

InterviewForge is a modular FastAPI and React application for privacy-aware adaptive technical interview preparation. It processes a confirmed redacted résumé, extracts candidate-reviewed projects, supports role-based and role-free project interviews, uses five bounded free-model agents for extraction, planning, question generation, evaluation, and reporting, and keeps deterministic application code in control of authorization, ranking, scoring, uncertainty, evidence, stopping, persistence, and privacy. The result is a grounded, auditable interview workflow that adapts to candidate answers without allowing an LLM to invent facts or directly control assessment state.
