# Local AI budget override and CSP repair — 21 October 2026

The user reported the CSP inline-script error and repeated AI budget denial, stated that the API key had been changed, and explicitly requested removing AI budgeting for now. The authorized change is active in the existing loopback app at `http://localhost:5174`.

## Result

- `INTERVIEWFORGE_ENFORCE_INFERENCE_BUDGET=false` is set in the live API environment and the two existing ignored local runtime environment files. The code and example environment default to true; production configuration rejects false.
- Real local calls skip cumulative budget reservation, dispatch and settlement. They still validate an owned identity, current hosted consent and any worker lease immediately before HTTP. Existing request-size checks, shared deadlines, bounded retries, zero-price provider preferences and free-only development model validation remain. Application agent-call/attempt telemetry still records subsequent use; the old cumulative ledger does not account for calls made while this override is disabled.
- The updated API key from root `.env` differed from the previous container key. It was securely copied into the live environment and verified to match after recreation. No key or fingerprint was printed or written to public verification output.
- The inline appearance initializer moved from `frontend/index.html` to `frontend/public/theme-init.js`; the frontend was rebuilt into the already-mounted `frontend/dist`. The strict `script-src 'self'` policy was retained.
- Current model assignments remain Xing for Profile/Interviewer/Report and Dots for Planner/Evaluator. Qwen is not activated.

## Verification

- Eight new offline regressions passed: successful mocked HTTP with zero allowance/unconfigured budget policy, old liabilities unchanged, revoked consent blocked, missing identity blocked, invalid lease blocked, default enforcement preserved, accurate local readiness, production override rejected and development paid-model rejection (parameterized cases account for eight tests).
- Eight affected compatibility tests passed: agent contracts/parsing, API readiness, held-slot readiness and candidate-safe hosted-failure messages.
- Ruff check and format check passed for the four affected Python files. Mypy passed for 100 source files. Frontend TypeScript/Vite build and ESLint passed.
- Appearance initialization passed four saved/system theme combinations and unavailable-storage handling.
- The served homepage returned HTTP 200, contained zero inline script bodies, and referenced `/theme-init.js`. The fetched external script matched the current source exactly, while the original strict script CSP remained active. See `frontend.json`.
- API health/readiness passed with `budget_admission=disabled_for_local_testing`. All 43 retained table counts/hashes, including the complete budget row, reservations, receipts, slot releases and agent calls, matched before and after restart. No database write or policy-fingerprint transition was needed. See `runtime.json`.
- An initial restricted-sandbox pytest run stalled in the threaded adapter path and was interrupted. The separately completed offline runs above used the same working `.venv-checkpoint` environment outside that restriction. No full-suite or real-model-quality claim is made.

**Zero hosted generations were executed during verification.** The refreshed key was checked against local runtime configuration, not validated by an inference request. Actual provider availability, key permissions and generated-question quality remain to be exercised by the user's new interview.

## Operations

The previous stopped API is retained as `interviewforge-local-live-api-repaired-before-budget-off-20261021`. Private encrypted configuration and maintenance preparation are under ignored `build/local-live/budget-off-20261021/`; never publish that directory. Existing historical questions, reports and candidate records were not rewritten. Refresh the browser and start a new interview to exercise the changed runtime; reconnecting to an existing saved fallback does not regenerate it.

To re-enable cumulative budgets, set `INTERVIEWFORGE_ENFORCE_INFERENCE_BUDGET=true` in the local runtime environment and recreate the idle API using the same preservation procedure. All previous counters and holds remain in force. No paid models, migrations, production release or Stage 8C work was introduced.
