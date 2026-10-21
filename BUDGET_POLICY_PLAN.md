# DeepSeek budget policy and ledger plan (proposal only, nothing applied)

Date: 2026-10-21. Built from `backend/app/agents/budget.py`, `deepseek.py`, `scripts/recover_local_live.py` (the earlier approved policy transition), and read-only queries of the live ledger. No ledger row, setting or container was changed.

## 1. Current ledger (read-only)

| Item | Value |
|---|---|
| Budget row `application` | initialized, **not frozen**, **`policy_matches = false`** |
| Counters | requests 28, tokens 1,851,137, micro-USD 0 |
| Reservations | 24 settled (45,893 tokens), 4 `unknown` (1,805,244 tokens, 0 micro-USD) |
| Unknown holds | 3x `dots-studio/dots-3-note-preview:free`, 1x `xingchen-agi/xing4.0-29b-a4b:free` (old free-model runs, not DeepSeek) |
| Slots | global limit 2; 2 slot releases already recorded, 2 holds still occupy slots, **0 available** |
| Container limits | requests 30, tokens 2,000,000, micro-USD 2,000,000, candidate requests 30, candidate concurrency 2, global concurrency 2, models `{}` |

Why `policy_matches=false` matters: `_locked()` refuses every reservation when the stored hash differs from the hash of the current settings (`budget.py:120`). The hash covers all `inference_*` settings plus the provider URL and thinking roles, so it changed when the provider moved to DeepSeek. **Even with a key and a model policy, calls stay blocked until the stored hash is updated.**

## 2. Gates that must all be cleared

1. Policy hash matches the stored row (needs a ledger write).
2. Each model has a certified policy (`INFERENCE_BUDGET_MODELS`).
3. Limits are all above 0 and leave headroom: requests 28/30, candidate requests, tokens 148,863 left.
4. A free slot exists: 2 of 2 slots are held by unknown reservations.

## 3. Proposed values

Prices are the peak, cache-miss prices already recorded in `.env.example` (2026-10-21). Rates are micro-USD per million tokens, the unit `_price()` divides by 1,000,000.

```json
INFERENCE_BUDGET_MODELS = {
  "deepseek-flash":  {"certified": true, "input_cap": 32512, "output_cap": 2500,
                      "input_rate": 300000,  "output_rate": 1200000, "fee": 0},
  "deepseek-v4-pro": {"certified": true, "input_cap": 32512, "output_cap": 3600,
                      "input_rate": 1320000, "output_rate": 3960000, "fee": 0}
}
```

- **Input cap 32,512** = the largest per-role request limit already enforced in `request_input_cap` (32,000 bytes) + 512 framing tokens. A token covers at least one byte, so tokens cannot exceed bytes. This is my derivation, not a provider-certified number (see section 6).
- **Output caps** equal the `max_tokens` the adapter already sends: 2,500 (flash, Profile max), 3,600 (pro, Evaluator max).
- With no `INFERENCE_REQUEST_BOUNDS`, every call reserves the model-level input cap. Without these caps a call would reserve the full ~1M-token context, which is why the 21 Oct live run's single Evaluator hold took 1.4M micro-USD.

Worst-case reservation per call (released down to actual usage when it settles):

| Agent | Model | Tokens reserved | Micro-USD reserved |
|---|---|---|---|
| Profile | flash | 35,012 | 12,754 |
| Planner | pro | 36,112 | 50,836 |
| Interviewer | flash | 32,812 | 10,114 |
| Evaluator | pro | 36,112 | 57,172 |
| Report | flash | 34,112 | 11,674 |

Limits:

| Setting | Now | Proposed | Reason |
|---|---|---|---|
| `INFERENCE_BUDGET_MICRO_USD` | 2,000,000 | **2,000,000 (unchanged)** | $2 hard money ceiling; settled spend so far is 0 |
| `INFERENCE_BUDGET_TOKENS` | 2,000,000 | **3,000,000** | the unknown holds use 1.8M; leaves about 1.15M for real use. Money stays the binding limit |
| `INFERENCE_BUDGET_REQUESTS` | 30 | **200** | one interview is roughly 27 requests (Profile 1, Planner 1, Interviewer 12, Evaluator 12, Report 1) |
| `INFERENCE_CANDIDATE_REQUESTS` | 30 | **200** | counted per user over their lifetime |
| `INFERENCE_GLOBAL_CONCURRENCY` | 2 | **4** | 2 slots are held by unknowns plus 2 live |
| `INFERENCE_CANDIDATE_CONCURRENCY` | 2 | **3** | same; must be at most global |

Rough real cost: about $0.15 to $0.25 per full 12-question interview (Evaluator dominates). $2 therefore allows several interviews, but the dollar figure assumes real usage, not the worst-case reservations above.

## 4. Ledger steps (in order, each reversible except the hash update)

1. **Preconditions (read-only):** no active operations (`interview_operations.active_slot = 1`), stored counters and reservation list captured to confirm nothing moves.
2. **Backup:** `pg_dump` of the live database from the `interviewforge-local-live-db` container into a private folder.
3. **Stop the API container** (single process; `docker stop --time 65`). Keep it stopped, not removed, like the earlier recovery did.
4. **Compute the new policy hash** under the new settings (`app.agents.budget.policy_hash()`).
5. **One ledger write**, following `scripts/recover_local_live.py`: in a single `SessionLocal.begin()` transaction, lock the `application` row, assert not frozen and counters equal to (28, 1,851,137, 0), then set only `policy_hash`. No counter changes, no reservation edits, no deletions. All four unknown holds stay.
6. **Recreate the API container** with the new settings, same DB, secrets, network alias and key (the same recreate I already did for the key).
7. **Verify (read-only):** `/readiness` shows `budget_admission: "available"` and agents `ready: true`; `scripts/inference_status.py` shows `policy_matches: true`, counters unchanged, one or more slots available.
8. **Bounded test (needs your separate go-ahead, it spends money):** start one DevOps interview and read `interview_turns.fallback_reason` / `agent_calls`. Expected: interviewer HTTP 200 and `question_source=dynamic`.

## 5. What this does not do

- No reset, refund or settlement of the four unknown holds; their 1.8M tokens remain counted.
- No further slot release: `hosted_unknown_release_limit` is 2 and 2 releases already exist, so concurrency is raised instead.
- No change to migrations, scoring or schema.
- No production claim: `agents.md` still says Stage 8C and release are not authorized.

## 6. Decisions only you can make

1. **Attestation:** `"certified": true` asserts the caps and prices are correct. The 32,512 cap rests on tokens <= bytes; no one has independently certified it for these models, and the project docs list that as an open gate. Confirm you accept this for local use.
2. **Prices:** confirm against your DeepSeek dashboard; they can change.
3. **Raising the token and request ceilings** and the concurrency limits loosens guards. The $2 limit stays.
4. **Alternative:** instead of editing the live ledger, use a fresh schema/ledger for testing (as the 21 Oct live run did). That leaves the existing ledger untouched but means new sessions use a different database.
5. **The previous `.env` mismatch:** the host `.env` still has budget limits of 0 and SQLite; the container's own environment is what matters. I would update `.env`/`.env.example` to match only if you want the host to stay consistent.
