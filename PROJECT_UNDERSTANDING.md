# InterviewForge — Project Understanding (working notes)

Written 2026-10-21 from reading the source, config, migrations list, tests list and docs. Where docs and code disagree, the code wins (per `agents.md`). Items I did **not** read in depth are marked *(not deeply read)*.

## 1. What it is

An **adaptive, resume-aware interview-preparation and skill-assessment web app** for students and early-career engineers. It is a *candidate practice tool*, not recruiter screening or a hiring-decision system (`PRODUCT.md`).

Research thesis: estimate a candidate's skill profile with the **fewest high-information questions**, while preserving evidence, coverage, uncertainty, privacy and auditability. It is deliberately *not* "an LLM chatbot that asks questions".

Core loop:

```
confirmed resume → profile → role competencies → blueprint
→ deterministic objective selection → validated fresh question
→ answer → evidence-grounded evaluation → mastery/uncertainty update
→ next question or stop → evidence-backed report → learning plan
```

## 2. Golden architecture rule

**LLMs propose; deterministic code decides.** Models may only emit typed, validated output. Application code owns authorization, consent, persistence, scoring/mastery/uncertainty math, question eligibility and ranking, stopping, budgets, role weights, memory writes, export/delete, state transitions. No model picks the next question, changes scores, or mutates state. Every model call has a deterministic fallback; a model failure must **never lower a candidate's score** (missing evidence ≠ negative evidence).

LangGraph (`orchestration/workflow.py`) is only a thin per-role dispatcher: one node per `AgentRole`, runs the transport in a bounded thread pool (8 workers / 16 slots), enforces the role deadline, returns a fallback `InvocationResult` on timeout/busy/error. It holds no state of record.

## 3. Stack and layout

- **Backend**: Python ≥3.12, FastAPI, SQLAlchemy 2, Alembic, Pydantic v2, httpx, LangGraph, Argon2, Fernet (cryptography), pypdf, python-docx. Optional extras: `voice` (faster-whisper + av), `research` (numpy), `dev` (pytest/ruff/mypy strict).
- **Frontend**: React 18 + Vite 6 + TypeScript, vitest + Testing Library. No router lib — `App.tsx` has a hand-rolled `route()` over screens `auth | dashboard | resume | role | ready | live | report | progress | settings | revision | assessments`. API types generated into `frontend/src/generated/api.ts` (`npm run types:generate`).
- **DB**: PostgreSQL in deployment; SQLite for local/tests. Alembic is the only schema authority (no `create_all`).
- **Deploy**: `compose.yaml` — `db` (postgres:16), `backend` (uvicorn, **`--workers 1`**, read-only FS, cap_drop ALL), `frontend` (Nginx serving build + proxying `/api`, bound to 127.0.0.1:5173). Variants: `compose.text-only.yaml`, `compose.voice-demo.yaml`, `compose.phase3-validation.yaml`.

```
backend/app/
  agents/         DeepSeek adapter, contracts (Pydantic), prompts/services, budget ledger,
                  accounting, grounding, recovery, telemetry, catalog
  api/            routes.py (main), learning.py, voice.py, schemas.py,
                  security_boundary.py, observability.py, dependencies.py
  application/    use-case services: interviews.py (2.5k lines, the core), reports.py, sessions.py,
                  operations.py, privacy.py, revision.py, learning*.py, voice/asr*, job_targeting,
                  candidate_context, contradictions, research ...
  assessment/     ranker, skill_state, objectives, measurement, policies, questions,
                  project_dimensions, provenance, shadow
  interviews/     question quality validators, probes, fallback wording (no separate domain/ package)
  infrastructure/ models.py (~730 lines), crypto.py, database.py, leases.py
  learning/       catalog, planner, exercises, evidence, optimization, transfer, schemas
  resumes/        service (PDF/DOCX extract + redact + spans), structured, projects
  roles/          catalog (3 active roles), topics (subtopics), openings, shared
  evals/          benchmarks, fixtures, runner, stage8a, resume_quality, human_assessment ...
frontend/src/     ~25 screens/components + tests (LiveInterview, ReportWorkspace, ResumeWorkspace,
                  LearningWorkspace/Execution, RevisionView, VoiceAnswer, JobTargeting, Privacy/Settings ...)
migrations/versions/  0001 … 0021_inference_slot_releases
tests/            ~45 test modules (backend); frontend tests live beside components
scripts/          ~90 verification/measurement/recovery scripts (stage-specific)
docs/             large stage/checkpoint history + adr/ + verification/ handoffs
```

## 4. The five (and only five) model agents

All use **DeepSeek only** (OpenAI-compatible, `https://api.deepseek.com`; config validator hard-rejects any other host/model). Defaults: Profile/Interviewer/Report → `deepseek-flash` (no thinking); Planner/Evaluator → `deepseek-v4-pro` (thinking). Model IDs are env config. Contracts in `agents/contracts.py`, prompts in `agents/services.py`.

| Agent | Input | Output | Hard limits |
|---|---|---|---|
| **Profile** | redacted resume text + span IDs | facts & projects with `span_ids` (min 1) | no mastery claims; contiguous excerpts; ignores in-resume instructions; cached per version/model/contract |
| **Planner** | competency IDs + profile (once per session); later `PlannerActionOutput` | coverage order, project probes, next action | must return every competency exactly once; no scoring/budget; in practice post-answer action is deterministic (`_deterministic_next_action`) |
| **Interviewer** | approved objective, difficulty, criteria, confirmed context | one question (JSON `question`, 20–600 chars, one `?`) | no rubric leakage, no bundled/paraphrased repeats, hypotheticals must be flagged as hypothetical |
| **Evaluator** | question, rubric, answer, prior evidence | one `CriterionEvaluation` per criterion: score 0–1, `evidence_status` (supported/contradicted/partial/unobserved/ambiguous), exact quote + offsets; reliability; optional topic proposals/diagnostics | app verifies `answer[start:end]==quote`, no dupes/missing, abstention ⇒ no score & reliability 0 |
| **Report** | finalized facts only | one section per competency, evidence indices | cannot change status/score; app renders labels; prose must be copied from `assessment_basis`/`next_practice` |

Deadlines: 10 s default, Evaluator 15 s, Report 30 s (raised to `model_timeout_seconds` ≤ 60), always capped by a shared per-operation deadline (`shared_deadline`). Failures are classified without logging bodies.

Non-LLM components that are *not* agents: orchestrator, local ASR (faster-whisper), JD keyword targeting, learning planner.

## 5. Assessment engine (deterministic)

**Roles** (`roles/catalog.py`, v2.0, active): Backend Engineer (8 competencies), AI/ML Engineer (8), DevOps/Cloud/SRE (8). Each competency has an importance weight (0.60–1.00), prerequisites, question families, subtopics (`roles/topics.py`), target mastery `0.55 + 0.30·weight`, min 2 independent evidence items. Legacy roles stay readable for old sessions.

**Per-session competency state** (`SessionCompetencyState`): mastery (init 0.5), uncertainty (init 1.0), evidence/independent-evidence/contradiction counts, coverage status, highest difficulty, familiarity. Resume mentions only set *familiarity/priority*, never mastery.

**Mastery update** (`assessment/skill_state.py`): `rate = 0.30·reliability`; `mastery += (score−mastery)·rate`. Uncertainty shrinks ×`(1−0.50·rel)` for a **new evidence family** (independent), only ×`(1−0.12·rel)` for a repeat; a score jump ≥0.55 vs. last = contradiction (+1 count, +0.15 uncertainty). `completed` when independent ≥2 and uncertainty ≤0.25.

**Aggregate score for a turn** (`_apply_evaluation`): rubric-weighted mean of criterion scores. If any criterion is unscored or reliability is 0, the turn adds criterion evidence but **no aggregate/mastery change** (no imputed zeros). Re-using an earlier answer under new wording inherits the prior novelty family (dependent evidence).

**Question selection** (`assessment/ranker.py`, `objectives.py`): three policies — `FIXED`, `LEGACY_HEURISTIC`, `OPTIMIZED_ADAPTIVE`. Adaptive utility =
`0.25·importance·uncertainty + 0.18·coverage + 0.15·info_value + 0.12·discrimination + 0.10·difficulty_fit + 0.08·novelty + 0.05·resume_relevance − 0.04·repetition − 0.03·time`.
Prerequisites need mastery ≥0.60 & uncertainty ≤0.65 unless `foundation`. Persisted in `QuestionSelectionDecision` with exclusions + stopping reason. In the hosted path questions are **objective-driven** (competency/dimension + subtopic + method {mechanism, decision, diagnosis, validation} + scenario {normal, changed constraints, edge case} + difficulty) and the catalog is the reference/fallback pool, not a finite hosted pool. Repeat detection uses token overlap + `SequenceMatcher ≥0.82`, checked against the candidate's whole history.

**Stopping**: question budget (default 12, 2700 s) or all competencies with importance ≥0.85 having ≥2 independent evidence, uncertainty ≤0.25, no contradictions.

**Next action after an answer**: contradiction → resolve; low score/completeness → verify gap (or switch if already verifying); high score + reliability on easy question → raise difficulty; else switch competency/dimension. Optional `criterion_targeted_followups` (default true here) targets the weakest rubric criterion.

**Measurement layer** (`assessment/measurement.py`): D-optimal information-gain proxy via Cholesky (`log1p` of solved norm). Selector mode `off` by default (`shadow` compares only); "coverage" and "effective rank" are not skill scores. Capped consumed Planner bonus (5%).

**Modes**: Role interview (optional resume), role-free Project Deep Dive (6 dimensions: ownership, architecture, technical-depth, decisions, debugging, validation), Combined adaptive, plus focused gap practice / learning-driven reassessments. Optional JD snapshot (frozen, encrypted) changes importance only.

**Report** (`application/reports.py`): per-competency classification — `not_assessed`, `unresolved_contradiction`, `insufficient_evidence` (<2 independent families or uncertainty >0.40), `strong_evidence`/`demonstrated_strength` (mastery ≥ max(0.80,target+0.10), unc ≤0.20), `meets_target`, `improvement_needed` (≥2 distinct reliable weak families), else `below_target_estimate`; plus `answered_evaluation_unavailable`. Overall number is a *reliability-weighted "evidence score in assessed areas"*, explicitly provisional if coverage <60 % or confidence <60 %, and "not overall role readiness". Facts are stored context-encrypted and immutable; the Report agent only narrates.

## 6. Interview lifecycle & operations

Routes (all under one router, `api/routes.py`): `auth/register|login|me`, `consent`, `resumes` (upload/confirm/structure/projects), `roles`, `sessions` (create/start/live/pause/resume/finish/answers/clarifications/report/skill-gaps/operations/transcriptions), `revision/questions`, `progress`, `privacy/export`, `privacy/account` (delete), `job-targeting/preview`, `models/readiness`; `learning.py` adds plans/journeys/tasks/assessments/catalog; `voice.py` adds voice consent/capabilities/transcription status. `/health` and `/readiness` live in `main.py` (readiness requires alembic head `0020`/`0021`).

Answers and starts are **asynchronous operations** (`InterviewOperation`, HTTP 202, polling, `Idempotency-Key`, unique active slot per session, 120 s leases, heartbeats, commit fencing, restart recovery via `recover_interrupted_operations`). `AgentCall`/`AgentAttempt` record transport / schema / application-acceptance / fallback separately.

Live UI shows only role, round, timer, neutral progress, question, answer box, clarify/pause/finish. Never mastery, uncertainty, rubric, utility, model IDs.

## 7. Learning (Stages 5–6)

`learning/` builds deterministic **one-week plans** from finalized evidence: versioned prerequisite graph and free, reviewed resource catalog (AI/ML 24/24 topics covered; Backend/DevOps partial). Priority = importance × need (`supported_weakness`=5 … `demonstrated`=1). Plans are immutable/encrypted; Stage 6 adds task activity ledger, topic-targeted diagnostics/reassessments and deterministic replanning. Priorities are policy, not proven learning gains.

## 8. Voice (Stage 7)

Optional, local-only CPU ASR (faster-whisper `base.en`/`small.en`), separate voice consent, idempotent/cancellable, supervised worker process, encrypted 10-minute recovery. Output is an **editable draft** — voice characteristics never affect scoring; TTS is browser-local. Model weights are never downloaded at startup (`asr_setup` preloads).

## 9. Security, privacy, spending

- Argon2 passwords; bearer tokens (480 min); auth rate-limit 30/min/address; body cap 16 MiB; security headers; docs endpoints hidden in production; trusted-host check.
- Fernet encryption at the app boundary with **context-bound** envelopes (`encrypt_bound`) so a ciphertext can't be moved between owners/fields. Resume, answers, questions, profiles, blueprints, report facts, JD, project snapshots encrypted.
- PII redaction + provenance spans; resume must be **confirmed** (immutable version) before use; hosted processing and long-term memory are separate opt-in consents.
- Candidate text is untrusted data in every prompt. Export and full account deletion implemented (`application/privacy.py`).
- Production config validator: PostgreSQL with non-default password, real Fernet key, ≥32-char session secret, explicit allowed hosts, budget enforcement mandatory.
- **Paid-spend guard** (`agents/budget.py`, migrations 0020/0021): durable PostgreSQL ledger of reservations → dispatch → finalize, per-candidate and global concurrency/request/token/micro-USD caps, unknown-liability holds retained, slot-release recovery. Hosted admission is **fail-closed**: key + `ALLOW_PAID_MODELS=true` + reviewed policy + certified per-model bounds (`INFERENCE_BUDGET_MODELS`) all required. Adding a key alone does not enable generation.

## 10. Current state (from `agents.md` / handoffs) — important for what's "allowed"

- Latest work: DeepSeek-only migration + a partial live check (21 Oct 2026). 7 generation POSTs: Profile, Planner, Interviewer passed; **Evaluator timed out** (15 s hard-coded deadline — since fixed offline only, not re-verified live); Report untested. An unknown hold of ~$1.40 is retained in the ledger. Normal API has a **blank key** and blocked hosted admission.
- Earlier completed stages: 1–8B.1 (adaptive core, agents ops, targeting/reports, resume measurement, batch 2 role/JD/anchors, accounting, learning, execution, voice, hardening, budget ledger), math upgrade Parts 1–2 (measurement diagnostics, shadow assessment; defaults all off/not promoted).
- Latest recorded verification (varies by doc, none a single green run claimed): ~686 backend tests at migration batch, 99 focused tests after the live fixes; 95 frontend tests.
- **Explicit STOPs**: Stage 8C and any production release are **not authorized**. No further hosted/paid run without explicit authorization. Keep **one API process**. Do not reset/migrate the normal candidate DB. Never expose or commit `.env`, keys, transcripts, candidate data.
- Blockers still open: independent semantic/human-rated quality validation, certified billing bounds, production ops (multi-process recovery, load), physical-mic/real-device voice checks.

## 11. Working rules I should follow here

1. Inspect source/tests/migrations before changing anything; smallest coherent change; no unrelated cleanup.
2. Preserve: formulas, rubrics, historical sessions/reports, encryption, consent gates, fail-closed budget, single-process assumption, five-agent boundary.
3. No hosted calls, no key activation, no schema migration on the real DB without explicit approval.
4. Verify before claiming: backend `python -m pytest`, `ruff check`, `ruff format --check`, `mypy`, `alembic upgrade head --sql`, `PYTHONPATH=backend python -m app.evals.runner`; frontend `npm run types:generate`, `npx tsc --noEmit`, `npm run lint`, `npm test`, `npm run build`. Set `$env:PYTHON` to `.venv-checkpoint\Scripts\python.exe` for type generation (`.venv` is broken).
5. After changing routes, regenerate the OpenAPI types.

## 12. Inconsistencies / things to be careful about

- `agents.md` is lowercase on disk; its text still contains the old "three checkpoints" plan and "no voice" exclusion, both superseded by later stages (voice shipped in Stage 7). Docs stack many dated status paragraphs; the newest (top) wins.
- `assessment/policies.py` still has a `QuestionPolicy` stub raising "not available until checkpoint two" — policy logic actually lives in `ranker.select_question`.
- README says head `0020_inference_budgets`; migrations go to `0021_inference_slot_releases` and `/readiness` accepts both.
- Workspace is dirty: only one commit exists and most files show as modified/untracked; there are large zips, several `.db` backups, `.checkpoint6-*` artifacts and cache dirs at the repo root (not source). `.env` exists locally — I did not read it.
- `.env.example` sets `CRITERION_TARGETED_FOLLOWUPS=true`, whereas some docs say the default is false; the code default in `config.py` is `True`.

## 13. Areas I only skimmed

`application/interviews.py` internals (question validation/fallback wording, ~1.2k lines of `_dynamic_wording`/`_objective_question`), `agents/deepseek.py` request/budget internals beyond line 260, `roles/topics.py` content, `learning/catalog.py` resource data, `evals/*`, the frontend component internals, and the individual migration bodies.
