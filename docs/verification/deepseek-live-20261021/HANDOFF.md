# DeepSeek live interview check — 21 October 2026

The live result is **partial**. Profile, Planner and question generation passed real provider and application validation in the corrected synthetic run. Evaluator timed out before returning usage; Report was not reached. This does not establish a completed live interview, evaluator quality, or production readiness.

## Bounded live evidence

Both batches used fresh schemas in the existing disposable PostgreSQL database, separate ledgers and a synthetic consented account. Each run allowed at most five generation POSTs, one per role, and a shared 90-second deadline. The run-specific billing policy reserved the complete documented model context at peak cache-miss rates; it did not claim an exact tokenizer/framing certification or change the normal ledger. Tracing was disabled. The original JSON evidence is preserved.

- [First run](live-run.json): three POSTs. Profile and Planner were accepted; Interviewer returned HTTP 200 and parsed output, but application validation rejected it as `not_one_bounded_question`. The rejected wording was not captured, so its precise defect cannot be reconstructed. All three requests settled.
- [Corrected run](corrected-live-run.json): four POSTs. Profile, Planner and Interviewer were accepted. Profile reused its application cache at session start without another generation. DeepSeek reported 384 cached input tokens for Profile and 256 for Planner. Evaluator hit the application's 15-second deadline without HTTP status or usage. The harness stopped, retaining the unknown liability. No Report generation or further paid retry ran.

The application accepted this generated question:

> When a client sends a signup request with a missing email field, how should the endpoint validate the request and shape its response so the API contract stays clear and compatible for existing clients?

Question acceptance demonstrates the existing bounded-question, objective, novelty and grounding guards for this one synthetic case. It does not prove general question quality. No live evaluator evidence, score-quality result, or completed report is claimed.

## Spending and retained liability

Seven generation POSTs ran in total. Six settled requests total **5,357 micro-USD ($0.005357)** under the conservative peak cache-miss estimate, which deliberately ignores cache discounts. One timed-out Evaluator reservation retains **1,398,377 micro-USD** and **1,052,176 tokens** as an unknown hold. The combined conservative settled-plus-unknown amount is **$1.403734**; it is not an actual invoice charge.

[Preflight](preflight.json) reported an available USD 2.00 balance. One fresh [post-test balance request](post-test-balance.json) reported USD 1.99. That rounded aggregate account balance does not reconcile, settle or refund the timed-out request. No unknown hold was released, no normal ledger was reset, and no further live run followed the timeout.

## Focused repairs

The first failure exposed two source-level format risks: question prompts requested plain question text while the transport requested JSON, and Interviewer parsing could wrap malformed or wrong-schema JSON as a question string. The prompts now consistently request a JSON `question` field, malformed/wrong-schema Interviewer output is rejected, and the outgoing question schema mirrors the existing 20–600 character and one-question-mark constraints. The application validators were not weakened and returned wording is not rewritten to pass them. The corrected run then produced an accepted question.

The Evaluator timeout had a separate confirmed source cause: `_evaluate_with_validation` imposed `shared_deadline(15.0)` despite a configured 45-second model timeout. It now uses the existing role deadline, preserving the default 15 seconds, the configured timeout capped at 60 seconds, the outer operation deadline and one combined deadline across validation attempts. This timeout correction is verified offline only; no further paid call tested it.

The synthetic harness now records the proposed synthetic question before application validation. It never records credentials, request headers or reasoning content.

## Verification and runtime status

Final focused offline results are recorded in [verification.json](verification.json). The previous migration's 686-test result predates these focused fixes. Offline fixtures do not constitute a live Evaluator or Report success.

The normal loopback API retains its blank runtime DeepSeek key and blocked hosted admission. Its 43-table data and existing holds remain unchanged. The supplied root `.env` key was read only into the isolated smoke process; it was not activated in the normal API. Keep one API process. Stage 8C and production release remain unapproved.
