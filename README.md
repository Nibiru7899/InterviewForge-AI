# InterviewForge

Latest live check (21 October 2026) is partial: seven bounded synthetic generation POSTs verified Profile, Planner and accepted question generation, with provider cache hits. Evaluator timed out and its unknown usage hold is retained; Report remains untested. Question JSON handling and the Evaluator deadline were repaired, with 99 focused offline tests passing; no further paid run verified the deadline fix. The normal API remains blank-key/hosted-blocked. [Measured outcomes and limits](docs/verification/deepseek-live-20261021/HANDOFF.md).

Current provider setup (21 October 2026): the five logical agents now use DeepSeek's OpenAI-compatible API only. Profile, Interviewer and Report use `deepseek-flash`; Planner uses `deepseek-v4-pro` with thinking; Evaluator uses `deepseek-v4-pro` with thinking disabled (a live Evaluator call was cut off at its output cap while thinking; see [the diagnosis](EVALUATOR_FIX_PROPOSAL.md)). Add your key to the blank `INTERVIEWFORGE_DEEPSEEK_API_KEY` in ignored `.env`. Old provider credentials and live fallback routes are removed. [Configuration, cache behavior and verification](docs/verification/deepseek-migration-20261021/HANDOFF.md). Earlier provider notes below describe historical runs.

Current bounded release-gate status (20 October 2026): Stage 8B.1 is locally verified at migration head `0020_inference_budgets`. Clean offline text/voice image pairs, durable PostgreSQL provider admission and synthetic recovery pass. Hosted defaults remain disabled; billing certification, independent quality and production operations still block Stage 8C. See [results and exact build commands](docs/INTERVIEWFORGE_2_STAGE_8B_1.md). Docker builds require the approved hash-verified wheel cache in `build/stage8b1/wheels`; they do not resolve packages over the network. Earlier release paragraphs are historical where superseded.

Stage 7 (20 October 2026) implements supervised local base.en CPU/int8 transcription, separate voice consent, idempotency/cancellation, encrypted ten-minute recovery and explicit review/use/submit with local-only browser TTS. Head is `0019_voice_operations`. Verification: 365 backend / 82 frontend tests, plus 10 voice tests after the final restart-cache correction; real cached ASR and network-disabled Docker inference, disposable PostgreSQL migration/concurrency and desktop/mobile browser journeys passed. Physical microphone, real-device mobile, production load/recovery and independent semantic quality remain unverified. Preserve Stage 6 planner behavior and retain one API process. See [Stage 7 implementation and evidence](docs/INTERVIEWFORGE_2_STAGE_7.md). Stop after Stage 7; Stage 8 requires separate approval. Earlier status below is historical where superseded.


Stage 6 (19 October 2026) adds task execution, independent topic-targeted diagnostics/reassessments, a shared weekly activity ledger and durable deterministic replanning. Head is `0018_learning_execution`. Verification: 355 backend / 80 frontend tests, static checks/build, disposable PostgreSQL migration/concurrency checks and two bounded desktop/mobile visual passes. No hosted inference or normal candidate persistence was used. Stage 4.1 semantic-scoring and human-quality validation remain production-release blockers; retain one API process pending broader recovery validation. See [Stage 6 implementation and evidence](docs/INTERVIEWFORGE_2_STAGE_6.md). Stop after Stage 6; Stage 7 is not authorized. Earlier stage/checkpoint status below is historical where superseded.

Stage 5 (19 October 2026) adds deterministic one-week learning plans from selected finalized evidence, versioned prerequisite/resource catalogs and immutable encrypted plan history. AI/ML introductory resource coverage is 24/24 topics; Backend and DevOps remain partial. Migration head is `0017_learning_plans`. No scoring or hosted-model changes occurred; Stage 4.1 semantic-quality limitations remain unresolved. See [Stage 5 implementation and verification](docs/INTERVIEWFORGE_2_STAGE_5.md). Stop after Stage 5; Stage 6 requires separate approval. Earlier checkpoint status is historical where superseded.

Stage 4.1 (19 October 2026) repairs natural question wording and the observed lexical false rejections. Verification: 309 backend / 75 frontend tests, build/static checks and controlled synthetic API replays passed; the new 24-case frozen wording set had zero false accepts/rejects. A separately authorized five-request smoke returned four HTTP 200 responses and a final 429; domain and semantic outcomes remain qualified. Defaults use configurable, catalog-verified free alternatives. Head remains `0016_agent_attempt_accounting`; scoring, migrations, UI and normal candidate data are unchanged. See [Stage 4.1 evidence and exact Stage 5 readiness](docs/INTERVIEWFORGE_2_STAGE_4_1.md). Stop after Stage 4.1. Earlier checkpoint/provider status below is historical where superseded.

Stage 4 (19 October 2026) is implemented locally with additive head `0016_agent_attempt_accounting`. Release verification: 296 backend tests, 75 frontend tests, 20 disposable real-API browser journeys, static checks/build, and limited real PostgreSQL migration/ledger checks passed. Question-quality acceptance remains partial: frozen holdouts retain three incumbent false rejections. The bounded hosted smoke used exactly five free-model requests in 8.406 seconds: Planner/Evaluator accepted; Profile/Interviewer/Report returned 404 for the configured Qwen endpoint. No normal candidate persistence, paid inference, automatic tracing, scoring change or Stage 5 work occurred. Keep one API process; production multi-process recovery and semantic quality remain unverified. See [the Stage 4 report](docs/INTERVIEWFORGE_2_STAGE_4.md). Stop after Stage 4; later stages require separate approval. Older release/checkpoint status below is historical where superseded.

## Current work - InterviewForge 2.0 Batch 2

Stages 2 and 3 are implemented and locally verified: optional-resume role interviews, frozen reviewed JD targets, accessible diagnostic openings, source-backed candidate topic context and bounded adaptive selection. Additive migration head: `0015_candidate_topic_anchors`. Stage 2 passed 266 backend/75 frontend tests before Stage 3; Stage 3 passed 286 backend/75 frontend tests and 20 disposable browser checks. Mastery mathematics, historical reports and the premium UI are preserved. PostgreSQL concurrency and actual hosted quality/cost remain unverified; keep one API process. See [implementation, comparisons, costs and limitations](docs/INTERVIEWFORGE_2_BATCH_2.md). Stop after Stage 3; Stage 4 needs separate approval. No normal candidate database was migrated or reset.


## Historical release - approved Checkpoint 5

Checkpoint 5 adds native PDF/DOCX provenance, a separate Skills/Projects resume workspace, reviewed structured resume data, evidence-measurement coverage, a bounded consumed Planner bonus, provider suppression, fenced operation leases, and encrypted report facts. Alembic head is `0010_resume_measurement`. Final verification: 126 backend tests and 34 frontend tests passed, with lint, format, type checks, build, and synthetic benchmarks completed. Production readiness is **not** claimed: actual PostgreSQL/Docker execution, complete manual review/merge features, and human-reviewed extraction/scoring quality remain outstanding. See [the detailed checkpoint record and requirement statuses](docs/CHECKPOINT_5_RESUME_MEASUREMENT_PRODUCTION.md).

Back up the database and encryption key, then run an **online** Alembic upgrade before starting the changed backend. Offline SQL alone does not perform the historical report-fact encryption backfill. Development remains free-only; paid model IDs require explicit production configuration. No paid inference was run during this checkpoint. The normal candidate database was not reset or migrated during validation.

## Earlier release — approved Checkpoint 3

Current tested free endpoints: Qwen `qwen/qwen3.8-27b:free` for Profile/Interviewer/Report, Dots `dots-studio/dots-3-note-preview:free` for Planner/Evaluator. A replacement synthetic live run produced usable outputs from all five roles and validated evidence; downstream question validation still required fallback for two of four questions. See [agent configuration and measured results](docs/AGENT_SYSTEM.md). Earlier endpoint-failure records remain historical, not current blanket unavailability claims. Restart the backend after changing `.env`; Docker requires backend recreation to reload environment variables.

The Checkpoint 3 schema head was `0009_phase3_targeting`. Optional CPU speech transcription (`base.en`/`small.en`), reviewed job targeting, competency-first reports, saved question explanations, claim evidence, and research exports are implemented. See [the Phase 3 implementation and verification record](docs/CHECKPOINT_3_VOICE_TARGETING_REPORTS.md). Below, Checkpoint 1/2 descriptions are historical milestones; their references to approval-gated Phase 3 are superseded. Earlier failed provider runs remain historical; the Checkpoint 5 record includes actual generated output followed by HTTP 429 and safe fallback, not uninterrupted live-model success.

InterviewForge is a privacy-conscious, evidence-led interview preparation workspace. It supports adaptive role interviews, role-free confirmed-project deep dives, evidence-backed reports, focused skill-gap practice, consented progress history, export, and account deletion.

## Adaptive questions and revision — Checkpoint 1

Hosted interviews now choose a competency/dimension, subtopic, evidence objective, scenario, and difficulty before asking the Interviewer model to generate fresh wording. The catalog remains a reference and offline fallback foundation, not a finite hosted question pool. Rules screen wording and objective signatures against the candidate's full assessment-question history. Resume familiarity affects priority, never mastery.

The new **Revision** screen (`/revision`) shows saved interview questions, original answers, validated evidence, bookmarks, and separate unscored practice attempts. Attempts cannot change original answers or reports. Run `python -m alembic upgrade head` before starting the updated backend; the additive head is `0010_resume_measurement`.

See [Checkpoint 1](docs/CHECKPOINT_1_ADAPTIVE_REVISION.md) for its verified foundation, [Checkpoint 2](docs/CHECKPOINT_2_AGENT_OPERATIONS.md) for operational agents and asynchronous interviews, and [Checkpoint 3](docs/CHECKPOINT_3_VOICE_TARGETING_REPORTS.md) for approved voice, job targeting, report, and research work. Provider availability and live-quality limitations are recorded explicitly.

## Local configurations

Voice-enabled defaults remain in `compose.yaml`. Use `compose.text-only.yaml` to omit voice dependencies and disable ASR, or `compose.voice-demo.yaml` to bind an existing Hugging Face cache read-only. The voice override requires `INTERVIEWFORGE_ASR_CACHE_DIR` to point to the cache directory containing `hub/`; startup never downloads model weights. Keep one API process.

Configuration checks (supply your deployment settings through an explicit environment file):

```powershell
docker compose --env-file .env -f compose.yaml -f compose.text-only.yaml config
docker compose --env-file .env -f compose.yaml -f compose.voice-demo.yaml config
```

These configuration shapes were verified with disposable settings; the normal persistent Compose stack was not started during repairs. See [repair verification and exact commands](docs/INTERVIEWFORGE_2_PRE_STAGE8_REPAIRS.md).

For the verified disposable browser demo, build the frontend and start the synthetic host from the repository root:

```powershell
npm --prefix frontend run build
$env:HF_HUB_OFFLINE='1'
.\.venv-checkpoint\Scripts\python.exe scripts/serve_stage7_browser.py
```

Open [the disposable demo](http://127.0.0.1:18083). Use `stage7-browser@example.com` / `synthetic-browser-only-password`. This host creates temporary SQLite and fake assessment providers; optional speech uses the real existing cached model. Production API documentation remains hidden by the security boundary.

## Persistence decision

PostgreSQL/SQLAlchemy normalized records are authoritative. Resume review text is encrypted with Fernet before persistence. Role definitions and project dimensions are versioned source data. Role sessions store their selected role version; project sessions store no role and initialize six project-dimension states.

## Runtime design

The backend is a modular FastAPI monolith. Alembic owns the normalized PostgreSQL schema. Sensitive resume, question, answer, clarification, profile, blueprint, and report narrative data is encrypted at the application boundary. The deterministic assessment package owns eligibility, ranking, scoring updates, uncertainty, budgets, and stopping.

The five consent-gated agent roles use the configured DeepSeek models through its OpenAI-compatible API. Paid-model use requires explicit opt-in. Provider usage is billable; no live DeepSeek model-quality or billing result is claimed. An absent key, rate limit, timeout, malformed output, or unavailable model always falls back safely. Tests never require the network. During a live interview the API/UI never exposes mastery, uncertainty, rubrics, ranking utility, model IDs, or diagnostics.

Run `python -m app.evals.runner` with `PYTHONPATH=backend` for the deterministic fixed/heuristic/adaptive fixture comparison. See `docs/OPERATIONS.md` for all verification commands.
