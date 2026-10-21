# Stage 4.1 — Interview quality and provider reliability

19 October 2026. Implementation stops here; no Stage 5 or DSA work began. Question regressions are repaired, but **unqualified Stage 5 quality readiness is not established**: independent semantic review and usable hosted Report evidence remain missing.

## Actual questions

The accepted fallback content was reviewed directly. `interviews/probes.py` now contains one authored core question, design focus, observable invariant and technical relationship anchors for each of the existing 72 topics. The seven separate application template overrides were consolidated into this inventory. Follow-ups ask for alternatives, causal evidence or an invariant test; they no longer insert a topic into “explain the mechanism involved.” Project contexts explicitly introduce a hypothetical situation. No additional judging agent or model call was added.

| Topic | Accepted before | Rendered after |
|---|---|---|
| Transactions | “Two transactions read the same stock count and both overwrite it after a purchase; how would you explain the transactions mechanism involved?” | “Two purchases read the same stock count before either commits; how can their writes lose one decrement?” |
| Adaptation | “A pretrained model needs to follow a narrow domain vocabulary; how would you explain the model adaptation mechanism?” | “How can training low-rank adapters change a transformer's outputs while its original weights stay frozen?” |
| Operational diagnosis | “Latency rises but CPU usage remains low; how would you explain the operational diagnosis mechanism?” | “How can requests spend longer waiting for a downstream service while CPU utilization stays low?” |

[Twelve before/after examples and an actual hosted question](verification/stage4-1/QUESTION_EXAMPLES.md) distinguish deterministic renderer outputs from hosted output. [576/576 final fallback checks passed](verification/stage4-1/fallbacks-final.json): 72 topics × four methods × role/project contexts. This is structural/objective coverage, not 576 expert-reviewed questions. Engineering-authored content still needs independent depth/difficulty review.

## False acceptance and rejection

The display-name gate missed valid technical relationships and inflections. Validation now accepts paired technical anchors and normal word forms, while retaining project identity, grounding, prerequisites, novelty, basic-depth, bounded-question and evidence-goal checks. Empty probes are rejected independently of exact topic wording. Concrete conditions are not rejected merely for resembling a generic opening.

| Set | Negative / positive cases | False accepts before → after | False rejects before → after |
|---|---:|---:|---:|
| New development | 9 / 9 | 1 → 0 | 8 → 0 |
| New frozen holdout, first evaluation | 12 / 12 | 2 → 0 | 6 → 0 |

[Fixtures and hashes](verification/stage4-1/datasets/manifest.json) were frozen before implementation. [First holdout results](verification/stage4-1/holdout.json) followed a [source freeze](verification/stage4-1/pre-holdout-source-freeze.json). These are agent-authored cases, not an independent expert dataset or representative accuracy estimate. The three original Stage 4 failures now pass as [previously inspected regressions](verification/stage4-1/previously-inspected-regressions.json); they are no longer described as independent.

The live smoke then exposed another valid causal-evidence phrasing. It and related examples became [explicit development regressions](verification/stage4-1/live-derived-development.json), leading to a general method-vocabulary repair. A later wording review also exposed the missing “decide” inflection. The [final repeat](verification/stage4-1/holdout-final-regression.json) remains zero false accepts/rejects, but is a regression run, not another unseen evaluation. The initial holdout evidence remains intact.

## Provider availability and bounded smoke

The [current OpenRouter catalog](https://openrouter.ai/api/v1/models) did not list the old Qwen ID. Public [Xing endpoint metadata](https://openrouter.ai/api/v1/models/xingchen-agi/xing4.0-29b-a4b:free/endpoints) and [Dots endpoint metadata](https://openrouter.ai/api/v1/models/dots-studio/dots-3-note-preview:free/endpoints) advertised available endpoints, zero prompt/completion pricing, sufficient context/output limits and structured-output parameters. [Captured preflight evidence](verification/stage4-1/provider-preflight.json) records exact IDs and hashes.

Configurable defaults/examples now use `xingchen-agi/xing4.0-29b-a4b:free` for Profile/Interviewer/Report and `dots-studio/dots-3-note-preview:free` for Planner/Evaluator. Both are checked alternatives, not permanent availability guarantees. Existing explicit environment overrides are preserved. Optional reasoning controls are configuration values. Preflight is an explicit operational check, not a background catalog service or automatic model-switching gateway.

Separate user opt-in authorized **five generation requests / 90 seconds**. The [actual experiment](verification/stage4-1/hosted-smoke.json) used **five requests in 25.406 seconds**, one attempt each, and stopped at the first 429. Public catalog GETs preceded generation. No paid model, real candidate data, retry or external tracing was used. The existing `AgentCall` ledger persisted prompt/attempt/usage outcomes in temporary SQLite.

| Agent | Requested model | HTTP / schema | Original domain result | Reported input/output tokens |
|---|---|---|---|---:|
| Interviewer | Xing | 200 / valid | rejected valid wording | 681 / 42 |
| Evaluator | Dots | 200 / valid | accepted after existing offset normalization | 446 / 280 |
| Profile | Xing | 200 / valid | partially accepted; one project removed | 631 / 197 |
| Planner | Dots | 200 / valid | rejected: only 4 of 8 competencies | 124 / 21 |
| Report | Xing | 429 / no output | unavailable; experiment stopped | unavailable |

Returned model IDs matched the exact requested IDs on all four successful responses. Total reported usage was **1,882 input + 540 output tokens**; the 429 usage remains unknown. Dollar billing was not independently reconciled. Four HTTP successes are not four successful quality assessments.

## Usefulness review and remaining risks

The hosted Interviewer asked: “If training accuracy is 98% and validation accuracy is 62%, what observable data would you collect to determine whether the gap is due to overfitting, underfitting, or a data problem?” It responds to the supplied answer and requests diagnostic evidence. The general gate repair accepts it **offline**. Its original rejected ledger result was not rewritten and no extra generation occurred.

Profile preserved teammate attribution and negation in facts, but rewrote Beacon's contribution rather than copying a contiguous excerpt; the existing filter removed that project. This safely under-extracts useful information and creates correction burden. Planner omitted half the required coverage, so its proposal provides no demonstrated benefit over the complete deterministic order. Evaluator quoted real answer text, but awarded 0.6 verification credit to implementation-only evidence; that appears generous under the supplied criterion. Its non-catalog optional topic proposal is not valid candidate context. Exact quote validation alone does not establish semantic scoring correctness.

Profile attribution/copying, Planner complete coverage and Evaluator criterion-specific evidence instructions were clarified **after** this observation. Those prompt revisions have offline regression coverage but were not re-tested live within the exhausted budget. Report produced no hosted narrative; deterministic reporting remains available. Independent reviewers were unavailable; these are disclosed qualitative engineering observations, not expert quality scores. No token-reduction claim conceals these issues, and no scoring formula or immutable rubric was changed.

## Controlled interview demonstration

[Four synthetic API replays](verification/stage4-1/replays/) cover all requested situations: AI/ML without a resume; Backend with a confirmed Atlas project; DevOps with a reviewed JD; spontaneous LoRA introduction; incomplete/incorrect answers; explicit contradiction correction; and an injected provider outage followed by a reviewed fallback. Saved transcripts, final reports and exact quote checks preserve evidence. LoRA mention alone leaves its unassessed competency at mastery 0.50; a high fake score alone does not resolve a contradiction.

These are fake-agent workflow demonstrations with assigned fixture scores. They are separate from the five hosted single-agent requests and do not prove hosted end-to-end scoring accuracy. Source and report checks passed; no normal candidate persistence was used.

## Verification and readiness

Final full backend acceptance: **309 passed**, two existing deprecation warnings, 180.86 seconds; [release log](verification/stage4-1/backend-release-final.txt). Frontend: **75 tests passed**; TypeScript (`tsc -b`), lint and production build passed. [Ruff, format checks and mypy passed](verification/stage4-1/static-checks.json). Controlled replays were repeated after their synthetic answers were made relevant to the rendered questions. Initial fixture and wording failures were repaired without relaxing provenance, depth or scoring guards.

No API, schema, migration, accounting architecture or UI redesign occurred; head remains `0016_agent_attempt_accounting`. Normal databases, existing reports and candidate data were untouched. Existing single API-process guidance remains; Stage 4's limited PostgreSQL ledger tests do not establish multi-process recovery. Source hashes verify assessment math remains unchanged.

**Stage 5 readiness:** engineering integration is ready for review; semantic quality acceptance remains conditional on independent Evaluator review, verified post-repair agent usefulness and hosted Report evidence under a separately authorized budget. Stop after Stage 4.1. No commit or push was made.
