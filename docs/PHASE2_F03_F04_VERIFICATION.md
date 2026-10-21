# Phase 2 — F03/F04 agent trust and grounding

Date: 13 October 2026. Scope: **only F03 and F04**, following the completed F01/F05 phase. This is a bounded application-validation repair, not certification of model accuracy or perfect semantic grounding.

## Preservation and implementation boundary

The current audit, Phase 1 verification, repository instructions, callers, contracts, tests and persistence paths were inspected. Git status contained the existing 44 tracked modified files and substantial untracked work. Existing developer changes were preserved.

No migrations, model IDs, provider configuration, authentication/ownership/consent rules, assessment formulas, difficulty policies, budgets, number of model roles or frontend styles changed. No hosted or paid inference ran. Tests use synthetic records, temporary SQLite databases and injected fake providers; the normal candidate database was not used or modified. No commit, push, deployment or Git reset occurred.

Installed Ecosystem Primer, FastAPI and Security Best Practices guidance was used. Systematic Debugging, Test-Driven Development and LangGraph Fundamentals were not installed under those names; work followed reproducing tests, minimal repairs and fresh verification without installing them or rewriting the graph. No tracing service or additional model-validation agent was added.

## 1. Exact root causes

### F03: lexical overlap was mistaken for supported facts

`_question_validation` accepted a project keyword and checked only capitalized unknown names. Lowercase `redis`, unsupported numeric accomplishments and an assertion combining legitimate FastAPI/PostgreSQL terms with invented facts passed. `validate_objective` checks the assessment topic/probe, not factual entailment: it cannot independently repair that omission.

Profile grounding and project replacement used source-token sets. Removing a negation or reordering source words could leave the same token set while changing the claim. Merely mentioning a technology in a negative or considered-alternative sentence could be mistaken for implementation.

The original assertion was:

> In Atlas, explain how your redis cache reduced latency by 90% across the component and data flow?

### F04: schema validity was mistaken for application trust

`ReportOutput` previously accepted an arbitrary narrative based only on length, and `ensure_report` marked any instance application-accepted. A narrative saying every skill was demonstrated and the candidate was ready for the entire role could therefore coexist with authoritative unassessed facts.

Criterion quotes/offsets were validated, but gap, misconception and contradiction strings had no independently verifiable references. They were copied to `follow_up_signals` and consumed by adaptation/reports. The separate F02 encryption defect made adding more free-form diagnostic persistence unsafe.

A further reference-path inspection found that conflict persistence selected the latest aggregate rather than the particular criterion cited by the diagnostic. Its first-criterion aggregate quote could be unrelated to the actual contradiction.

## 2. Changed files attributable to this phase

| File | Phase-specific change |
|---|---|
| `backend/app/agents/grounding.py` — new | Shared bounded alias, negation, ordered-excerpt, numeric-context, hypothetical-scope and accomplishment checks. |
| `backend/app/agents/contracts.py` | Optional diagnostic references and fact-linked report sections; legacy free text remains parseable but untrusted. |
| `backend/app/agents/services.py` | Explicit data-only prompts, extractive report contract, hypothetical framing and bounded prior-evidence input. |
| `backend/app/application/interviews.py` | Grounding admission, independent diagnostic validation, bounded earlier-evidence references, no free-form signal writes and no legacy-signal promotion to generation. |
| `backend/app/application/profiles.py` | Source-local ordered excerpts, positive technology support and `profile-v4-grounded` cache validation version. |
| `backend/app/resumes/projects.py` | Additional ordered-excerpt/positive-technology checks before accepting extracted project claims. |
| `backend/app/application/reports.py` | Complete fact-linked section acceptance, application-rendered labels, truthful fallback and no legacy free-string promotion into new report facts. F01 guard unchanged. |
| `backend/app/application/contradictions.py` | Persist the cited validated criterion pair, using existing encrypted conflict storage. |
| `tests/test_phase2_trust.py` — new | Adversarial and legitimate grounding, report, diagnostic, extraction, API fallback and persistence regressions. |
| `tests/test_objectives_revision.py` | Synthetic contradiction provider now supplies actual prior criterion references; its contradiction scenario seeds real prior evidence. Existing adaptive assertions retained. |
| `docs/PHASE2_F03_F04_VERIFICATION.md` — new | This verification record. |

The agent contracts are internal. Public API response schemas and frontend generated types did not change, so OpenAPI regeneration was not needed. The existing five-role LangGraph dispatch remains unchanged.

## 3. Behavior before and after

### F03 admission

- Known technical aliases are matched case-insensitively, including PostgreSQL/Postgres and Kubernetes/k8s. AWS does not imply every AWS service: Lambda, EC2 and S3 are distinct supported claims.
- Negative and considered-technology mentions are not implementation evidence. Profile facts must be ordered contiguous excerpts from valid cited sources, with conservative negation-context checks rather than token-set membership.
- Numeric claims need literal source support and compatible nearby measurement terms. The same `90%` for accuracy cannot authorize a `90%` latency reduction. Procedural counts such as “2 options” are not treated as project achievements.
- Unsupported concrete deployment, training, production, sole-contribution and outcome assertions are rejected even when the project name and legitimate tools occur elsewhere in the question.
- Explicit If/Suppose/Imagine scenarios can introduce an unconfirmed tool or changed constraint. An introductory conditional cannot launder a later “how did your … already …” assertion about actual work.
- Existing objective selection, novelty, rubric snapshots and bounded generation/fallback loops remain. Invalid wording still falls back without another validator LLM call.
- The live API regression proves the exact original Redis/90% assertion is never displayed and a validated standard fallback is returned.

### F04 evaluator diagnostics

- Valid criteria remain the scoring input; unsupported diagnostics cannot destroy them.
- Optional diagnostics reference a criterion, exact answer quote and bounds. Each item is checked independently. Gap/misconception hypotheses attached to a high-scoring criterion are discarded.
- Contradiction references additionally require an earlier criterion ID actually supplied in the bounded context, from the same session/competency, with the same criterion ID and a different turn. At most six earlier criterion references and 400 characters per quote are sent; the existing evaluation deadline/retry policy is unchanged.
- Free-form legacy gap, misconception and contradiction strings are discarded at the application boundary. A validated contradiction can still drive the existing resolution behavior through a static coded notice.
- Conflict persistence now links the exact cited earlier criterion and current criterion, not an unrelated aggregate quote. Conflict summaries continue using the existing encrypted field. Numeric mastery/uncertainty formulas and explicit grounded reconciliation requirements are unchanged.
- `follow_up_signals` receives only its existing numeric completeness metadata for new evaluations. Diagnostic quotes/text/reference payloads are not added to plaintext JSON. Legacy rows are not rewritten.
- Existing saved reports return unchanged. For newly finalized reports, old unreferenced strings are not promoted into gap/misconception explanations or strengths.

### F04 Report Agent

The application accepts **extractive fact-linked sections**, not arbitrary generated conclusions:

1. Every finalized competency must appear exactly once.
2. Each classification must exactly match the authoritative fact.
3. Explanations must exactly copy that area's application-computed assessment basis or next-practice objective.
4. Evidence indices must address real evidence summaries, without duplicates or out-of-range indices. Supported strength/gap/target classifications require evidence references.
5. The application renders names and labels. A separate free narrative is accepted only if it exactly matches that validated rendering; any extra role/hiring-readiness conclusion rejects the output.
6. Invalid, missing, duplicated, inconsistent or overlong output uses the existing deterministic narrative. Agent metadata distinguishes schema validity from application rejection with a safe failure code.

This intentionally sacrifices paraphrase freedom for a verifiable trust boundary. It does not rely on a keyword blacklist as proof that arbitrary prose is truthful. A supported-looking JSON object is insufficient.

## 4. Regression evidence and results

### Red reproductions

The initial new-test run produced **12 failures and 6 passes** before runtime fixes. It reproduced acceptance of the exact Redis/90% assertion, lowercase deployments, sole ownership/outcomes, unsupported metrics, a mixed conditional/past assertion, the fabricated all-skills narrative and unreferenced diagnostic persistence. It also reproduced rejection of legitimate hypothetical/negated Redis questions.

Intermediate full verification exposed two historical synthetic contradiction fixtures using unreferenced free strings. The fixtures were updated to provide actual earlier criterion evidence, rather than weakening the required resolution/adaptation assertions. Another profile test initially selected the one-word Projects heading, whose reversal was identical; it was corrected to use a genuinely multiword source span. A misplaced test tail was restored before final verification. Initial failed/intermediate runs are not substituted for the final results below.

### New coverage

All **50 new trust cases** pass. The suite covers:

- Original lowercase Redis/90% assertion; uppercase/mixed-case variants; k8s, unknown deployments, fabricated fine-tuning and sole ownership; legitimate keywords cannot mask invented claims.
- Confirmed FastAPI/PostgreSQL facts, Postgres aliases, explicit Redis/k8s hypotheticals, future improvement probes, negated alternatives and procedural counts.
- Accuracy-versus-latency metric contexts and negative technology forms, including “No Redis,” “Redis was not used” and “didn't deploy Redis.”
- Ordered/negated source claims, fabricated span IDs, profile filtering and provider-versus-service alias distinctions.
- Unassessed-area promotion to strength/gap; unknown competency IDs; invented explanations; missing, duplicate and fabricated evidence references; hidden/duplicated report areas; blanket readiness prose; valid extractive reports accepted once.
- Mixed valid/invalid diagnostic items, exact current quotes, invented earlier references, preserved criterion evidence and exact cited-pair conflict persistence.
- No new plaintext diagnostic storage; legacy strings ignored by new reports without rewriting the legacy rows; repeated report reads preserve ciphertext/facts.
- Instruction-like questions, injected explanations and candidate-controlled diagnostic strings rejected as authority.
- Actual synthetic project-session API admission/fallback, not just a direct validator call.

Existing full-suite coverage includes F01 progress integrity, unavailable evaluation, assessment mathematics/independence, objective/novelty rules, grounded conflict resolution, encryption, historical reports, revision, consent, privacy deletion/export and ownership.

### Final verification ledger

The final complete backend rerun passed on the last edited implementation. Earlier complete runs passed 195, 202 and 203 cases as additional regressions were added; those intermediate runs are not substituted for final verification.

| Check | Result |
|---|---|
| Final complete backend tests | **204 passed**, two existing dependency/deprecation warnings, **176.37 seconds**. |
| Ruff | Passed. |
| Ruff format check | Passed; final cleanup check reported 108 Python files already formatted. |
| mypy | Passed; 60 application source files. |
| Frontend tests | **46 passed**, 8 files, including all 11 F05 navigation regressions. |
| TypeScript | `npx tsc --noEmit` passed. |
| ESLint | `npm run lint` passed. |
| Production frontend build | Passed; public interfaces/frontend behavior unchanged. |
| Live hosted inference | **Not run**, by instruction. |
| PostgreSQL/Docker or new migrations | Not performed; outside this approval. |
| New browser run | Not needed for backend-only changes; frontend mocks/regressions were rerun. Phase 1 browser evidence remains separately documented. |

The final backend command was `.venv-checkpoint\Scripts\python.exe -m pytest --basetemp .phase2-verification/final-signed-off -p no:cacheprovider -q`. Create the disposable `.phase2-verification` parent before reproducing that exact command. No test drops or recreates the normal candidate database. Temporary test databases were removed after verification; regression sources and this report remain.

## 5. False-rejection and semantic limitations

- This is a finite alias/pattern validator, not a universal technology recognizer or entailment model. Unknown lowercase tools, unusual grammar, indirect causal assertions and novel phrasing may evade a lexical check. The passing fixtures do not establish perfect factual grounding.
- Capitalized proper-name checks can reject legitimate technical language. Profile paraphrases, cross-span rewrites, ambiguous negation, numerical unit conversions and abbreviated metrics may be conservatively rejected despite being valid. Local extraction and candidate correction remain available.
- Hypothetical scope is rules-based. Some legitimate complex conditional questions may fall back; adversarial language outside the tested patterns remains a risk. Explicit prompt-injection vocabulary used in a legitimate security discussion may also be rejected.
- Confirmed context is candidate-reported, not independently verified real-world project truth. Exact spans preserve provenance, not external factual accuracy.
- Exact quotes and references establish traceability, not that the evaluator's technical score or contradiction interpretation is correct. Those judgments remain model-proposed hypotheses and require a separately approved human/model-quality study.
- Report prose is deliberately extractive. Benign creative paraphrases are rejected. Provider support and practical acceptance rate for the stricter internal contracts are unverified because no live calls were authorized.
- No accuracy, skill-gap precision, semantic duplicate rate or quality-superiority metric is inferred from automated pass counts.

## 6. Explicitly deferred dependencies

### F02 — encrypted derived diagnostics

Detailed candidate-specific diagnostic explanations and their persistent structured reference payloads remain **deferred**. They must not be restored to plaintext `follow_up_signals`. This phase validates references transiently, preserves encrypted criterion evidence and uses existing encrypted conflict records, but does not introduce new storage or perform a legacy backfill. Existing plaintext legacy rows still require the separately approved F02/F07 migration work.

### F09 — immutable project revision per session

The selected project remains a mutable referenced row. Editing/reconfirming it can still change later context. The new guards validate against the confirmed context presented to them; they do not freeze that context or rewrite historical sessions. Session-specific encrypted project revisions remain **deferred to F09**.

Historical reports, including older unvalidated narratives, are not retroactively sanitized or rescored. Their immutability is preserved. Any remediation of historical user data needs separate approval.

## Phase boundary

The original F03/F04 failure paths are repaired within the bounded validation scope above. Dependent diagnostic storage, semantic/model-quality validation and project freezing are not claimed complete. No other audit phase is started.
