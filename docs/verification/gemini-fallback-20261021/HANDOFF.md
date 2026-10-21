# Gemini-first provider fallback — 21 October 2026

The user explicitly requested storing the supplied Google AI Studio key in `.env` and using alternative models when it fails. The local app is now configured with Gemini as primary, existing OpenRouter models as secondary, and the existing deterministic application fallback as final fallback. There are still exactly five logical agent roles; no graph, assessment formula, rubric, evidence validator or report aggregation was changed.

## Configuration and behavior

- `INTERVIEWFORGE_GEMINI_API_KEY` is saved in ignored root `.env` and the local runtime environment files. No actual key is included in source, tests, public verification files or this report.
- `INTERVIEWFORGE_GEMINI_ENABLED=true` and `INTERVIEWFORGE_GEMINI_MODEL=gemini-2.5-flash-lite` activate Gemini for all five roles in the running local API. The source/example default is disabled.
- The existing HTTP adapter now supports Google's documented OpenAI-compatible endpoint without adding an SDK or dependency. It sends Google's key only to Google and OpenRouter's key only to OpenRouter. Google receives its supported `reasoning_effort=none`, without OpenRouter-specific provider or reasoning fields.
- Gemini gets one HTTP attempt, capped by the lesser of 12 seconds and half the remaining role deadline. OpenRouter uses the remaining shared deadline and existing bounded retries. A shared explicit smoke cap remains authoritative across both providers.
- Missing Gemini keys, provider errors including 400/401/403/404/429/5xx, timeouts and invalid JSON/schema output invoke OpenRouter fallback. Quota/server failures retain the existing short provider suppression. Cancellation, missing ownership, revoked consent and lease/admission failures do not bypass authorization by calling another provider.
- Primary schema-valid output still undergoes normal application validation. A semantic/evidence rejection by the application is not a provider outage and does not automatically cause another provider call. Existing deterministic fallback remains available.
- Attempt ordinals and telemetry cover both providers. Gemini attempt outcomes carry a `gemini:` prefix within the existing string column; returned model IDs remain actual provider-reported values. Reported token counts are combined across providers. No migration was needed.

## Free-tier and budget boundaries

The configured Gemini models are restricted to `gemini-2.5-flash-lite` or `gemini-2.5-flash`, which Google documents as free-tier eligible. A free-tier-eligible model is not an account-level billing guarantee: Google determines actual charges using the AI Studio project's plan. No automatic switch to paid-only models or paid OpenRouter endpoints was added. OpenRouter still sends zero-price provider restrictions for free models.

The previously authorized `enforce_inference_budget=false` local override remains active. Direct Gemini refuses dispatch when durable budget enforcement is enabled, and configuration rejects enabling Gemini in production. Existing consent, worker-lease, payload-size, timeout, output-validation and privacy safeguards remain. All prior cumulative usage records and unresolved holds are preserved; local budget-off calls use application attempt telemetry rather than cumulative reservation accounting.

## Verification

- One authenticated Google `GET /v1beta/models` returned HTTP 200 and listed both `gemini-2.5-flash-lite` and `gemini-3.1-flash-lite` with generation support. The former was selected because optional thinking can be disabled within the existing small visible-output limits. This was metadata authentication, not a generation result.
- Final focused offline run: **36 passed** (25 Gemini/fallback cases, eight prior local-budget tests, two agent-contract tests and one readiness API test), with one existing LangGraph deprecation warning. Coverage includes all five roles, structured outputs, credentials by destination, provider failure statuses, invalid JSON, shared deadlines, quota cooldown, both-provider failure, shared smoke caps, revoked consent, missing identity, cancellation, ownership/factory cleanup and enforcement/production restrictions. All HTTP in these tests was mocked; databases contained synthetic data only.
- Ruff and format checks passed for all six affected Python files. Mypy passed for **101** source files. No frontend route or public API schema was changed, so contract regeneration/build changes were not required for this provider-only batch.
- The idle local API was recreated from the same image, command, mounts, resource limits, single-worker setting and frontend network IP. Health/readiness passed. Hashes/counts for all **43** retained tables, including the complete budget row, reservations, receipts, slot releases and agent calls, matched before and after. No database writes or policy-fingerprint transition were required. See `runtime.json`.
- Post-restart configuration was independently checked: Gemini enabled, exact saved key matched privately, model `gemini-2.5-flash-lite`, `GeminiFallbackAdapter` with Gemini primary/OpenRouter secondary, and budgets still off. Homepage HTTP 200 and proxied unauthenticated API HTTP 401 confirmed reachability. See `live-configuration.json`.

**Zero hosted generation requests were made during this batch.** Actual generated-question quality, role-specific schema acceptance by Google and end-to-end fallback under real provider failure remain unverified. No whole-suite, calibration, semantic-quality or production-readiness claim is made.

## Operations

Use `http://localhost:5174`, refresh and start a new interview. Existing saved fallback questions remain immutable. Set `INTERVIEWFORGE_GEMINI_ENABLED=false` and recreate the idle API to return to the existing OpenRouter-only setup. Private rollback configuration is in ignored `build/local-live/gemini-fallback-20261021/`; the previous stopped container is `interviewforge-local-live-api-repaired-before-gemini-fallback-20261021`. Never publish private environment files or encrypted rollback material.

Official references checked during implementation: [OpenAI compatibility](https://ai.google.dev/gemini-api/docs/openai), [model capabilities](https://ai.google.dev/gemini-api/docs/models/gemini-2.5-flash-lite), and [free/paid pricing tiers](https://ai.google.dev/gemini-api/docs/pricing).
