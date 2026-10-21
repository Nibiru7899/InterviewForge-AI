# DeepSeek provider migration — 21 October 2026

## Configuration and scope

DeepSeek is the only active hosted provider, using `https://api.deepseek.com` and OpenAI-compatible chat completions. Add the new key to the blank `INTERVIEWFORGE_DEEPSEEK_API_KEY` in ignored `.env`, then recreate the local API environment to load it. Preserve the database connection, Fernet key and session secret. Old provider credentials are removed from repository environment files; this does not revoke keys on the providers' websites.

| Logical role | Model | Thinking |
| --- | --- | --- |
| Profile | deepseek-flash | disabled |
| Planner | deepseek-v4-pro | enabled |
| Interviewer | deepseek-flash | disabled |
| Evaluator | deepseek-v4-pro | disabled (was enabled at migration; changed 2026-10-21 after a live call hit its output cap) |
| Report | deepseek-flash | disabled |

Schema and exact-evidence validation remain application-owned. Failed hosted generation retains deterministic fallback. No scoring formula, migration, candidate record or historical report is changed. Historical verification source copies and provider results are retained as evidence, not active provider routes.

## Prompt reuse and cost

DeepSeek automatically caches matching prefixes. Stable per-role system instructions and schema appear before dynamic user context. Cache usage metadata, when returned, is observable without storing prompt/response bodies. Repeated resume Profile extraction also retains the existing encrypted version/model/contract-scoped application cache. No cross-user candidate response cache is introduced; provider cache hits and retention are not guaranteed.

[DeepSeek pricing](https://api-docs.deepseek.com/quick_start/pricing/) checked on 21 October 2026 lists these peak USD rates per million tokens:

| Model | Input cache miss | Input cache hit | Output |
| --- | ---: | ---: | ---: |
| deepseek-flash | 0.30 | 0.006 | 1.20 |
| deepseek-v4-pro | 1.32 | 0.044 | 3.96 |

Off-peak rates are half. Peak cache-miss rates provide the conservative estimate; thinking tokens consume output budget. Actual charge and remaining credits must be checked on the provider dashboard. No live usage, authentication, credit balance, cache-hit rate or semantic model quality is claimed.

Local paid use is explicitly opted in, and cumulative budget enforcement is restored to `INTERVIEWFORGE_ENFORCE_INFERENCE_BUDGET=true`, superseding the earlier free-model local exception. The configured ceiling is 2,000,000 micro-USD ($2). Hosted admission remains fail-closed until separately certified exact-model bounds and the existing ledger policy transition are reviewed; adding a key alone does not enable generation. Existing balances and unresolved holds are preserved. No ledger reset or fabricated certification occurs; a configured ceiling is not a claim of verified provider billing enforcement.

## Runtime verification

The supervisor recreated the single loopback API after a peer-reviewed maintenance script. [Sanitized runtime evidence](runtime.json) confirms `DeepSeekAdapter` loaded all five expected models, the key is blank, and budget enforcement is true. All 43 database tables match their pre-maintenance hashes. Nine stopped API containers retaining old provider environments were removed; the old secret text scan found zero remaining hits. No data volume or candidate record was deleted. A separate final supervisor inspection of every `interviewforge-*` container found no populated provider key variables.

The frontend returned HTTP 200, unauthenticated authentication checks returned 401, and readiness reported an available database and compatible schema. All hosted agents remain blocked and provider availability unverified; application readiness does not mean paid inference is enabled. Hosted request count: zero.

## Offline verification

Final supervisor mypy passed all 100 active source files. Ruff checks pass for active source and tests, and format verification passes 143 files. The deterministic fixture benchmark completed successfully with 34/34 controlled capability checks; scripted fixture comparisons are not hosted-model quality measurements. The entire backend suite passed: **686 passed**, two deprecation warnings, 463.54 seconds, exit code 0. Fake HTTP transports used a verified isolated synthetic PostgreSQL database; no provider requests or normal candidate writes occurred during testing. The earlier interrupted run was not a completed result. [Verification summary](verification.json) and [complete backend test log](backend-pytest.log). The two warnings concern existing LangGraph serialization and Starlette HTTP-422 deprecations; neither blocks this result. Keep one API process. Stage 8C and production release remain unapproved.
