# Stage 5 — Evidence-driven learning foundation

19 October 2026. Stage 5 is implemented locally. **This is not a production assessment-quality release.** Stage 4.1 semantic-quality limitations remain open, and Stage 6 reassessment execution/automatic replanning has not begun.

## Architecture and evidence interpretation

The existing FastAPI/SQLAlchemy monolith now has a pure learning planner, a read-only evidence projection, a reviewed catalog and owner-scoped persistence services. [Changed-file/source inventory](verification/stage5/final-source-manifest.json) records this batch. No sixth agent, inference gateway, external tracing, vector store, new role or DSA was introduced. Ordinary generation makes zero model/network calls. Existing assessment selection, scoring, mastery, uncertainty, reports and agent accounting are unchanged; [source preservation checks](verification/stage5/preservation.json) verify the relevant prior-stage hashes.

The projection reads only the explicitly selected completed assessment. It preserves the saved report classification and joins accepted aggregate evidence to the recorded objective's topic. A topic is demonstrated only with the existing strong-evidence semantics and sufficient independent supporting families. Supported topic weakness additionally requires an improvement-needed report classification and independent reliable weak evidence for that topic. The conservative default weak-family threshold already used by reports is retained; no new mastery calculation occurs.

| Saved state | Learning interpretation |
|---|---|
| Strong evidence / meets target | Demonstrated only within attributable topic evidence |
| Improvement needed | Supported remediation only where independently attributable |
| Below-target estimate / insufficient evidence | Diagnosis; no confirmed deficit |
| Not assessed | Unknown |
| Unresolved contradiction | Clarification before concluding a deficit |
| Answered, evaluation unavailable | Diagnosis with explicit evaluation limitation |

Missing historical topic attribution remains unknown. Competency-wide conflicts are disclosed as such rather than assigned an invented topic cause. Resume keywords, introduced anchors, missing JD overlap and neutral priors do not establish weakness or knowledge. Different-role assessment evidence is not transferred. Existing unscored practice can suppress a duplicate application exercise but cannot satisfy a prerequisite or change ability.

## Catalog, graph and algorithm

`learning.2026-10-19.v1` extends the existing 24 competencies and 72 topics with **60 hard/soft edges**. Competency prerequisites use explicit entry-topic references; this is a reviewed pilot graph, not an exhaustive pedagogical dependency model. Shared concepts reuse the existing crosswalk without mastery transfer. Reference/kind/duplicate/cycle validation and stable topological traversal reject invalid catalogs. Recommendation explanations retain prerequisite paths.

The [resource inventory](verification/stage5/RESOURCE_CATALOG.md) contains **19 official free references**. AI/ML has 24/24 introductory topic mappings and 24 authored synthetic exercises. Backend has 2/24 mapped topics; DevOps has 1/24. These two roles are explicitly partial. Content mapping is implementation-authored editorial review, not independent curriculum certification. [Direct URL verification](verification/stage5/resource-verification.json) passed 19/19 pages; HTTP success does not certify educational quality. Metadata includes access, signup, difficulty, estimated reading slice, prerequisites, review status and verification time. Resource prerequisites are additional to topic-graph prerequisites.

Generation uses the confirmed **one-week, free-access** policy with a default 180 minutes and range 15–2,400. It builds diagnostic, preparation, remediation, application, advanced and future-verification bundles. Rank order is target importance, supported need, prerequisite-unlocking value, diagnostic information value, soft-prerequisite fit, reviewed quality and stable topic ID. It does not divide priority by duration, so short tasks do not automatically outrank coherent work.

Hard unknown prerequisites schedule diagnostics; dependent learning remains an unscheduled conditional preview. Known supported prerequisite needs can add ordered preparatory bundles. Shared preparation is deduplicated, complete bundles must fit, and omitted priorities remain explicit. Demonstrated foundations skip beginner reading. Planned reassessment reserves time but cannot execute or award ability in this stage. All durations are editorial estimates, not calibrated learning gains.

Selection is deterministic greedy constrained selection, **not a proof of globally optimal learning allocation**. [Ten example starting states](verification/stage5/example-plans.json) include no assessment/resume, no JD overlap, leakage misconception, insufficient deployment evidence, LoRA mention, contradiction, unavailable evaluation, known foundations and multiple gaps.

## API, persistence and compatibility

Additive head `0017_learning_plans` adds catalogs, plans, ordered encrypted actions and request-key records. Public additions:

- `GET /api/learning/catalog`: version and exact role coverage.
- `GET /api/learning/targets`: candidate-owned reviewed JD snapshots only.
- `POST /api/learning/plans`: role, optional finalized assessment and reviewed target references, weekly minutes and request key.
- `GET /api/learning/plans?limit=&offset=` and `GET /api/learning/plans/{id}`: immutable history and details.

Input fingerprints include evidence projection, report hash, target snapshot, relevant practice IDs, budget, catalog hash and policy version. Identical inputs reuse a saved plan; conflicting request-key reuse returns 409. Changing target/budget/catalog produces another version. Database uniqueness and a candidate-row transaction lock prevent duplicate plans and fence account deletion. First-use catalog insertion also handles uniqueness races. Indexed ownership lookups reject foreign-account references with 404. Sensitive snapshots/reasons/actions use context-bound encryption. Candidate export and deletion include learning records; finalized reports are never rewritten.

Saved plans serve as the deterministic result cache. Relevant input changes invalidate reuse through the fingerprint; there is no hidden candidate-wide evidence cache. Resource availability is checked only by the explicit maintenance command, which creates a distinct review-candidate version. Operators must review/promote that catalog version before changing recommendations; link checks never mutate old plans or silently alter production catalogs.

The compact Progress/Practice additions preserve navigation, existing evidence history, themes and unscored revision. Controls select evidence, role/JD target and weekly minutes. Ordered actions expose reasons, durations, free links, source-report links and expandable instructions/dependencies/limitations. The selector initially loads the latest 20 plan versions; older records remain available through the paginated API. Mobile form text remains usable at 16px. No fabricated readiness or learning-progress metric is displayed.

## Verification and benchmark results

All runs used disposable SQLite/PostgreSQL and synthetic evidence. Interpreter: repository `.venv-checkpoint/Scripts/python.exe`; commands ran from this repository, frontend commands from `frontend/`.

| Check | Actual outcome |
|---|---|
| Full backend regression | **329 passed**, two existing warnings, 140.59 s |
| Final focused learning suite | **24 passed**, 6.86 s; includes four later-added scope tests and final soft-prerequisite tie-break |
| Full frontend suite | **77 passed** in 16 files; changed-component checks repeated after presentation fixes |
| TypeScript, frontend lint/build | Passed |
| Ruff, format, mypy | Passed; 123 files checked for formatting, 84 application modules checked |
| Disposable PostgreSQL | Online upgrade from 0016, metadata comparison, eight concurrent requests collapsing to one candidate plan, separate-account plan passed |
| New-plan DB cost sample | 10 statements including user lookup; 17.439 ms in this disposable run, not an SLA |
| Isolated browser journeys | **14 checks passed** across Progress/Practice, light/dark, 1440×900, 1920×1080 and 390×844 |
| Resources | 19/19 direct public-page checks passed; no hosted inference |
| Assessment fixtures | Existing offline runner completed; [output](verification/stage5/assessment-regression.json) |

The full backend count predates the four additional focused cases; do not describe 333 tests as a freshly executed full run. [Backend log](verification/stage5/backend-release.txt), [final learning log](verification/stage5/learning-focused.txt), [PostgreSQL results](verification/stage5/postgresql.json), and [browser evidence](verification/stage5/browser/results.json) preserve actual outcomes.

Initial failures were repaired: timestamp normalization after SQLite reload; explicit SQL types on migration foreign keys; screenshot path decoding; mobile selector overflow. Sandbox-denied temporary-directory/network requests were rerun with approval. The first full-chain offline migration command stopped intentionally at historical migration 0012's online encrypted-backfill gate; that safeguard was preserved. The [Stage 5-only PostgreSQL SQL range](verification/stage5/stage5-postgresql.sql) and actual disposable online upgrade passed. Do not use the partial full-chain SQL artifact as a deployable migration script.

Two bounded visual passes inspected actual rendered screens. [First review](verification/stage5/browser/review1.json) identified mobile overflow and repeated detail; corrected captures confirm no horizontal overflow. These are implementation reviews, not independent accessibility certification. [Desktop](verification/stage5/browser/progress-dark-1440.png) and [mobile](verification/stage5/browser/practice-light-390.png) captures show the final UI.

The [90 comparisons](verification/stage5/benchmark.json) use ten authored synthetic states and three budgets, with identical inputs across policies. Aggregate counts across each policy's 30 runs:

| Metric | Static roadmap | Verified-gap only | Prerequisite-aware |
|---|---:|---:|---:|
| Prerequisite violations | 144 | 2 | **0** |
| Unsupported weakness reasons | 0 | 0 | 0 |
| Unnecessary beginner tasks | 20 | 0 | 0 |
| Missing supported priorities | 55 | 52 | **68** |
| Budget feasible / deterministic runs | 30/30 | 30/30 | 30/30 |

Priority coverage regresses: complete bundles and prerequisite diagnosis consume more time than isolated baseline readings. These baselines do not contain the same full exercise/verification sequence, so raw topic coverage is not interchangeable with completed learning. Distinct-topic coverage includes diagnostics and is not ability. Runtime/diversity/resource metrics are in [benchmark summary](verification/stage5/benchmark-summary.json); the pure planner makes zero DB queries. No human learning gains, independent expert ratings or personalized assessment accuracy were measured.

## Limits and stopping point

The AI/ML pilot is introductory resource coverage, not comprehensive role proficiency. Graph/selection policy and time estimates need external pedagogical review. Hosted notebooks may require accounts or computing resources even when linked reading is free; no model or training dependency was installed. Resource health can change after verification. Old historical reports may lack topic-level evidence and therefore produce diagnostic-heavy plans. The greedy planner may omit important work and does not optimize actual learning gains.

Stage 4.1 Evaluator scoring review, Profile attribution, Planner contribution, hosted Report reliability, provider quotas and broader human-reviewed interview quality remain unresolved. Controlled accepted evidence validates learning integration only. Keep existing single-process operational guidance; this stage does not certify production worker recovery.

Engineering foundations are available for separately approved Stage 6 design. Automatic reassessment/replanning is not implemented. No normal candidate database was accessed or migrated, no new hosted requests were made, and no commit/push/reset occurred. **Stop after Stage 5.**
