# InterviewForge — Production Hardening Part 3

Date: 14 October 2026. Scope: approved frontend redesign, F11/F12/F13 UX/accessibility improvements and final integration verification. Parts 1 and 2 remain the backend baseline. Alembic head remains **0013_session_project_snapshot**.

## Outcome and preserved boundaries

The candidate workspace now uses a coherent compact dark visual system: ink-blue navigation, graphite content, pale sky actions, readable typography, consistent form controls and clearer task hierarchy. The design is recorded in `DESIGN.md` and `.impeccable/design.json`; Impeccable guided the design, bounded browser review and documentation.

No backend runtime, model configuration, assessment formula, threshold, evidence rule, interview budget or migration was changed in this phase. Project mode remains **4–7 questions / 25 active minutes**, with the seven-question maximum explicitly described as selective screening rather than exhaustive coverage. Existing reports were not rewritten. Authentication, ownership, encrypted snapshots, consent, revision, privacy deletion/export and async operation contracts remain intact.

Existing uncommitted work was preserved. There were no commits, pushes, deployments, new installed dependencies, hosted-model calls or normal candidate-database migrations. Browser integration used a separately created temporary SQLite database, fresh migrations through 0013, synthetic users and injected existing fake agents.

## Implemented UX changes

### F11 — Clear next action and evidence-first reports

- Overview separates confirmed **resume text** from reviewed project/context claims. It no longer implies that text confirmation completes every context-review step.
- Confirmed resumes have a clear **Continue to interview setup** handoff, while keeping resume selection, replacement uploads and structured review available.
- Reports lead with session scope, assessed-area count, supported gaps and explicit limitations. A visible **Review your answers** action leads to revision.
- Exact competency facts, quotes, recommendations, coverage, narrative, saved selection reasons and job/claim details remain available through native keyboard-operable disclosures. The long repeated evidence-card stack no longer precedes the conclusion.
- Existing evidence scores retain their exact API values and assessed-area interpretation. Missing evidence is never converted into weakness by the frontend. Historical reports retain their qualification.

### F12 — Responsive navigation and accessibility

- A content-sized mobile/tablet shell replaces stretched navigation rows. Sign-out remains visible and reachable at all tested widths, including short pages.
- Current navigation uses `aria-current`; mode, role and project choices expose pressed state. Standard buttons retain native keyboard behavior.
- Added a first-focusable skip link, a single main-content landmark and explicit answer-label association. Page titles follow the current screen.
- Consistent focus rings, labelled controls, native disclosures, reduced-motion handling, wrapping long content and 16px mobile form text are part of the shared styles.
- Collapse/expand uses the existing drawn SVG icon vocabulary rather than text glyphs. The live category is part of the question/time metadata, not a decorative overline above the question.
- Consolidated the base and workbench styles into deliberate tokens and shared components instead of keeping repeated historical overrides. No external font request, decorative image, chart or invented metric was added.

### F13 — Corrections and revision recovery

- Setup project corrections are now persisted in tab-scoped storage keyed by account token suffix and project ID. Refresh/mode changes restore the correction; failures retain it; successful confirmation or explicit discard clears it.
- Editing a selected project's facts invalidates its ready selection until saved/confirmed. Editing does not automatically confirm extracted claims.
- Server confirmation/provenance metadata is excluded from the dirty-field comparison. The actual browser run found and verified this fix: confirmed facts must not remain blocked as unsaved merely because server metadata changed.
- Existing résumé-review correction storage remains intact. These are still two entry points, not a claim that all review state was merged into a new editor or backend store.
- Revision filters are expandable, with active-filter feedback and a one-action reset. Filtered-empty results differ from never-started history.
- A request sequence guard prevents older question-detail responses, including errors, from replacing a newer selection.

### Feedback and async draft safety

- Privacy export/deletion now show pending/error feedback and permit retry instead of leaving rejected promises unhandled. Consent save/reload/conflict semantics were preserved.
- Clarification failure leaves the answer in place and supplies a retry explanation.
- Draft protection also covers edits made before the answer-acceptance POST returns. Operation cleanup compares the submitted draft, rather than mistaking a newer typed draft for the accepted answer. The live success callback likewise avoids removing a newer stored draft.
- Existing route/session guards, reconnect/retry keys, paused-state recovery and processing deadlines remain in use; there was no router or async-worker rewrite.

## Changed files

Paths are repository-relative. Pre-existing Git changes are not attributed wholesale to this phase.

| Area | Files |
| --- | --- |
| Shell, setup, live and report presentation | `frontend/src/App.tsx`, `frontend/src/Icon.tsx` |
| Project correction workflow | New `frontend/src/SetupProjectCard.tsx` |
| Privacy/revision feedback | `frontend/src/PrivacySettings.tsx`, `frontend/src/RevisionView.tsx` |
| Draft cleanup | `frontend/src/interviewOperations.ts` |
| Shared visual system | `frontend/src/styles.css`, `frontend/src/workspace.css` |
| Tests | `App.test.tsx`, `PrivacySettings.test.tsx`, `RevisionView.test.tsx`, `Deadline.test.ts`, new `SetupProjectCard.test.tsx`, new `ReportPresentation.test.tsx` |
| Reproducible browser verification | New `frontend/scripts/verify-hardening-part3.mjs`, `verify-part3-integration.mjs`, `serve-isolated-part3.py`, `vite.part3.config.mjs` |
| Design documentation | New `DESIGN.md`, `.impeccable/design.json`, `.impeccable/part3-direction.md` |
| Verification document | This file |

No public API schema or generated API types changed in Part 3, so regeneration was unnecessary. The frontend continues using the existing OpenAPI-derived types.

## Automated verification

Targeted frontend checks ran during implementation. A complete backend suite ran once after integration; it was not repeatedly rerun for minor UI edits. The frontend's first complete production build caught an optional historical-project field error; the null-safe rendering and its regression were added before the final complete frontend run. A test-launcher import formatting issue was also corrected before final lint verification.

| Final check | Actual result |
| --- | --- |
| Complete backend pytest | **236 passed**, two existing deprecation warnings, 92.65 seconds |
| Complete frontend Vitest | **65 passed** across 12 files |
| Ruff check | Passed |
| Ruff format check | Passed: 120 files already formatted |
| Mypy | Passed: 63 backend source files |
| TypeScript project build (`tsc --build`) | Passed |
| ESLint | Passed |
| Vite production build | Passed: 39 transformed modules |
| Git diff whitespace check | Passed; existing LF/CRLF notices are not whitespace failures |
| Disposable fresh migration through 0013 | Executed successfully by the real integration host |

Commands used `.venv-checkpoint/Scripts/python.exe` for pytest (`-p no:cacheprovider`), Ruff and mypy, and the declared frontend toolchain for tests, lint and build. `tsc --build`/the production build validate the project's referenced app configuration; a bare solution-level `tsc --noEmit` is not treated as equivalent proof.

After the complete suites, a mobile authentication-heading word-spacing correction was checked with the 11 shell tests, ESLint and another production build. Only its three authentication screenshots were refreshed from built static assets; the full suites and full visual matrix were not needlessly repeated for that copy-only change.

Eleven added frontend cases cover:

- Project selection semantics, account-scoped correction restoration, mode/refresh recovery, failure/retry, explicit discard, server metadata changes and historical payloads lacking technologies (five tests).
- Report conclusion/disclosure order, next action, exact-fact preservation, historical qualification and skip destination (two tests).
- Revision filter reset and stale detail responses (two tests).
- Privacy export failure without a consent mutation (one test).
- Draft edits before answer acceptance returns (one test).

Existing tests for backend evidence, progress, encryption, consent races, snapshots, migrations, privacy, worker fencing and frontend route identity/recovery all remain in the complete suites.

## Actual browser verification

Playwright MCP was not available. The bundled Playwright package drove installed Chrome directly; no browser automation dependency was added to the project.

### Visual and interaction matrix

The actual application was rendered with explicitly synthetic API fixtures at **1440×960**, **768×960** and **390×960**. Six screens per width were captured: overview, setup, report, privacy, résumé and live interview. Authentication was also captured at all three widths. Captures use reduced motion and full-page output. Initial captures and final captures are retained under `.impeccable/review/before-*` and `after-*`.

The 18 screen/width combinations had no document overflow. Tests also verified visible sign-out; role-free project selection; answer restoration after refresh; pause/resume; report Back navigation; filter reset; keyboard skip-link focus; one main landmark; visible form labels; and effective 720px reflow (equivalent layout width to a 1440px window at 200% zoom, not a claim of native browser-zoom certification).

Computed foreground/background contrast was sampled for visible `.muted`, `small`, navigation, text buttons and enabled primary buttons. The lowest sampled ratio was **6.256:1**. No visible unlabelled form controls were found in that matrix. This was a bounded computed-style check, **not** a full axe audit, screen-reader study or WCAG certification; disabled elements and unsampled states are not covered by that number.

The first complete visual review identified two material fixes: move the live category to metadata and replace collapse glyphs with drawn icons. Final three-width captures were regenerated after the fix batch. The independent reviewer marked both listed fixes **resolved**, with disposition **ship for those fixes only**. No approved raster comp or externally supplied quality-bar board existed; a whole-product design/accessibility certification is not implied. The mechanical detector returned no findings for the changed UI targets. No design warnings were suppressed.

Selected artifacts:

- [Desktop overview](../.impeccable/review/after-dashboard-1440.png)
- [Tablet setup](../.impeccable/review/after-setup-768.png)
- [Mobile report](../.impeccable/review/after-report-390.png)
- [Mobile live interview](../.impeccable/review/after-live-390.png)
- [Visual/interaction result ledger](../.impeccable/review/after-results.json)

### Real browser-to-API integration

`serve-isolated-part3.py` creates a new temporary database, applies Alembic through 0013 and injects the existing `OperationalAgents` fake. The separate loopback Vite validation configuration proxies to this host, leaving normal development configuration unchanged. The hosted key is explicitly blank in this host. Browser tests use synthetic credentials and a generated synthetic DOCX only.

The final run passed nine journey checkpoints with **zero uncaught browser errors**:

1. Register and load the authenticated overview.
2. Explicitly save hosted-processing/progress consent (the host still uses fake agents).
3. Upload a real DOCX, inspect extracted/redacted text and confirm its immutable version.
4. Confirm/select a project and create a role-free, seven-question-cap session; begin through durable asynchronous operations.
5. Type an answer, refresh, pause/resume, submit it and reach question two.
6. Finish early, read the evidence-first report and restore it through browser history.
7. Open revision, retain the original answer and save a separate unscored practice attempt.
8. Download privacy export; revoke hosted consent, save and verify it remains off after refresh.
9. Password-confirm deletion of the synthetic account and return to authentication.

This is one early-finished project journey with one submitted answer, **not** a seven-answer model-quality study or proof of all live policy branches. Other modes, historical/session ownership and failure paths remain covered by the automated suites. No claim is made about hosted question quality or scoring agreement with humans.

The initial browser test proxy could not forward multipart uploads correctly; validation was changed to a real same-origin Vite proxy. A missing async-resume fixture and ambiguous browser selectors were corrected in the synthetic harness. Those harness failures were not hidden as successful application runs. The later server-metadata dirty-state bug was an application issue and has its own regression test.

Result ledger: [Real API integration](../.impeccable/review/integration-results.json).

### Reproduction

From the repository root, use `.venv-checkpoint/Scripts/python.exe frontend/scripts/serve-isolated-part3.py`. In `frontend`, start `node node_modules/vite/bin/vite.js --config scripts/vite.part3.config.mjs`, then run `node scripts/verify-part3-integration.mjs`. The integration runner requires the synthetic DOCX in `.impeccable/review/synthetic-resume.docx`; it contains only the documented synthetic Atlas context, not a candidate résumé. Port 18074 must belong to this newly started disposable host, not an existing service.

The visual runner uses a separate loopback Vite instance on 18073 and synthetic request fixtures: `node scripts/verify-hardening-part3.mjs`. Both runners support `PLAYWRIGHT_MODULE` and `CHROME_PATH` for local installed paths; the default bundled Playwright path reflects this Windows workspace. These are development verification tools, not production services.

## Remaining production blockers and verification limits

1. **The normal candidate database remains untouched.** Migration head is still 0013; any actual upgrade requires separate approval, backup, the existing encryption key and coordinated writers. This UI work does not authorize a deployment or data backfill.
2. **PostgreSQL and native Docker/Nginx runtime remain unverified.** This phase verified migrated SQLite and Vite, not production PostgreSQL locking/concurrency, container filesystem/security configuration, TLS or public routing. Part 2's engine blocker was not converted into a runtime-success claim.
3. **Retain one API process.** Multi-process recovery/admission and hard cancellation of arbitrary local execution remain outside the verified boundary. Provider deadline and lease limits from Part 2 still apply.
4. **Project screening remains selective.** Seven primary-answer turns cannot guarantee two independent examples in every critical dimension. Budgets, screening eligibility, targets and confidence policies were intentionally not changed.
5. **Hosted-model quality/availability was not tested.** All inference paths here were fake/offline. Free-provider availability, semantic follow-up quality, factual grounding and human scoring agreement still need separately approved evaluation.
6. **Accessibility is improved, not certified.** A native screen-reader review, wider browser/device coverage, native zoom testing and comprehensive state/contrast auditing remain useful release checks. Browser captures cover bounded synthetic content, not every long real résumé/report.
7. **Deployment/security decisions remain.** Trusted proxy/IP policies, TLS, external secret management, real backup/restore, long-lived bearer/local-storage policy and independent security/privacy review are not replaced by frontend polish.
8. **Historical facts are preserved, not repaired.** Lost original project revisions cannot be reconstructed; historical report interpretation remains as saved and explicitly labelled. Dependency locking/CI and broader extraction/PII work were not silently added to this frontend phase.

Part 3 stops here. No assessment-policy change, infrastructure expansion or next phase has been started.
