# Checkpoint 3 — voice, targeting, reports, and research

Implementation record: 4 October 2026. This is the approved Phase 3 extension of the Adaptive Questions/Revision roadmap, not a rewrite of Checkpoints 1 and 2.

Subsequent user-approved free-model repair: defaults, `.env.example`, local `.env` model entries, and Compose defaults now use Qwen 3.8 27B for Profile/Interviewer/Report and Dots 3 Note Preview for Planner/Evaluator. API key was not changed or printed. Optional reasoning is disabled for these verified endpoints, and non-strict JSON agents receive their output schema explicitly. All five roles succeeded in a synthetic live run; two of four generated questions passed application validation, three answers produced usable evidence. See [the current agent record](AGENT_SYSTEM.md) for exact measurements and limitations. Backend regression verification now passes **91 tests**, Ruff/format and mypy. Earlier live failures in this document describe the former configuration and earlier experiments, not the new defaults. Assessment math/novelty/budgets were not weakened to obtain success.

## Scope and preserved behavior

The application retains five logical agents, deterministic authorization and assessment ownership, 70/30 familiarity-based objective selection, immutable turn rubrics, candidate-wide rules-based novelty screening, encrypted content, revision attempts separate from assessment, and historical loading. The mastery and uncertainty update equations are unchanged. No voice characteristics contribute to technical scores. No new LLM supervisor, paid model, voice response, video analysis, execution sandbox, or fine-tuning was added.

## 1. Voice input

The browser optionally records audio in one-second MediaRecorder chunks, with manual speech-end/Stop and a 60-second recording limit. It releases microphone tracks on completion/unmount. Audio is posted as a raw request body rather than a multipart file, avoiding disk-spooled uploads. The authenticated session must be owned and active with no conflicting operation. Byte size is capped at 8 MB and decoded duration at 90 seconds before model inference.

Local `faster-whisper` runs on CPU with int8, English transcription, beam size 1, and VAD. The configured default is `small.en`; this machine uses the smaller `base.en`. Models must be explicitly preloaded. Normal requests do not download models. One worker/slot bounds concurrent ASR; timeout is 30 seconds by default. A timed-out CPU job cannot safely be killed, so its slot remains occupied until it exits. Late output never changes application state. Text input remains available for missing dependencies/models, unsupported recording, permission refusal, busy processing, empty speech, and timeout.

The returned transcript is an editable answer draft, never an automatically submitted answer. Submission uses the existing idempotent answer/evaluation pipeline. Audio bytes are never stored in the database or revision. Metrics contain ASR processing time, audio duration, real-time factor, and browser roundtrip/review timing, not audio. Browser metrics are session-local and included only in an explicitly downloaded study export.

Install/preload from the repository root:

```powershell
.\.venv-checkpoint\Scripts\python.exe -m pip install -e '.[voice]'
$env:INTERVIEWFORGE_ASR_MODEL='base.en'
.\.venv-checkpoint\Scripts\python.exe -m app.application.asr_setup
```

PyAV is constrained below 17 because the installed faster-whisper 1.2.1 decoder uses a removed PyAV API. This incompatibility was found and repaired using real transcription, not just mocks. Ollama is not used for ASR.

## 2. Reviewed job descriptions

Optional job text is redacted and encrypted. A local, inspectable alias/boundary matcher maps candidate-reviewed requirements to existing versioned competency/subtopic IDs only. Preview includes required/preferred requirements, mapped IDs, recognized terms, responsibility lines, seniority hints, and unmapped limitations. It is a keyword mapper, not a semantic completeness claim.

Required mentions multiply competency importance by at most 1.35; preferred mentions by at most 1.15. Duplicate mentions do not compound. Initial mastery remains 0.5 and uncertainty 1.0. Targeting is allowed in role/Combined sessions, not role-free Project Deep Dive. Unmapped requirements never create scored competencies.

## 3. Competency-first reporting

Completed reports lead with competency facts, then supported gaps and narrative; the aggregate appears later as **Evidence score in assessed areas**, explicitly not overall role readiness. Uppercase presentation labels are `STRONG_EVIDENCE`, `MEETS_TARGET`, `IMPROVEMENT_AREA`, `INSUFFICIENT_EVIDENCE`, and `NOT_ASSESSED`. Historical lowercase fields remain compatible, and historical immutable reports are not rewritten.

A supported gap requires at least two independent evidence families, uncertainty at most 0.40, and mastery below the versioned target. When aggregate evidence records are available, real distinct families must support the counters. A low answer or an evaluator gap flag alone is insufficient. Supported strength additionally requires mastery at least max(0.8, target + 0.1) and uncertainty at most 0.20. Unresolved contradictions are presented as insufficient/conflicting evidence, not verified gaps.

Cards include target, mastery estimate, uncertainty, evidence counts, exact summaries, observed missing concepts, and highest **demonstrated** difficulty. Difficulty is demonstrated only by a linked aggregate evidence result with score at least 0.7 and reliability at least 0.65; merely asking a difficult question is not evidence of ability. Weighted score aggregation math is retained. Report prose receives a minimized set of finalized facts and cannot mutate those facts.

## 4. Resume-claim verification

Role familiarity comes from confirmed resume spans, not self-reported mastery. Verification uses linked interview evidence for the corresponding subtopic, distinguishing demonstrated, partial, and insufficient evidence. Project contribution, architecture, and outcome claims have explicitly dimension-scoped evidence. A strong project dimension does not automatically verify every technology or factual resume claim. Technology claims remain unverified without claim-specific support. The UI exposes these distinctions after completion only.

## 5. Saved question explanations

Reports include saved objective/selection factors and bounded action reason codes. Importance, uncertainty, independence count, familiarity, difficulty, and exclusions are audit snapshots, not invented extra ranking terms. Historical missing factors remain missing. No hidden prompts, chain-of-thought, or reconstructed utility weights are displayed.

## 6. Research exports and benchmarks

Completed, owned session exports include questions, answers, immutable rubric snapshots, exact criterion evidence, configured/returned model IDs, logical agent-call latency, requests, available token usage, outcomes, operations, and saved selection audit. Missing usage remains null rather than zero. Resume-stage calls are separate because cached profile calls may be reused across sessions. Seven human-review ratings remain blank until reviewers supply them. Exported candidate content is sensitive and must not be committed.

The controlled benchmark runs three identical scripted evaluator profiles against fixed, documented heuristic, adaptive 70/30, and utility-based strategies. These are **simulation/control tests**, not evidence that generated LLM questions are relevant or that scoring agrees with humans. Catalog strategies and objective-based strategies have a representation confound; no superiority conclusion is warranted. Observed outputs averaged across the three fixtures:

| Strategy | Questions | Competency coverage | Mean uncertainty | Estimated answer time (seconds) |
| --- | ---: | ---: | ---: | ---: |
| Fixed | 12 | 75.0% | 0.5186 | 2520 |
| Documented heuristic | 12 | 83.3% | 0.4878 | 2560 |
| Adaptive 70/30 | 12 | 87.5% | 0.4794 | 2160 |
| Utility-based | 12 | 100.0% | 0.4355 | 2560 |

All runs used 12 scripted independent families. Time is catalog/objective estimation, not wall-clock interviewing. No live models or humans participated. Latency, tokens, ASR, agreement, and contradiction resolution are unmeasured/null in these fixtures. Live exports support a later human-reviewed study; no such study has been claimed.

## 7. Persistence and APIs

Additive migration `0009_phase3_targeting` adds encrypted job description, targeting metadata, and returned model ID. Normal Alembic startup remains authoritative. The local SQLite database was backed up before upgrading from 0008 to 0009; existing sessions were not reset. PostgreSQL migrations were also run in an isolated Docker project.

New authenticated interfaces:

- `POST /api/job-targeting/preview`
- `POST /api/sessions/{id}/transcriptions`
- `GET /api/sessions/{id}/research-export`
- Session creation accepts optional reviewed job description for role/Combined mode.

Privacy export includes targeting data; account deletion removes the owned session records. No audio table or second transcript store exists. OpenAPI generation yields 36 frontend schema types.

## 8. Provider behavior and security

Only free model IDs remain permitted. Saved model defaults were not silently changed. The user-authorized synthetic live test found the configured Nex Planner/Evaluator and Ling Interviewer endpoints unavailable (404); Gemma was rate-limited (429). Public model metadata did not list those original Nex/Ling endpoints at validation time. Temporary process-only free alternatives were explored without changing `.env` model IDs.

Live testing exposed nullable usage/content in provider responses. The adapter now validates response envelopes/text, treats absent usage as unknown, safely classifies invalid output, and retains configured model IDs even when workflow transports fail. Fake transport regressions cover these cases. The 10/15/30-second elapsed provider deadlines and single corrective retry remain unchanged. Missing evaluation produces no negative evidence. No keys, raw provider bodies, prompts, or candidate content were logged during testing.

The final temporary-alternative experiment used `apodex/apodex-1.1-mini:free` for Planner/Evaluator and `inclusionai/ling-3.0-flash-sante:free` for Interviewer. It returned model IDs and some usage but **no usable validated payloads**; Profile/Report remained rate-limited. Across session agents there were 14 HTTP requests, logical-call p50 2729 ms / p95 10992.2 ms, and 100% fallback. Whole operations took start 9238 ms, three answers 9974/9697/15603 ms, finish 1286 ms. Answer latency includes evaluation plus subsequent generation and polling, so the provider evaluation deadline is not a whole-answer deadline. Aggregate tokens remain unknown because not every request reported usage. All competencies correctly remained not assessed. These numbers establish bounded failure/recovery behavior, not functional hosted scoring or question-quality success. No saved model defaults were changed.

## 9. Frontend and recovery

The dark workspace retains persistent routes and candidate-safe live fields. Optional voice and reviewed targeting fit existing workflows. Sidebar widths are 210/60 px with persistent collapse preference. Desktop type is compact, with 16 px mobile form controls and visible keyboard focus. Original answer drafts survive transcription/submission failures and refresh. Research details and assessment internals are available only after completion.

## 10. Executed verification

- Backend pytest: **89 passed**, 29.52 seconds. Warnings: upstream LangGraph/Starlette deprecations and a non-fatal local pytest cache permission warning.
- Ruff check: passed. Ruff format check: **83 files already formatted**.
- Mypy: **51 source files**, no issues.
- Alembic offline SQL generation: passed; real isolated PostgreSQL upgrade also passed.
- Evaluation runner: completed controlled fixtures and 12 four-strategy research runs.
- OpenAPI generation: **36 schema types**. The old `.venv` points to a removed Anaconda installation; generation succeeded with `PYTHON` set to `.venv-checkpoint\Scripts\python.exe`.
- Frontend TypeScript, ESLint, production build: passed. Frontend tests: **26 passed**, four files.
- Actual local CPU `base.en` ASR on one synthetic 7.793-second phrase: **2057 ms**, real-time factor **0.264**. The transcript matched that phrase. This is one measurement, not an accuracy or general latency benchmark.
- Docker Compose isolated Nginx/FastAPI/PostgreSQL build and authenticated synthetic workflow passed against final images, with actual schema head 0009. Start 272 ms, recovered start 276 ms, answers 274/272/268 ms, finish 269 ms; measurements include 250 ms polling. Paused-session recovery retained the same current turn after a backend restart. The synthetic account was deleted via password-confirmed API. OpenRouter was intentionally disabled, so reports correctly remained not assessed. Voice dependencies were not enabled in this container experiment; Docker ASR is not claimed.

## 11. Files and implementation boundaries

Added application modules: `transcription.py`, `asr_setup.py`, `job_targeting.py`, `report_audit.py`, `research.py`. Added experiment modules: `research_benchmark.py`, `live_synthetic.py`. Added migration 0009, `VoiceAnswer.tsx`, `JobTargeting.tsx`, Phase 3 frontend/backend tests, Docker context exclusions, and an isolated Compose override.

Updated session creation, completed reports, privacy export, model-call metadata/response validation, schemas/routes, frontend client/generated contracts/report/setup/styles, objective audit snapshots, optional dependencies/configuration, evaluation runner, and relevant historical tests. Existing tests were retained; old one-answer-gap assertions were corrected to the approved evidence threshold.

## 12. Remaining limitations / stop boundary

No successful live-model quality study, human agreement measurement, speech accuracy dataset, automatic browser silence detection, semantic JD completeness guarantee, or production multiworker leases is claimed. Manual Stop marks speech end; backend VAD assists transcription. CPU ASR timeout does not kill native inference. Browser voice timing is session-local, not a persistent analytics store. Live free-model availability must be repaired with approved endpoint choices before dependable hosted interviewing can be promised. Report narrative semantic consistency remains bounded by validation but is not formally guaranteed. Voice processing currently uses the existing active-session clock, so transcription time is not separately subtracted from its budget.

Stop after this Phase 3 scope. Further model changes, human research collection, voice refinements, deployment expansion, or fine-tuning require a separate decision.

After verification, only the temporary `interviewforge-phase3-validation` containers/network were removed. Database/cache volumes were retained; the normal application stack was not restarted or removed. Synthetic test accounts were removed through the application's deletion API. No candidate accounts were deleted.
