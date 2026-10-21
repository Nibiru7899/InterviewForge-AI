# Batch 2 — Role intelligence and evidence-guided interviews

Implementation boundary: Stage 2 followed by Stage 3 only. Stage 2 passed its separate gate before Stage 3 code changes; see [the Stage 2 record](INTERVIEWFORGE_2_STAGE_2.md). Normal candidate persistence, paid inference, later stages, commits, pushes and resets were excluded.

## Implemented behavior

**Roles and targets.** The same three roles, 24 competency IDs and 72 topic IDs remain. Topic definitions specify observable evidence; reviewed aliases and a versioned shared-concept crosswalk connect related delivery, reliability and security meanings. A shared concept never transfers a candidate's score between roles. Existing question references and historical rubric snapshots remain readable.

JD mapping now distinguishes required, preferred, contextual, ambiguous and unmapped content. Context and ambiguity do not boost importance. Required/preferred importance remains bounded at 1.35/1.15; no mastery change. The candidate previews and confirms a mapping digest. Role/text changes invalidate that review. Session creation recomputes the mapping and rejects stale digests. The full mapping, priorities and target depths are frozen with context-bound encryption, not reconstructed from future parser behavior. Required depth wins if a topic also occurs in a preferred clause. Mechanism/application targets constrain topic difficulty to .40/.65 respectively; prerequisites and current evidence can require an easier question. These are conservative early-career software policies, not expert-calibrated difficulty estimates or proprietary company hiring patterns.

Existing API clients can continue submitting `job_description` without the new optional digest; their snapshot is explicitly labeled `legacy_submitted_description`. The new UI requires explicit digest review. No client-supplied importance, mastery or rubric is trusted.

**Optional resume.** Role interviews and verified-gap practice accept no resume. They create no dummy Resume/ResumeVersion/cache entries. An empty internal profile with source `no_resume` skips Profile inference. Supplied resumes still require ownership and confirmation. Project Deep Dive and Combined still require a genuine owned confirmed project from the selected resume version. Null references work through interview start, reports, revision and privacy export.

**Reviewed openings.** A normal role interview begins with an accessible API contract, generalization or Linux process diagnostic. A resume does not establish ability. Hosted wording may personalize the same objective only through existing grounding/wording validation. An unavailable provider uses a reviewed deterministic fallback. Candidate-wide novelty still applies; an already-used opening objective is not repeated merely to preserve the opening order.

**Candidate context.** `candidate_topic_anchors` stores session/turn references, answer SHA-256 version, exact offsets, an encrypted quote, canonical role topic/competency, introduced/repeated/affirmed/denied stance, claimed experience versus knowledge claim/demonstrated knowledge, role/JD relevance and probe eligibility. Source is rechecked on loading. New context is independent of `CompetencyEvidence` and never calls mastery update functions. Demonstrated-knowledge labeling additionally requires accepted criterion evidence for that exact assessed topic; mentioning another topic in a strong answer is insufficient.

The existing Evaluator can propose up to eight context references. Malformed optional entries are independently dropped/capped without destroying core criterion evidence. Local matching of reviewed role terms provides a bounded fallback, including when evaluation fails. Both paths require exact source text and canonical role mappings. Full local clauses determine negation, so a model cannot remove a preceding denial by clipping its quote. Overlong unresolved clauses are conservatively excluded. Mere question-keyword repetition and dense topic lists cannot create eligible familiarity. Generic ambiguous terms are excluded. These rules are conservative heuristics, not a verified semantic understanding model.

## Selection and state ownership

```text
persist answer and idempotency key
→ existing bounded Evaluator and exact criterion validation
→ existing deterministic evidence update / honest unavailable state
→ validate and persist topic context in the same fenced update
→ enumerate valid objectives and prerequisite-compatible depth/methods
→ reserve important role/JD breadth; exclude used evidence objectives
→ bounded contradiction / gap / follow-up handling
→ enforce time and question budgets
→ information need and measurement ranking
→ optional grounded preference
→ validated wording and immutable rubric snapshot, or safe exhaustion
```

The budget stop is checked before generation; no valid fresh question yields an explicit stop. Important unasked role areas and required JD topics reserve remaining question slots. A normal uninterrupted line allows two follow-ups after its initial question. Contradictions have a separate maximum of two consecutive diagnostic probes, allowing an explicit correction after an evasive answer without monopolizing the interview. Focused practice remains within its verified competency and changes subtopic when needed. Unresolved contradictions remain unresolved in reports rather than being erased by a high score.

Resume familiarity can be overridden by a candidate's denial. Eligible answer context contributes familiarity for at most three subsequent turn positions; stale context does not dominate a session. It never bypasses prerequisites, breadth, novelty or budgets. Difficulty uses the existing competency state, semantic depth anchors, topic-specific evidence and fallback scenarios, plus reviewed target depth. Mastery/uncertainty formulas are byte-for-byte unchanged against the frozen incumbent. Expert semantic difficulty calibration remains outstanding.

`INTERVIEWFORGE_CANDIDATE_CONTEXT_POLICY` accepts `incumbent` (default), `none`, `50/50`, `70/30`, `80/20`. The application freezes its choice into the existing encrypted blueprint and overwrites any model-proposed choice. Historical blueprints without the field load the incumbent setting. This is a ranking preference, not a question quota. New ratio variants apply at most a 12% bonus among objectives within 80% of the best evidence need; `none` and 50/50 are neutral. Preference is inactive without meaningful grounded/independent alternatives. The incumbent familiarity weighting remains the default; the required provenance, breadth, bounds and denial safeguards are active. The exact pre-Stage-3 selector is retained separately for comparison, not silently relabeled as the new implementation.

## Controlled comparisons

Source and inputs: `backend/app/evals/context_benchmark.py`, frozen selector in `verification/batch2/incumbent/`, results in `policy-comparison.json`. All seven strategies use the same 36 authored role/scenario combinations and the same existing deterministic mastery math: **252 simulated runs**, up to 12 questions each. The seventh strategy measures the updated default separately from the exact incumbent reference.

| Strategy | Mean competency breadth | Mean weighted breadth | Mean independent evidence | Repeated objectives |
|---|---:|---:|---:|---:|
| Frozen incumbent | 87.85% | 89.58% | 10.67 | 0 |
| Updated incumbent default | 88.89% | 90.60% | 10.67 | 0 |
| Fixed reviewed sequence | 100% | 100% | 10.67 | 0 |
| Adaptive, no familiarity | 88.89% | 90.60% | 10.67 | 0 |
| 50/50 | 88.89% | 90.60% | 10.67 | 0 |
| 70/30 | 88.89% | 90.60% | 10.67 | 0 |
| 80/20 | 88.89% | 90.60% | 10.67 | 0 |

This deliberately small simulation does not estimate real candidate information gain, psychometric accuracy, objective naturalness or model quality. The fixed sequence covers more competencies mechanically; it is not established as a better assessment. Equivalent ratio results provide no evidence of a winning ratio. No experimental ratio was promoted. Mean selector-plus-local-wording CPU work for the entire twelve-question simulation was approximately 26–30ms for adaptive variants and 16ms for fixed, on this run; this is not provider latency. Candidate wording rejections are recorded separately (roughly 2.7–2.8 per adaptive run), and rejected questions are not served. Human quality ratings, real token usage and billing remain null.

Actual API before/after cases verify that a partial answer introducing LoRA selects the adaptation objective without scoring that competency from the mention. A denial or unrelated answer does not select it on that basis. Strong answers may first receive bounded deepening and mandatory breadth; an anchor is not a promise of an immediate next question. Repeated submissions reuse the same turn and do not multiply Evaluator calls.

## Cost and bounded inference

`scripts/measure_batch2.py` ran six temporary-database API sessions (three roles × partial/strong fake scores), each with three submitted answers and a saved report. Existing `AgentCall` rows recorded one Planner, four Interviewer, three Evaluator and one Report call per session; zero Profile calls and zero retries in those fixtures. Median local API work was **363ms**, range **345–511ms**. The fake adapter reports zero provider latency and 10/20 input/output tokens per invocation; these are synthetic metadata, not real model tokens, network latency or billing. Actual external hosted requests were zero. An initial Windows temporary-file cleanup error was fixed by disposing the measurement engine; the final measurement command completed successfully.

There is no sixth agent, extraction-only model call, new gateway, heavy dependency or new service. The Evaluator prompt now includes the allowed role topic IDs/names and optional proposal instructions. Its real token/acceptance/latency impact remains unmeasured. Existing shared deadlines, validation retries, free-only policy and accounting remain authoritative. Stage 4 must measure actual consented free-provider behavior before any cost/quality claim or output-budget change.

## Schema, concurrency and compatibility

- `0014_optional_role_resume`: nullable existing resume FK; no dummy rows or historical rewrite.
- `0015_candidate_topic_anchors`: indexed session/turn FKs and a unique `(turn_id, topic_id)` constraint. Quotes use application context-bound encryption. Forward-only migrations avoid silently destroying provenance or inventing resume associations.
- Existing normalized SQLAlchemy records own state. LangGraph remains bounded coordination for the same five agents, with no new checkpointer/state store.
- Answer persistence precedes external evaluation. Read/retry-accounting transactions end before Evaluator network waits. Anchor/evidence writes commit through the existing operation lease fence. A stale worker loses its entire pending update; retries cannot duplicate anchors, turns or committed effects.
- Existing idempotency keys bind to the original answer; candidate context stores the answer hash and immutable turn reference. Privacy export includes validated source references; deletion removes anchor rows before turns/sessions. Live responses expose no registry, rubric, score or internal ranking fields.
- Finalized reports remain immutable. Newly finalized question audits contain context references; existing encrypted report facts are returned as saved. Fresh/legacy migration, schema, authorization, correction, privacy, lease/fencing and report-preservation regressions are covered by the acceptance suite.

## Verification and limitations

Evidence logs and screenshots are under `docs/verification/batch2/`. Stage 2: **266 backend/75 frontend tests**. Stage 3: **286 backend tests**, two upstream warnings, **109.38 seconds**; **75 frontend tests**, TypeScript/build, ESLint, Ruff check/format and mypy (**68 source files**) passed. **20 browser checks** passed using an explicitly controlled partial-score fake. Desktop/mobile light/dark screenshots and the spontaneous-topic live workspace are in `stage3-browser/`. The full log is `stage3-backend-release.txt`; a final focused context rerun also covers invalid negative offsets on historical loading. Static checks, migrations, API measurement and browser results are separate artifacts. One Stage 3 full run reproduced a contradiction-correction regression introduced by the generic follow-up cap; a separate bounded diagnostic allowance corrected it before acceptance. Long-negation, malformed-proposal, depth precedence, exact-source, idempotency and privacy regressions pass. **Gate: PASS with the qualifications below.**

PostgreSQL/Docker could not run because the Linux engine pipe is absent; SQLite does not establish multi-process PostgreSQL locking or recovery. Keep one API process. Hosted inference was disabled or replaced by explicit fakes throughout. Expert role/JD/opening review, real candidate trials, semantic anchor accuracy, model schema acceptance, actual token costs and real-provider latency remain unverified. Prior Stage 1 OCR and real-resume evaluation gaps remain unchanged. The frozen parser benchmark/holdouts and premium frontend design were preserved.

Stage 4 agent/cost work can begin as a separately approved development batch once this evidence is reviewed. Production readiness is not established. No Stage 4 work is implemented here.

## File map

Runtime additions: `roles/shared.py`, `roles/openings.py`, `application/candidate_context.py`. Runtime extensions: role/topic catalog, existing JD/session/interview/report-audit/privacy services, existing agent contracts/services, configuration, models, API schemas/routes/readiness and compact assessment setup controls. Additive migrations: 0014/0015. Verification additions: `test_batch2_roles.py`, `test_batch2_adaptation.py`, `RoleIntelligence.test.tsx`, controlled selector benchmark, API measurement script and disposable browser scripts. Exact existing/new source inventory and hashes are in `scope-verification.json`; unrelated dirty changes were preserved.
