# Adaptive interviewing repair

The reported interview is session `d134426c-5ec1-4d3f-a634-abe2581b9f54`.
Its four persisted questions were inspected using a PostgreSQL read-only
transaction. No answers, resumes, prompts or credentials were printed. Historical
turns were not regenerated or rewritten.

## What actually happened

| Turn | Persisted source | Why |
|---|---|---|
| Q1 `d6d174b2…` | Deterministic fallback | Real Interviewer HTTP 200, schema parsed, question rejected: `does_not_test_evidence_objective` |
| Q2 `cf946fc2…` | Accepted real AI (`dynamic`) | Real Interviewer HTTP 200 and application validation accepted |
| Q3 `f5492509…` | Deterministic fallback | Real Interviewer HTTP 200, question rejected: `does_not_test_selected_subtopic` |
| Q4 `fe24df16…` | Deterministic fallback | Real Interviewer HTTP 200, question rejected: `does_not_test_selected_subtopic` |

These calls used the configured Dots free model through OpenRouter. This is
existing saved runtime evidence, not new hosted execution by this repair.
The failures in this interview were **application validation**, not concurrency
or budget denial. Rejected provider wording was not retained, so it is not
possible to establish whether those particular checks were false rejections or
the model drifted off target. Validators were not weakened to conceal this.

After Q1, an initially rejected evaluation was retried and accepted. The saved
deterministic action was `increase_difficulty`; Q2 stayed on baseline comparisons
with a decision objective. After Q2, accepted evaluation again requested increased
difficulty. The rejected Q3 generation was replaced by a stock baseline validation
probe. After Q3, both evaluation attempts were rejected; the last attempt cited a
quote absent from the answer. With no accepted evaluation, the old code silently
defaulted to `switch_competency`, producing the generic metrics Q4 fallback.
Personalizing Q2 from the resume did not establish answer-aware semantic quality.

## Fixes

- Enabled the existing criterion-targeted flag after focused regression testing.
  It previously defaulted off from the experimental mathematical checkpoint.
  The lowest accepted criterion below 0.45 maps through existing versioned
  concept/mechanism, tradeoff/decision, verification/validation metadata. Rubric
  order breaks ties. Contradictions retain priority; a verification follow-up
  cannot recursively force more criterion follow-ups.
- Generation receives the previous question, bounded answer excerpt, accepted
  criterion evidence, evaluation availability and approved criterion target.
  Candidate statements remain attributed, untrusted statements; accepted source
  locations are not certification of technical truth. Scores stay out of live UI.
- The prompt now supplies a concrete approved reference and explicitly keeps the
  selected subtopic/method authoritative over resume personalization. No extra
  model call or retry was added. Provider improvement remains to be measured.
- Follow-up references and offline wording address the preceding approach.
  Versioned technical probes for baseline comparisons, generalization and metrics
  ask about held-out tests, learning curves, leakage, precision or recall rather
  than resetting to an independent generic stock question.
- Unavailable evaluation produces one bounded clarification, not an inferred
  technical deficit. It persists an explicit deterministic action and the UI
  discloses that evaluation was unavailable. Existing coverage, prerequisites,
  difficulty, question/time and follow-up guards still own eligibility.
- A changed scenario label alone cannot reuse the same topic/method probe in a
  session. A single targeted criterion clarification can revisit that method
  with different follow-up wording. Full candidate wording history screens both
  AI and fallback output. This is conservative deterministic protection, not a
  universal semantic-equivalence detector.
- Validation failures now populate the Interviewer AgentCall failure code; the
  original failure details survive fallback-objective search. Final invalid
  Evaluator output retains `evidence_validation_rejected` on every attempt.
- The frontend requires **Continue with this offline question** or **Pause
  interview** before answering a saved fallback. The choice is scoped to owner,
  session and turn in browser session storage; it is a UI safeguard, not a new
  server authorization rule. Enabling AI affects future questions and does not
  silently regenerate the saved one. Pausing stops the existing active timer.

## Concrete controlled examples

Starting from the same ML generalization question, scripted accepted evaluations
produce these distinct technical targets:

| Answer evidence in the controlled fixture | Next probe |
|---|---|
| Correct training/held-out comparison | Which learning-curve result favors regularization over more model capacity? |
| Confidently wrong training-accuracy-only explanation | How would training and held-out learning curves change with more training examples if overfitting is the cause? |
| Partial answer without verification | What controlled test separates overfitting from leakage using independent held-out examples? |
| Vague answer | A concrete mechanism clarification, tied to the quoted answer |
| Contradictory accepted evidence | Existing reconciliation diagnostic takes priority |
| Invalid/unavailable evaluation | Unscored clarification; no fabricated criterion gap |

These prove application branching and context handling using fake providers.
They do **not** prove that a real Evaluator will identify those cases correctly.
See `verification/answer-adaptation-repair/answer-examples.json` for the actual
synthetic input and output wording and `runtime-before.json` for saved provenance.

## Verification and runtime

Detailed commands/results and post-restart preservation evidence are in
[the handoff](verification/answer-adaptation-repair/HANDOFF.md).
No migration, model switch, cap/concurrency change or new agent was introduced.
No hosted generation or metadata request was issued during this repair.
New generated turns use the new behavior; Q1–Q4 retain their original provenance.

Still unverified: real-provider follow-up usefulness, actual reduction in model
validation rejection, semantic correctness of new real evaluations and the next
live interview trajectory. These need separate hosted-inference authorization.
