# Stage 8A — offline Evaluator calibration follow-up

20 October 2026. **Offline checkpoint complete; semantic quality remains unverified.** The consumed hosted pilot was read, not rerun. No new model judgment, provider GET, deployment or Stage 8B/C work occurred. No runtime code, prompt, rubric, assessment formula, provider setting, API contract or migration changed. Migration head remains `0019_voice_operations` by unchanged migration sources; migrations were not rerun for this review.

Evidence: [offline results](verification/stage8a/calibration-followup-20261020/results.json), [preservation](verification/stage8a/calibration-followup-20261020/preservation.json), [original pilot](verification/stage8a/hosted-pilot-20261020/results.json). New development tooling: `scripts/review_stage8a_calibration.py` and `tests/test_stage8a_calibration.py`. The original Stage 8A report's pre-pilot sections are historical; its appended pilot result and this follow-up supersede their “no hosted requests yet” status.

## 1. Evidence offsets: what failed and what acceptance means

Replayed the raw provider message content through the current `EvaluatorOutput`, `_normalize_evaluation` and `_valid_evaluation`. All **12/12 raw criterion offsets were invalid**, **1/12 was zero-length**, all 12 quotes occurred at exactly one answer location, and all four evaluations passed the existing normalization gate. Every normalized quote matched the source. Scores and reliability were unchanged; the saved pilot was not rewritten. This is source-location repair, not validation of technical reasoning.

| Reference/control | Fresh observation | Remaining limit |
|---|---|---|
| Pilot incorrect offsets | Unique locations repaired; raw validity remains separately false in follow-up evidence | AgentCall/AgentAttempt record schema and application acceptance, not a durable per-reference raw-offset validity flag. Raw pilot output is retained separately. |
| Pilot zero-length reference | Partial/candidate verification `[138,138)` repaired to `[178,222)` from the unique quote | Zero-length spans do not become evidence without a nonempty source quote. |
| Repeated quotations | Valid first and second occurrences preserved exactly, including different surrounding negation | Exact occurrence alone does not establish criterion support or interpret negation. |
| Ambiguous invalid/zero-length spans | Rejected for repeated and overlapping text (`aaa` / `aa`) | No first-match, fuzzy, case-folded or proximity-based repair was added. |
| Empty quote, missing/duplicate/unknown criteria | Rejected by existing normalization/schema checks | Optional context is checked separately from core criterion acceptance. |
| Quote reused across criteria / supports another criterion | Controlled mechanism-only quote accepted for all three valid criterion IDs | No criterion-specific entailment or technical-truth check exists. Reuse can be legitimate, so universal deduplication is not a justified fix. |
| Exact negated “not tested” text with assigned high score | Structurally accepted; score and reliability retained in the controlled regression | This is an authored fault control, not independently labeled model accuracy. No semantic score heuristic was introduced. |

Raw and normalized offsets for all 12 references are exported in `results.json`; the original pilot report also includes exact quotes and both spans. The offset problem is established by literal substring comparison. It does not require a human technical label. Whether a quote deserves a particular criterion score does.

## 2. Blinded independent-review packet

Distribute **only [reviewer-packet](verification/stage8a/calibration-followup-20261020/reviewer-packet/README.md)**, containing human-readable `cases.md`, machine-readable `cases.json`, and separate blank forms for reviewer A and B. Administrative mapping and blank adjudication records are outside that directory. A/B are unfilled slots, not invented people. No reviewer was contacted and no ratings, agreement or adjudication were fabricated.

The subset contains **18 of the existing frozen 36 cases**, six per role and three per authored category: correct, partial, incorrect, ambiguous, contradictory, unassessable. Each role uses two topics. It includes the two pilot cases. Unsupported proof claims are present, for example the source answer asserting that exit code 137 proves CPU-quota exhaustion, and an in-memory dictionary guarantees restart/worker correctness. Those are selection descriptions for the administrator, not labels exposed to reviewers. Verification procedures and claims have no external run evidence; lack of execution logs alone must not invalidate a criterion explicitly allowing a proposed method.

Opaque IDs and shuffled ordering hide authored categories, assigned score intervals, splits, model scores and prompt variants. Actual approved frozen questions, criterion IDs/descriptions/weights and candidate answers are copied unchanged. The content itself can reveal correctness; this is label/result blinding, not an unseen answer benchmark. The administrator/implementer has seen the source. The packet cannot certify independence without separately collected reviewer identities, competence declarations and independent submissions.

Review instructions require criterion-level unweighted scores, exact quotes, reasoning, uncertainty, contradiction notes and a distinction between mechanisms, proposed procedures, asserted success and supported observations. Reviewers may abstain when unable to judge and must explain why. Original reviews must be preserved before separate adjudication. **Completed reviews: 0. Semantic calibration, agreement and accuracy: unmeasured.**

## 3. Optional topic-proposal persistence boundary

Traced the production path, without changing it:

1. `agents/services.py:evaluate_answer` supplies allowed role topics and asks for optional exact source proposals. `EvaluatorOutput.bounded_context` retains at most eight dictionaries and discards non-list/non-dictionary input; it does not validate topic identities or source references. That permissiveness does not authorize persistence.
2. `submit_answer` first obtains the owned session, checks current hosted consent through `_evaluate_with_validation`, normalizes core criterion evidence and records AgentCall/AgentAttempt. It separately calls `candidate_context.register_topics`, including when evaluation is unavailable so locally sourced candidate mentions still work.
3. `register_topics` verifies turn/session identity, parses each model dictionary with `TopicProposal`, checks the topic against that session role, requires positive bounded offsets and an exact answer quote, and requires a known topic name/alias in the quote. Unknown `pipeline_isolation`, `concept`, cross-role IDs, missing quotes and forged spans do not pass these gates.
4. A bounded local fallback independently extracts catalog terms from the answer. A malformed model proposal therefore does **not** imply zero legitimate local anchors in every answer. Existing local proposals take precedence for the same topic. Clause context is retained for polarity; an excerpt cannot simply remove preceding negation. Denied, repeated, stuffed and non-substantive text has restricted eligibility. These are bounded lexical stance checks, not universal natural-language understanding.
5. Persistent `CandidateTopicAnchor` stores encrypted, context-bound text, offsets, answer hash, role/competency identity, stance and eligibility. `anchor_payload` revalidates the stored source/hash on use. Changed answers or invalid offsets disable eligibility. Objective selection uses source-valid anchors, stance, eligibility and recency; legitimate introduced context may intentionally influence familiarity. It does not directly copy an anchor into mastery.
6. `register_topics` writes no competency evidence or mastery. `demonstrated_knowledge` labeling itself depends on current-objective/competency matching, substantive source and accepted score/reliability; it is not independent proof of mastery. `_apply_evaluation` remains the separate evidence-update authority.

**Fresh actual-pilot boundary results:** four paired disposable trials with identical normalized core evaluations, with versus without optional proposals. All four comparisons were identical: **0 anchors, familiarity_active=0, identical selected objectives, every mastery=0.5, 0 competency-evidence rows, 0 learning plans**. Thus the pilot's invalid optional proposals were not accepted candidate context. The independently valid core scores would still affect mastery if submitted through the actual assessment path; rejecting optional proposals does not invalidate or repair those scores.

Six additional adversarial comparisons (unknown ID, missing fields, cross-role ID, out-of-range span, zero-length span, wrong-type ID) matched their no-proposal controls. Existing Stage 3 regressions also passed for source-hash changes, negative offsets, encryption, negation hiding, oversized clauses, idempotency, candidate-introduced objective changes, and unchanged off-target mastery. Authorization/consent and privacy checks were included in the focused verification below. These bounded cases do not prove every semantic stance or cross-project attribution correct.

## 4. Reliability, completeness and downstream risk

Provider reliability was **1.0 / 0.75** on the correct baseline/candidate case and **0.7 / 0.5** on the partial baseline/candidate case despite invalid raw criterion offsets. The schema requires reliability in `[0,1]`; omission or out-of-bounds values are rejected. No independently validated correctness-probability interpretation exists.

The value is operationally influential: `SkillState.apply_evidence` uses `0.30*r` for mastery updates and `1-0.50*r` for independent uncertainty reduction. Fresh formula checks at the four observed reliability values passed without modifying the formulas. Reports reliability-weight evidence, and learning projection uses reliability thresholds (including `0.65`) alongside scores, independence and conflicts. A confidently wrong but structurally valid evaluation can therefore affect reports, “demonstrated”/“weak” classifications and learning activities. This remains a release blocker, not a calibration claim.

All four raw provider messages omitted `answer_completeness`; all effective objects defaulted to **0.5**. It is not a measured provider assessment. `_deterministic_next_action` tests `<0.5`, so the default does not trigger incompleteness on its own. A controlled score0.8/reliability0.9/difficulty0.55 trial chose `increase_difficulty` at the default, versus `verify_gap` at completeness0.49. Defaulting can hide missing metadata even while preserving compatibility. No completeness or reliability weight was changed.

Immediately verifiable safeguards already preserved: bounds, immutable criterion membership, exact-source validity, unique-only repairs, proposal isolation, consent/ownership and append-only historical loading. Recommended structural follow-up **not implemented here**: distinguish raw validity/repair outcome from accepted output in durable telemetry and retain field-presence metadata, with an explicitly reviewed additive contract/storage policy. Do not persist candidate content in the ledger. Requiring nonempty exact references is structural; automatically reducing reliability for repairs, keyword-based score caps, semantic negation rules or a new abstention weight are unvalidated policy changes requiring independent review, a versioned policy and explicit approval.

## 5. Prompt comparison and future experiment proposal

Runtime Evaluator wording is unchanged. The two existing frozen prompt variants were compared using the same answers and immutable rubrics:

| Case | Baseline concept/tradeoff/verification | Candidate | Reliability baseline/candidate | Existing weighted total baseline/candidate |
|---|---|---|---|---|
| Correct AI/ML leakage | 1 / 1 / 1 | 1 / 0.6 / 0.4 | 1 / 0.75 | 1 / 0.68 |
| Partial Backend idempotency | 0.6 / 0.4 / 0.1 | 0.5 / 0.5 / 0 | 0.7 / 0.5 | 0.38 / 0.35 |

The correct-case candidate reused the implementation excerpt for every criterion while omitting the supplied instrumented fit-check/control procedure from its verification reference. The partial-case candidate cited the explicit absence of concurrent/restart testing for zero verification credit. These explain observable reference/score differences; they are not independently validated preferred scores. The immutable verification wording allows an explicit validation method, so a prompt must not silently require completed observed experiments in every case. Lower scores are not automatically better calibration. No winner, statistical significance or causal prompt superiority is established by two cases with one sample per arm.

[Future proposal — NOT approved or executed](verification/stage8a/calibration-followup-20261020/future-hosted-PROPOSAL-NOT-APPROVED.json) freezes 12 existing cases across three roles and four authored categories (correct controls, partial, incorrect, contradictory), two identical-input prompt arms, two samples per arm, counterbalanced order. That proposal requires **new explicit approval**, independent technical review, frozen analysis rules and a separately reviewed runner; the consumed pilot runner must not be reused.

| Proposed future ceiling | Bound |
|---|---:|
| Generations | 48 HTTP attempts total, 12 batches of at most4 |
| Fresh catalog/endpoint GETs | At most2 per batch /24 total |
| All HTTP attempts | 72 |
| Completion tokens | 1,800 per generation /7,200 per batch /86,400 total |
| Active experiment time including preflight | 90 seconds per batch /1,080 seconds total |
| Message content / serialized body | 8,000 /24,000 UTF-8 bytes per generation |

Exact Dots free ID only, fresh advertised-zero compatible endpoints before every batch, existing adapter/accounting, disposable synthetic persistence, no retries/substitutes/tracing; stop the entire experiment at the first transport/schema/application, identity, pricing or budget failure or429. No automatic continuation or replacement sample. Current availability was not checked in this offline follow-up. Compare technical scores only against real independent reviews once obtained; always report failed attempts, raw/normalized evidence, abstention, optional-proposal rejection and reported usage separately. Two repetitions are exploratory, not a reliable variance estimate or production-release study.

## 6. Verification, preservation and stop

Fresh verification used empty provider credentials, disabled tracing and disposable SQLite. The replay script additionally rejects httpx sends and has no live mode. No normal candidate database, provider configuration file or historic report/plan was opened or changed. Existing source and migration hashes, all frozen datasets, original proposal/runbook and the entire original pilot directory were compared before and after; all unchanged. The full exact manifests and command outcomes are retained under the follow-up evidence directory.

| Fresh command | Outcome |
|---|---|
| `.venv-checkpoint\Scripts\python.exe scripts/review_stage8a_calibration.py` | Exit0;4 pilot replays,4 identical topic-boundary comparisons,18 blinded cases,0 network requests,0 independent reviews |
| Focused pytest selection recorded in `verification-commands.json` | Exit0;**131 passed**,45.94s pytest /49.205s command; existing LangGraph warning and pytest-cache permission warning |
| Final `tests/test_stage8a_calibration.py` after five additional metadata checks, `-p no:cacheprovider` | Exit0;**31 passed**,9.25s pytest /12.308s command; existing LangGraph warning only |
| Ruff and format check of the two added Python files | Exit0; logs and timing in `static-command.json` |

The first selection contained26 new calibration cases plus105 existing regressions; the final file contains31, so **136 distinct cases were exercised across the two runs**, not136 in one full-suite run. The selected existing regressions cover all21 role/learning propagation/history controls, contradiction resolution, report immutability, topic grounding and objective influence, cross-account learning/privacy access, historical semantic resolution and no-hosted-consent fallback. All fresh. No full backend/frontend, migrations, model or deployment rerun was justified by development-only changes. Historical406-backend verification remains historical.

Remaining release blockers: independent criterion labels and adjudication; semantic evidence entailment and contradiction resolution; model reliability/abstention calibration; incorrect positive/negative learning propagation; Profile attribution/project linkage and independent question/report quality from the earlier checkpoint. Passing structural tests does not close these blockers. One API process, five model roles and existing release gates remain in force. **STOP after this offline checkpoint.**
