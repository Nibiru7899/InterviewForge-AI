# InterviewForge 2.0 — Stage 4 implementation and evidence

Date: 19 October 2026. Scope ends at Stage 4. No personalized learning, DSA, new roles, new model gateway, paid inference, automatic external tracing, commit, push or reset was performed.

Implementation and local application integrity are verified. **Question-quality acceptance remains partial:** frozen holdouts retain three incumbent false rejections. Hosted generation quality is unverified for Interviewer, Profile and Report because their configured endpoint returned 404. These limits are not hidden by passing tests or reduced request sizes.

## 1. Root cause

The observed question, “Explain how model adaptation works internally under normal operation?”, came from `OperationalAgents.invoke` in `tests/test_phase2_operations.py`. The disposable browser host loads that fake adapter. Its Interviewer branch combined the approved topic, evidence method and scenario into a generic sentence. Production validation checked topic terms and method verbs but did not reject this empty shell. The selected adaptation objective was valid; the accepted wording was weak.

The API's `dynamic` label indicates accepted adapter output, not proof of hosted generation. This screenshot provides no evidence about real-model question quality. The incumbent adaptation fallback already contained a concrete domain-vocabulary scenario. The new guard rejects the fake shell and can use that reviewed fallback.

The same fake pattern existed for mechanism, decision, diagnosis and validation across all roles. Positive OperationalAgents and ScriptedAgents fixtures now use reviewed scenarios. Generic patterns remain explicit negative regression cases.

## 2. Actual implementation

* `interviews/quality.py` supplies a versioned empty-probe check and reviewed mechanism aliases. `assessment/objectives.py` accepts several natural evidence-method alternatives while retaining objective, project, basic-depth and observable-probe checks. It remains lexical validation, not a semantic judge.
* `agents/services.py` removes the exact-display-phrase mandate. The Interviewer receives the approved target, evidence goal, depth, immutable criteria, context and previous answer excerpt. Local hashes, measurement vectors and internal version metadata are omitted from its hosted input; full novelty screening stays local. There is no per-question judge call.
* The 65 scenario-backed fallback topics now ask for justified choices and observable tests without listing an obviously safe answer against a clearly unsafe one. Seven existing concrete overrides remain. A project-related role fallback now names the selected project and introduces its scenario with “suppose”, preventing an invented past incident from becoming candidate experience. Project-dimension probes and contradiction reconciliation remain available.
* `InvocationResult` gains defaulted metadata and immutable attempt snapshots. Existing fake/custom adapter constructors and the five logical roles remain compatible.
* Prompt IDs include role, Stage 4 version and a hash of the stable system template. `AgentCall` gains nullable prompt version, effective message characters and request bytes. Its new `agent_attempts` children record ordinal, bytes, characters, outcome, latency, HTTP status, reported usage, returned model and schema result. Failed requests and repairs are retained individually. No raw prompts or candidate content are stored in this metadata.
* `agents/accounting.py` attaches this metadata at the existing Interview, Profile and Report call sites. Transport threads never write application state. Application acceptance and fallback use remain separate from transport/schema success. Historical calls remain readable with null metadata.
* `telemetry.SmokeBudget` enforces the authorized shared experiment limit immediately before HTTP. It permits one attempt per role, counts failed requests, checks deadlines, refuses paid IDs/non-OpenRouter routing, and stops after a 429. The existing provider remains the only provider abstraction.
* Migration `0016_agent_attempt_accounting` is additive. The composite attempt primary key indexes parent lookups and prevents duplicate ordinals. Foreign-key cascade and explicit account-deletion cleanup preserve privacy behavior. Readiness now expects the new head.
* The existing Profile grounding filter was extracted into `grounded_profile` so benchmarks exercise production acceptance. Its filtering semantics and cache contract were preserved.

Scoring formulas, mastery updates, rubric IDs/weights, authorization, consent, confirmed resumes, frozen JD semantics, adaptive ranking, historical reports, frontend routes and premium frontend source were preserved. The Stage 4 frozen comparison confirms `assessment/skill_state.py` is byte-identical to its incumbent source.

## 3. Before/after questions and fallback coverage

[Twelve reviewable examples](verification/stage4/QUESTION_EXAMPLES.md) cover AI/ML, Backend and DevOps/SRE, each with no-resume, project, reviewed-JD and candidate-topic follow-up conditions. [Structured inputs and outputs](verification/stage4/question-examples.json) identify their synthetic context and provenance.

Examples use reconstructed frozen fake wording before and the actual production fallback renderer after. Some incumbent fallbacks were already appropriate; unchanged before/after fallback text is shown honestly. These are deterministic examples, not hosted question outputs or independent expert ratings. Actual hosted Interviewer coverage was blocked by 404.

The [fallback coverage artifact](verification/stage4/fallback-coverage.json) records **576/576 structural/objective checks passed**: 72 existing topics × four evidence methods × role/project contexts. This is coverage of the existing reviewed inventory and bounded templates, not 576 newly reviewed questions or a human technical-quality score. It does not prove every depth/scenario variation is equally effective.

## 4. Frozen agent regressions

The [dataset manifest](verification/stage4/datasets/manifest.json) freezes seed cases before tuning. Development/holdout counts are Profile 12/6, Planner 12/6, Interviewer 24/12, Evaluator 18/12, Report 12/6. The [pre-holdout implementation snapshot](verification/stage4/implementation-freeze-pre-holdout.json) fixes the benchmark implementation and wording validators before the holdout run. Three erroneous catalog identifiers are explicitly mapped in the results; case wording and expectations were not changed. Existing resume-parser holdouts were not reused or tuned.

These are **implementation-authored synthetic regression expectations**, with empty human-rating fields. Non-Interviewer cases reuse a small number of validator families with different roles/seeds. Their holdouts are preliminary regression evidence, not statistically representative accuracy estimates or independent technical assessments. Seed-to-output construction is inspectable in `evals/agent_quality.py`.

Production acceptance paths are used: Profile grounded extraction; Planner exact coverage; Interviewer structural plus objective validation; Evaluator criterion/quote normalization; Report immutable extractive facts. Score-preservation checks test the controlled Evaluator output, not an independent judgment of its technical correctness.

| Agent | Development cases | Dev false accept / false reject, before → after | Frozen holdout cases | Holdout false accept / false reject, before → after |
|---|---:|---|---:|---|
| Profile | 12 | 0/0 → 0/0 | 6 | 0/0 → 0/0 |
| Planner | 12 | 0/0 → 0/0 | 6 | 0/0 → 0/0 |
| Interviewer | 24 | 8/8 → 0/0 | 12 | 4/3 → 0/3 |
| Evaluator | 18 | 0/0 → 0/0 | 12 | 0/0 → 0/0 |
| Report | 12 | 0/0 → 0/0 | 6 | 0/0 → 0/0 |

For Interviewer, development denominators are eight negative and sixteen positive cases; holdout denominators are four negative and eight positive cases. Do not interpret these selected-case rates as population accuracy. No new false rejection was measured, but three valid held-out alternatives still fail the incumbent topic-word gate. They involve downstream-latency diagnosis and a boundary-testing paraphrase. The frozen results were not used to add topic-specific exceptions.

Full case results: [development](verification/stage4/development.json), [holdout](verification/stage4/holdout.json), [aggregates](verification/stage4/metrics-summary.json). The initial development run is retained separately; its two project-prefix false accepts were corrected before opening holdout results.

The deterministic Planner baseline covers every required competency with zero requests; controlled model proposals passed coverage for 8/12 development and 4/6 holdout cases. This does not establish that proposed ordering improves interviews. The [deterministic baselines](verification/stage4/deterministic-baselines.json) also render all Report fixture facts without inference. No independent preference or actionability benefit over the existing renderer was established, so existing defaults were retained.

The holdout run preceded an independently checked project-fallback naming fix and operational deadline/attempt-label hardening. Wording-validator and benchmark semantics were not tuned after holdout inspection. Final source hashes identify the delivered implementation separately.

## 5. Effective request sizes, efficiency and cost

Request bytes include the actual JSON body, including appended Profile/Report schemas and strict response-format schemas. Message-character counts cover the effective system/user messages. These are measured sizes, not estimated model tokens.

| Agent | Development effective request bytes, before → after | Frozen holdout bytes, before → after |
|---|---:|---:|
| Profile | 30,974 → 30,974 | 15,462 → 15,462 |
| Planner | 13,976 → 13,976 | 6,988 → 6,988 |
| Interviewer | 91,878 → 79,461 (13.51% less) | 46,251 → 39,936 (13.65% less) |
| Evaluator | 81,890 → 81,890 | 54,542 → 54,542 |
| Report | 25,616 → 25,616 | 12,758 → 12,758 |

Evaluator input was deliberately preserved: full answer, full immutable rubric, conflict context, relevant prior evidence and allowed topic context. A regression passes a long answer through the service and verifies the unique ending, rubric and prior evidence survive. Existing Profile/JD reuse and bounded retries remain. No cheaper model, lower output budget or reduced evidence was introduced to manufacture savings.

Mock transport latency is local harness overhead (typically 0–1 ms per recorded invocation), not provider latency. Offline fixture responses supply no fake usage tokens; cost per accepted operation is unknown there. Byte savings do not demonstrate lower billed tokens or improved end-to-end hosted latency. The authoritative `AgentCall` extensions now make actual per-attempt measurement possible.

## 6. Bounded actual hosted smoke

[Actual hosted evidence](verification/stage4/hosted-smoke.json): exactly **five HTTP requests**, one per role, **8.406 seconds total**, zero retries, no 429, no paid model IDs, no real candidate content and tracing disabled. Configuration was checked locally before invocation. All writes used a temporary synthetic database, migrated to head. Metadata was persisted through `AgentCall` and exported before temporary storage cleanup.

| Role | HTTP | Latency ms | Reported input/output tokens | Schema / application acceptance |
|---|---:|---:|---|---|
| Interviewer | 404 | 1,131 | unavailable | no / no |
| Evaluator | 200 | 4,208 | 397 / 191 | yes / yes |
| Profile | 404 | 362 | unavailable | no / no |
| Planner | 200 | 2,238 | 93 / 45 | yes / yes |
| Report | 404 | 405 | unavailable | no / no |

Configured Profile/Interviewer/Report model: `qwen/qwen3.8-27b:free`; Planner/Evaluator: `dots-studio/dots-3-note-preview:free`. Returned IDs for the successful responses matched the latter. Qwen's observed 404 is a current endpoint-availability failure, not an assessment of generation quality. No model substitution or extra request was made after exhausting the authorized budget.

The two successful responses reported 490 input and 236 output tokens combined. Three failed requests provided no usage; null is preserved rather than replaced with zero. Dollar billing was not returned/measured by this accounting path. Free-only routing establishes that no paid model was requested; it is not a billing reconciliation. Cost per accepted operation cannot be generalized from this experiment.

The hosted Evaluator assigned zero scores/reliability to a generic synthetic answer. Its raw quote offsets were imperfect; existing production normalization repaired them from the exact quote before acceptance. This is application acceptance, not expert confirmation of score accuracy. Planner returned complete role coverage. One response per role does not prove production quality; three roles produced no usable hosted output.

## 7. Verification and safety

Repository/interpreter were verified against the actual checkout. All backend verification used `.venv-checkpoint/Scripts/python.exe` (Python 3.12.14), with explicit test settings and synthetic encryption/signing keys. The broken older `.venv` interpreter was not used. Commands ran from the repository root except frontend checks, which ran from `frontend/`.

| Check | Actual outcome |
|---|---|
| Full release backend `python -m pytest -p no:cacheprovider -q --tb=short` | **296 passed**, two existing deprecation warnings, 155.45 seconds; [log](verification/stage4/backend-release.txt) |
| Frontend `npm test -- --run` | **75 passed** across 15 files |
| Frontend `npm run lint` | passed |
| Frontend `npm run build` (`tsc -b`, Vite) | passed |
| Backend Ruff check / format check and mypy | passed; exact final commands/outcomes in verification artifacts |
| `python -m app.evals.runner` | completed successfully; [offline assessment benchmark](verification/stage4/assessment-benchmark.json) |
| Real API browser workflows on temporary SQLite/fake agents | **20 passed**, zero browser errors; [results](verification/stage4/browser/real-api-results.json) |
| New migration PostgreSQL offline range `0015_candidate_topic_anchors:head --sql` | passed; [DDL](verification/stage4/0016-postgresql-offline.sql) |
| Full historical offline SQL generation | stopped at existing migration 0012's required online encryption preflight; no guard was bypassed |
| Disposable PostgreSQL online chain + 0015→0016 upgrade | passed |
| PostgreSQL model/schema parity, historical null metadata, two concurrent inserts of the same attempt ordinal, FK deletion cascade | passed; [evidence](verification/stage4/postgresql-results.json) |

The initial backend run found an obsolete generic positive fake fixture; it was repaired rather than weakening the new guard. A transient asynchronous test timeout passed in isolation and both subsequent full suites. The first SQLite cascade test needed foreign keys enabled, matching the production SQLite engine; account deletion also explicitly removes owned child attempts.

Docker verification used an already-local `postgres:16-alpine` image, a specifically labeled temporary container, loopback port 18076 and tmpfs storage. No image download or normal candidate database was used. This proves the limited ledger/schema checks above, not multi-process interview recovery or production throughput. Retain one API process until those broader controls are separately verified.

Browser screenshots cover 1440×900, 1920×1080 and 390×844, with light/dark setup and actual interview/report flows. The [follow-up screenshot](verification/stage4/browser/candidate-context-follow-up.png) now shows the concrete adaptation probe. Screenshots are fake-provider/synthetic persistence evidence. Visual inspection found the focused Live shell and compact setup preserved, with no horizontal overflow in the tested mobile navigation. No frontend redesign was performed in Stage 4.

No public API contract changed, so generated frontend API types did not require regeneration. Normal candidate persistence, existing reports and historical migrations were not edited or migrated by these checks.

## 8. Separate acceptance gates and remaining work

| Gate | Disposition |
|---|---|
| Question quality | **PARTIAL**: fewer empty-shell accepts, development paraphrases improved, 576 fallback checks passed; three pre-existing holdout false rejections and independent human naturalness/depth review remain |
| Agent correctness | **Local validator regression gate passed; semantic gate unverified**: unchanged controlled Profile/Planner/Evaluator/Report outcomes; narrow authored fixtures cannot establish technical scoring accuracy, project-attribution accuracy on real resumes, or planning/report benefit |
| Inference efficiency | **Measured request-size improvement** for Interviewer; no measured regression for other agents; hosted cost/quality-normalized latency comparison remains unavailable |
| Application integrity | **Local acceptance passed** on backend/frontend/browser and limited real PostgreSQL checks; production multi-process recovery/load remains unverified |

Further quality calibration requires genuinely independent technical reviewers, more varied untouched holdouts, valid paraphrase coverage beyond lexical aliases, real-resume evaluation with consent, and a separately authorized provider-availability/quality experiment. Frozen holdouts must not become tuning examples while still being reported as independent evidence. OCR and resume-parser behavior were not changed in this stage; previous real-resume/OCR limitations remain.

The implementation foundation can support later learning work, but **Stage 5 readiness is on hold for the remaining quality gates and a separate approval**. No learning-path or DSA implementation began.

## 9. Spending reservations and skills

[ADR 003](adr/003-inference-spending-reservations-design.md) documents a concurrency-safe reservation proposal using short transactions, idempotency, existing worker fencing, settlement and unknown-usage reconciliation. It remains design-only.

Applied installed skill guidance: `ecosystem-primer` and `langgraph-fundamentals` preserve the existing bounded deterministic workflow and runtime-only prompt closures; no new orchestration framework or tracing was introduced. `supabase-postgres-best-practices` informed the indexed FK/primary key, nullable additive schema, cascade behavior and short-transaction reservation design. Existing frontend design was preserved; no unrelated visual skill-driven redesign was introduced into this backend stage.

## 10. File and evidence map

Added runtime files: `agents/telemetry.py`, `agents/accounting.py`, `interviews/quality.py`, `evals/agent_quality.py`; added migration `0016_agent_attempt_accounting.py`; added tests `test_stage4_quality.py`.

Changed runtime files: `agents/openrouter.py`, `agents/services.py`, `orchestration/workflow.py`, `assessment/objectives.py`, `interviews/fallbacks.py`, `application/interviews.py`, `application/profiles.py`, `application/reports.py`, `application/privacy.py`, `infrastructure/models.py`, `main.py`. Existing fake fixtures and the head assertion changed in `test_phase2_operations.py` and `test_objectives_revision.py`.

Added verification scripts: `freeze_stage4.py`, `measure_stage4.py`, `smoke_stage4.py`, `verify_stage4_postgres.py`. Evidence lives only under `docs/verification/stage4/`; earlier Stage 1/Batch 2 evidence remains intact. No source file was deleted or deprecated. Current status documentation points here and marks prior checkpoints historical.
