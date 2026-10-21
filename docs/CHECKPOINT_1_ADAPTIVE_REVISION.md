# Adaptive Questions and Revision — Checkpoint 1

Status: implemented and verified locally, October 3, 2026. Only Checkpoint 1 of the newly approved roadmap is included. This is an extension of the existing application, not a replacement. Existing uncommitted changes were preserved.

## Runtime workflow

Confirmed redacted resume or confirmed project → deterministic assessment objective → hosted Interviewer wording → rule validation and history screening → encrypted turn with immutable rubric snapshot → submitted answer → evidence-validated Evaluator output → deterministic assessment update → next objective or safe stop.

Hosted processing still requires consent. Offline/provider-failure paths use standard objective templates backed by catalog reference metadata and criteria. No model directly mutates assessment state. The original catalog IDs remain loadable for historical turns without snapshots.

## Assessment objectives and role coverage

- Each of the 24 role competencies has three explicit subtopics: 72 in total. Subtopics have stable IDs, aliases, observable evidence, and `topics.v1` versioning. Existing role/competency IDs and `v2.0` versions are preserved. Early-career target levels are tagged `early-career.v1`; four observable depth anchors are recorded in role definitions.
- Objective selection chooses a subtopic, method (`mechanism`, `decision`, `diagnosis`, or `validation`), scenario, difficulty, and intent. Each accepted turn receives a unique `generated.*` identity and `objectives.v1` question version, a reference catalog ID, a structured signature, and a rubric snapshot. Candidate-specific wording is encrypted, not copied into the snapshot template.
- The catalog need not contain an unused question ID. Evidence sufficiency, existing budgets, elapsed active time, or inability to produce a fresh valid question control stopping. A rejected hosted candidate can fall back; subsequent fallback searches do not make additional model calls.
- Budgets are unchanged: role 12 questions/45 active minutes; project 4–7 questions/25 minutes; focused gap practice 5 questions/20 minutes.

Confirmed-span aliases determine mentioned versus unmentioned subtopics. A mention records source span IDs and exposure only; it never increases mastery. Only relevant confirmed redacted span excerpts are supplied to role-question generation (up to five excerpts, each at most 500 characters). Project generation receives the selected confirmed project, not unrelated role/resume claims.

For normal adaptive coverage, each remaining topic's evidence need is:

```text
need = importance × uncertainty / (1 + questions already asked on this topic)
mentioned share = 0.70 × mentioned need / weighted total need
unmentioned share = 0.30 × unmentioned need / weighted total need
```

The 70/30 setting is a preference, not a mandatory seven-versus-three question quota. Topic need is counted once per group regardless of how many possible methods/scenarios exist. A sole eligible group receives the allocation. Targeted follow-ups and prerequisite checks override ordinary coverage selection; project-only interviews do not use role familiarity weighting.

Supporting prerequisites require at least one evaluated evidence item, mastery at least `0.60`, and uncertainty at most `0.65`. Mere answer submission is insufficient. Deeper requested probes redirect to an unproven prerequisite when available; advanced objectives otherwise remain bounded to a foundational mechanism probe.

Validated strong answers (`score >= 0.78`, reliability `>= 0.65`) can increase depth by `0.15` before ordinary coverage switching. Vague/weak answers (`score < 0.45` or completeness `< 0.50`) get a verification probe; another weak answer to that probe moves on. Evaluator contradiction signals request a diagnostic clarification. These are application-control thresholds, not a claim that model judgments are scientifically calibrated.

## Novelty and independent evidence

Screening includes every owned assessment turn, not just the last six turns or the current session. It excludes other candidates. Checks include normalized text equality, wording similarity (`>= 0.82`), token overlap (`>= 0.75` with at least four shared content tokens), and structured objective signatures.

The signature contains competency/dimension, subtopic, evidence objective, scenario, and confirmed project reference. Difficulty and intent are deliberately excluded. Rewording, changing difficulty, or changing intent cannot turn the same objective/scenario into a new question. Different objectives or materially different scenarios may revisit a concept, subject to wording screening.

Fallback wording passes the same validation. When no fresh objective or valid wording remains, the session finishes with a saved selection limitation rather than repeatedly displaying a rejected question. The frontend handles completion during start without leaving an empty live view.

If an answer repeats a prior same-competency example, its aggregate evidence reuses that prior family, even if question intent or wording changed. Practice attempts never enter this evidence pipeline.

Generation validation checks question structure, selected topic/dimension, evidence-method cues, selected project grounding, rubric leakage, and repetition. These are inspectable rules, not a semantic correctness oracle: they can miss a paraphrase or reject a legitimate close-sounding probe. Human-reviewed question quality is not yet measured.

## Revision and privacy

Original encrypted interview turns remain the transcript source. No duplicate transcript table was created. Revision supports:

- session, role, project, case-insensitive partial topic, date, and bookmark filters;
- paginated question history and direct question retrieval;
- original answer display and validated evidence excerpts;
- explicit missing-evaluation labels;
- feedback withheld until assessment completion;
- bookmarks and separate encrypted, unscored practice attempts;
- draft recovery after refresh or failed save, and retry-safe submission keys.

Historical project choices are learned from browsed history pages; the session filter can locate older project interviews even after the active resume changes. Practice requires a completed assessment. Reusing a practice key with different text returns a conflict. Successful practice changes neither original answers, assessment evidence, mastery, report facts, nor long-term skill summaries.

Authenticated APIs:

```text
GET   /api/revision/questions
GET   /api/revision/questions/{turn_id}
PATCH /api/revision/questions/{turn_id}          {bookmarked}
POST  /api/revision/questions/{turn_id}/attempts {answer, idempotency_key}
```

List parameters: `session_id`, `role_id`, `project_id`, `topic`, `since`, `until`, `bookmarked`, `limit` (1–100, default 30), and `offset`. Dates are inclusive UTC calendar dates. Ownership is enforced before every question mutation/detail read. Export contains bookmark references, original turn IDs, and decrypted practice answers for the owning candidate; password-confirmed account deletion removes attempts/bookmarks before original turns.

## Persistence and migration

`0007_objectives_revision` adds familiarity JSON to competency states; reference IDs, objectives, signatures, and rubric snapshots to turns; and revision bookmark/attempt tables. Existing rows default to empty metadata and retain their original IDs. Attempt submission uniqueness is enforced by the database. Normalized SQLAlchemy records remain authoritative.

The real local SQLite database was upgraded from `0006_role_free_projects` to `0007_objectives_revision` without dropping existing tables or candidate rows. A pre-upgrade backup is retained as `interviewforge.pre-0007.db`, ignored by Git alongside the active database. Automated migration tests instead use temporary databases and include an old resume, paused session, and catalog turn.

## Main files

Added:

- `backend/app/roles/topics.py` — explicit role subtopics and depth anchors.
- `backend/app/assessment/objectives.py` — familiarity, objective ranking, signatures, wording screening.
- `backend/app/application/revision.py` — owned history, bookmarks, and unscored attempts.
- `migrations/versions/0007_objectives_revision.py` — additive persistence changes.
- `frontend/src/RevisionView.tsx` and `RevisionView.test.tsx` — revision UI and behavior tests.
- `tests/test_objectives_revision.py` — checkpoint unit/API/migration fixtures.

Changed: agent question request/prompt contracts; interview lifecycle and snapshot loading; catalog prerequisites; SQLAlchemy models; revision API schemas/routes; privacy export/deletion; frontend routing/client/generated contracts/styles; existing frontend fixtures to match same-origin fetch and complete report responses; README and repository guidance. Small static typing fixes in the already-modified report/benchmark files were needed for the declared mypy check. The existing benchmark runner now labels simulated follow-up opportunities instead of presenting them as measured question usefulness.

## Verification

The original `.venv` referenced an unavailable Python 3.13 installation. An ignored `.venv-checkpoint` was created with Python 3.12 and the declared `.[dev]` dependencies. Verification below uses that environment. Windows sandbox restrictions required permission to run pytest temporary-database checks and Vite checks outside the restricted process sandbox.

| Check | Actual result |
| --- | --- |
| Backend pytest, isolated databases and fake agents | 55 passed |
| Ruff check | Passed |
| Ruff format check | Passed, 69 files |
| mypy | Passed, 42 source files |
| SQLite migration from 0006 with historical fixtures | Passed |
| Local database migration | At 0007 head, backup retained |
| Full Alembic SQL generation with PostgreSQL dialect | Passed; no database connection used |
| OpenAPI TypeScript generation | Passed, 32 schema types |
| TypeScript `--noEmit` for app config | Passed |
| Frontend ESLint | Passed |
| Frontend tests | 15 passed |
| Production frontend build | Passed |
| Existing offline evaluation runner | Completed; catalogue-policy simulations, not live-model quality measurements |

The checkpoint tests cover familiarity without mastery inflation, 70/30 reallocation, prerequisites, catalog exhaustion, objective identity, cross-session history, repeats beyond six questions, generic-topic rejection, fresh hosted-path fakes, evidence available to the next generation request, strong/weak/contradictory next objectives, repeated-answer dependence, selected-project grounding, complete offline 12/7-question flows, refresh/idempotency, safe exhaustion, historical rubric loading, revision ownership/bookmarks/attempts, encryption, report immutability, privacy export/deletion, and migration compatibility.

Command equivalents:

```powershell
.\.venv-checkpoint\Scripts\python.exe -m pytest -q -p no:cacheprovider
.\.venv-checkpoint\Scripts\python.exe -m ruff check .
.\.venv-checkpoint\Scripts\python.exe -m ruff format --check .
.\.venv-checkpoint\Scripts\python.exe -m mypy
.\.venv-checkpoint\Scripts\python.exe -m app.evals.runner
$env:PYTHON=(Resolve-Path '.venv-checkpoint\Scripts\python.exe').Path
npm --prefix frontend run types:generate
npm --prefix frontend test
npm --prefix frontend run lint
npm --prefix frontend run build
```

For PostgreSQL offline migration SQL, set `INTERVIEWFORGE_DATABASE_URL` to a disposable PostgreSQL-dialect URL in that shell only, then run `python -m alembic upgrade head --sql`. Full offline SQLite SQL remains limited by the pre-existing 0006 batch-table reflection; SQLite upgrades were verified against live temporary databases instead.

## Limitations and next checkpoint

- No live OpenRouter calls or candidate-key tests were performed. Hosted-path tests used injected fakes; actual provider availability, latency, question relevance, and evaluator agreement need opt-in measurement.
- No Docker/PostgreSQL container startup was claimed. PostgreSQL migration SQL was generated; actual migration execution here used SQLite.
- The existing evaluation runner is not a scientific comparison of live dynamic interviews. Its output explicitly distinguishes scripted opportunities from measured question usefulness.
- A third-party LangGraph deprecation warning remains. It does not fail tests.
- Operational LangGraph, Combined mode, asynchronous start/answer/finish, total elapsed provider deadlines, and processing-clock exclusion belong to Checkpoint 2.
- Report-number interpretation, old contradiction-resolution accounting, job-description targeting, optional voice, and human-reviewed quality studies belong to Checkpoint 3. Existing report facts are preserved, not silently reclassified here.
- No new model defaults, paid provider, embedding download, voice dependency, or infrastructure service was introduced.

Checkpoint 1 is the approval boundary. Review the new adaptive/revision behavior before authorizing Checkpoint 2.
