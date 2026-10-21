# Checkpoint 5 — Resume, measurement, and production-hardening record

Date: 5 October 2026. Scope: the existing EndSemester checkout, not another repository.

This checkpoint implements and verifies the core resume workspace, evidence-measurement extension, and bounded provider/operation repairs. **It is not a claim of production readiness or complete implementation of every requested production requirement.** The requirement table and Section 20 identify remaining work. No later checkpoint, video, hiring decisions, or fine-tuning was added. Existing uncommitted work was preserved; no commit or push was performed.

## 1. Resume extraction architecture

The runtime path is:

```text
owned PDF/DOCX upload
  -> size, extension, MIME, signature, and document validation
  -> native extraction in a thread pool
  -> email/phone redaction and source blocks
  -> encrypted extraction payload and candidate text review
  -> immutable confirmed resume version and redacted-text spans
  -> section-aware structured resume + grounded cached Profile extraction
  -> separate Skills and Projects review
  -> objective selection -> validated question -> exact answer evidence
```

`backend/app/resumes/service.py` owns file parsing. `structured.py` owns deterministic sections and literal technology normalization. `projects.py` owns project candidates and confirmed project records. `application/profiles.py` validates hosted Profile output and caches it. Hosted calls receive confirmed redacted text and valid span IDs, never the original document bytes.

Limits: 8 MB input, 30 PDF pages, 32 MB uncompressed DOCX ZIP contents, 1,000 extracted lines, 100,000 extracted characters, and 4,000 characters per line. Oversized/ambiguous failure paths return actionable errors rather than storing a silently truncated resume. Parsing is off the async event loop, but not sandboxed in a killable process; these bounds do not prove protection against every adversarial parser workload.

## 2. Exact parsers used

- PDF: `pypdf` 5.x, `page.extract_text(extraction_mode="layout")`. Page and line provenance is retained. A constrained recovery rule splits columns when recognized aligned section headings identify a boundary; arbitrary two-column layouts are not reliably reconstructed.
- DOCX: `python-docx` 1.x, ordered `iter_inner_content()` paragraphs/tables. Table text is extracted in document order, with merged-cell deduplication and paragraph/hyperlink text. Table rows retain source kind.
- No generic regex-only PDF parser, external document service, or paid resume parser was introduced.

The source hash fingerprints uploaded bytes. Confirmed span offsets refer to the candidate-confirmed **redacted text**, not the original binary. Changed text does not retain invented page coordinates. Bounding boxes, font-based hierarchy, and arbitrary visual layout reconstruction are not implemented.

## 3. OCR behavior

OCR is not implemented. Image-only PDFs fail with `OCR_REQUIRED` / `TEXT_NOT_EXTRACTABLE`; encrypted PDFs fail with `PASSWORD_PROTECTED`. Normal text PDFs do not require an OCR dependency. A scanned PDF is tested as an explicit rejection, not counted as a successful extraction fixture. No OCR accuracy is claimed.

## 4. Structured resume schema

`CandidateResume` (`resume.v1`) contains source version, review revision, parser, source blocks, section-to-block IDs, items, and warnings. Supported sections are Summary, Experience, Projects, Skills, Education, Certifications, Achievements, Publications, and Other.

Each `ResumeItem` contains identity, displayed name, raw text, normalized name, optional canonical ID, category, source type, source spans, explicit-skill/project-derived flags, extraction confidence, and candidate confirmation. Unmapped literal list entries such as Kotlin or Spring Boot are retained with no invented canonical ID. Extraction confidence is not mastery or a calibrated accuracy probability.

Project payloads add duration, claimed contributions, architecture components, methods/models, evaluation metrics, datasets, deployment details, outcomes, links, and source type to the existing confirmed-project contract. The local parser populates only supported information; several fields remain empty when unknown. Experience and education are currently source-linked line items, not complete employer/title/date or institution/degree/date entities.

## 5. Skills vs projects behavior

Explicit Skills-section entries and technologies inside a project are separate signals. An inline `Technologies:` / `Tools:` / `Stack:` label within Projects is not promoted into a global Skills section. Alias-only duplicates normalize to one skill. One technology can legitimately carry both explicit and project-derived flags, with all relevant source IDs.

Project technology mentions indicate exposure only. They do not establish candidate ownership, mastery, or an assessment result. Contribution text is not inferred from the mere presence of a technology name. Employment and education section headings terminate project extraction, preventing automatic internship-to-personal-project merging.

Profile/project grounding now requires valid cited spans and support for claim tokens, rather than accepting one common long word. This deliberately conservative rule may reject legitimate paraphrases. It is not general semantic fact verification.

## 6. Candidate confirmation workflow

The original text correction and immutable confirmation workflow remains. After confirmation, the Resume workspace has Overview, Skills, Projects, Experience, Education, and Original Resume tabs. Original Resume shows extracted redacted text, not the binary document.

Authenticated `GET /api/resumes/{id}/structure` loads the owned version; `PATCH` saves a review against its version/revision. Skills can be edited, confirmed, removed, or added. New/edited facts are labelled `USER_CONFIRMED_ADDITION`; the client cannot rewrite original provenance, categories, extraction confidence, or source flags. Known canonical IDs are derived server-side. Unknown additions remain literal and unmapped. Concurrent updates use a ciphertext compare-and-swap and return 409 instead of overwriting another review. Skill drafts survive refresh in session storage scoped to resume/version/revision and are preserved after failed saves.

Existing project cards can be edited and reconfirmed; hosted re-scan remains available. Confirmed projects are not automatically replaced. Project edit drafts are preserved on request failure, but do not yet survive page refresh. Manual project creation/deletion/merging and an explicit generic item-merge action are not implemented.

Once structured review has been saved, familiarity uses confirmed review items. Original confirmed text still grounds the Profile cache. Compatibility preserves the original text-confirmation prerequisite; there is not yet a new mandatory backend gate requiring every structured item to be reviewed before all interviews. Project interviews still require one owned confirmed project.

## 7. Extraction benchmark results

Command: `PYTHONPATH=backend python -m app.evals.resume_quality`.

Nine version-controlled synthetic fixtures are defined in `backend/app/evals/fixtures/resume_quality.json`: one column, aligned two-column PDF, DOCX table skills, bullet projects, project-only technologies, internship/tool overlap, no explicit Skills section, poor-spacing PDF, and DOCX aliases. The runner generates native PDF/DOCX bytes, invokes actual parsing and project extraction, and uses an isolated in-memory database. No private resume is included.

| Metric | Observed result | Interpretation |
| --- | ---: | --- |
| Expected-section recall | 1.00 | Not section precision or a real-world accuracy study |
| Explicit skill precision / recall | 1.00 / 1.00 | Labelled synthetic entries only |
| Project technology precision / recall | 1.00 / 1.00 | Labelled synthetic aliases only |
| Exact project count | 9/9 | Matches the expected counts |
| Project title-set accuracy | 9/9 | Matches expected title sets |
| Unsupported known technology count | 0 | Limited alias-grounding check, not all-fact hallucination rate |

The suite found and drove fixes for a false project title from a metric line and a whitespace-separated skills regression. Perfect scores on nine developer-designed fixtures do not establish production extraction quality. Unknown technologies are separately unit-tested. Real-world layouts, OCR, and human annotation remain unverified.

## 8. Measurement-space equations

`backend/app/assessment/measurement.py` defines `measurement.v1` and `measurement-policy.v1`. The basis is the ordered set of actual session competency/dimension IDs, preserving role and role-free project separation.

For nonnegative finite capability weights `v`, normalize with:

```text
v_hat[k] = v[k] / sqrt(sum(v[j]^2))
R(v, H) = max(dot(v_hat, h_hat) for h in observed history H), default 0
G(v) = sum(v_hat[k] * importance[k] * uncertainty[k] * (1 - coverage[k]))
```

Invalid negative/nonfinite weights are rejected; a zero vector becomes empty. Current generated objectives persist a **primary-only unit vector**. This is an explicit limitation: the engine supports sparse vectors, but there is no claim that every question has independently validated multi-competency capability.

An asked question's capability is not answer evidence. Only a validated aggregate with a positive exact criterion span for the same turn/competency contributes an observed direction. A secondary capability without its own supported criterion contributes nothing. The previous generic copying of one evaluation score into secondary competency states was removed.

## 9. Coverage equation

For an evidence item, demonstrated depth is turn difficulty only when aggregate score is at least 0.70 and reliability at least 0.65; otherwise depth is zero. Reliability and score come from application-validated evaluator output.

```text
strength[k, family] = max(v_hat[k] * reliability * (0.5 + 0.5 * demonstrated_depth))
coverage[k] = 1 - exp(-sum(strength[k, family] over independent families))
```

The maximum per novelty family prevents repeated evidence from accumulating coverage. Coverage below 0.50 is labelled an unobserved direction in research output, not a weakness. Coverage is separate from the existing mastery/uncertainty formulas and does not directly assign a candidate score. Criterion spans are validated upstream against exact answer quotes; the measurement function checks the stored supported-pair relation rather than invoking an LLM again.

## 10. Question utility equation

Selection first applies existing completion, novelty, demonstrated prerequisite, preferred follow-up, and eligible objective constraints. The optimized objective selector then uses:

```text
need(topic) = importance * uncertainty / (1 + current-session topic count)
base_utility = group_share * need / max(group_remaining_need, 0.001)
utility = base_utility * (1 + 0.20 * G - 0.05 * R) * (1 + planner_bonus)
```

Planner bonus is at most 0.05, based on validated blueprint order. It cannot undo prerequisite exclusions or choose a question itself. Fixed and documented heuristic policies retain their existing base behavior. Saved audits include evidence need, group shares, measurement gain/redundancy, Planner bonus, and importance/uncertainty/difficulty/familiarity snapshots. Snapshot fields are not additional hidden utility terms.

The 0.20 and 0.05 measurement weights are versioned engineering hypotheses, not empirically calibrated optima. Existing budgets and evidence-based stopping remain authoritative; matrix rank does not stop or score interviews.

## 11. Effective-rank implementation

Observed supported vectors form rows of `A`, with session basis IDs as columns. Optional NumPy SVD computes singular values. Numerical rank counts singular values above `max(rows, columns) * largest_singular_value * machine_epsilon`. For positive retained singular values:

```text
p[i] = singular_value[i] / sum(singular_values)
effective_rank = exp(-sum(p[i] * log(p[i])))
```

Empty observed history yields zero rank. If NumPy is not installed, research rank fields are null while standard-library coverage still works. Install `.[research]` for SVD. Runtime next-question selection uses `compute_svd=False`; SVD is reserved for final/report/research calculations. Effective rank describes measurement diversity, not candidate capability or a readiness score.

## 12. 70/30 interaction

For role/Combined sessions, remaining mentioned and unmentioned topic needs are counted once per topic, not once per available scenario. Group shares are normalized from `0.7 * mentioned_need` and `0.3 * unmentioned_need`. Empty groups allocate to the other group. This is a dynamic preference, not an exact quota of seven questions out of ten. Contradictions, follow-ups, and necessary prerequisite checks constrain selection first. Role-free project dimensions do not use the role familiarity split.

Measurement terms multiply the surviving objective utility; they do not replace the 70/30 allocation. Resume mentions only initialize familiarity/relevance. Neither structured skill extraction nor hosted Profile output raises mastery.

### Controlled A/B measurement benchmark

`python -m app.evals.measurement_benchmark` runs six offline simulations: strong (0.9), partial (0.6), and limited (0.3) scripted evidence for each strategy, reliability 0.9, the same eight Backend competencies, the same objective space, and a 12-question budget. These are not live-model or human-quality results.

| Metric | Existing objective selector A | Measurement-aware B |
| --- | ---: | ---: |
| Questions, each fixture | 12 | 12 |
| Competencies with evidence | 7/8 | 8/8 |
| Mean remaining uncertainty | 0.479406 | 0.440172 |
| Mean directional redundancy | 0.416667 | 0.333333 |
| Independent evidence items | 12 | 12 |
| Matrix rank | 7 | 8 |
| Effective rank | 6.780703 | 7.811436 |
| Mean measurement coverage, strong | 0.534999 | 0.574888 |
| Mean measurement coverage, partial/limited | 0.440555 | 0.467435 |
| Estimated time | 2,160 seconds | 2,160 seconds |
| Stopping reason | question_budget | question_budget |

B broadened coverage on these fixtures. The unchanged uncertainty behavior across score fixtures follows identical reliability/independence updates; it is not evidence that answer quality does not affect mastery. Estimated time is not observed provider latency. This comparison does not prove generalized superiority, fewer questions, or calibrated scoring accuracy.

## 13. Performance optimizations

- Native parsing runs in a thread pool rather than blocking the async event loop.
- A locked shared adapter reuses an HTTP connection pool (eight connections/keepalive slots).
- Validated profiles use the existing cache with the bumped `profile-v3` contract; unchanged confirmed context reuses the result. Fallback cache entries expire after 60 seconds.
- Planner runs once initially and its bounded order is now consumed. Per-answer adaptation does not add another Planner call.
- Question generation makes one normal wording attempt; no three-way speculative branches or unused question prefetch were added.
- Minimum selected confirmed claims are bounded to five; role/project/evidence/history contracts retain their context bounds.
- Measurement evidence support is indexed once, avoiding a repeated all-evidence scan for every aggregate; SVD is skipped during selection.
- Provider retries share one elapsed deadline, rather than multiplying timeout periods. Failed routes are temporarily suppressed.

No large-history load test, SQL query-count baseline, PostgreSQL query-plan study, or broad N+1 optimization was performed. Candidate-wide novelty checks still require historical question information.

## 14. Model call behavior

The five logical agents remain Profile, Planner, Interviewer, Evaluator, and Report. Profile sees only confirmed redacted resume context. Planner proposes a bounded blueprint. Interviewer generates fresh wording for the approved objective. Evaluator supplies criterion scores/exact spans; application validation controls state updates. Report receives finalized facts and cannot change classifications.

Development configuration remains Qwen `qwen/qwen3.8-27b:free` for Profile/Interviewer/Report and Dots `dots-studio/dots-3-note-preview:free` for Planner/Evaluator. No user secret is included here, in fixtures, or in generated frontend contracts.

Generation/Profile/Planner deadline: 10 seconds; Evaluator: 15 seconds; Report: 30 seconds. At most one corrective/transient retry fits inside that original deadline. HTTP 429/500/502/503/504 retries use short jitter. Exhausted transient failures suppress the same configured route for 30 seconds; application validation fallback remains separate from transport success. Suppression keys are hashes, not logged credentials.

### Explicit free-provider synthetic run

An opt-in synthetic authenticated run used the configured free key, not private candidate content. Profile succeeded (6,798 ms) and its cached session lookup made zero requests; Planner succeeded (1,903 ms). The first Interviewer question was dynamic (619 ms). A subsequent Interviewer request returned HTTP 429 after two bounded attempts (811 ms); later wording/report calls were suppressed and used fallback. Evaluator calls took 5,129 / 4,539 / 4,802 ms; one schema-valid result failed downstream evidence validation and was not applied.

Session-stage metadata recorded five transport successes, five schema-valid calls, four application-accepted calls, five application fallbacks, nine metadata records, and seven actual HTTP requests. These stages must not be confused. The subsequent instrumentation fix computes application fallback rate from `fallback_used`, not merely the transport outcome. The five-of-nine count is the observed application-fallback count; no second live run is claimed after that correction.

Observed operation elapsed times: start 2,603 ms; answer submissions 6,149 / 4,638 / 4,896 ms; finish 265 ms. Session model-latency p50 was 3,221 ms and p95 5,047.25 ms; these exclude resume-stage Profile and are a tiny single-run sample. Seven competencies remained not assessed and one had insufficient evidence. No validated gap or candidate score was invented from failed evaluation.

The provider's key endpoint was reachable and still reported remaining allowance, while inference returned 429. A fresh key or remaining allowance therefore does not establish free-model route availability. This run proves recovery and some actual model outputs, not uninterrupted dynamic generation or evaluator accuracy.

## 15. Provider abstraction

Existing `AgentAdapter.invoke()` and typed `InvocationResult` remain the boundary; fake transports support fully offline tests. Results now include safe HTTP status plus request/token/latency metadata. Persisted call records separately indicate schema validity, downstream acceptance, and fallback use. Cache hits have zero request count.

Model IDs and provider URL remain backend settings. Development/test reject paid IDs. Production permits paid IDs only with explicit `INTERVIEWFORGE_ALLOW_PAID_MODELS=true`, production environment, and valid non-default secrets. HTTPS URLs containing credentials/query strings are rejected. Pydantic configuration errors hide input values so keys are not printed in validation errors.

No paid inference ran. No additional vendor SDK, hosted production provider integration, or benchmark of paid models was added. Local capability metadata does not certify an arbitrary production model's strict-schema support; production endpoint validation remains required.

## 16. Production hardening

Durable operation rows now reserve a 120-second lease even while queued. Workers atomically claim a preparing operation, assign an owner, renew every ten seconds, and fence commits against owner and unexpired lease. Heartbeats cannot resurrect expired leases. Startup recovery preserves another live worker's lease; polling can mark expired work failed and expose explicit safe retry. Answers remain encrypted and committed before evaluation, and failed processing does not discard drafts or punish mastery.

Operation creation locks the user row on PostgreSQL and retains the unique active-session operation/idempotency constraints. Late commits after lease loss/deletion are rejected. SQLite compare-and-swap review concurrency was exercised with two simultaneous requests. SQLite timezone bulk-update predicates use database/fetch synchronization, preventing naive/aware datetime evaluation errors.

ASR holds a session operation slot and stops the candidate clock during transcription; concurrent answer submission is rejected while transcription is processing. Audio is not persisted. Actual cached `base.en` CPU transcription of a 5.034-second synthetic spoken sentence took 2,448 ms (real-time factor 0.486), producing an editable transcript. No speech-accuracy dataset, voice scoring, or audio-based candidate inference was used. Default `small.en` was not available in the cache for this test.

`/readiness` distinguishes application/database readiness from optional provider and ASR configuration. Provider/ASR availability is explicitly unverified rather than inferred from a key/dependency. Database failure yields `ready=false` in the JSON response; a readiness-specific HTTP 503 policy is not implemented.

Privacy export/deletion includes structured resume data and existing revision/assessment data. New resume extraction/structure and report facts are context-bound encrypted. Existing generic encrypted turn/profile/project columns were not all migrated to contextual ciphertext. Existing redaction is email/phone regex-based, not comprehensive name/address/government-ID NER. Endpoint rate limiting, a comprehensive log-redaction filter, per-request correlation IDs, production key rotation, backup/restore drills, and a security audit remain outstanding. These limitations prevent a production-ready claim.

## 17. DB changes/migrations

Additive Alembic head: `0010_resume_measurement`, parent `0009_phase3_targeting`.

- `resumes.encrypted_extraction` stores encrypted parser/provenance payload.
- `resume_versions.encrypted_structure` stores encrypted reviewed structured data.
- `assessment_reports.encrypted_facts` stores context-bound immutable report facts. Online upgrade encrypts historical `facts` and clears the plaintext JSON column; downgrade restores the same JSON facts before dropping the encrypted column.
- `interview_operations.lease_owner` / `lease_expires_at` support fenced execution/recovery.
- `agent_calls.http_status`, `schema_valid`, `application_accepted`, `fallback_used` distinguish stages. Historical metadata remains nullable, not invented.

Question measurement vectors reuse immutable objective JSON; no duplicate transcript or independent aggregate-snapshot store was added. Completed facts include measurement diagnostics; candidate live responses do not.

Fresh SQLite, historical 0006-to-head preservation, and 0009 report upgrade/downgrade/re-upgrade tests passed. PostgreSQL offline SQL generation passed, but actual PostgreSQL execution was blocked by the unavailable Docker engine. SQLite offline `--sql` fails at the pre-existing 0006 batch-reflection migration; it is not represented as a successful command.

**Deployment:** back up the database and encryption key, then perform an **online** Alembic upgrade with the existing key before starting the changed backend. Offline SQL generation alone does not perform the Python report-fact encryption backfill. The normal local candidate database was not reset, dropped, or upgraded in this turn. Validation used isolated databases only.

## 18. Tests added and file inventory

`tests/test_phase5.py` contributes 32 collected cases, including nine native fixtures, unknown literal skills, invalid/empty/scanned/encrypted/over-complex files, total text/item bounds, repeated-skill provenance round-trip, ownership/source tampering/stale review revisions, simultaneous review saves, criterion-supported independent coverage, vectors/rank, provider 429/503 bounded suppression, production configuration/secret handling, historical report encryption migration round-trip, ciphertext context mismatch, lease fencing/recovery, and ASR clock/concurrency handling.

Frontend additions: four `ResumeWorkspace` tests (separate tabs, confirmation/source-safe save, failed-save draft preservation, additions) and two completed-only `AssessmentCoverage` tests. Existing objective/adaptation, fake agents, privacy, reports, revision, operations, voice, and targeting tests were retained. An existing historical migration test's expected head was updated to 0010.

New checkpoint files:

```text
backend/app/resumes/structured.py
backend/app/assessment/measurement.py
backend/app/infrastructure/leases.py
backend/app/evals/resume_quality.py
backend/app/evals/measurement_benchmark.py
backend/app/evals/fixtures/resume_quality.json
migrations/versions/0010_resume_measurement.py
tests/test_phase5.py
frontend/src/ResumeWorkspace.tsx
frontend/src/ResumeWorkspace.test.tsx
frontend/src/AssessmentCoverage.tsx
frontend/src/AssessmentCoverage.test.tsx
docs/CHECKPOINT_5_RESUME_MEASUREMENT_PRODUCTION.md
```

Related runtime files changed: resume service/projects, API routes/schemas, sessions/interviews/reports/privacy/profiles/operations/transcription/research, objective selector, agent provider/adapter, configuration/main, infrastructure models/crypto, frontend App/styles/generated contract, `.env.example`, `pyproject.toml`, README, and repository release notes. Some related files already contained uncommitted earlier-checkpoint work; their entire diff must not be attributed to this checkpoint. No files were deleted or moved.

## 19. Actual verification results

Final verification used the repository `.venv-checkpoint` Python and the frontend's declared scripts. Backend tests create temporary databases; frontend scripts required the available runtime permissions. No candidate data was used as a fixture.

| Command/check | Actual result |
| --- | --- |
| `python -m pytest -q -p no:cacheprovider` | 126 passed, 49.53 seconds; two existing dependency/deprecation warnings |
| `python -m ruff check .` | Passed |
| `python -m ruff format --check .` | Passed; 94 files already formatted |
| `python -m mypy` | Passed; 56 source files |
| `npm run types:generate` | Passed; 39 OpenAPI schema types |
| `npx tsc --noEmit -p tsconfig.app.json` | Passed; checks the actual app project |
| `npm run lint` | Passed |
| `npm test` | 34 passed in seven files |
| `npm run build` | Passed; JS 201.14 kB / 62.34 kB gzip, CSS 26.90 kB / 6.53 kB gzip |
| `python -m app.evals.resume_quality` | Nine fixture results in Section 7 |
| `python -m app.evals.measurement_benchmark` | Six controlled A/B runs in Section 12 |
| `python -m app.evals.runner` | Completed; existing adaptive 5/5, grounding 8/8, fallback 18/18, independence 3/3 and policy fixture output |
| PostgreSQL `alembic upgrade head --sql` | Passed through 0010 using a nonconnecting validation URL |
| Fresh/historical SQLite migrations | Passed in isolated validation environments/tests |
| `python -m app.evals.live_synthetic` | Completed authenticated offline flow, three answers, finish/report/study/export/deletion |
| Explicit `--live` synthetic free-provider run | Completed with one dynamic question, later HTTP 429/fallback; limitations in Section 14 |
| Real local CPU ASR | Completed with cached base.en; Section 16 |
| Actual PostgreSQL / Docker Compose | Externally blocked: Docker Desktop Linux engine pipe unavailable |

One post-change offline synthetic run measured start 269 ms, answers 282 / 288 / 276 ms, finish 277 ms. All four question states were standard fallback and all eight competency outcomes were not assessed, because no hosted evaluator was invoked. These are non-punitive recovery checks, not positive scoring-quality results. The runner's 250 ms polling interval influences these observed times; a later bounds-only regression run also completed successfully.

Browser acceptance used an isolated localhost preview, synthetic account/resume, blank provider key, and migrated temporary SQLite—not the user's running candidate database. Overview, Skills, Projects, Experience, Original Resume, setup, live answer submission, and completed report were inspected. The initial giant confirmed-text area and mobile overflow were found and corrected. At a 390 px mobile viewport, document scroll width was 390 px; the temporary viewport was reset. Completed report coverage was verified after refreshing into the completed session. A native Finish confirmation temporarily stalled browser automation; completion was verified through the API and then the report UI, rather than claiming that initial click worked. Full keyboard-only traversal and every loading/error visual variant were not exercised.

### Requirement evidence matrix

`VERIFIED` means the stated bounded behavior has direct evidence; it never implies full production validation. `PARTIAL` means a required portion remains missing or inadequately verified. `NOT VERIFIED` indicates no adequate verification/implementation. `EXTERNALLY BLOCKED` names the unavailable external prerequisite.

| Requirement | Code evidence | Test evidence | Runtime evidence | Status |
| --- | --- | --- | --- | --- |
| Bounded native PDF/DOCX ingestion | resumes/service.py | invalid/scanned/encrypted/complex + nine fixtures | Actual native fixture runner | VERIFIED |
| Source spans after redaction | service.py, structured.py, routes.py | Offset equality, provenance tamper rejection | Synthetic upload/confirm/workspace | VERIFIED |
| Arbitrary multi-column/bounding-box extraction | Limited heading rule only | One constrained column fixture | No realistic layout corpus | PARTIAL |
| OCR | Explicit rejection only | Scanned PDF rejection | No OCR engine | NOT VERIFIED |
| Separate explicit skills/project tools | structured.py, projects.py | Nine labelled fixtures + unmapped skills | Separate Skills/Projects tabs | VERIFIED |
| Full structured project/experience entities | Optional project fields, line-based experience | Grounding and fixture coverage only | Unknown fields remain unknown | PARTIAL |
| Grounded hosted project extraction | profiles.py, projects.py | Existing fake-grounding tests | Profile accepted in synthetic live run | VERIFIED |
| Manual edit/add/remove/merge + all-item pre-interview review | Skills CRUD, project edit/confirm | Revision/ownership/concurrency tested | Skills review inspected; no general merge/gate | PARTIAL |
| Profile caching, no mastery from mentions | profiles.py, sessions.py | Existing profile/cache/objective tests | Profile cache hit with zero requests | VERIFIED |
| Planner result consumed, bounded authority | objectives.py, interviews.py | Existing fake Planner/adaptive tests | Initial Planner success; persisted-order path | VERIFIED |
| Multi-competency measurement vectors with distinct criteria | Sparse helpers, primary-only objective vectors | Secondary-without-evidence contributes zero | No general multi-dimensional rubric generation | PARTIAL |
| Independent evidence coverage and non-score interpretation | measurement.py, AssessmentCoverage.tsx | Family max, zero unsupported secondary, display tests | Benchmark and completed report | VERIFIED |
| SVD effective rank | measurement.py, optional research dependency | Empty/vector support checks | Actual six-run SVD results | VERIFIED |
| Preserve adaptive prerequisites/70-30/budgets | objectives.py + unchanged state rules | Existing objective tests + final regression suite | Offline A/B uses same objective space | VERIFIED |
| Pooled bounded calls/short transient suppression | openrouter.py, provider.py | 429/503 fake transports, existing deadline tests | Real 429 recovered within bounded attempts | VERIFIED |
| No speculative branches/minimal stage calls | Profile cache + one Planner + one wording attempt | Existing operation/fake call-count tests | Live stage counts and cache metadata | VERIFIED |
| Durable lease fencing and recovery | operations.py, leases.py, 0010 | SQLite fencing/expiry/idempotency tests | Isolated async start/answer/finish run | VERIFIED |
| Multi-process PostgreSQL/restart safety under load | Row locking and leases implemented | No real multi-process PostgreSQL test | Docker engine unavailable | EXTERNALLY BLOCKED |
| ASR processing excluded from answer time | transcription.py | Concurrent answer denied; clock stopped | Actual base.en synthetic transcription | VERIFIED |
| Production-configurable model IDs, no paid calls | config.py, adapter interface | Development rejection/explicit production acceptance | Free-only synthetic run; no paid invocation | VERIFIED |
| Accurate call outcome/usage/latency stages | models.py, research.py, services | Provider and agent regression tests | Success vs schema vs acceptance distinguished | VERIFIED |
| Request/operation correlation and complete operational metrics | Per-call metadata only | No complete correlation test | ASR timing browser-only; usage can be unknown | PARTIAL |
| New sensitive resume/report data context encryption | crypto.py, models.py, routes.py | Context mismatch/migration/plaintext absence | Privacy export/report synthetic checks | VERIFIED |
| Comprehensive encryption/logging/rate limits | Legacy fields + partial redaction retained | Existing ownership/privacy tests | No rate limiter/security audit | PARTIAL |
| Database readiness distinct from provider configuration | main.py, openrouter.py | Existing API suite | Synthetic API boot; availability marked unverified | PARTIAL |
| Fresh and historical migrations | 0010 + historical loaders | SQLite online preservation/round-trip tests | Fresh temporary preview startup | VERIFIED |
| Actual PostgreSQL migration/Compose startup | DDL SQL generated | No actual engine execution | Docker Desktop pipe unavailable | EXTERNALLY BLOCKED |
| Compact workspace and responsive UI | ResumeWorkspace/App/styles | Six additional frontend cases | Desktop/mobile/report inspection | VERIFIED |
| Complete keyboard/loading/error acceptance | Focus styles + existing recovery controls | Some frontend states tested | Not every route/state keyboard-tested | PARTIAL |
| Synthetic extraction and selector comparisons | evals runners + fixtures | Repeatable offline suite | Actual results above | VERIFIED |
| Human-reviewed extraction/evaluator accuracy | No labelled human study added | None | No fabricated ratings | NOT VERIFIED |

## 20. Remaining limitations and next required work

This checkpoint stops here, without starting another feature phase. Before production activation, finish or explicitly waive:

1. General visual-layout/OCR extraction, richer structured experience/education/project fields, larger independently labelled resumes, and real unsupported-fact measurement.
2. Manual project add/remove/merge and generic review merge; refresh-safe project edit drafts; a version-compatible all-item review gate; immutable selected-project snapshots if projects are edited during an active session.
3. Fully criterion-backed multi-competency measurement vectors and a calibrated gain/redundancy policy. Primary-only vectors and six scripted fixtures cannot establish measurement quality or optimality.
4. Actual PostgreSQL migrations, multi-process lease/failure/restart testing, Docker startup, load/query-plan tests, and database backup/recovery drills. Keep a single API process until those concurrency checks are performed.
5. Comprehensive request correlation, operational rate limiting, structured log redaction, broader PII protection, context-bound migration for remaining sensitive columns, and production security review.
6. Explicit provider capability verification for any new production model. The free-provider synthetic run encountered HTTP 429 and application-invalid evaluation; fallback safety does not prove consistently available dynamic generation or accurate evaluation.
7. Human-reviewed question/evidence/scoring validation. Missing evidence must remain missing evidence; neither unanswered coverage nor model failure may be called candidate weakness.
8. Full keyboard-only and visual recovery acceptance. The existing UI consent gate still restricts starting an interview without hosted consent even though the backend supports offline fallbacks; this pre-existing behavior was preserved rather than silently changed.

No normal candidate database, secret, configured model ID, or existing transcript was deleted or reset. Production schema installation requires the online migration described above. This report records verified work and unresolved requirements; it does not label the application production-ready because unit tests pass.
