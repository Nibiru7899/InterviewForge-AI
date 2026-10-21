# Stage 1 — Resume intelligence evaluation

This records actual deterministic parser work, not production readiness or live model-quality validation. The approved premium frontend, public API schemas, migrations, assessment policy/formulas and candidate data were not changed.

## Baseline freeze and experimental discipline

Before runtime edits, captured `start-manifest.json`, interpreter/package versions, incumbent sources, full baseline logs and measured native-nine/development outputs under `verification/resume-intelligence/`. Incumbent service, structure and project modules are loaded from that frozen snapshot in a separate benchmark process. They are not runtime fallback modules or imports in the application.

The original nine synthetic fixtures retain their original checks and all still pass. They are a compatibility set, not the challenge denominator. Their perfect baseline results did not establish broad quality: arbitrary columns, ownership, negation and OCR were inadequately covered.

The challenge contains **18 authored synthetic documents: 12 development, 6 holdout**. Physical PDF coordinates and DOCX tables/nesting are represented; the two image-only PDFs contain rasterized text, not hidden text. Corpus/annotations were hashed before changes. Incumbent holdout outputs were written sealed and not consulted during development. After development tests, runtime/benchmark/test hashes were frozen in `implementation-frozen.json`; only then was the improved holdout evaluated and compared with the sealed baseline. No implementation was changed in response to holdout results.

The same author constructed the corpus and implementation: this is a development/holdout separation, not independent human annotation or a blind external evaluation. Six heldouts are preliminary regression evidence, not a statistically representative accuracy estimate. No real resumes were acquired. Expected facts are explicit authored annotations; no LLM generated expected outputs. No malformed/security case enters these quality denominators.

## A versus B results on identical inputs

A = frozen incumbent native extraction. B = improved native extraction using existing pypdf/python-docx. Both reject the image-only document in each split with a recoverable `OCR_REQUIRED / TEXT_NOT_EXTRACTABLE` response. Quality fractions below cover the 11 development / 5 holdout text-bearing files; unsupported coverage is reported separately and never hidden as successful extraction.

| Axis | Development A → B | Frozen holdout A → B |
|---|---|---|
| Supported documents | 11/12 → 11/12 | 5/6 → 5/6 |
| Skill precision | 79.17% → 100% | 90.91% → 100% |
| Skill recall | 86.36% → 100% | 100% → 100% |
| Exact source references/offsets | 11/11 → 11/11 | 5/5 → 5/5 |
| Deterministic profile/cache provenance | 11/11 → 11/11 | 5/5 → 5/5 |
| Exact project-title set | 6/11 → 11/11 | 3/5 → 4/5 |
| Missing annotated contribution excerpts | 2 → 0 | 0 → 0 |
| Unsupported team/exposure attribution | 1 → 0 | 1 → 0 |
| Annotated negation cases | 0/2 → 2/2 | 0/1 → 1/1 |
| Annotated reading order | 7/11 → 11/11 | 4/5 → 5/5 |
| Repair-count proxy | 20 → 0 | 5 → 1 |

These are distinct measurements, not one composite accuracy. Project-title checks include files annotated with no projects; per-file results are provided so empty cases are visible. Reading-order checks compare authored ordered text anchors, not a general visual-layout oracle. Provenance checks compare exact redacted-text slices, valid structure/project references and serialized/profile/cache facts; they do not prove semantic entailment. Unsupported attribution checks cover specifically annotated forbidden team/exposure statements, not every possible unsupported claim.

The repair-count proxy totals skill additions/removals, missing/unsupported contribution annotations, project-title-set and reading-order corrections. It is **not measured candidate clicks, time or cognitive effort**. Actual correction burden requires consented human usability evaluation.

## Remaining holdout failure

`holdout02_offset`: the skills are retained, but the project title is not extracted from an unfamiliar, offset heading layout. The case remains failed and was not used to tune section aliases, column routing or project heuristics. Fixing it requires a new development cycle and new unseen holdouts. The two image-only cases remain unsupported in both strategies. No universal quality claim follows from the remaining passing small synthetic set.

## Actual implementation

Only three incumbent runtime files changed:

- `backend/app/resumes/service.py`: coordinate-assisted recovery for confidently separated, independently headed unrotated PDF columns; legacy layout path for ambiguous columns; column-wise headed DOCX tables; recursive nested table traversal; preservation of recognizable education/experience year ranges during phone redaction. Existing upload/type/page/expansion/complexity limits remain. Native parser identifiers now end in `.v2`; no schema field was added.
- `backend/app/resumes/structured.py`: normalize heading whitespace/punctuation, add development-supported section aliases, suppress explicit denied technologies while preserving the exact source text, and retain affirmative/exposure mentions as claims rather than ability. Known canonical aliases and literal unknown skills remain distinct. No item is auto-confirmed.
- `backend/app/resumes/projects.py`: recognize section aliases consistently; keep metadata labels such as Architecture inside their project; collect contribution excerpts per candidate action line, rather than promoting a whole description containing team statements into personal contributions. Technologies associated with a project still do not establish personal ownership or mastery.

Added the challenge builder, scan renderer, reproducible comparator and quality/provenance regressions. Existing Profile/cache and `AgentCall` implementations were reused without changes. No duplicate inference gateway, provider selection changes or new heavy dependency was introduced.

The native fallback remains bounded lexical/layout processing. Negation, ambiguous subject attribution, rotated/transformed documents, unusual headers and complex mixed layouts are not solved generally. Source text and review remain available instead of invented experience.

## Provenance, confirmation and history

Tests verify exact source text after PII replacement, structured serialization, database span storage, encrypted structure loading and deterministic Profile caching. Explicit structured-name corrections remain `USER_CONFIRMED_ADDITION`, preserving the original raw source/reference instead of relabelling a correction as original extraction. Corrected full text creates a new confirmed version and invalidates old layout references; page/layout coordinates are not reused against changed text.

The prior confirmed version, encrypted review revision and cached profile are byte-preserved when a new version is confirmed. Historical parser IDs remain loadable. Existing finalized-report/project-snapshot immutability and authorization regressions are retained. The application does not re-extract or overwrite stored historical structures as a migration. Human confirmation is still required; parsing, exposure and confident wording never establish assessed mastery.

## Processing time, resources and inference accounting

Three untraced extraction timings per file were captured; allocations were sampled separately to avoid including tracemalloc overhead in those timings. Small synthetic files and concurrent test load do not establish production p95 or hardware requirements.

| Measurement | Development A → B | Holdout A → B |
|---|---|---|
| Median of per-document median parse time | 10.16 → 11.12 ms | 9.86 → 11.13 ms |
| Median deterministic Profile construction | 1.81 → 1.85 ms | 2.04 → 1.93 ms |
| Median Profile cache read | .340 → .351 ms | .332 → .362 ms |
| Worker lifetime peak working set | 153.74 → 154.00 MB | 152.80 → 152.41 MB |
| Largest traced Python allocation peak | 2.307 → 2.307 MB | 2.308 → 2.308 MB |

MB above is decimal. Working-set figures include the benchmark interpreter, imports and database machinery; they are cumulative worker peaks, not per-file incremental memory or minimum deployment RAM. Reported extraction latency is not end-to-end upload/HTTP/model latency. The quality improvement has a modest measured parsing overhead; no speedup is claimed.

**Outbound model calls/requests: 0. Retries: 0.** Hosted processing was explicitly disabled. Provider-reported input/output/cache tokens and billed costs are **not available**, rather than invented zero-token billing records. Deterministic parsing and deterministic Profile/cache timings are measured; live Profile Agent semantic extraction quality and provider cost are **not verified**. Separate fake-agent integration records demonstrate wiring/accounting only; their synthetic token values are not real provider billing. Existing `AgentCall` transport/schema/domain-acceptance distinctions and operation linkage remain authoritative.

## C — Optional local layout/OCR fallback

No installed Docling, RapidOCR, pytesseract or Tesseract executable was found in the verified environment. **C was not run or installed.** Native A/B failures on the same two raster documents are recorded. The small synthetic coverage gap does not demonstrate that a heavy model/parser installation offers sufficient real-resume benefit to justify its dependency, licensing, download, latency and operational cost. There is no fabricated OCR comparison, memory estimate or accuracy claim. Future C evaluation must use the identical supported inputs, licensed local models, redaction/provenance validation and separate resources, followed by genuinely unseen evaluation. The current recoverable unsupported state is retained.

## Verification and acceptance

Stage 0 baseline: 236 backend tests, 73 frontend tests and static/type checks pass. Focused Stage 1 run: 116 passed and one test-harness failure caused by using PUT instead of the existing PATCH review endpoint; corrected to PATCH without changing the application API. The corrected encrypted-correction/history/cache regression passes.

Final acceptance:

| Command / evidence | Actual result |
|---|---|
| Root `.venv-checkpoint/Scripts/python.exe -m pytest -p no:cacheprovider -q --tb=short` | **257 passed**, 2 upstream deprecation warnings, 243.72 seconds; `final-backend.txt` |
| Root Ruff check, including new builder | Passed |
| Root Ruff format check, including new builder | Passed; 82 files already formatted |
| Root mypy | Passed; 64 backend source files |
| `frontend/`: `npm test` | **73 passed**, 14 files |
| `frontend/`: `npx tsc --noEmit -p tsconfig.app.json` | Passed |
| `frontend/`: `npm run lint` | Passed |
| `frontend/`: `npm run build` | Passed; 52 modules; unchanged frontend output hash names/sizes |
| Incumbent nine-fixture comparison | Original measured checks still pass; baseline/improved JSON retained |
| Isolated browser/real-API journey | **18 checks passed**, no page errors; fake agents and disposable SQLite only |
| Scope/freeze hashes | Three incumbent native parser files changed; frontend, generated contracts, migrations and all other incumbent backend source unchanged; frozen candidate hashes match |

Twenty-one additional tests cover the twelve development documents, polarity/exposure, year-range redaction, frozen hashes, serialized legacy loading, corrections, encryption and historical cache preservation. The six holdouts were evaluated separately after freezing; they were not turned into development unit tests to conceal the unresolved case.

The browser host used the existing `serve-isolated-part3.py`/Vite verification config, a temporary SQLite database, random synthetic key and `OperationalAgents` test adapter. Fresh migrations through 0013 ran only in that temporary database. The harness copied to `verification/resume-intelligence/verify-browser.mjs` writes new evidence without overwriting the prior redesign evidence. Its 18 checks cover registration/consent, upload/confirmation, review/source persistence, project confirmation, role/project/Combined creation and submission, draft refresh, pause/resume, reports, unscored revision with unchanged report facts, mobile navigation, local appearance, export and cancelled/confirmed deletion. Screenshots and results are in `verification/resume-intelligence/browser/`. These verify real API/persistence wiring with fake model outputs, not live agent quality.

The first Windows resource probe needed an explicit pointer signature and was corrected before baseline measurement; no partial failed measurement was reported as a completed baseline. Existing pytest cache/temporary-directory permissions require the approved execution context; isolated tests do not use a candidate database. Docker's Linux daemon remained unavailable on a read-only probe, so no PostgreSQL runtime/concurrency or container deployment result is claimed. Online SQLite migration and model-schema compatibility tests passed; contextual data migrations intentionally do not support a substitute offline-SQL backfill.

Security and malformed-input testing remains separate from the quality table. Existing tests cover empty/mismatched/encrypted/complex documents, expansion limits, source tampering, cross-account denial and stale review revisions. Full final suite also exercises scoring, evidence rejection, operation recovery, migrations, privacy and finalized reports. Source hashes verify that frontend runtime/generated contracts and all migrations remain unchanged, and that only the three approved native parser files changed among incumbent backend sources.

**Stage 2 readiness is qualified:** the verified native improvements may be used for the existing workflows. Role/JD work can begin after owner review, with the remaining parser/OCR limits carried forward. This is not evidence that arbitrary resumes, live semantic profiling, PostgreSQL multi-process recovery or production deployment are validated. No later stage, DSA, commit/push/reset or normal candidate-data change is included.
