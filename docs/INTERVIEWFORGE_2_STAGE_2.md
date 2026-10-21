# Stage 2 acceptance gate

Completed before Stage 3 implementation on 19 October 2026. PASS with environment/quality qualifications.

- 266 backend tests passed, two upstream deprecation warnings, 230.87 seconds. First full run exposed missing opening-decision audit metadata (265 passed/one failed); corrected before this gate.
- 75 frontend tests passed; TypeScript production build, ESLint, Ruff check/format and mypy (66 source files) passed. OpenAPI regenerated: 39 schema types.
- Fresh and legacy SQLite migration/schema/encryption/authorization tests passed. Additive head `0014_optional_role_resume` makes the session resume reference nullable. Historical references, ciphertext, mastery and reports are retained. Migration is forward-only; rollback must not assign fictional resumes.
- 19 real API/browser checks passed on a temporary SQLite host with fake agents. Screenshots in `verification/batch2/stage2-browser/` include 1440×900, 1920×1080 and 390×844 light/dark setup, no-resume opening and preserved workflows. Browser review corrected checkbox alignment. Existing design tokens and page compositions preserved.
- Docker availability checked with and without sandbox restrictions: Linux engine pipe absent. No psql executable. PostgreSQL locking/concurrency remains unverified; retain one API process.

## Actual implementation

Existing 24 competency IDs and 72 topic IDs retained across the same three roles. Descriptions now state their specific observable evidence. Versioned reviewed aliases improve HTTP/OpenAPI, authorization, SQL, ML evaluation/PEFT/retrieval, CI and infrastructure terminology. Five explicit shared-concept links connect related delivery/reliability/security topics without reading or merging another role's mastery. Each topic/method combination was checked against its reference rubric and wording validator. Human calibration remains required.

The existing JD parser remains deterministic. Required/preferred scopes affect importance; contextual and ambiguous statements do not. Unmapped fragments remain limitations. Application/mechanism target depths and the full mapping are frozen, encrypted and context-bound to a session, with a digest and snapshot ID. The UI previews and explicitly confirms the digest; changing role/text invalidates review. Stale digests receive 409. Older clients may still submit the existing JD field: these snapshots are explicitly labeled `legacy_submitted_description`, not represented as digest-reviewed. All weights are recomputed server-side; no client-provided score or weight is accepted. Company names imply no hiring policy.

Role and verified-gap sessions may omit a resume. No Resume, ResumeVersion or profile-cache placeholder is created. The session receives an empty internal profile with source `no_resume`, and no Profile Agent call. Supplied resumes must still be owned and confirmed. Project Deep Dive/Combined still require an owned confirmed project from the selected version. Practice creation and report claims loading handle null references. No-resume interviews produce normal insufficient-evidence reports when evaluation is unavailable.

Normal role sessions begin with reviewed accessible API validation, train/new-data generalization or Linux process diagnosis objectives at mechanism depth. Hosted phrasing must pass the same objective validator. Confirmed context can personalize wording, never change the selected evidence objective or initialize mastery. Historical novelty still excludes used objectives; exhaustion falls through to other valid objectives rather than repeating.

## Scope and evidence

Actual changed files are identifiable against `verification/batch2/start-manifest.json`. Parser baseline/holdouts were not changed. The incumbent selector, interviews, math and contracts are frozen in `verification/batch2/incumbent/` for Stage 3 comparisons. Mastery mathematics, five-agent graph and existing operation accounting were unchanged. Normal candidate persistence was not used. No paid/hosted inference, commit, push or reset occurred.

Applied ecosystem-primer/LangGraph guidance to preserve bounded coordination and SQL state ownership; FastAPI guidance to retain typed additive contracts; PostgreSQL guidance to keep schema changes additive; design-system/frontend-design guidance to reuse approved components, typography and tokens. No telemetry service or new gateway added.

Stage 3 may begin. Expert role/JD/opening ratings, real hosted quality, arbitrary JD semantics and PostgreSQL concurrency remain unverified.
