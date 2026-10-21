# Operations

## DeepSeek-only local setup — 21 October 2026

The active hosted provider is `https://api.deepseek.com`, using the OpenAI-compatible chat-completions format. Set `INTERVIEWFORGE_DEEPSEEK_API_KEY` in the ignored root `.env`; the supplied placeholder is blank. Keep the existing database, encryption key and session secret. Profile, Interviewer and Report default to `deepseek-flash` with thinking disabled. Planner defaults to `deepseek-v4-pro` with thinking enabled; Evaluator uses `deepseek-v4-pro` with thinking disabled (thinking exhausted its output cap in a live call). Changing thinking roles changes the budget policy hash, so the ledger `policy_hash` must be updated by the reviewed maintainer procedure before hosted calls are admitted. All five preserve deterministic fallback, consent, worker leases, elapsed deadlines and application validation.

DeepSeek automatically caches matching prompt prefixes. The adapter places stable per-role instructions and the JSON contract before dynamic candidate context, enabling provider prefix reuse. Cache hits are opportunistic, scoped by the provider and never guaranteed. The existing encrypted Profile cache also suppresses duplicate requests for the same confirmed resume/model/contract. Do not add shared candidate-response caches.

This is a paid API. `INTERVIEWFORGE_ALLOW_PAID_MODELS=true` is an explicit local opt-in. Cumulative enforcement is restored to `INTERVIEWFORGE_ENFORCE_INFERENCE_BUDGET=true`, superseding the earlier free-model local exception. The configured spending ceiling is 2,000,000 micro-USD ($2), but hosted admission remains fail-closed until the existing ledger policy is reviewed for DeepSeek and exact-model billing bounds are certified. Existing counters and unresolved holds are preserved; inserting a key alone does not enable generation. Provider dashboard credit is authoritative. No key is present and no DeepSeek generation or balance query was run during this migration. Production release remains unapproved.

Current official peak prices per million tokens are Flash input cache miss $0.30 / hit $0.006 / output $1.20, and Pro input miss $1.32 / hit $0.044 / output $3.96; off-peak prices are half. Conservative local estimates should use peak cache-miss input plus output prices. Prices can change. [Official pricing](https://api-docs.deepseek.com/quick_start/pricing/) and [migration handoff](verification/deepseek-migration-20261021/HANDOFF.md).

Earlier checkpoint descriptions below are historical where superseded by the provider setup above.

Stage 7 (20 October 2026) implements supervised local base.en CPU/int8 transcription, separate voice consent, idempotency/cancellation, encrypted ten-minute recovery and explicit review/use/submit with local-only browser TTS. Head is `0019_voice_operations`. Verification: 365 backend / 82 frontend tests, plus 10 voice tests after the final restart-cache correction; real cached ASR and network-disabled Docker inference, disposable PostgreSQL migration/concurrency and desktop/mobile browser journeys passed. Physical microphone, real-device mobile, production load/recovery and independent semantic quality remain unverified. Preserve Stage 6 planner behavior and retain one API process. See [Stage 7 implementation and evidence](INTERVIEWFORGE_2_STAGE_7.md). Stop after Stage 7; Stage 8 requires separate approval. Earlier status below is historical where superseded.


Stage 6 (19 October 2026) adds task execution, independent topic-targeted diagnostics/reassessments, a shared weekly activity ledger and durable deterministic replanning. Head is `0018_learning_execution`. Verification: 355 backend / 80 frontend tests, static checks/build, disposable PostgreSQL migration/concurrency checks and two bounded desktop/mobile visual passes. No hosted inference or normal candidate persistence was used. Stage 4.1 semantic-scoring and human-quality validation remain production-release blockers; retain one API process pending broader recovery validation. See [Stage 6 implementation and evidence](INTERVIEWFORGE_2_STAGE_6.md). Stop after Stage 6; Stage 7 is not authorized. Earlier stage/checkpoint status below is historical where superseded.

Stage 5 (19 October 2026) adds deterministic one-week learning plans from selected finalized evidence, versioned prerequisite/resource catalogs and immutable encrypted plan history. AI/ML introductory resource coverage is 24/24 topics; Backend and DevOps remain partial. Migration head is `0017_learning_plans`. No scoring or hosted-model changes occurred; Stage 4.1 semantic-quality limitations remain unresolved. See [Stage 5 implementation and verification](INTERVIEWFORGE_2_STAGE_5.md). Stop after Stage 5; Stage 6 requires separate approval. Earlier checkpoint status is historical where superseded.

Current Stage 4.1 status: [question repairs, provider evidence and remaining gates](INTERVIEWFORGE_2_STAGE_4_1.md). Natural core probes and technical-relationship validation replace empty wording. Free-model IDs remain configurable and require refreshed catalog checks; the five-request smoke ended at Report HTTP 429. Semantic scoring quality and hosted Report quality remain unverified. Stop after Stage 4.1; earlier checkpoint/provider statements below are historical where superseded.

Current Stage 4 status (19 October 2026): see [implementation, separate gates and evidence](INTERVIEWFORGE_2_STAGE_4.md). Head is `0016_agent_attempt_accounting`; `AgentCall` owns nullable prompt metadata and child HTTP attempts. Local checks passed; quality holdouts retain three false rejections and the Qwen free endpoint returned 404 in the bounded smoke. Spending reservations remain design-only. Retain one API process and stop after Stage 4. Earlier checkpoint/provider results below are historical where superseded.

Batch 2 requires online migration through `0015_candidate_topic_anchors` with the existing encryption key before running this backend. Validation migrated only disposable databases; the normal candidate database was not changed. New migrations are forward-only: do not assign dummy resumes or discard source-backed context to roll back. Back up persistence and the encryption key before a separately authorized real upgrade. Keep one API process until disposable PostgreSQL lease/recovery validation is available. `INTERVIEWFORGE_CANDIDATE_CONTEXT_POLICY` defaults to `incumbent`; opt-in values `none`, `50/50`, `70/30`, `80/20` are frozen when a blueprint is created, not applied retroactively. No experimental ratio has demonstrated a reliable advantage. See [Batch 2 evidence](INTERVIEWFORGE_2_BATCH_2.md).


Current schema head: `0010_resume_measurement`. Back up the database and existing encryption key, then run an **online** `python -m alembic upgrade head` before starting the backend; normal startup does not create schema. Offline SQL does not execute historical report-fact encryption. Queued/running operations now have 120-second leases, worker heartbeats and commit fencing; expired work becomes retryable, while another worker's live lease is preserved. Retain one API process pending actual multi-process PostgreSQL verification. See [Checkpoint 5](CHECKPOINT_5_RESUME_MEASUREMENT_PRODUCTION.md) for actual results and limitations. No live model call is required for offline tests.

Measurement research: install `.[research]` for optional NumPy SVD, then run `python -m app.evals.resume_quality` and `python -m app.evals.measurement_benchmark` with `PYTHONPATH=backend`. DeepSeek use requires `INTERVIEWFORGE_ALLOW_PAID_MODELS=true`; production additionally requires valid non-default secrets. No paid inference is implied or automatically enabled. `/readiness` reports database readiness and optional provider/ASR configuration, not verified external availability. The latest Docker engine check was blocked, not a successful Compose validation.

Optional voice: install `.[voice]`, set `INTERVIEWFORGE_ASR_MODEL=base.en` or `small.en`, and run `python -m app.application.asr_setup` to explicitly preload the CPU model. The verified local environment is `.venv-checkpoint`; the older `.venv` references a missing Anaconda executable. Before `npm run types:generate`, set `$env:PYTHON` to the absolute `.venv-checkpoint\Scripts\python.exe` path. Docker voice is opt-in with `INTERVIEWFORGE_INSTALL_VOICE=true`; preload using `docker compose exec backend python -m app.application.asr_setup`. Text-only Docker needs no voice dependencies.

Isolated production validation: `docker compose -f compose.yaml -f compose.phase3-validation.yaml -p interviewforge-phase3-validation up --build -d`. Nginx port 15139, hosted inference deliberately disabled. `python -m app.evals.live_synthetic --url http://127.0.0.1:15139 --restart-validation-docker` tests synthetic authentication, completion, privacy cleanup, and restart recovery. It restarts only the isolated backend. Candidate databases are not reset. Docker context exclusions prevent secrets/databases/private artifacts entering images.

Copy `.env.example` to `.env`, generate a Fernet key and a long session secret, then run `docker compose up --build`. The Fernet placeholder is not a valid key; generate one with `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"` before storing candidate data. Open `http://localhost:5173`. The backend applies Alembic migrations before Uvicorn starts. DeepSeek is optional; leave its key empty for completely offline deterministic operation.

Backend verification from the repository root:

```powershell
python -m pytest
python -m ruff check .
python -m ruff format --check .
python -m mypy
alembic upgrade head --sql
$env:PYTHONPATH="backend"; python -m app.evals.runner
```

Frontend verification from `frontend`:

```powershell
npm run types:generate
npx tsc --noEmit
npm run lint
npm test
npm run build
```

Live provider generation requires an explicit bounded authorization and a configured DeepSeek key. Offline verification uses mock transports and never requires credentials. Sanitized results may include role, outcome, failure category, latency, token counts and cache-hit counts. Never print or commit `.env`, candidate exports, raw responses, transcripts or keys. HTTP success and schema validity do not establish semantic question or scoring quality.
