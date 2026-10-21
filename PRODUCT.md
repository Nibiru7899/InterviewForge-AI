# InterviewForge

<!-- impeccable:product-schema 1 -->

Product context initialized on 13 October 2026. Audience and purpose were confirmed by the owner; capability descriptions below are grounded in the existing checkout, not a new claim of runtime or production verification.

## Platform

web

## Users

Students and early-career engineers practicing technical interviews. Candidates want to explain their technical knowledge and project contributions, identify supported improvement areas, and revisit previous questions and answers.

InterviewForge is a candidate preparation tool, not recruiter screening, candidate ranking, or an automated hiring-decision system.

## Product Purpose

Help candidates practice relevant interviews using their reviewed resume and actual answer evidence. Successful use produces a useful conversation, understandable feedback, and concrete next-practice objectives without presenting missing evidence as weakness.

## Positioning

An evidence-led interview workspace rather than a generic question chatbot. Confirmed resume claims establish context; hosted generation produces fresh questions around selected assessment objectives. Application rules validate outputs and control assessment state, coverage, budgets, and stopping. The catalog supplies definitions, rubrics, reference material, and outage fallback rather than the normal hosted question pool.

Resume mentions influence familiarity and interview priority, never demonstrated mastery. Project questions must remain grounded in the candidate-selected, confirmed project.

## Operating Context

- Account and consent → resume upload, redaction, correction, and confirmation → interview setup → interview → completed report → revision and optional progress history.
- Existing setup supports Role Interview, role-free Project Deep Dive, Combined Adaptive Interview, and focused gap practice. Preserve their distinct prerequisites and interpretation.
- Candidates upload PDF/DOCX resumes, review extracted skills and projects, and can select among available resumes.
- Live sessions support typed answers, clarification, pause/resume, completion, asynchronous processing, reconnect/retry, and draft recovery. Optional local speech transcription provides editable text; voice characteristics do not affect technical assessment.
- Revision retains original questions and answers, bookmarks, available validated feedback, and separate unscored reattempts. Reattempts must not overwrite historical assessment facts.
- Development uses an existing React/Vite/TypeScript frontend and FastAPI modular-monolith backend with SQLAlchemy and Alembic. PostgreSQL is the deployment database; isolated local/test paths also use SQLite.

## Capabilities and Constraints

- Active role scope: Backend Engineer, AI/ML Engineer, and DevOps/Cloud/SRE Engineer.
- Preserve existing functionality, route behavior, authentication, ownership isolation, consent, encryption, privacy export/deletion, historical sessions, and report immutability during frontend work.
- Exactly five logical model roles: Profile, Planner, Interviewer, Evaluator, and Report. The application orchestrator is not a sixth LLM agent.
- Hosted processing is consent-gated; provider credentials remain backend-only. Development/test models are free-only. Model availability and output quality are not guaranteed.
- Invalid or unavailable evaluation must not lower candidate mastery. Offline question generation and unavailable evaluation are distinct states and must be communicated honestly.
- Live screens show the question, answer controls, time, neutral progress, and recovery actions—not mastery, uncertainty, rubrics, ranking utilities, model IDs, or internal diagnostics.
- Completed feedback distinguishes supported strengths, supported gaps, conflicting evidence, insufficient evidence, unavailable evaluation, and unassessed areas. An evidence score in assessed areas is not overall role readiness.
- New features, backend assessment changes, and infrastructure expansion are outside the frontend redesign request.

## Brand Commitments

- Keep the InterviewForge name.
- The owner requests a distinctive, premium, professional interface without generic AI-generated UI patterns, while preserving all existing functionality.
- The approved replacement uses compact desktop-first workspaces, system-default Light/Dark appearance, top navigation and a dedicated live interview shell. Linear density and Apple precision are references, not permission to copy branding or components.
- Use direct, candidate-friendly language. Explain limitations without inflated promises or developer jargon.

## Evidence on Hand

- `frontend/src/App.tsx`: application shell, routes, setup, interview, report, progress, and privacy views.
- `frontend/src/ResumeWorkspace.tsx`, `RevisionView.tsx`, `JobTargeting.tsx`, and `VoiceAnswer.tsx`: existing task-specific interfaces.
- `backend/app/api/routes.py` and `backend/app/agents/contracts.py`: public workflows and bounded agent contracts.
- `tests/` and frontend test files: automated contracts and regression evidence; tests must be rerun before claiming current success.
- `docs/END_TO_END_INTERVIEW_EXPERIENCE_AUDIT.md`: historical candidate-experience evidence; preserve it rather than rewrite it to match a redesign.
- `docs/CHECKPOINT_5_RESUME_MEASUREMENT_PRODUCTION.md` and earlier checkpoint records: implementation evidence with limitations, not proof that every feature is production-ready.
- No verified testimonials, adoption figures, hiring outcomes, or human-reviewed model-quality statistics were supplied. Do not invent them.

## Product Principles

1. Preserve candidate trust: distinguish evidence from claims, estimates, and unavailable assessment.
2. Make the next useful action clear while retaining back, exit, pause, and recovery paths.
3. Protect candidate context and drafts; do not silently switch resumes or discard work.
4. Keep AI generation bounded and assessment decisions auditable without exposing hidden live state.
5. Improve presentation without changing product truth or removing working capabilities.

## Accessibility & Inclusion

Preserve keyboard operation, visible focus, labelled inputs, readable contrast, responsive navigation, and readable mobile form controls. Text entry remains available when voice or hosted processing is unavailable. No accessibility conformance certification is claimed.

## Open Decisions

- The replacement visual direction is selected and implemented; see DESIGN.md and docs/UI_REDESIGN_SPEC.md. Further product or backend changes remain outside this interface work.
- Deployment target, public launch positioning, pricing, and production-readiness claims are not established here.
- Additional audiences beyond students and early-career candidates require separate confirmation.

## Stage 5 learning foundation

Progress and Practice now provide explicit one-week, free-resource plans from selected finalized evidence or diagnostic-only starting states. Saved plan versions are private and immutable. Reassessment execution and automatic replanning remain Stage 6 work; recommendations do not certify assessment accuracy or learning gains.
