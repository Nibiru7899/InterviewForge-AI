# Stage 0 acceptance gate

Scope: actual checkout, not a clean rebuild. Initial hash manifest, frozen incumbent sources and environment are under `verification/resume-intelligence/`. Existing unrelated changes were preserved. Normal candidate persistence was never used. All test configuration was supplied before imports; hosted credentials were cleared. No runtime source had changed when this gate was assessed.

## Fresh baseline and decision

- Backend: **236 passed**, 2 upstream deprecation warnings, 230.85 seconds. Includes fresh/legacy online SQLite migrations, authorization, evidence/scoring, encryption, consent, idempotency, leases/fencing, revision, and deletion tests. Full log: `baseline-backend.txt`.
- Frontend: **73 passed**, 14 files. Full log: `baseline-frontend.txt`.
- Ruff check: passed; format check: 79 files formatted; mypy: 63 source files passed, before new evaluation utilities were added.
- Nine incumbent synthetic native fixtures: all their original checks pass; exact results and overall processing time frozen in `baseline-native-nine.json`. This is narrow synthetic coverage, not general parsing accuracy.
- Twelve challenge development documents: incumbent parses 11, image-only input explicitly unsupported. Skill precision .7917 / recall .8636; exact provenance/cache 11/11; project titles 6/11; reading order 7/11; two annotated negation cases fail. Two expected contribution excerpts missing and one unsupported attribution. Repair-count proxy 20, not a human-effort measurement. Timings/outputs frozen in `baseline-development.json`.
- Six holdout baseline outputs sealed before runtime changes; corpus and annotation hashes fixed. Holdout results must not guide development.

**Gate: PASS WITH ENVIRONMENT/QUALITY QUALIFICATIONS.** No unresolved critical scoring-integrity, authorization, data-loss or operation-recovery defect was reproduced in the covered baseline. Resume quality issues reproduced are bounded extraction/interpretation defects, not scoring changes. Stage 1 may proceed. PostgreSQL multi-process behavior, live provider quality and human semantic quality remain unverified. Any later critical integrity reproduction reopens this gate and prevents a successful Stage 1 completion claim.

## All seventeen historical candidate-experience findings

Reference: `END_TO_END_INTERVIEW_EXPERIENCE_AUDIT.md`, defect register D01–D17 (the original table lists D17 before D16). Passing regression evidence is not a claim of human quality or unlimited provider availability.

| Finding | Priority mapping | Current verified disposition and evidence |
|---|---|---|
| D01 Perfect evidence shown as verified gap | P01 | Existing fix passes `test_perfect_answers_below_conservative_target_are_not_a_verified_gap`, gap independence tests. Conservative estimate retained separately; no estimator inflation. |
| D02 Correction fails to resolve conflict | P03 | Existing semantic conflict fix passes explicit grounded-resolution and cited-criterion tests. Historical conflict records retained; score changes alone do not reconcile contradictions. |
| D03 Cross-role novelty prevents new session | P04 | Existing fix passes both three-role ordering regressions and boilerplate similarity test; identical meaningful questions still blocked. |
| D04 Generic/poor fallback questions | P05 | Existing per-topic/per-intent fallback regressions pass. Naturalness/technical depth remain insufficiently human evaluated; not declared universally solved. |
| D05 Answered but unevaluated shown as unasked | P02 | Existing `test_report_distinguishes_unasked_unavailable_and_valid_evidence` and provider-failure tests pass; answered-evaluation-unavailable remains distinct and non-punitive. |
| D06 Unsaved project correction lost | Remaining finding | Existing frontend project draft refresh/discard tests pass in `ResumeWorkspace.test.tsx` and `SetupProjectCard.test.tsx`. |
| D07 Explicit contribution not surfaced | P07 together with D11 | Historical LoRA regression passes. New development corpus reproduces missing contribution handling/field boundaries and team attribution limitations. Stage 1 repair target, without claiming ownership from mere exposure. |
| D08 Inline JD priorities/unmapped fragments | P09 | Existing mixed-line required/preferred/unmapped regression passes. No JD rewrite in Stage 1. |
| D09 ML JD aliases | P09 | Historical example now maps model evaluation → evaluation metrics, LLMs → adaptation, PyTorch → deep-learning architecture; output recorded in `stage0-jd-reproducer.json`. Existing repair verified for this case; broader alias/role alignment still needs Stage 2 expert evaluation. |
| D10 Numerically easier but semantically unsuitable probe | P06 | Intent/topic fallback and adaptive capability tests pass; semantic difficulty calibration and expert ratings remain partial. Existing screening/target-budget limitations remain explicitly disclosed; no formula/policy change here. |
| D11 Negated deployment implies familiarity | P07 | Existing local familiarity negation test passes. Separate native resume skill extraction still reproduces negation defects in development corpus; Stage 1 repair target. Familiarity/selector changes excluded. |
| D12 Chosen older resume lost on reload | Remaining finding | Existing selected-resume local storage/load path and navigation/context regressions pass. Choice is account-scoped; current UI retained. |
| D13 Mobile/raw labels/delete input | Remaining finding | Prior redesigned screens plus current 73 frontend regressions provide implementation evidence; labels/native controls and menu exist. Physical-device/screen-reader conformance not certified. |
| D14 Evaluator exact evidence rejected without recovery | P08 | Existing one-corrective-retry, partial-diagnostic validation and unavailable-state tests pass. Bounded failure can still leave an answer unevaluated honestly; live acceptance rate unverified. |
| D15 SQLite static SQL migration fails | Remaining finding | Online fresh/legacy migration tests pass. Data/contextual encryption backfills intentionally require online persistence; static SQL is not a supported substitute. Do not weaken migrations to manufacture a pass. |
| D16 Provider 429/unavailable report behavior | P10 | Mock transport rate-limit/failure and fact-grounded report fallback tests pass. Actual free quota/quality not tested; hosted inference disabled. External provider availability remains a limitation, not a solved application guarantee. |
| D17 Agent-call/operation linkage | Remaining finding | Existing `test_async_agent_calls_are_linked_to_the_operation` and instrumentation regressions pass; AgentCall includes operation linkage, usage and acceptance metadata. |

The twelve prioritized investigations do not equal twelve historical IDs. P11 is additional finalized Report Agent factual acceptance (covered by extractive report acceptance, fabricated evidence rejection and immutable facts tests). P12 is additional refresh/retry/concurrent operation consistency (covered by operation, hardening, consent and frontend race/draft tests). P07 spans D07+D11 and P09 spans D08+D09. Remaining original findings D06, D12, D13, D15 and D17 remain individually visible above.

## Inventory and architectural discrepancies

Implemented/tested: native extraction, redaction, source blocks, immutable confirmed text versions, editable structured reviews, project snapshots, Profile cache, five-agent dispatch, deterministic objectives/evidence, reports/revision/privacy and durable operations. Implemented but not fully evaluated: semantic extraction/model quality, fallback naturalness, difficulty calibration, real ASR and PostgreSQL concurrency. Partial: robust arbitrary-layout reading order and contribution/negation interpretation. Absent: OCR fallback, reviewed real-resume gold corpus, source-backed dynamic anchor registry, learning optimizer/resource catalog and budget-reservation governance. Deferred: Stage 2+ features, role expansion and all DSA.

API/service/database/UI currently require a confirmed resume for session creation: no-resume interviewing needs a later coordinated extension, not a prompt tweak. Existing role prerequisites and JD mapping must be extended, not duplicated. LangGraph is runtime-only bounded dispatch; SQLAlchemy remains authoritative. Existing `AgentCall` already records accounting; this batch must not create a second inference gateway. Existing migration head is 0013, superseding historical checkpoint paragraphs.

## Safety and residual limitations

All inference in baseline tests is fake or disabled; tokens asserted by test adapters are synthetic transport metadata, not real billing. No candidate secrets or contents were exported to tracing. Database migrations run only against test databases. Docker/PostgreSQL availability is checked separately; lack of runtime evidence qualifies the gate and blocks production-readiness claims. Six held-out synthetic files will only provide preliminary regression evidence. Real resume acquisition, human annotation and physical microphone testing are not authorized by synthetic verification.
