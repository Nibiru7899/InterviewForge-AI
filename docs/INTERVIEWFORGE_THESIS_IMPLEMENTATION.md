# InterviewForge: Design and Implementation of an Evidence-Grounded Adaptive Interview Preparation System

**Document type:** Thesis-style implementation chapter and project-status account  
**Prepared:** 17 October 2026  
**Scope:** Existing InterviewForge implementation, completed repairs, recorded verification and future work

## Abstract

InterviewForge is a candidate-facing technical interview preparation platform that combines résumé processing, adaptive questioning, evidence-based assessment and longitudinal practice support. The implemented system supports role-oriented interviews, role-free project interviews and combined role-and-project interviews. Five logical model-agent roles perform profile extraction, initial planning, question generation, answer evaluation and report narration. A deterministic application layer controls authorization, consent, objective selection, assessment-state updates, stopping and persistence. This separation allows generated content to vary with candidate context while preventing a model from directly changing scores or application permissions.

The implementation includes confirmed résumé versions, source-linked project claims, immutable session project snapshots, encrypted sensitive persistence, asynchronous operations, revision history, privacy controls and a redesigned responsive frontend. Subsequent hardening addressed unsupported progress updates, stale session rendering, ungrounded generated claims, unreliable diagnostic references, schema drift and consent concurrency. Recorded tests establish bounded functional and regression evidence; they do not establish psychometric validity or superiority over human interviewers. Direct PostgreSQL/container execution, large-scale operational validation and human-reviewed model-quality studies remain incomplete. This chapter distinguishes implemented functionality from these remaining validation requirements.

**Keywords:** adaptive interviews, evidence-grounded assessment, large language models, résumé processing, uncertainty, privacy, asynchronous workflows.

## 1. Introduction

### 1.1 Background and motivation

Conventional interview preparation commonly relies on fixed question lists and generic feedback. These approaches may not explore a candidate's own projects, distinguish a vague answer from a conceptual weakness, or explain why a particular follow-up is necessary. Unconstrained chatbot interviewing introduces different risks: repeated questions, invented project details, inconsistent evaluation and unsupported claims about candidate readiness.

InterviewForge addresses these problems by separating conversational generation from assessment control. The platform does not merely ask the next item from a list. It selects an assessment objective, requests a question for that objective, validates the question and evaluates the resulting answer against an immutable rubric. The next objective depends on accumulated evidence and the remaining interview budget.

### 1.2 Implemented objectives

The completed work provides:

1. A secure candidate account and consent workflow.
2. PDF/DOCX résumé extraction, redaction, correction and confirmation.
3. Source-grounded profile and project processing.
4. Role, project-only and combined adaptive interview modes.
5. Fresh hosted question generation with validated fallback behavior.
6. Evidence-grounded evaluation and separate mastery/uncertainty tracking.
7. Final reports that distinguish supported gaps from missing evidence.
8. Consent-based progress summaries and separate revision practice.
9. Recoverable asynchronous processing and persistent route identity.
10. A responsive candidate workspace and documented security hardening.

### 1.3 Intended use and boundaries

The platform is intended for interview practice and formative feedback, particularly for students and early-career engineers. It is not validated as an automated hiring decision system. An interview evidence score is not a probability of employment, a certified proficiency measurement or a measure of overall role readiness.

## 2. System Architecture

### 2.1 Architectural organization

InterviewForge uses a modular monolith. This means the backend remains one application while its internal responsibilities are separated into modules. It avoids introducing distributed services merely to represent different AI roles.

| Layer | Implementation | Responsibility |
|---|---|---|
| Candidate interface | React, TypeScript and Vite | Authentication, setup, interviews, reports and privacy |
| API/application | FastAPI and Pydantic | Authenticated requests, validation and use-case coordination |
| Assessment | Python domain/application rules | Objectives, evidence, mastery, uncertainty and stopping |
| Agent integration | Typed contracts, OpenRouter adapter and LangGraph | Bounded dispatch of five logical agent roles |
| Persistence | SQLAlchemy and Alembic | Normalized records and versioned schema changes |
| Sensitive storage | Application-boundary encryption | Protection of candidate-specific payloads |
| Deployment configuration | Docker Compose and Nginx | Production-oriented service configuration and API proxying |

PostgreSQL is the intended container database. SQLite supports local persistent development and isolated tests. The existence of PostgreSQL-compatible code and configuration is not evidence that PostgreSQL runtime behavior has been verified.

### 2.2 End-to-end information flow

```text
Candidate account and consent
    → résumé upload and text extraction
    → PII redaction and candidate confirmation
    → grounded profile/project context
    → mode and context selection
    → initial bounded interview blueprint
    → application-selected assessment objective
    → generated and validated question
    → durably stored candidate answer
    → validated criterion-level evaluation
    → mastery, uncertainty and evidence update
    → next objective or stopping
    → immutable report facts and optional narrative
    → consented progress summary and revision history
```

### 2.3 Division between AI and application control

Models produce proposed content. They do not own candidate records or make unrestricted assessment decisions. Application code validates model outputs before allowing them to influence assessment state. LangGraph coordinates agent execution; it is neither a second database nor an additional AI supervisor.

The deterministic orchestrator acts as the supervisory control layer. It enforces permission checks, evidence rules, deadlines, question budgets and state transitions. Thus, the application contains five logical AI roles, not five agents plus a sixth model-based supervisor.

## 3. Account, Authorization and Consent Implementation

### 3.1 Candidate authentication and ownership

Registration and sign-in are implemented through the FastAPI authentication boundary. Passwords use Argon2 hashing rather than reversible storage. Authenticated requests establish candidate identity, and resource access is checked against that identity. A session, résumé, project or report identifier alone does not grant access to another user's records.

The frontend stores authentication state and protects candidate routes. Expired sessions return to a sign-in form with an explanatory message. The visual correction also removed the misleading combination of an expired-session sign-in warning above a registration form.

### 3.2 Consent integrity

Hosted AI processing and long-term progress memory are separate permissions. The database enforces one authoritative consent record per candidate. Initial creation uses conflict-safe insertion with permissions disabled. Consent responses are returned only after persistence succeeds.

Current clients submit a consent revision for compare-and-set updates. If two tabs edit the same revision, a stale write receives a conflict instead of silently replacing the newer permission state. The privacy interface provides unsaved, saving, success, failure and retry states.

Queued work rechecks committed consent before relevant dispatch. Revocation cannot recall content already transmitted to a provider. Legacy clients without a revision retain documented compatibility behavior and do not receive the same stale-tab protection.

## 4. Résumé Processing and Confirmed Context

### 4.1 Document validation and parsing

The upload pipeline accepts PDF and DOCX documents. Validation checks file extension, declared MIME type, signature and size. The current parser limits uploads to 8 MB, rejects protected PDFs, restricts PDF page count and checks DOCX expansion limits and package structure.

PDF extraction uses `pypdf` in layout mode. It retains line and page context and includes a bounded recovery rule for identifiable two-column layouts. DOCX extraction uses `python-docx`, traversing paragraphs and tables. Blocking parsing work is moved away from the asynchronous request loop using a thread-pool boundary.

The parser records text blocks, source identifiers, offsets, parser information and warnings. These records support later source inspection rather than treating extracted text as unexplained model input. The implementation does not imply universal OCR support or correct interpretation of every résumé layout.

### 4.2 PII redaction

PII means personally identifiable information. The current redaction function uses Python regular expressions to replace recognized email addresses and phone-number patterns with placeholders before hosted profile processing.

This is a custom pattern-based implementation, not a complete identity-detection service. It should not be described as reliably removing every name, address, account identifier or indirect identifier. Pattern-based redaction can miss unusual formats and may incorrectly match some numeric text. Broader redaction evaluation remains future work.

### 4.3 Candidate review and immutable confirmation

Candidates can inspect extracted content, correct it and confirm a résumé version. Confirmation establishes the context accepted for interview preparation. A résumé mention affects topic relevance, not demonstrated mastery.

The structured review interface separates skills, projects, experience, education and the extracted original text. Explicitly listed skills and project-derived technology mentions remain distinguishable. Candidates can inspect source excerpts and preserve unsaved review/project corrections across refresh.

### 4.4 AI-assisted project extraction and grounding

The Profile role extracts structured project facts from confirmed redacted text and valid source spans. Project fields include description, technologies, contribution, architecture, outcomes and uncertainties. Application checks validate source references and supported claims before accepting the extraction.

Grounding repairs added ordered-excerpt, negation, technology-support and numeric-context checks. These prevent some cases where a model uses legitimate source words to invent a different claim. A deterministic extraction path remains available when hosted processing is unavailable. Grounding is bounded validation, not a proof of perfect semantic entailment; difficult layouts and merged project fragments remain possible limitations.

### 4.5 Session-specific project snapshots

New project-backed sessions freeze an encrypted snapshot of the confirmed project. Generation, session titles, reports and revision use that snapshot. Editing a project later changes future interviews, not the established context of an existing interview.

Migration `0013_session_project_snapshot` introduced this storage together with operation queue timestamps. Historical snapshots explicitly identify the context available at upgrade. Original project facts overwritten before snapshot support cannot be reconstructed retrospectively.

## 5. Interview Modes and Assessment Content

### 5.1 Role interviews

The active role scope includes Backend Engineer, AI/ML Engineer and DevOps/Cloud/SRE Engineer. Versioned application catalogs define competencies, importance, observable evidence, rubric anchors, prerequisites, subtopics and target levels. These concepts were explicitly authored in application data; the model is not independently discovering a complete professional skill standard.

Role interviews have a maximum of 12 questions and 45 active minutes. The catalog also contains reference/fallback questions and supports controlled policy comparisons.

### 5.2 Role-free Project Deep Dive

Project mode requires one owned, confirmed project and does not require a job role. It evaluates six dimensions: ownership, architecture, technical depth, decision-making, debugging/failure handling, and validation/outcomes.

The configured project interview is selective screening, normally bounded to 4–7 questions and 25 active minutes. Seven questions cannot guarantee two independent primary-answer examples across every important dimension. Reports therefore state coverage limitations rather than manufacturing completeness.

### 5.3 Combined interviews and focused practice

Combined mode requires both a role and a confirmed project. It uses related project scenarios to explore role competencies before addressing remaining role requirements. Evidence for one project answer is not automatically copied into unrelated competencies. Focused gap practice is also supported through bounded follow-up sessions. The respective configured budgets remain application-controlled.

## 6. Five-Agent Implementation

| Logical role | Implemented function | Restriction |
|---|---|---|
| Profile | Extract grounded résumé/profile/project context; reuse validated cached results | Cannot initialize demonstrated mastery |
| Planner | Propose an initial bounded coverage blueprint | Cannot override budgets or score answers |
| Interviewer | Generate fresh wording for an approved objective and context | Cannot select unrestricted targets or mutate state |
| Evaluator | Propose criterion scores and answer-linked evidence | Outputs must pass application validation |
| Report | Produce fact-linked candidate-facing explanations | Cannot change finalized classifications or scores |

The Planner runs initially rather than being called after every answer. Subsequent adaptation combines evaluator signals with validated application rules, reducing unnecessary model calls. Profile results are cached against context/model/contract identity; changing confirmed context invalidates inappropriate reuse.

Current source defaults assign `qwen/qwen3.8-27b:free` to Profile, Interviewer and Report, and `dots-studio/dots-3-note-preview:free` to Planner and Evaluator. These replace the much earlier proposed Gemma/Nex/Ling mapping. Environment configuration can override defaults. This chapter does not inspect or disclose secrets.

Availability must be distinguished from configuration. The recorded 14 October check authenticated the configured key but found no advertised serving endpoints for the configured Qwen model. No new availability or inference check was run for this chapter. Therefore, the implementation of five model-backed paths must not be presented as proof that every configured endpoint is currently usable.

## 7. Adaptive Question Generation

### 7.1 Assessment objectives before wording

The objective layer selects a competency or project dimension, subtopic, difficulty, intent, scenario and evidence objective before wording is generated. Generated questions have their own identity and immutable rubric snapshot. Historical catalog identifiers remain readable.

Hosted interviews request fresh wording using confirmed context, relevant prior evidence and question history. The catalog supplies reference criteria and outage fallback; it is not intended to be the normal hosted wording sequence. Provider or validation failure can still cause a standard question to be displayed.

### 7.2 Evidence-driven adaptation

Strong evidence can permit a deeper objective or broader coverage. Vague evidence can justify a targeted verification probe. Validated contradictory evidence can trigger clarification. Prerequisite checks require demonstrated supporting evidence, not merely the fact that a previous question was answered.

Role relevance includes a 70/30 initial preference between résumé-mentioned and unmentioned eligible skills, normalized against remaining evidence need. This is a priority policy, not a fixed guarantee that exactly 70% of questions concern mentioned skills. Necessary prerequisite checks and contradiction resolution take precedence. Optimized objective selection also considers measurement/coverage factors, redundancy and a capped contribution from validated Planner order.

### 7.3 Novelty and grounding validation

Question screening compares current and previous candidate questions using normalized text, wording similarity, token overlap and objective/scenario signatures. Rewording an identical scenario is not sufficient to create independent evidence. Fallback questions pass history checks too.

Generated project questions must remain within confirmed facts or clearly framed hypothetical reasoning. Validation checks unsupported technologies, accomplishments and numbers as well as the selected objective. These checks reduce known repetition and grounding failures but cannot guarantee detection of every semantic duplicate or fabricated implication.

## 8. Evaluation, Scoring and Skill-Gap Calculation

### 8.1 Evaluator output admission

The AI proposes rubric-criterion scores, reliability and evidence. The application checks schema validity, complete/non-duplicated criterion identifiers, score bounds, exact answer quotes and offsets. Diagnostic gaps, misconceptions and contradictions require validated references; schema-valid free text alone is not trusted evidence.

A valid quote proves that the candidate wrote those words; it does not by itself prove that the AI's technical interpretation is correct. Human-reviewed scoring agreement remains necessary research validation.

### 8.2 Mastery and uncertainty

For the base skill-state update, let `M` represent mastery, `U` uncertainty, `s` the admitted normalized evidence score and `r` reliability. Values are bounded to `[0,1]`.

```text
Initial mastery M = 0.50
Initial uncertainty U = 1.00
M_new = clamp(M + 0.30 × r × (s − M))

New independent evidence family:
U_new = clamp(U × (1 − 0.50 × r))

Repeated evidence family:
U_new = clamp(U × (1 − 0.12 × r))
```

The neutral initial mastery is a prior, not a measured mark. Repeated examples reduce uncertainty less than genuinely different examples. The base state helper detects a new contradiction when successive admitted scores differ by at least 0.55 and adds 0.15 uncertainty. Application-level contradiction records additionally preserve validated evidence references and resolution handling. A historical contradiction must not be repeatedly treated as a new event.

For illustration, two independent perfect observations with reliability 1 move mastery from 0.50 to 0.65 and then 0.755, while uncertainty moves from 1.00 to 0.50 and then 0.25. This illustrates conservative updating; these numbers are not an experimental accuracy result.

Unavailable, rejected or otherwise non-evaluable responses do not supply negative evidence. Answers remain stored, but unsupported evaluations do not reduce mastery.

### 8.3 Final evidence score

The report score is distinct from running mastery. For each area, the observed score is the reliability-weighted mean of admitted aggregate evidence:

```text
Observed = Σ(score_i × reliability_i) / Σ(reliability_i)
Area evidence score = clamp(0.75 × Observed + 0.25 × Mastery)
```

The final displayed number is an importance-weighted average over eligible, scoreable areas, multiplied by 100. Missing evidence and unresolved contradictions are excluded rather than silently converted to zero. If no area is scoreable, no numeric score is produced.

Score confidence combines reduced uncertainty (55%), mean reliability (25%) and independent-evidence sufficiency (20%). The final result is provisional when weighted coverage or confidence is below 60%. These are implemented heuristic assessment rules, not calibrated statistical confidence intervals.

The correct label is **Evidence score in assessed areas**. A high score with low coverage means strong observed performance in a limited subset, not demonstrated readiness across the whole role.

### 8.4 Supported gaps and classifications

Reports distinguish not assessed, insufficient evidence, evaluation unavailable, conflicting evidence, supported strength, meeting target, provisional below-target estimates and improvement areas.

A supported gap requires sufficient independent evidence, uncertainty at most 0.40 and validated weakness relative to the target. Reliable weak evidence from distinct families is required; a conservative prior or a single AI gap flag is insufficient. Strength has additional mastery and uncertainty requirements. Project results concern project dimensions and do not become role-readiness scores.

For qualifying role gaps, the implementation computes:

```text
Gap priority = importance × max(0, target − mastery) × (1 − uncertainty)
```

This ranks already-supported gaps. It must not be used to invent a weakness where evidence is missing.

## 9. Reports, Progress and Revision

### 9.1 Immutable report facts

Application services finalize competency facts, evidence summaries, classifications, coverage and limitations before invoking the Report role. Generated explanations must link to the finalized facts. Unsupported narratives are rejected in favor of deterministic fact-backed text. Subsequent report reads preserve saved facts instead of rescoring history.

### 9.2 Reliable progress memory

Progress memory stores consented validated skill summaries, not raw answers. A repaired defect previously merged the neutral prior from an unavailable evaluation into strong historical progress, changing 0.90 to 0.60. The fix restricts memory admission to supported classifications with an observed score.

Valid admitted evidence retains the existing historical/new weighting of 25%/75%. Unsupported completions cannot create a decline, while genuinely supported weaker new evidence can still change a summary. Repeated report generation does not apply the merge twice.

### 9.3 Revision history

Revision reuses encrypted interview turns rather than duplicating the original transcript. Candidates can filter questions, inspect original answers and available evidence, bookmark questions and save separate practice attempts. Practice attempts do not overwrite the original answer, alter historical reports or count as new independent assessment evidence.

## 10. Asynchronous Operations and Recovery

Interview start, answer processing and finish support durable asynchronous operations. Accepted answers are persisted before evaluation. Idempotency keys prevent repeated submissions from creating duplicate turns. Candidate-safe statuses communicate preparation, evaluation, waiting and recoverable failure without revealing hidden assessment state.

Workers use queue timestamps, leases, heartbeats and commit fencing. A stale worker cannot freely overwrite replacement work or resurrect deleted candidate data. Provider submissions and outstanding work are bounded. Retries share elapsed deadlines rather than repeatedly receiving a fresh full timeout.

Recorded hardening bounds ordinary frontend API waiting to 15 seconds and operation polling to 60 seconds. Provider roles retain bounded deadlines, and asynchronous processing also shares an overall provider deadline. These bounds are not a universal hard cancellation guarantee for arbitrary local CPU/database work. Processing and pause intervals are separated from candidate answer time.

Route/session identifiers are authoritative in the frontend. Navigation epochs reject stale asynchronous results; changing the browser URL cannot leave a different session's report visible. Draft and retry-key protection survives timeouts, refresh and late responses.

## 11. Persistence, Privacy and Security Hardening

### 11.1 Normalized storage and migrations

Users, consent, résumé versions, projects, sessions, turns, evidence, operations, reports and memory are stored as normalized records. Alembic is the schema authority. Forward migrations preserve existing identifiers and historical readability.

Schema-parity hardening reproduced 20 differences in a disposable migration-built SQLite database and reconciled intended nullability, foreign keys, uniqueness and indexes. Critical answer-idempotency and ownership constraints were preserved. Migration parity checks include databases built by Alembic, not only ORM table creation.

### 11.2 Encryption and compatibility

Sensitive payloads are encrypted at the application boundary. Context-bound envelopes associate protected fields with their intended turn, session or owner. Follow-up signals were moved from sensitive plaintext persistence to encrypted storage while preserving compatibility reading and owned export. Copying ciphertext into the wrong context fails validation.

This is server-side application encryption, not end-to-end encryption against the application operator. Existing keys must remain available for migration and reading. Historical backups may contain older plaintext and require separate protection.

### 11.3 Export, deletion and production safeguards

Authenticated privacy export and password-confirmed account deletion are implemented. Ownership checks and deletion ordering cover associated candidate records. Compose, FastAPI and Nginx configuration were hardened for request limits, headers, network exposure and unsafe defaults. These measures are implemented safeguards, not an independent security certification or a deployed production environment.

## 12. Frontend Implementation and Visual Correction

The frontend provides authentication, overview, résumé review, interview setup, live interview, report, progress, revision and privacy routes. Live screens intentionally omit scores, mastery, uncertainty, rubrics, model IDs and internal utility.

The latest visual correction replaced the rejected layout with self-hosted Schibsted Grotesk typography, a graphite/plum palette and restrained gold actions. Overview prioritizes the actual ongoing interview and presents history with date, status and actions. Résumé review uses a section rail and detail pane, explicit extraction-review counts, project confirmation state and expandable long descriptions. Progress has a consent-safe next action; Revision has an explicit selection state instead of a blank detail pane.

Desktop/mobile screenshots were captured from the owner-authenticated real application. Rendered inspection led to actual layout corrections, including bounded project previews and mobile navigation treatment. The shared theme extends to remaining screens, but the latest signed-in account had no completed report; a fresh real-report execution was not claimed.

## 13. Optional Supporting Features

Reviewed job-description targeting maps requirements to existing competencies/subtopics and changes importance rather than inventing new scoring criteria. Unmapped requirements remain limitations.

Optional local `faster-whisper` transcription supports editable answer drafts with constrained small English models. Text remains available; voice characteristics do not affect technical scores. This is transcription support, not an additional AI assessment agent or a validated voice-interview study.

Measurement/research support includes evidence coverage, optional SVD-based research metrics, saved selection explanations, model-call outcomes, available usage and measured latency. Research metrics are not candidate skill scores. Exports leave human-review ratings unfilled until real reviewers supply them.

## 14. Completed Work and Recorded Verification

The figures below are recorded verification results, not newly executed tests for this document.

| Completed phase | Recorded evidence | What it supports |
|---|---|---|
| Progress and session identity repair | 14 progress and 11 frontend navigation regression cases documented | Unsupported progress admission and stale-route reproductions repaired |
| Agent trust/grounding repair | Adversarial extraction, question, diagnostic and report regressions | Known fabricated-claim/reference failure cases rejected |
| Hardening Part 1 | 220 backend and 50 frontend tests; quality checks passed | Migration parity, derived encryption and consent safeguards |
| Hardening Part 2 | 236 backend and 54 frontend tests; quality checks passed | Snapshots, operations, security configuration and targeted query improvements |
| Earlier Part 3 integration | Nine checkpoints in one isolated, fake-agent project journey | Browser/API workflow and recovery, not hosted model quality |
| Latest visual correction | 69 frontend tests; lint, TypeScript and production build passed | Frontend regressions after the final UI changes |

A synthetic revision-query fixture used four SELECTs for both one and eleven questions, compared with 34 for the former eleven-question per-row pattern. This supports a query-count improvement for that workload, not a production latency claim.

The approved real local database upgrade was separately recorded on 14 October: existing `0009` data migrated to `0013` after backup and validation, preserving users and assessment records. Integrity checks found zero foreign-key violations and 345 populated encrypted fields were verified decryptable. These are historical maintenance results; this thesis-writing task did not query or modify candidate records.

No hosted inference, application mutation or new test suite was run to prepare this chapter. Older synthetic live-model timings remain narrow historical observations and are not presented here as general performance results.

## 15. Current Limitations and Future Work

### 15.1 Validation still required

1. Execute fresh/historical migrations, concurrency and lock tests directly on disposable PostgreSQL.
2. Validate native Docker/Nginx runtime, TLS, trusted-proxy settings and recovery procedures.
3. Establish multi-process worker/admission safety before scaling beyond the verified single-process boundary.
4. Recheck configured free endpoints and run authorized live quality evaluation with documented failures and latency.
5. Evaluate unusual résumé layouts, project boundaries and broader PII patterns.
6. Conduct comprehensive accessibility, screen-reader and device testing.

### 15.2 Assessment research

Human-reviewed datasets are needed to measure question relevance, grounding, duplication, follow-up usefulness and evaluator agreement. Controlled policy comparisons should use identical labelled scenarios and disclose sample size and representation differences. Test pass counts must not be relabelled as model accuracy.

Scoring calibration should examine reliability estimates, rubric validity, conservative priors, target levels and confidence interpretation. Changing formulas, thresholds or interview length requires an explicit policy decision and regression validation. The seven-question project mode remains selective screening until a different budget is approved.

### 15.3 Future model adaptation

Fine-tuning is a future research option, not a completed feature. Consented, anonymized and human-reviewed examples could support LoRA/QLoRA experiments for question generation or evaluation. Candidate adapters should be compared against the current approach and shadow-tested before activation. Deterministic validation, authorization and evidence safeguards must remain in place regardless of the model used.

## 16. Conclusion

InterviewForge implements an end-to-end candidate practice platform with adaptive objective selection, model-generated questions, validated evidence, conservative assessment state, immutable reports and privacy-aware persistence. The central contribution is the separation of flexible AI generation from accountable application control. Subsequent repairs improved the trustworthiness of progress, grounding, consent, historical context and recovery.

The completed implementation constitutes a substantial working prototype with recorded regression evidence. It should not yet be represented as a psychometrically validated assessor or fully production-certified system. The next stage is targeted runtime and human-quality validation rather than adding unsupported claims to the completed feature list.

## Appendix A. Implementation Source Map

Paths are relative to the repository root.

| Concern | Primary implementation/evidence |
|---|---|
| Authentication/API | `backend/app/api/routes.py`, `backend/app/auth/` |
| Extraction and PII patterns | `backend/app/resumes/service.py` |
| Structured résumé and project processing | `backend/app/resumes/structured.py`, `projects.py`, `application/profiles.py` |
| Agent contracts and transport | `backend/app/agents/contracts.py`, `services.py`, `openrouter.py` |
| Grounding | `backend/app/agents/grounding.py`, `application/interviews.py` |
| Workflow coordination | `backend/app/orchestration/workflow.py` |
| Objective selection and novelty | `backend/app/assessment/objectives.py` |
| Running state and catalogs | `backend/app/assessment/skill_state.py`, `project_dimensions.py`, `roles/catalog.py`, `roles/topics.py` |
| Reports and memory | `backend/app/application/reports.py` |
| Durable work | `backend/app/application/operations.py`, `infrastructure/leases.py` |
| Frozen project context | `backend/app/application/project_context.py` |
| Consent and privacy | `backend/app/application/consent.py`, `privacy.py` |
| Persistence/encryption | `backend/app/infrastructure/models.py`, `crypto.py`, `database.py` |
| Latest additive migration | `migrations/versions/0013_session_project_snapshot.py` |
| Candidate UI | `frontend/src/App.tsx`, `AuthView.tsx`, `Dashboard.tsx`, `ResumeWorkspace.tsx`, `RevisionView.tsx`, `PrivacySettings.tsx` |
| Visual system | `frontend/src/styles.css`, `workspace.css`, `DESIGN.md` |

## Appendix B. Evidence Documents and Interpretation

- `docs/PHASE1_F01_F05_VERIFICATION.md`: exact progress and route-identity causes and regressions.
- `docs/PHASE2_F03_F04_VERIFICATION.md`: agent grounding, diagnostic and narrative trust repairs.
- `docs/INTERVIEWFORGE_HARDENING_PART1.md`: schema parity, encryption and consent.
- `docs/INTERVIEWFORGE_HARDENING_PART2.md`: snapshots, operational bounds, security and query measurements.
- `docs/INTERVIEWFORGE_HARDENING_PART3.md`: earlier isolated frontend/API verification; its unmigrated-real-database statements are historical and superseded by the real launch record.
- `docs/INTERVIEWFORGE_REAL_APP_LAUNCH.md`: approved real database migration and dated provider metadata checks.
- `docs/CHECKPOINT_3_VOICE_TARGETING_REPORTS.md`: supporting voice, targeting and report/research behavior.
- `docs/CHECKPOINT_5_RESUME_MEASUREMENT_PRODUCTION.md`: structured extraction, measurement and bounded workflow work.
- `docs/AGENT_SYSTEM.md`: historical model mappings and dated synthetic live observations, not current availability guarantees.
- `.impeccable/review/correction/`: latest real-app visual correction captures; these contain private workspace content and are not publication-ready anonymized research artifacts.

**Academic-use note:** This chapter is an implementation account, not a literature review. Add institutional formatting, external scholarly references, figure captions and independently obtained research results before using it as a complete thesis submission. Do not publish private screenshots, transcripts or candidate data without appropriate consent and anonymization.
