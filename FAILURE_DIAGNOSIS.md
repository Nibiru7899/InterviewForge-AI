# Why interviews fall back to "standard interview question" — diagnosis

Date: 2026-10-21. Method: three read-only investigations (code path, config/budget gates, persisted data). Nothing was edited, no network or paid call was made, no secret values were read or printed.

## Symptom

Live screen (DevOps / SRE session `5d820995…`, question 1 of 12) shows:

> The AI provider is unavailable or returned invalid output. Using a standard interview question. Offline questions are not validated AI follow-ups.

## Verdict

**Root cause (confirmed by stored data): the running API container has an empty DeepSeek API key, so no request is ever sent.**

Evidence for session `5d820995…` in the PostgreSQL DB used by the running stack:

- `interview_turns`: 1 turn, `question_source=deterministic_adaptive_fallback`, `fallback_reason=missing_api_key`.
- `agent_calls`: profile, planner and interviewer rows all `failure_code=missing_api_key`, `http_status` null, `request_count=0`, 0 ms. `agent_attempts` has 0 rows, so no HTTP request was made.
- The host `.env` has a non-empty key (length 35), but the container `interviewforge-local-live-api-repaired` has `INTERVIEWFORGE_DEEPSEEK_API_KEY` set to an empty string. Docker only reads `.env` when the container is created/recreated, so the running container never received it.
- Hosted consent is ON for the user (otherwise the text would be "Using offline interview mode…"), schema is at head `0021_inference_slot_releases`, so neither consent nor migration lag is the cause.

The UI text maps to `missing_api_key`, `model_unavailable`, `provider_rejected` or `invalid_output` when consent is on (`interviews.py:247-282`). Only `missing_api_key` is raised before any HTTP request (`deepseek.py:210-211`).

## Second blocker, hidden behind the first

Even with the key fixed, the code would still refuse the call. The key check runs first, so these have not shown up yet. They previously showed as `budget_exhausted` / `candidate_limit` / `rate_limited` (about 14 of the last 20 fallback turns).

1. **Per-model billing policy is missing.** `INFERENCE_BUDGET_MODELS={}` means neither `deepseek-flash` nor `deepseek-v4-pro` is `certified`, so `reserve()` raises `budget_policy_unverified` (`budget.py:215-217`).
2. **Ledger is nearly full.** Requests 28/30, tokens 1,851,137 of 2,000,000. Four `unknown` reservations (`usage_unknown`, from the earlier free-model runs, not DeepSeek) hold about 1.8M tokens, leaving roughly 149k. A new reservation adds input+output caps and would likely be denied with `budget_exhausted`.
3. **Limits differ between `.env` and the container.** `.env` has no `INFERENCE_BUDGET_REQUESTS/TOKENS/CANDIDATE_REQUESTS`, so the defaults of 0 apply, and 0 is rejected by `_limits()` (`budget.py:87`). The container runs with 30 / 2,000,000 / 30. Changing any `inference_*` setting also changes the policy hash and freezes admission until the ledger is re-initialized (`budget.py:121`).
4. **Budgeted calls need PostgreSQL** (`budget.py:98`). `.env` points at SQLite, which can never admit a call, while the container uses PostgreSQL. Starting the API from `.env` on the host would hit this.
5. **Ledger must be initialized once** (`initialize()`); it is never created on startup.

## Other findings

- `interviewforge.db` in the repo root is a stale SQLite file (migration `0013`, last agent call 2026-10-04). The running app does not use it; the session lives in PostgreSQL (container `interviewforge-local-live-db`, published on 127.0.0.1:18095).
- The frontend at `:5174` proxies `/api` to `127.0.0.1:8001` (`frontend/vite.config.ts`). The subagent found nothing listening on 8000/8001/18000, yet the UI loaded the session. **Unverified:** which host port the API container actually publishes. Confirm with `docker ps` before assuming the proxy target is right.
- The "Offline questions are not validated AI follow-ups" sentence is frontend copy shown beside any standard fallback (not checked in source).
- Earlier failures were not all the key: `does_not_test_selected_subtopic` (3) and `does_not_test_evidence_objective` (1) are validation rejections of generated wording, and `rate_limited` / `provider_temporarily_suppressed` came from the free provider. Those are separate, later issues.
- Remaining risks from the 21 Oct live check still apply once calls flow: the Evaluator 15 s deadline fix is unverified live, Report is untested, and the interviewer response is capped at 300 tokens (`finish_reason=length` becomes `invalid_output`).

## Suggested fix order (nothing applied yet)

Steps 2-4 involve paid spend and ledger changes, so each needs your explicit go-ahead.

1. **Confirm the diagnosis (read-only):** `docker ps`, then `docker inspect` of the API container for the key's *length* only. Check the container logs for `"event":"inference_fallback"`.
2. **Recreate the API container so it receives the key from `.env`** (compose environment-passthrough), keeping the same database volume and Fernet/session secrets. Do not run a second API process.
3. **Fix the budget policy for DeepSeek:** set a certified entry per model in `INFERENCE_BUDGET_MODELS` (flash and v4-pro, with input/output caps and rates from the pricing in `.env.example`), set positive request/token/candidate limits consistently in `.env` and the container, then re-initialize the ledger with the final policy.
4. **Decide what to do with the four unknown holds (about 1.8M tokens).** Options: raise the cap, or reconcile them with `scripts/recover_inference_slots.py` / `inference_status.py`. Do not delete ledger rows by hand; `agents.md` says to preserve unresolved holds.
5. **Local-testing alternative (not production):** `ENFORCE_INFERENCE_BUDGET=false` skips the ledger and needs only consent and a worker lease. This was used before for free models, but the 21 Oct migration deliberately restored enforcement for paid DeepSeek, so this is a policy choice for you.
6. **Re-test with one bounded run** and read `interview_turns.fallback_reason` and `agent_calls` again. Expected: interviewer `http_status=200` and `question_source=dynamic`.

## Where to look next time

```sql
SELECT sequence, question_source, fallback_reason FROM interview_turns
 WHERE session_id = '<id>' ORDER BY sequence;
SELECT agent_role, outcome, failure_code, http_status, request_count
  FROM agent_calls WHERE session_id = '<id>' ORDER BY created_at;
```

`request_count=0` means the call was blocked before any HTTP request (key, consent, paid-models flag, or budget). A non-zero `http_status` means the provider was reached. The backend log line `inference_fallback` repeats the code.
