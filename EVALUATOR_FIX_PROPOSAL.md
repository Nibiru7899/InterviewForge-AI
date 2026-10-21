# Evaluator `invalid_output` — diagnosis and proposed fix (not applied)

Date: 2026-10-21. Read-only investigation of `backend/app/agents/deepseek.py`, `application/interviews.py`, `agents/budget.py`, the persisted attempt row, and DeepSeek's public docs. No code, setting, ledger row or container was changed, and no further DeepSeek call was made.

## What happened

Evaluator call for session `a8991b05…` (model `deepseek-v4-pro`, thinking enabled):

| Field | Value |
|---|---|
| HTTP status | 200 |
| Outcome | `invalid_output`, `schema_valid = false` |
| Prompt tokens / completion tokens | 2,123 / **3,600** |
| Latency | 34.5 s |
| Request size | 9,700 bytes (8,751 characters) |

## Code path

1. `_invoke` builds the body with `"thinking": {"type": "enabled"}` and `"reasoning_effort": "low"` for Planner and Evaluator only (`deepseek.py:301,319,332-333`), and `max_tokens = 3600` for the Evaluator (`deepseek.py:321-327`).
2. After a 200 response it sets `schema_valid = False`, then rejects any `finish_reason` other than `None` or `"stop"` with `ValueError("Incomplete completion")` (`deepseek.py:507-510`). This check runs **before** the content is parsed.
3. That `ValueError` is caught at `deepseek.py:576-577` and becomes `failure_code = "invalid_output"`.
4. `_evaluate_with_validation` (`interviews.py:2112+`) sees no payload, records the call as a fallback and **does not retry** (`interviews.py:2238`), so there was no second paid call. The turn becomes `evaluated_without_evidence`: no evidence, no penalty.

## Root cause assessment

- **High confidence: the response hit the output limit.** Completion tokens (3,600) equal `max_tokens` exactly. DeepSeek's reference says `finish_reason = "length"` means the `max_tokens` limit was reached, and the adapter treats that as invalid.
- **Medium confidence: thinking tokens used up the allowance.** DeepSeek's docs set the default `max_tokens` in thinking mode to 64K versus 8K otherwise, which implies chain-of-thought counts against it. They do not say so explicitly. The Evaluator prompt is also long and rule-heavy, which tends to lengthen reasoning. The Planner (thinking, 2,000 cap) finished in 631 tokens, so the Evaluator is the outlier.
- **Not observed:** `finish_reason` and `completion_tokens_details.reasoning_tokens` are not stored anywhere (the `agent_attempts` table has no column for them and the log line omits them). So the cause is inferred from the token count, not read from the response.
- `reasoning_effort: "low"` is already the lowest value DeepSeek offers (`low`, `high`, `max`), so effort cannot be reduced further.
- This also explains the 21 Oct live run: an Evaluator that reasons for ~35 s is close to any short deadline.

## Fix options

| Option | Change | Cost / effect | Risk |
|---|---|---|---|
| **A. Evaluator without thinking (recommended)** | Thinking only for Planner. Evaluator uses non-thinking mode, same model and 3,600 cap | Output probably 1-1.5k tokens, roughly 10-15 s, about $0.004 per evaluation instead of $0.018 | Reverses the "Evaluator thinks" default you chose in the migration. Evaluation quality may drop. Failure stays safe: the app still requires exact quotes and offsets, so worse output means more rejected evaluations, not wrong scores |
| B. Keep thinking, raise the cap | `max_tokens` 3,600 to about 6,000, Pro `output_cap` to match, `MODEL_TIMEOUT_SECONDS` 45 to 60 | About $0.025 per evaluation. Answers take roughly 45-60 s, close to the 60 s ceiling, so timeouts remain likely | Slow user experience; might still truncate |
| C. Evaluator on `deepseek-flash` | Change `MODEL_EVALUATOR` | Cheapest and fastest | Weaker model for the most quality-sensitive agent |

## Proposed change set for option A (not applied)

1. **`deepseek.py:301`:** `thinking = role is AgentRole.PLANNER` (the existing `if thinking` branch then sends temperature 0.1 for the Evaluator).
2. **`budget.py:65`:** `values["thinking_roles"] = ["planner"]`. This is part of the financial policy hash because thinking changes output tokens, so the hash changes and the ledger needs the same one-row `policy_hash` update as before (stop API, assert counters and reservations unchanged, set only `policy_hash`, recreate API).
3. **Diagnostics (no schema change, no spend):** capture `finish_reason` and `usage.completion_tokens_details.reasoning_tokens` in the attempt journal and the `inference_fallback` log line, so the next failure shows its real cause instead of an inference.
4. **Tests:** update the thinking assumption in `tests/test_deepseek.py:49` and add cases for a `finish_reason = "length"` response and a non-thinking Evaluator request body.
5. **Docs:** update `agents.md`, `README.md` and `docs/AGENT_SYSTEM.md` where they say the Evaluator uses thinking.
6. **Offline verification:** `python -m pytest tests/test_deepseek.py`, `ruff check`, `ruff format --check`, `mypy`.
7. **One bounded live check (needs your go-ahead):** answer question 1 of a fresh session once. Success means Evaluator HTTP 200, `schema_valid = true`, `application_accepted = true`, evidence rows present, latency well under 45 s, and a spend of roughly $0.01. If evaluations are rejected for quote or offset errors, move to option B.

## Things you decide

- Whether to drop thinking for the Evaluator (option A) or keep it and accept slower, costlier answers (B).
- Whether the diagnostics change (item 3) may go in even if you choose B, since it is useful either way.
- The turn 1 of `a8991b05…` stays `evaluated_without_evidence`; it is not re-evaluated automatically. Use a fresh session for the next test.
