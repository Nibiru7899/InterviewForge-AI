# InterviewForge — Full-stack, Agentic AI and Product Polish Audit

**Audit date:** 13 October 2026  
**Checkout:** `C:\Users\SAI KRISHNA\OneDrive\Documents\EndSemester`  
**Scope:** inspection, isolated offline verification and recommendations only. No application fixes, model changes, deployments, commits or hosted inference were performed.

## 1. Executive summary and readiness assessment

InterviewForge is a substantial, functioning preparation prototype, not just a chatbot with five agent labels. Its application services genuinely connect five model roles, choose evidence objectives, generate and validate wording, persist answers before evaluation, update assessment state, and produce reports. Role, project-only, combined, revision, privacy and optional voice paths exist in executable code.

**Verdict: suitable for controlled development and demonstrations with explicit limitations; not ready to claim production-quality privacy, assessment validity or reliable hosted interview quality.** A rewrite is not justified. Targeted correctness and privacy repairs should precede the visual redesign.

The current offline suite is green: **140 backend tests and 35 frontend tests passed**. Ruff, formatting, mypy, the frontend build, migration generation and existing synthetic benchmarks also completed. Nevertheless, this audit reproduced important defects outside those assertions:

- A failed evaluation changed an existing consented progress summary from **0.90 to 0.60** and replaced its status with `answered_evaluation_unavailable`.
- Evaluator-derived candidate text remained readable in the database's `follow_up_signals` JSON even though the answer itself was encrypted.
- The project question validators accepted an invented lowercase `redis` cache and an unsupported **90% latency reduction** for a project containing only FastAPI/PostgreSQL claims.
- An offline fake Report response claiming that every skill was demonstrated and the entire role was ready was accepted alongside insufficient/unassessed deterministic facts.
- Browser Back returned to the Atlas report URL while still displaying the Backend Engineer report.
- `alembic check` failed against a freshly migrated disposable SQLite database: ORM metadata and migration-created constraints/nullability differ.

These are distinct observations, not live-model quality measurements. No cross-user data leak or P0 incident was demonstrated. Findings are classified as **10 P1 and 7 P2**, with no invented P0 finding. Production exposure and assessment-trust findings remain release gates even where an exploit was not exercised.

### Boundaries and repository state

The checkout was already heavily modified: the initial tracked status contained 44 modified files, plus substantial untracked implementation/test/documentation files. Examples include the operation/profile/revision services, structured resume workspace, migrations `0007`–`0011`, and Checkpoint 6 tests. Existing changes were preserved; this is an audit of the working tree, not a claim about a clean Git release.

The executable Alembic head is **`0011_evidence_contradictions`**. README, operations and the approved Checkpoint 5 status still name `0010_resume_measurement`; those documents describe an earlier release. The new report facts identify `checkpoint6.v1`. This audit does not approve or certify that unfinished release.

Only this audit document is intended to remain. Audit helpers, synthetic databases, temporary browser captures and loopback preview processes are disposable. The normal candidate database was not migrated, reset, queried for candidate content or used for experience tests. Existing `.env` values were not printed or changed.

## 2. Verified current system architecture

```text
Candidate browser
  React 18 / TypeScript / Vite
  App + ResumeWorkspace + RevisionView + VoiceAnswer + JobTargeting
          |
          | same-origin /api, bearer authentication
          v
  Development: Vite proxy -> 127.0.0.1:8001
  Production: Nginx static assets + /api proxy -> backend:8000
          |
          v
FastAPI routes + CurrentUser / DbSession dependencies
          |
          +-- Resume extraction/review -> encrypted confirmed versions and projects
          +-- Session creation -> versioned competency/dimension states
          +-- Durable operations -> session active-slot uniqueness / leases / polling
          +-- Privacy/revision/progress/report application services
          |
          v
Interview services
  cached Profile -> initial Planner -> deterministic objective selection
       -> Interviewer -> wording checks -> encrypted turn
       -> persisted answer -> Evaluator -> evidence checks
       -> deterministic mastery/uncertainty/contradiction update -> next objective
       -> stop -> immutable encrypted report facts -> optional Report prose
          |
          | each model-role invocation
          v
LangGraph START -> selected logical role node -> END
          |
          v
Injected AgentAdapter -> shared OpenRouter HTTP client / bounded retries
          |
          v
Normalized SQLAlchemy records
  PostgreSQL deployment; isolated SQLite development/tests
  Alembic schema authority; application-boundary encryption
```

### Ownership of decisions

LLMs propose content and criterion judgments. Application code owns authentication, candidate isolation, consent, state transitions, persistence, objective eligibility/ranking, score aggregation, evidence independence, budgets, stopping and immutable report facts. The orchestrator is not a sixth model agent.

`backend/app/orchestration/workflow.py:49` builds five conditional dispatch nodes. A call executes one role and ends; the application sequences the interview. There is no autonomous five-agent conversation, shared tool-using supervisor or LangGraph database. SQLAlchemy records and the operation leases own durable state. This explicit boundary is sensible for this product.

### Main source map

| Responsibility | Executable source |
|---|---|
| Shell, navigation, setup, live/report/privacy views | `frontend/src/App.tsx` |
| Network client and same-origin boundary | `frontend/src/api.ts:20` |
| Async polling/retry identity | `frontend/src/interviewOperations.ts` |
| Entry point, recovery/shutdown, health/readiness | `backend/app/main.py` |
| API ownership and public response models | `backend/app/api/routes.py`, `dependencies.py`, `schemas.py` |
| Five contracts and role prompts | `backend/app/agents/contracts.py`, `services.py` |
| Provider connection pool, retries and suppression | `backend/app/agents/openrouter.py` |
| Interview lifecycle, evidence validation and generation | `backend/app/application/interviews.py` |
| Durable operation creation/dispatch/recovery | `backend/app/application/operations.py` |
| Lease heartbeat and commit fencing | `backend/app/infrastructure/leases.py` |
| Objectives, familiarity, novelty and prerequisites | `backend/app/assessment/objectives.py` |
| State mathematics and catalog-policy baselines | `skill_state.py`, `ranker.py` |
| Evidence measurement and optional research rank | `backend/app/assessment/measurement.py` |
| Facts, final score, classification and progress memory | `backend/app/application/reports.py` |
| Native extraction, structured resume and projects | `backend/app/resumes/service.py`, `structured.py`, `projects.py` |
| Storage/encryption | `backend/app/infrastructure/models.py`, `crypto.py` |
| Migration authority | `migrations/env.py`, `migrations/versions/0001`–`0011` |

## 3. Existing strengths to preserve

1. **Real separation of objective and question wording.** Hosted sessions do not normally just select and reword a catalog entry. An objective has its own signature, subtopic, scenario, method, difficulty and rubric snapshot; generated wording is checked against it.
2. **Non-punitive current-session provider failure.** Invalid/unavailable evaluation preserves the submitted answer and does not call mastery updates. The report now explicitly distinguishes answered-but-unavailable from unasked areas. The progress-memory exception is F01, not a reason to remove this rule.
3. **Inspectable assessment rules.** Scores, reliability, uncertainty, independence and coverage have separate meanings. Selection factors and exclusions are saved rather than hidden inside a prompt.
4. **Candidate-wide novelty checks.** History is screened locally across sessions; the hosted prompt only receives a bounded recent history. Rule-based limitations remain, but earlier generic-shell collisions have regression tests.
5. **Resume provenance and correction.** PDF layout extraction, ordered DOCX paragraphs/tables, source blocks, immutable text versions, project review and explicit candidate-added claims exist. Mentions do not initialize demonstrated mastery.
6. **Security boundaries.** Argon2 password hashes, signed expiring bearer tokens, object ownership checks, encrypted answers/projects/profiles, encrypted/context-bound report facts, and password-confirmed account deletion are present. SQL queries use ORM expressions rather than interpolated user SQL.
7. **Durable answers and retry identity.** Answer persistence precedes hosted evaluation. Active-slot and request-key constraints, worker leases, commit fencing and staged polling are materially stronger than a fire-and-forget task.
8. **Revision integrity.** Reattempts are encrypted, separately stored and unscored. They do not overwrite original answers or completed report facts. Feedback is withheld while the assessment is live.
9. **Bounded model orchestration.** Profile caching, one initial Planner, short relevant context, pooled HTTP connections, safe failure codes, token/call/latency metadata and route suppression reduce avoidable calls.
10. **Evidence-conscious reporting.** Missing evidence is not automatically weakness; historical facts remain historical; research exports leave human ratings blank. These distinctions must survive redesign.
11. **Compact frontend base.** Current body text is about 14px, the workspace uses charcoal surfaces and system typography, live screens do not expose scores/rubrics, and mobile text inputs are 16px. No branding imitation is needed.

## 4. Frontend design and UX audit

### Method and rendered coverage

A separate loopback preview used an audit-owned SQLite database, synthetic DOCX, synthetic account and disabled provider key. The existing frontend was served on port 18067 against that isolated backend. Browser control used the available CUA/Playwright surface; no new Playwright dependency was installed.

The nine authenticated surfaces below were captured after their main content became visible at **1440×900, 768×900 and 390×844**. Screenshots and DOM/geometry inspection were used together. Report, resume, setup, live, revision and privacy captures were visually reviewed. Authentication was also inspected in the rendered desktop browser and in source; a complete three-width authentication interaction matrix was not completed. Physical touch devices, microphone permissions, screen readers, forced colors and full contrast certification were not tested.

| Surface | Current behavior and audit observation |
|---|---|
| Authentication/onboarding | Labelled email/password inputs, 12-character minimum, busy and error text. Expired-token sign-in was observed. No password-reset/email-verification flow is present. Do not imply that one was tested. |
| Overview | Recent sessions and continue actions exist. The resume summary says “Confirmed and ready” even when structured claims still need review. In-memory session cards can remain stale until refresh. |
| Resume review | Newer-upload action, section navigation, source excerpts and review controls work. A confirmed synthetic resume simultaneously showed nine items needing review. No explicit end-of-review handoff to interview setup. |
| Skills/projects | Explicit versus project-derived skills and candidate corrections are separated. ResumeWorkspace persists correction drafts; setup has a second project editor with weaker draft behavior. |
| Setup/mode selection | Role, role-free project and Combined cards exist. Selecting Project Deep Dive removed the role cards, as intended. Setup does not identify the currently selected resume clearly. Tall role cards consume considerable mobile space. |
| Ready | Budgets and an AI-consent warning are shown. Begin is disabled while hosted consent is off. This is more restrictive than the documented optional offline interview path; it is a product-policy mismatch, not evidence that the API fallback is absent. |
| Live/processing | Neutral progress, question, answer, clarify, voice, pause/finish and reconnect controls. Refresh restored the synthetic typed draft; pause/resume retained it. Processing feedback appeared during resume. No hidden live assessment values were observed. |
| Completion/report | Answered/unavailable status was truthful. Six dimension cards and six coverage rows precede the narrative, gaps and overall score basis; on mobile this creates a long report before the reader learns the main conclusion. Browser Back displayed the wrong report (F05). |
| Revision/practice | Original questions/answers and unscored practice are visible. Seven filters are immediately shown; no reset action. The no-match message suggests starting an interview even if filters hide an existing history. |
| Progress | Empty consented-history state is honest but has no direct action. At tablet/mobile widths its short content causes an excessively tall navigation area. Populated progress is covered by API/component tests, not a human longitudinal study. |
| Privacy/settings | Checkboxes, export and password-confirmed deletion are visible. Save/export/delete callbacks lack consistent pending/success/error feedback. Mobile/tablet navigation hides the only Sign out control. |

### Responsive, keyboard and accessibility observations

- No whole-document horizontal overflow was measured on the nine main authenticated routes at the three specified widths. Long questions wrapped in the inspected live view. This does not establish behavior for every possible filename, language or project payload.
- At 768px the sidebar/navigation measured approximately **267px on Resume** and **376px on empty Progress**; long-content pages used about 109px. The grid does not define content-sized mobile rows, so short pages stretch the top navigation. At 390px the empty Progress navigation measured about **357px**.
- Below 840px `.sidebar-foot` is `display:none`. DOM checks found no visible Sign out button on all nine mobile routes. There is no replacement account menu.
- Keyboard Tab reached Sign out and exposed a visible computed focus outline. Global `:focus-visible` styling is present. This was a sample check, not exhaustive keyboard/accessibility certification.
- Mode/role cards are real buttons, but selection is conveyed through CSS classes rather than `aria-pressed` or radio semantics. Resume navigation does expose `aria-current`.
- Several small controls were approximately 38–40px high. A 44px touch target is a recommended design objective, not by itself proof of a WCAG AA failure; target spacing and the actual standard must be checked.
- Reduced-motion button transition handling exists. Some base CSS motion and inherited rules still need a systematic preference check.
- Report mastery/uncertainty/weighted-gap jargon is legal after completion but is not explained in candidate-friendly terms. Saved JSON factors are useful audit data, not a polished primary report presentation.

### Impeccable technical appraisal

This is a **scope-limited expert checklist appraisal**, not a measured usability score, benchmark, WCAG certificate or user study.

| Dimension | Appraisal / 4 | Basis |
|---|---:|---|
| Accessibility | 2 | Labels/focus exist; selected-state semantics and complete assistive-technology verification are missing. |
| Performance | 3 | Small production build; no major animation machinery. Fetch/polling and global loading behavior need hardening. |
| Theming | 2 | Workspace tokens exist, but two layered stylesheets retain duplicated/hard-coded colors. |
| Responsive design | 2 | Routes fit tested widths; stretched navigation and hidden account action remain. |
| Implementation integrity | 3 | Coherent evidence-led workspace; inconsistent editing and handoff patterns remain. |
| Total | 12 / 20 | Significant focused work, not a recommendation for a wholesale UI rewrite. |

The bundled source detector returned three warnings: Inter in base CSS, a notice left border, and a report quote left border. The **Inter warning is not the rendered font**: `main.tsx` imports `workspace.css` later, which overrides it with Segoe UI/system fonts. Quote borders identify actual evidence quotations; notices communicate operational states. Those contextual accents are not grounds to remove functional distinctions. Card repetition, excessive vertical setup space and developer-oriented report details are more consequential than blindly satisfying a detector.

No DESIGN.md was established by the earlier init. PRODUCT.md correctly records candidate practice, code-first development, privacy, no hiring claims and preservation of functionality. Missing design documentation does not make this a blank frontend.

## 5. Backend quality and security audit

### Boundaries that are working

- `CurrentUser` verifies a signed timed token and loads the user. Session/resume/project/turn ownership checks return not-found responses for another candidate's resources. Existing API tests exercise isolation.
- Request schemas bound answers to 20,000 characters, resume corrections to 100,000, JDs to 20,000 and passwords to 12–128. Some flexible output/metadata dictionaries remain; not every public endpoint has a deeply typed response.
- The bearer-header design is not cookie authentication. Absence of a cookie CSRF token is therefore **not** reported as a present CSRF defect. A future HttpOnly-cookie migration would require a CSRF design.
- The API client uses `/api`; Vite and Nginx proxy it. Widening CORS to arbitrary origins is unnecessary and would not fix an underlying 500. Reviewed CORS origins are explicit localhost development addresses.
- Resume uploads check MIME, extension and magic bytes, enforce an 8MB compressed limit, reject encrypted/scanned PDFs with explicit errors, cap PDFs at 30 pages and DOCX expansion at 32MB, and bound extracted text. Native parsing runs in a threadpool.
- Sensitive source content is encrypted before normal persistence. New resume structures/extraction and report facts also bind ciphertext to an owner/field context. Older generic ciphertext is authenticated but not universally context-bound.
- Application startup does not create tables. Compose applies Alembic before Uvicorn. The audit preview's `create_all` was only a disposable fixture, not proof of migration-created runtime parity.
- Operations atomically claim answers, persist request hashes, and use one active slot per session. Leases, heartbeats and commit fencing prevent a stale operation worker from freely committing over a replaced lease in the tested single-process environment.

### Release concerns

**Derived text encryption is incomplete (F02).** Encrypting an answer does not protect a readable candidate-specific gap/misconception/conflict summary copied into JSON. Report-fact backfill fixed one historical copy, not every derived copy.

**Schema parity is not established by the green suite (F07).** Most tests use `Base.metadata.create_all`, while production uses migrations. A fresh online upgrade and SQL output succeeded, but `alembic check` found nullability/index differences. The selected-project FK discrepancy is deliberately SQLite-specific in `0004`; do not misreport that alone as a proven missing PostgreSQL FK. Actual PostgreSQL execution remains blocked.

**Consent/account races need hardening (F10/F08).** Consent has an indexed but non-unique `user_id`, and get/update use select-then-insert. Concurrent first requests can create more than one preference row. Registration prechecks a unique email but does not handle commit-time uniqueness failure as a controlled 409. No abuse throttling is visible in app or the supplied Nginx config.

**Production deployment defaults are too exposed (F08).** Compose selects production mode but supplies public default database credentials and publishes PostgreSQL and the backend on host interfaces. Nginx lacks explicit body/security-header policy; the backend Dockerfile runs as the default root user. Fernet/signing-key production checks are good but do not secure this whole boundary. TLS may be provided by an external edge; its absence from this local checkout is not, by itself, an exploited vulnerability.

**Client storage is a known threat boundary.** The token persists in localStorage; drafts persist in sessionStorage. No current DOM-XSS sink was found in reviewed React rendering, which uses escaped text, but an XSS or privileged browser extension could read those values. Sign out currently removes the token without purging all candidate drafts. Harden this intentionally rather than silently removing draft recovery.

**Database/performance limits.** Common owner/session FKs are indexed, but some project/version/conflict references and high-volume access patterns need measured plans. Listing all resumes returns decrypted text, session listing is unpaginated, and revision list payloads issue per-turn evidence/attempt/bookmark queries. Candidate-wide history is repeatedly loaded/decrypted during novelty search. These are source-visible scalability concerns, not measured production latency claims. Obtain PostgreSQL query plans before adding indexes indiscriminately.

**Errors/observability.** Safe provider failure codes avoid raw response logging. Broad exception handling protects candidates but operational failures often lose causal detail. There is no comprehensive structured-log redaction/correlation layer. `/readiness` proves connection availability with `SELECT 1`, not migration head, schema parity, provider availability or an ASR model file.

## 6. Agentic AI architecture and quality audit

### Current model configuration — verified without inference

The loaded settings resolved to the following IDs; a backend key was configured, but **no request was made with it**:

| Logical role | Current configured model | Actual runtime influence |
|---|---|---|
| Profile | `qwen/qwen3.8-27b:free` | Confirmed resume extraction/profile; valid facts/projects can change candidate review and relevant context. |
| Planner | `dots-studio/dots-3-note-preview:free` | Initial coverage order; consumed as a bounded ranking preference, not final control. |
| Interviewer | `qwen/qwen3.8-27b:free` | Fresh normal hosted wording from an application-approved objective. |
| Evaluator | `dots-studio/dots-3-note-preview:free` | Criterion scores, reliability and answer signals; validated evidence affects deterministic state. |
| Report | `qwen/qwen3.8-27b:free` | Optional completed-session prose; immutable facts remain application-owned. |

There are **two distinct configured model IDs for five logical roles** in this checkout, not the historical three-model Gemma/Nex/Ling mapping. Availability, pricing and current provider capability were not reverified externally because hosted calls were prohibited. Development/test require `:free`; paid production IDs require explicit opt-in and valid secrets. No paid inference occurred.

### Role-by-role contracts and triggers

| Role | Inputs / output contract | Trigger, validation, fallback and persistence |
|---|---|---|
| Profile | Confirmed redacted text and span IDs → `CandidateProfileOutput` facts/projects | Runs at confirmed-context extraction/cache refresh. Cache is version/model/contract scoped (`profile-v3`). Text tokens must be supported by cited spans; projects receive further grounding checks. Encrypted profile/cache payload; invalid claims discarded, local extraction retained. Token inclusion is not semantic entailment. |
| Planner | Active competency IDs + bounded profile → `InterviewBlueprintOutput` | One initial session blueprint, not an LLM call after every answer. IDs/coverage and probe spans are checked. Encrypted blueprint/order; deterministic full-coverage fallback. Selector consumes model order through at most a 5% preference, after prerequisites/follow-up restrictions. |
| Interviewer | `DynamicQuestionRequest`: selected objective/criteria, mode, confirmed project, recent answer/evidence/signals and limited history → `InterviewerOutput` | Each next hosted turn. Plain text; one bounded question, no hidden assessment terms, novelty/objective/project checks. Encrypted wording, prompt hash, signature and validation provenance. Invalid/unavailable wording uses a validated standard objective fallback, then other fresh fallback objectives if needed. |
| Evaluator | Question, immutable criterion IDs/descriptions, answer, open conflicts → `EvaluatorOutput` | Submitted hosted-consented answer. Every criterion exactly once; scores/reliability bounded, quote must be nonempty and appear in the answer. Offsets can be deterministically repaired to an exact occurrence. One corrective evaluation is allowed within the shared 15s deadline. Invalid/unavailable evaluation stores no negative evidence. Criterion/aggregate quotes are encrypted; freeform signals are not fully validated/encrypted. |
| Report | Final competency/gap/coverage/scoring facts → `ReportOutput` | First completed report creation. Prompt forbids invented claims/hiring conclusions, but application acceptance checks only the narrative contract. Immutable facts and narrative encrypted separately. Deterministic fallback is evidence-backed; unsupported successful prose remains F04. |

`services.plan_next_action` and `phrase_question` exist, but they are not the normal current adaptation path. `_plan_after_answer` explicitly discards its hosted flag and saves a deterministic approved action. Do not present these helpers as additional autonomous reasoning at runtime.

### Actual adaptive mechanics

`objectives.select_objective` selects competency/dimension, subtopic, evidence method, scenario and difficulty before wording. It excludes previously used signatures and sufficiently completed areas. An unmet prerequisite redirects deeper proposals to supporting concepts; demonstrated support requires evidence, mastery at least 0.60 and uncertainty at most 0.65. Advanced methods are restricted while prerequisites are missing.

For eligible role topics, remaining need depends on importance, uncertainty and current-session topic coverage. Mentioned and unmentioned groups receive a normalized **70/30 preference**. This is not a promise that exactly 70% of displayed questions mention resume skills. Forced contradiction/prerequisite/follow-up paths can override the split. Measurement coverage gain/redundancy and the bounded Planner-order bonus then influence optimized utility. Catalog baselines remain separate from normal objective generation.

Per-answer rules choose:

- supported contradiction signals → resolution probe;
- low score or incomplete answer → one easier verification probe, then switch if already verifying;
- strong/reliable answer at lower difficulty → greater depth;
- otherwise → project probe/dimension switch or role coverage switch.

Open persisted conflicts can override the next target. Recent answer excerpts and valid evidence reach the Interviewer, so adaptation is more than an appearance. **Its semantic quality is not proven:** lexical keyword/capitalization guards can miss invented facts, a lower numeric difficulty is not universally a simpler concept, and model-proposed signals remain partially unconstrained.

### Scoring and evidence meanings

The Evaluator proposes each criterion score; the application computes the weighted mean. Reliability is also model-proposed, not independently measured evaluator accuracy.

For current state:

```text
M_next = clamp(M + 0.30 × reliability × (answer_score − M))
U_next = U × (1 − 0.50 × reliability)   for a new evidence family
U_next = U × (1 − 0.12 × reliability)   for a repeated evidence family
A newly detected score swing can add 0.15 uncertainty, clamped to [0,1].
```

Resume familiarity never applies this mastery update. Repeated answer examples can reuse the previous family instead of becoming independent merely through changed wording. Exact criterion evidence and one aggregate per primary competency are persisted. New objective questions do **not** automatically copy primary scores to unrelated secondary competencies.

Final observed score is reliability-weighted answer evidence. The displayed per-area evidence score blends **75% observed evidence + 25% conservative mastery**. The aggregate averages scoreable areas by importance. Missing, insufficient and unresolved areas are excluded; coverage/provisional status is shown. It is not overall role readiness.

Verified gaps require real independent families, uncertainty at most 0.40, and reliable below-target evidence; perfect answers below a conservative prior are now `below_target_estimate`, not a verified deficiency. Strong evidence uses a separate high mastery/uncertainty gate. Completion/target/strength coherence is still an open design issue (F06).

Persisted contradiction rows now distinguish OPEN, UNRESOLVED and RESOLVED, retain evidence references, and require explicit quoted reconciliation rather than any later high score. Old numeric-only conflicts remain historical. Last-score handling still deserves explicit SQL ordering; unordered aggregate queries are not a reproducibility guarantee.

### Provider reliability and limitations

- Shared async HTTP client: up to eight connections/keepalive connections. Generation/Profile/Planner use 10s, evaluation 15s and report 30s role deadlines.
- Transient 429/5xx may retry once within the elapsed provider deadline; a rejected structured format can trigger repair. Route suppression lasts 30s for relevant failed HTTP responses.
- The graph wraps pure transports in an eight-thread executor; timed-out arbitrary synchronous fakes cannot be forcibly killed. Real HTTP cancellation is stronger, but executor/operation queue saturation was not stress-tested.
- Initial Profile caching and one Planner avoid repeated setup calls. Hosted history is limited to recent summaries; local novelty checks use full history.
- AgentCall stores configured/returned IDs, request counts, HTTP status, token availability, latency and separate schema/application acceptance. Unknown usage remains unknown.
- No model may directly commit assessment state. Prompts are not persisted in graph state/audit traces. Prompt injection defenses depend on role instructions, bounded output contracts and application checks; they are not a proven universal protection.
- The configured-key readiness registry is not a remote capability or quota check. Historical HTTP 429 logs do not establish present key exhaustion, and current key presence does not establish endpoint availability.

## 7. Historical regression status

The previous `FINAL_IMPLEMENTATION_AUDIT.md`, `END_TO_END_INTERVIEW_EXPERIENCE_AUDIT.md`, checkpoint reports, current architecture/agent docs and Impeccable critique were consulted. Earlier dates/results are not substituted for fresh verification.

| Earlier issue | Current status | Evidence / remaining boundary |
|---|---|---|
| D01: perfect answers become verified gaps | Fixed for covered case | `test_checkpoint6` passes the perfect-answer neutral classification. F06 still identifies completion versus target/strength mismatch. |
| D02: no explicit contradiction resolution | Fixed for covered cases; calibration partial | New `contradictions.py`, migration 0011 and explicit-resolution tests pass. Semantic conflict judgments remain model-proposed. |
| D03: cross-role generic-shell novelty collision | Fixed for tested sequence | Backend→ML→DevOps regression and meaningful-token novelty tests pass. Arbitrary semantic paraphrases are not guaranteed detected. |
| D04: generic/ungrammatical fallback | Substantially improved; quality partial | Curated subtopic scenarios and project prompts exist; all-topic fallback tests pass. Some stock phrasing remains; no human question-quality study was run. |
| D05: unavailable evaluation shown as unasked | Fixed in report; progress regression present | Rendered Atlas report correctly said answered/evaluation unavailable. F01 proves that this status is still merged into long-term progress. |
| D06: project draft disappears | Partially fixed | ResumeWorkspace persists project-review drafts and restore tests pass. Setup ProjectCard has independent in-memory drafts (F13). |
| D07: grounded contribution left empty | Fixed for tested contribution | Explicit contribution regression passes. Arbitrary resume layout/extraction quality remains unverified. |
| D08/D09: JD mixed priorities / aliases | Improved for tested fixtures | Mixed Required/Preferred segmentation and ML alias tests pass. Unmapped requirements remain coverage limits; no open-world mapping accuracy established. |
| D10: lower difficulty still advanced | Partially fixed | Basic Linux permission guard and semantic depth anchor exist. Most subjects lack equivalent content-level guards. |
| D11: negated claims imply familiarity | Fixed for tested language | Local negation/limited-exposure tests pass. Broader linguistic negation remains rules-based. |
| D12: resume selection lost on refresh | Fixed for stored-selection path | Per-account selected resume ID is restored by loadWorkspace. Structured/project draft versions are checked. Setup still does not clearly show which resume is selected. |
| D13: mobile navigation/privacy labels | Partially fixed | No document overflow on tested routes; delete password has a label. New captures show stretched nav and missing mobile Sign out (F12). |
| D14: valid-schema evaluation rejected downstream | Improved; still safe fallback | Corrective evidence-validation retry test passes. Exact quote acceptance is not technical judgment accuracy. |
| D15: SQLite offline SQL failure | Fixed and freshly verified | SQLite `upgrade head --sql` completed through 0011. F07 is a different schema-parity failure. |
| D16: provider 429 | Not reverified live | Mock retry/suppression tests pass; no quotas were consumed. Neither current availability nor exhaustion is asserted. |
| D17: calls cannot join operations | Fixed for tested path | `AgentCall.operation_id` and operation-linkage regression pass. Complete queue/network/browser latency distributions remain unmeasured. |
| Historical plaintext report facts | Fixed for covered migration/persistence | Historical backfill/context-bound encryption tests pass. Other derived JSON remains plaintext (F02). |
| Background operation recovery | Improved; production gate open | Lease/fencing/recovery/idempotency fakes pass. Actual PostgreSQL multi-process/crash recovery was not executed. |

## 8. Test results and verification limitations

### Fresh verification ledger

| Check | Actual result | What it establishes / does not establish |
|---|---|---|
| `python -m pytest --basetemp .audit-polish/recheck -p no:cacheprovider` | **140 passed**, 59.43s, two deprecation warnings | Isolated SQLite/unit/API/fake-agent regressions. Not hosted model accuracy or PostgreSQL concurrency. |
| `python -m ruff check .` | Passed | Existing repository checked before audit helpers; later repeated with `.audit-polish` excluded. No fix mode. |
| `python -m ruff format --check .` | Passed; 102 files already formatted | Check only; repeated with temporary helpers excluded. |
| `python -m mypy` | Passed; 59 source files | Static type checks in declared project scope. |
| `npx --no-install tsc --noEmit` + `npm run lint` | Completed without diagnostics in the initial verification chain | Subsequent standalone confirmation attempt was not executed because automatic approval review hit its usage limit. Production build also completed its TypeScript stage. |
| `npm test` | **35 passed**, seven test files | Component/API-mock contracts, not physical-device/human usability. |
| `npm run build` | Passed | Vite built 37 modules; JS 202.63kB / gzip 62.84kB, CSS 26.90kB / gzip 6.53kB. Not measured end-user load performance. |
| OpenAPI generation comparison | **Exact match** | Existing generator was executed in memory with filesystem writes intercepted; current generated API file was not changed. `npm run types:generate` was deliberately not used as a mutating audit step. |
| Disposable SQLite online `alembic upgrade head` / `current` | Passed; head **0011** | Fresh migration path executes. Historical report migration is also covered by the full suite. Normal database untouched. |
| SQLite `alembic upgrade head --sql` | Passed; 430 lines | Static SQL output, not data backfill execution. |
| PostgreSQL `alembic upgrade head --sql` | Passed; 389 lines | PostgreSQL dialect generation only; no live PostgreSQL connection. |
| Disposable SQLite `alembic check` | **Failed** | Real metadata-versus-migration drift; see F07. This failure must not be hidden behind the successful upgrade. |
| `python -m app.evals.runner` | Completed | Controlled decisions 5/5, wording safety 8/8, project fallback 18/18, independence 3/3; scripted policy simulations. No generated-question/human quality measurement. |
| Native resume-quality runner | Completed after sandbox retry | Nine synthetic native fixtures; all reported extraction metrics 1.0 and zero unsupported known skills. Narrow fixture/alias measure, not real-world parser accuracy. |
| Measurement benchmark | Completed | Six scripted runs; observed controlled coverage/redundancy differences. Estimated time and optional matrix rank, not measured learning gain. |
| Isolated browser experience | Completed within described scope | Nine authenticated routes at three widths, expired-token sign-in, draft refresh, pause/resume, role-free setup and two-report Back regression. No real candidate account. |
| Additional synthetic probes | Confirmed F01–F04 plus read-only budget checks | Separate audit DB/fake providers. Unsupported narrative and plaintext signal were deliberately injected fixtures, not real model observations. |
| Docker engine check | **Blocked** | Docker Desktop Linux engine named pipe absent. No Compose startup, actual PostgreSQL or container E2E was performed. |
| Live provider inference | **Not run, by instruction** | API configuration was inspected without key disclosure; no availability/latency/quality claims. |
| Extra mutation-based project-context probe | **Not executed** | Safety review rejected its ambiguous generic test-account name. F09 is source evidence only; no workaround was attempted. |

The first sandboxed native resume benchmark did not produce output and was stopped; an explicitly approved synthetic-only retry completed. The first backend test launch lacked a retained completion handle, so the table uses the separately completed 140-test run, not an assumed result.

### Useful quantitative evidence, with correct scope

The measurement fixture reported existing-objective coverage **7/8** versus measurement-aware **8/8**, and average directional redundancy **0.4167** versus **0.3333**, across the supplied scripts. Both used 12 questions. The four-policy study likewise averaged 12 questions for every strategy. These outputs **do not demonstrate fewer questions, better real interviews or superior evaluator accuracy**.

The runner's `bounded_dynamic` label does not call the Interviewer; it increments simulated follow-up opportunities. Its zero repetition count is not a measured semantic duplicate rate. Resume fixture success is not a representative resume benchmark. Keep these distinctions in review slides.

### Outstanding evidence

Live model acceptance/latency, actual free availability, human evaluator agreement, representative question relevance/groundedness, real resume formats, actual voice/microphone interactions, physical mobile gestures, complete WCAG review, deployment headers, backups/restore, production keys, PostgreSQL lock behavior and multi-process recovery remain unverified.

## 9. Prioritized P0/P1/P2 findings

Each finding below includes the implementation target, evidence, impact, established cause, proposed repair, change risk, regression tests, acceptance and dependencies. Recommendations are **not implemented**.

### F01 — P1: unavailable evaluation corrupts consented progress

- **Location:** `backend/app/application/reports.py:622`, `_merge_memory`; `ensure_report:556`.
- **Evidence:** synthetic prior summary 0.90 became 0.60/status `answered_evaluation_unavailable` after a failed Evaluator. Report/current-session mastery remained non-punitive.
- **Impact:** outage is presented as declining skill; recurring practice history becomes unreliable.
- **Cause:** merge excludes only `not_assessed`/`insufficient_evidence`; neutral unavailable states enter `0.25 × old + 0.75 × current`.
- **Implementation:** allowlist evidence-supported memory states; require usable validated independent evidence; never merge unavailable/unasked/conflicting/neutral estimates as demonstrated skill. Decide an explicit audited repair policy for already contaminated summaries—do not silently rewrite historical reports.
- **Risk:** medium; history is user data and classifications are versioned.
- **Regression:** prior strong memory + timeout/malformed/consent-disabled/no-evidence completion; repeated completion; contradictory results.
- **Acceptance:** unavailable evaluation changes neither historical mastery nor evidence-session count/status; a genuinely supported new result can update memory exactly once.
- **Dependencies:** evidence-status contract F06; no new infrastructure.

### F02 — P1: derived candidate signals remain plaintext

- **Location:** `models.py:216` `InterviewTurn.follow_up_signals`; `interviews.py:1747` assignment; reports `_facts:313` consumers.
- **Evidence:** a fake Evaluator's private marker was readable in a direct SQL selection of `follow_up_signals`, while the original answer column was ciphertext.
- **Impact:** database/backup exposure reveals candidate-specific weaknesses, misconceptions and conflict details without the encryption key.
- **Cause:** freeform derived strings are copied to a normal JSON field.
- **Implementation:** additive encrypted/context-bound signal payload; retain only safe coded metadata in plaintext; online historical backfill using the existing key; compatibility loader and export/deletion handling.
- **Risk:** high; encrypted historical data/backfill and key continuity require care.
- **Regression:** sentinel search in persistence/exports, historical upgrade, wrong-context decryption, worker retries, privacy deletion.
- **Acceptance:** sensitive derived signal text cannot be read from persisted JSON; owned APIs still return intended completed feedback; historical loading preserves content.
- **Dependencies:** F07 migration discipline and F04 typed signal contracts.

### F03 — P1: project factual grounding can be bypassed lexically

- **Location:** `interviews.py:306` `_question_validation`; `objectives.py:417` `validate_objective`; Profile grounding in `application/profiles.py`.
- **Evidence:** “In Atlas, explain how your redis cache reduced latency by 90% across the component and data flow?” passed **both** guards for a FastAPI/PostgreSQL-only project.
- **Impact:** the candidate can be asked to defend an invented technology/outcome; project interviews cease to be grounded.
- **Cause:** common-term presence and capitalized-name detection are treated as fact checks. Lowercase technologies, unsupported metrics and relational assertions evade them. Token support is also not entailment for Profile claims.
- **Implementation:** distinguish confirmed fact references from hypothetical scenario constraints; check technology aliases case-insensitively and outcome/metric references explicitly. Prefer a bounded claim-reference contract over arbitrary factual assertion validation. Preserve one question and safe local fallback. Any semantic validation must have an explicit bounded cost and cannot be represented as infallible.
- **Risk:** medium/high; an overstrict validator could reject legitimate hypothetical probes.
- **Regression:** lowercase/mixed-case tools, invented metrics/deployments, changed constraints marked hypothetical, valid confirmed facts, reordered/negated profile claims.
- **Acceptance:** the demonstrated invented assertion is rejected before display; genuine hypothetical exploration remains valid; selected project references are retained.
- **Dependencies:** F09 frozen session context; F04 signal contracts; no sixth agent.

### F04 — P1: valid JSON is mistaken for supported report/diagnostic claims

- **Location:** `agents/contracts.py:54` `EvaluatorOutput`, `ReportOutput:120`; `interviews.py:1401/1416/1637`; `reports.py:556` `ensure_report`.
- **Evidence:** a fake narrative claiming every skill/entire-role readiness was persisted while deterministic facts were insufficient/unassessed. Gap/misconception/contradiction lists contain arbitrary strings without their own evidence references.
- **Impact:** optional prose or unsupported diagnostics can contradict the actual report, undermine trust and steer follow-ups.
- **Cause:** exact criterion quotes are validated, but freeform conclusion entailment is not. A prompt prohibition and narrative length bounds are the only prose controls.
- **Implementation:** structured report sections tied to finalized fact IDs/classifications; render authoritative labels from facts. Validate/reject prose that promotes unsupported classifications or adds evidence. Give each diagnostic a criterion/quote/span reference; discard unsupported signals independently without discarding an otherwise valid evaluation.
- **Risk:** medium; preserve good evaluation evidence and deterministic fallback when a prose section fails.
- **Regression:** unsupported strengths/gaps/role readiness, invented evidence, injected answer instructions, valid explanations, partially valid diagnostics, inconsistent report prose.
- **Acceptance:** the reproduced fabricated narrative is not accepted as authoritative; every candidate-specific diagnostic is traceable to validated evidence; facts never change through prose.
- **Dependencies:** F02 encrypted signal storage; a later human-quality study remains necessary.

### F05 — P1: browser history changes URL but not session/report context

- **Location:** `frontend/src/App.tsx:96` popstate handler; `loadWorkspace:57`, `openSession`, `liveAction`.
- **Evidence:** Atlas report → Overview → Backend report → Back → Back left the Atlas URL displaying Backend Engineer. The rendered heading and pathname were read together.
- **Impact:** wrong owned report is shown; the same stale session pattern could misdirect live actions. Cross-user access was not demonstrated.
- **Cause:** popstate only changes `screen`; route ID does not rebind/fetch `session`, `live` or `report`.
- **Implementation:** make route ID the authoritative context; load or clear the matching resource on every navigation and cancel/ignore stale requests. A small central route hook is sufficient; a router migration is not required.
- **Risk:** medium; protect drafts and async recovery while replacing context.
- **Regression:** two reports, two active sessions, Back/Forward, refresh, delayed out-of-order fetches, logout/token expiry.
- **Acceptance:** displayed and action-target session IDs always match the URL; stale responses cannot overwrite a newer route.
- **Dependencies:** none; fix before redesign.

### F06 — P1: evidence sufficiency, targets and question budgets are inconsistent

- **Location:** `sessions.py:91`; `ranker.py:98` stopping; `interviews.py:1551` completion; `objectives.py:267` exclusion; `reports.py:139` classification; `roles/catalog.py:66` targets.
- **Evidence:** Project Mode has seven primary-only turns, but five critical dimensions require two independent results each: **minimum ten turns** for its evidence-sufficiency stopping condition. That early stop cannot be reached under the present seven-turn cap. Separately, two perfect reliability-1 answers produce M=0.755/U=0.25: selector marks the area complete/excludes it, while a target 0.85 report says `below_target_estimate` and recommends more evidence.
- **Impact:** short projects routinely end with thin dimension evidence; even ideal answers can be removed from further assessment before target/strength gates are satisfied. Honest reports then recommend evidence the current session policy stopped collecting.
- **Cause:** completion is uncertainty/family-based, classification is conservative-target-based, and budgets were set independently of primary-only scoring.
- **Implementation:** define a coherent short-session objective: selective depth versus broad screening. Derive achievable stopping/coverage expectations from it. Align completion and report language, or explicitly mark screening completion separately from target demonstration. Do not lower evidence requirements or inflate secondary coverage merely to make reports look stronger; any budget change needs product approval.
- **Risk:** high; changes affect verified mathematics, session duration and report interpretation.
- **Regression:** ideal/weak/mixed scripts for all modes, attainable early stopping, target/strength boundaries, repeated families, insufficient evidence, exact budget limits.
- **Acceptance:** every advertised stopping path is mathematically attainable; completed areas and report recommendations have consistent meaning; short sessions state their selective coverage limits.
- **Dependencies:** F01/F04; versioned policy and report contracts.

### F07 — P1: migration-created schema differs from tested ORM schema

- **Location:** `infrastructure/models.py`; migrations `0003`, `0004`, `0006`, `0011`; `tests/conftest.py` fixture.
- **Evidence:** fresh SQLite upgrade reached 0011, but `alembic check` exited 1. Differences include nullable session/turn/state fields, nullable conflict session ID, a migration-only turn-idempotency unique index, email-index uniqueness, and SQLite-only selected-project FK treatment.
- **Impact:** create_all tests do not prove real deployment integrity; blind autogeneration could remove the important idempotency index.
- **Cause:** model declarations and additive historical migrations evolved separately; most API tests bypass Alembic.
- **Implementation:** explicit additive reconciliation after inspecting historical rows, intentional dialect differences documented/filtered, preserve idempotency uniqueness in both schema definitions, and run a migration-built API test fixture. Do not rewrite already-used historical migrations or blindly accept generated drops.
- **Risk:** high; nullability/FK backfills must handle historical data non-destructively.
- **Regression:** fresh + historical migration schemas, null/orphan fixtures, idempotency races, downgrade where supported, PostgreSQL parity when available.
- **Acceptance:** no unexplained Alembic differences; migration-built APIs pass; dialect exceptions are specific and tested.
- **Dependencies:** actual PostgreSQL/Docker verification before production sign-off; F02/F09 schema changes must use this discipline.

### F08 — P1: production deployment/auth boundary lacks safe operational defaults

- **Location:** `compose.yaml:3–43`, backend Dockerfile, `frontend/nginx.conf`, `auth/security.py`, `App.tsx:29/104`.
- **Evidence:** production Compose uses checked-in default DB credentials and publishes 5432/8000; root container default; no visible auth/expensive-endpoint throttles or production security-header policy; bearer token persists for an eight-hour default in localStorage.
- **Impact:** public deployment would expose avoidable database/abuse/session risks. No external exploit or leaked runtime key was demonstrated.
- **Cause:** development exposure defaults coexist with production mode; edge controls are not specified.
- **Implementation:** isolate DB/API on the Compose network; optional loopback-only development ports; environment-provided DB secrets; non-root runtime; explicit request-size/security-header/host/proxy policy; bounded auth and per-candidate operation admission. Threat-model token storage and rotation before changing transport; HttpOnly cookies require CSRF work.
- **Risk:** medium/high; deployment connectivity and authentication compatibility can break.
- **Regression:** production config validation, rejected default secrets, unpublished DB, headers, login abuse limits, safe error responses, expiry/logout/recovery.
- **Acceptance:** a documented production profile has no default credentials/public database port, controlled admission and verified edge/session policy. Do not infer TLS from a local test.
- **Dependencies:** F07 and actual isolated Docker/PostgreSQL run; deployment choice by owner.

### F09 — P1: active project sessions read mutable project facts

- **Location:** `resumes/projects.py:273` `update_project`; `interviews.py:289` `_project_context`; `reports.py:313/472`; session stores selected project ID rather than a frozen project revision.
- **Evidence:** source inspection: edit mutates the same encrypted payload and clears confirmation; `_project_context` returns None until reconfirmed, then reads the new payload. A mutation-based runtime probe was blocked, so no observed mid-interview corruption is claimed.
- **Impact:** another edit can remove/replace grounding mid-session; reports can describe a later project revision rather than the context originally interviewed.
- **Cause:** immutable resume text does not make its referenced project row immutable.
- **Implementation:** freeze an encrypted confirmed project revision/snapshot at session creation; edits create later revisions for future sessions. Historical loaders must retain current compatibility without rewriting reports.
- **Risk:** high; resume/project editing and historical links cross several workflows.
- **Regression:** edit/reconfirm/rescan during active and completed sessions, old/new session contexts, owner isolation and privacy deletion.
- **Acceptance:** every turn and final report uses the same approved project context for that session; later edits affect only deliberately new context.
- **Dependencies:** F07 additive migration; F03 claim references.

### F10 — P1: consent persistence and UX can leave ambiguous privacy state

- **Location:** `models.py:39` Consent; `routes.py:305/322`; `App.tsx:130/183` SettingsView callbacks.
- **Evidence:** no unique user constraint; GET and PUT can create rows through select-then-insert. Save callback has no pending/success/error handler; toggle UI can remain changed if persistence fails. This concurrency/privacy failure is source-inspected, not a new concurrent runtime reproduction.
- **Impact:** candidate may believe hosted processing is off while stored consent is unchanged, or duplicate rows may disagree.
- **Cause:** privacy settings use a weaker mutation pattern than interview operations and lack a single-row invariant.
- **Implementation:** reconcile duplicates non-destructively with an explicit consent policy, unique user constraint/transactional upsert, robust Save pending/confirmed/error state and refresh from stored truth. Consider consent version checks around already-running processing; define whether revocation can cancel an in-flight call.
- **Risk:** high; never infer affirmative consent when deduplicating historical rows.
- **Regression:** concurrent first GET/PUT, save failure/retry, revocation during queued work, stale tabs, deletion/export feedback.
- **Acceptance:** one authoritative preference per user; candidate sees persisted state or an explicit unsaved failure; no accidental hosted authorization.
- **Dependencies:** F07, F08 admission; policy decision for in-flight revocation.

### F11 — P2: resume/report hierarchy obscures the next useful action

- **Location:** `App.tsx` Dashboard/ResumeView/ReportView:181; ResumeWorkspace overview; AssessmentCoverage.
- **Evidence:** confirmed-and-ready summary alongside nine review items; six cards plus six coverage rows before conclusion; mobile report capture is a long repeated stack.
- **Impact/cause:** mixed confirmation meanings and duplicated detail increase cognitive load without a clear continuation action.
- **Implementation:** distinguish text confirmed/context review complete; explicit next-step handoff. Report begins with a short truthful evidence summary, supported gaps and next practice; keep quotes/coverage/calculation details available by expansion.
- **Risk:** low/medium; no fact/classification changes permitted in visual work.
- **Regression:** empty/unavailable/strong/gap/conflict/historical reports; setup prerequisites and screen-reader order.
- **Acceptance:** candidate can identify the result, limitations and next action in the first report viewport; detailed evidence remains accessible.
- **Dependencies:** F04/F06 factual contracts first; then `$impeccable clarify`/`distill`/`layout`.

### F12 — P2: responsive shell and selected-state accessibility are incomplete

- **Location:** `styles.css:3`, `workspace.css` 840px media rules; App RoleView and sidebar; report controls.
- **Evidence:** 267–376px tablet navigation on short pages; 357px mobile Progress header; Sign out hidden on every inspected mobile route; selected mode/role has no ARIA selected-state semantics.
- **Impact/cause:** grid auto-row stretching wastes space, account action disappears, and assistive users cannot discover the selected choice reliably.
- **Implementation:** content-sized shell rows/compact wrapping navigation, an accessible account action at every breakpoint, appropriate radio/pressed semantics, target spacing and state announcements. Consolidate tokens without an unrelated CSS rewrite.
- **Risk:** medium; preserve navigation, collapsed mode and form focus.
- **Regression:** 1440/768/390, short/long pages, keyboard-only selection/logout, text zoom, long content, reduced motion.
- **Acceptance:** short-page nav remains compact; Sign out is visible/keyboard-reachable; selected choices are programmatically exposed; no overflow regression.
- **Dependencies:** F05 routing; `$impeccable adapt`/`harden`, final `polish`.

### F13 — P2: duplicate project editors and revision filters have inconsistent recovery

- **Location:** `App.tsx:174` ProjectCard; `ResumeWorkspace.tsx`; `RevisionView.tsx:75` filters/empty state.
- **Evidence:** ResumeWorkspace persists scoped project drafts; setup ProjectCard uses local state only. Two editing surfaces differ in confirmation and feedback. Revision immediately exposes seven filters with no clear/reset action.
- **Impact/cause:** edits made during setup can be lost on refresh; filter/no-results guidance can send the candidate to create unnecessary interviews.
- **Implementation:** reuse the existing correction workflow or its draft contract, identify selected resume, compact expandable filters plus active chips/reset, different never-started versus filtered-empty messages.
- **Risk:** medium; preserve confirmed facts and never auto-confirm extracted claims.
- **Regression:** edit/refresh/mode switch/save failure, resume switch, filtered-empty reset, delayed detail response.
- **Acceptance:** every editing entry point restores or warns about unsaved drafts; user can clear filters in one action.
- **Dependencies:** F09 revision contract, F11 handoff; no new transcript store.

### F14 — P2: release documentation/dependency/benchmark provenance drifts

- **Location:** README/agents.md/OPERATIONS/SYSTEM_DESIGN; pyproject.toml; frontend package/scripts; eval runners.
- **Evidence:** documents name head 0010 and 126/34 tests while current head/tests are 0011 and 140/35. Backend version ranges are not a complete lock; no `.github` workflow directory was present. Generated types match current OpenAPI, but the Windows generator defaults to `.venv` rather than the usable audit environment. `bounded_dynamic` is a simulation label, not generation.
- **Impact/cause:** reviewers/operators can overstate readiness or run a different dependency/schema state; old metrics can be mistaken for fresh measurements.
- **Implementation:** one current release/evidence ledger with historical sections dated; reproducible backend dependency resolution and CI checks; a documented PYTHON override; benchmark titles that state simulator versus actual runtime.
- **Risk:** low/medium; do not rewrite old audit evidence or install/update dependencies unapproved.
- **Regression:** clean environment build/type generation, migration-built tests, CI command parity, benchmark output scope.
- **Acceptance:** every current status agrees with executable head and actual results; historical results remain identifiable; no “dynamic quality” claim from a simulated counter.
- **Dependencies:** fixes finalized before updating release status.

### F15 — P2: PII/extraction protection is narrower than its umbrella terminology

- **Location:** `resumes/service.py:57` `redact_pii`, `_parse_document`; projects deterministic parser; privacy copy.
- **Evidence:** PII redaction is email/phone regex replacement. Names, addresses and many identifiers are not comprehensively masked. Nine synthetic fixtures pass, but OCR is explicitly absent and two-column recovery recognizes particular headings only. PDF resource complexity is checked mainly after parsing.
- **Impact/cause:** hosted confirmed text can still contain personal information; uncommon layouts/projects can be missed; pathological parsing is not a bounded CPU operation.
- **Implementation:** accurate privacy wording and review preview first; consented redaction policy for additional fields; representative parser fixtures; parser CPU/resource safeguards and explicit manual project recovery. Do not claim NER/OCR is already implemented.
- **Risk:** medium; overly broad masking can destroy technical metrics/project evidence.
- **Regression:** identifiers versus technical numbers, legitimate technologies, two-column/no-heading projects, malformed/complex PDF/DOCX, no-OCR messaging.
- **Acceptance:** candidate is told exactly what is masked and what remains; no automatic mastery from extracted claims; pathological parsing fails within a declared limit.
- **Dependencies:** F03 grounding and F08 upload/edge admission.

### F16 — P2: bounded provider calls do not bound the entire recovery experience

- **Location:** `operations.py` executor/lease/recovery; `workflow.py:31` transport futures; `interviewOperations.ts:4`; `api.ts:20`; ReadyView/LiveInterview.
- **Evidence:** four operation threads/eight transport threads; no visible queue admission cap; queued leases age before a worker starts; fetch has no abort deadline; 75 polling iterations are not a strict elapsed bound when a fetch stalls. Live timer is derived from the last server payload, not continuously updated. These are source concerns; no production load distribution was measured.
- **Impact/cause:** outages/overload can look stuck, fail queued work or leave a stale timer even though each provider request is bounded.
- **Implementation:** bounded queue/admission, explicit queued/working age and retry state, elapsed client deadline/abort, recovery without dropping drafts, server-synchronized visible timer and key-versus-availability messaging. Keep lease fencing and non-punitive evaluation.
- **Risk:** medium; cancellation must not imply cancellation of a persisted answer/worker.
- **Regression:** stalled fetch, queued lease expiry, saturation, cancelled navigation, repeated reconnect, processing clock exclusion, provider suppression and shutdown.
- **Acceptance:** user receives bounded visible feedback and a safe recovery action; accepted answers remain durable; no late worker state write; active time excludes processing.
- **Dependencies:** F05, F08 admission and actual PostgreSQL recovery evidence.

### F17 — P2: scalability and scoring reproducibility need measured follow-up

- **Location:** `_apply_evaluation:1450` unordered previous aggregates; `_candidate_question_history:677`; resume/session list routes; revision_payload/list; database.py.
- **Evidence:** last-score logic receives an aggregate query without explicit ordering; history is repeatedly decrypted; revision payloads issue per-row lookups; list endpoints lack consistent pagination. No query-plan/load study was run.
- **Impact/cause:** PostgreSQL row ordering can make score-swing behavior inconsistent; long history can increase selection/list latency.
- **Implementation:** deterministic timestamp/sequence/ID ordering, fetch necessary history once per operation, bounded/paginated lists and batched revision data. Add indexes only after relevant PostgreSQL EXPLAIN measurements. Keep schema/source-of-truth ownership unchanged.
- **Risk:** medium; historical ordering, novelty and pagination compatibility need tests.
- **Regression:** shuffled evidence insertion, timestamp ties, long-history repeated rejection, pagination ownership and query-count budgets.
- **Acceptance:** identical ordered evidence produces identical state/contradiction results; declared list/selection latency targets are measured on representative synthetic scale.
- **Dependencies:** F07 migration parity; F16 instrumentation; no Redis/vector DB justified yet.

## 10. Recommended frontend redesign scope

After correctness repairs, retain the quiet charcoal workspace and implement a **compact evidence-led workbench**, not a promotional AI dashboard.

1. **Shell:** consistent compact desktop/sidebar and mobile navigation, stable content-sized headers, accessible account action, route-owned context.
2. **Resume:** one clear selected resume identity, explicit confirmation/review stages, one correction workflow, provenance on demand and an obvious setup handoff.
3. **Setup:** compact modes/role rows; project selection before editing; no unnecessary version metadata in the primary choice; preserved drafts and clear prerequisites.
4. **Live:** focused readable question, stable answer surface, actual timer, discreet processing/recovery state. No live scores, diagnostic model details or ornamental charts.
5. **Report:** outcome/coverage limitations first, supported next practice second, evidence details and saved explanations beneath. Use plain language without deleting auditability.
6. **Revision/progress:** concise question list and meaningful detail, optional advanced filters, correct empty-state actions, progress summaries that never imply measured improvement from outages.
7. **Privacy:** confirmed persisted preferences and reliable export/deletion feedback, not silent callbacks.

Use a small semantic token/component specification for spacing, typography, surface hierarchy, focus, notices and assessment status. Avoid gradients, glass, decorative metrics, generic hero cards or changing product claims. Code-first iteration remains the owner's preference. Suggested sequence: `$impeccable clarify` → `adapt`/`harden` → `distill`/`layout` → `polish`, with real three-width screenshots and bounded verification passes.

## 11. Backend hardening roadmap

**Stage B1 — trust repairs:** F01 memory guard, F02 encrypted derived content, F07 schema reconciliation, F10 consent single-row/feedback contract. Preserve report immutability and migration compatibility.

**Stage B2 — stable context:** F09 project revisions; explicit deterministic evidence ordering; owned context/version references used consistently across generation, report, revision and privacy.

**Stage B3 — operational boundary:** F08 safe Compose profile/edge limits/auth admission, F16 bounded queue/deadlines/readiness. Retain one API process until multi-process PostgreSQL fencing/recovery tests pass.

**Stage B4 — measured performance:** representative long-history query counts/EXPLAIN/latency, then targeted batching/indexes. Add reproducible dependency/CI commands and backup/key-restore drills. Do not add infrastructure to solve an unmeasured problem.

Every stage needs a small additive change set, isolated tests, real results and approval at the relevant checkpoint. Existing historical migrations are not a cleanup target.

## 12. Agentic AI improvement roadmap

1. **First repair trust contracts:** evidence-linked diagnostics, factual/hypothetical question separation, frozen project context and fact-linked report sections (F03/F04/F09).
2. **Align assessment policy:** decide the purpose of short project interviews, achievable evidence coverage and completion semantics (F06). Preserve uncertainty/independence guards; do not make every area appear assessed by copying scores.
3. **Improve validation precision:** adversarial factual assertions, negation and paraphrase fixtures; measure rejection reasons and valid-question false rejections. Rules-only novelty remains the selected baseline until a separate approved change demonstrates benefit.
4. **Reduce calls thoughtfully:** reuse validated context, retain one initial Planner and bounded relevant history; do not speculative-generate branches before actual answer evidence. No additional agents are required.
5. **Evaluate actual quality separately:** only after approval, use synthetic/consented anonymized data and current free endpoints, record every failure/fallback, and have human reviewers judge relevance, depth, grounding and scoring.
6. **Calibrate, do not relabel:** reliability/confidence/target weights are hypotheses. Compare criterion scores to human reference judgments before claiming accuracy, role readiness, optimal information gain or reduced interview length.

The existing LangGraph dispatch pattern can remain. An autonomous supervisor, RAG/vector database, agent framework migration or fine-tuning is not justified by this audit. Fine-tuning is future research after a consented, human-reviewed dataset and baseline comparison exist.

## 13. End-to-end testing roadmap

### Test layer A — business correctness, offline

- Migration-built disposable DB plus historical fixtures, not only create_all.
- All three roles and role-free Project/Combined/focused practice with strong, vague, repeated, weak, contradictory and corrected answers.
- Every invalid model contract and timeout/429/schema-repair path; exact evidence, unsupported diagnostics, invented lowercase facts/metrics and report promotion.
- Outage completion with pre-existing progress memory; no history penalty.
- Seven-question project coverage attainability and ideal-answer completion/strength semantics.
- Owned export/deletion, worker leases, duplicate operations and immutable reports/revision.

### Test layer B — browser journey, synthetic accounts

Use isolated server/database and Playwright flows at 1440/768/390: registration/expiry → upload/correct/confirm → select mode/project → start → draft → clarify/submit/pause/refresh/retry → finish → correct report → revision → progress/privacy. Include Back/Forward between two distinct sessions and delayed requests, unsaved edits and consent-save failures. Assert request-target IDs as well as visible headings.

### Test layer C — real deployment substrate

When Docker works, run a uniquely named disposable Compose project without a hosted key. Verify actual PostgreSQL migrations/constraints, Nginx proxy/build, authenticated journeys and deletion. Then test worker replacement, lease expiry, process crash after answer commit, saturated queues and key-preserving restore. Do not run these against the normal candidate database.

### Test layer D — model-quality study, explicit separate approval

Use a fixed labelled dataset, current model/config/version, at least two independent reviewers and a documented disagreement protocol. Measure question relevance/grounding, repetition, follow-up usefulness, criterion-score agreement, supported-gap precision, fallback rate and actual p50/p95 end-to-end latency. Count failures in denominators. Keep transport success, schema validity and application acceptance separate. Dataset size must be reported, and no superiority claim is allowed unless the results support it.

Neither 140 green tests nor a 5/5 scripted rule check can replace this study. Candidate learning improvement would need a separate longitudinal design, not a synthetic benchmark.

## 14. Proposed implementation order

| Order | Scope | Exit gate |
|---|---|---|
| 1 | F01 progress failure guard; F05 route/session identity | Reproductions fail before repair and pass afterward; no historical facts changed. |
| 2 | F04 supported diagnostics/prose; F03 project facts | Unsupported output rejected; valid evidence retained; no extra unbounded calls. |
| 3 | F07 schema parity; F02 encrypted signals; F10 consent invariant | Migration-built tests, safe historical backfill and no unexplained schema diff. |
| 4 | F09 frozen projects; F06 coherent evidence/budget/completion policy | Versioned owned context and mathematically achievable, honestly described outcomes. |
| 5 | F08/F16 deployment, admission/deadlines/recovery | Actual disposable PostgreSQL/Docker verification; one-process restriction retained until proven safe. |
| 6 | F11/F12/F13 frontend workbench redesign | Functional/browser regressions and three-width visual/accessibility review pass. |
| 7 | F14/F15/F17 documentation, extraction/performance evidence | Reproducible current evidence ledger, representative fixtures and measured query behavior. |
| 8 | Separately approved live/human study | Real question/scoring quality and latency evidence, with limitations and failures reported. |

Do not batch this into another broad rewrite. A practical first approval can be limited to **F01 and F05**: two concrete reproduced defects, small interfaces and clear regression gates. The broader roadmap does not authorize any changes yet.

## 15. Top five highest-impact improvements

1. **Preserve progress through evaluation outages (F01).** This restores the promise that provider failures cannot make a candidate appear weaker.
2. **Encrypt remaining candidate-specific derived signals (F02).** Protect the data actually persisted, not only its source transcript.
3. **Validate project assertions rather than keyword overlap (F03).** A project deep dive must not invent technologies, outcomes or ownership.
4. **Bind explanations and diagnostic claims to finalized evidence (F04).** A JSON-valid model response is not automatically a truthful report.
5. **Make navigation own its session context (F05).** Correct URLs, displayed reports and action targets must agree through Back/Forward and recovery.

Immediately afterward, reconcile migrations and the evidence-budget/completion policy. Preserve the modular monolith, five bounded roles, objective-first adaptive loop, privacy/ownership controls, durable answers, exact quoted evidence, revision integrity and honest unavailable/insufficient states.

**Audit handoff:** implementation remains stopped pending explicit roadmap approval. Passing checks and historical hosted runs are not a production or model-quality certification.
