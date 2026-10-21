# Repair Phase 1: question validation — 21 October 2026

Phase 1 is implemented locally. The confirmed baseline-label bypass and the
confirmed majority-class paraphrase rejections are repaired in the current
checkout. Selected scenarios are now checked separately for the two requested
ML topics. This is a bounded deterministic repair, not semantic certification.
Stop here; Evaluator redesign and later release work require separate review.

## Inspection and baseline

Inspected current objective selection/validation, technical probes, quality
checks, deterministic fallback rendering, generation acceptance/fallback callers,
topic evidence definitions, related tests and the learning transfer caller.
The repository already contained extensive local changes; these were preserved.

The first unchanged run of `tests/test_objectives_revision.py` and
`tests/test_stage41_quality.py` could not complete in the sandbox. `.venv` points
at a missing `C:\Anaconda3\python.exe`; `.venv-checkpoint` works. With that
environment, Windows asyncio stalled creating its loopback socket pair, before
the API application lifespan. The stack is preserved in
[baseline.txt](verification/repair-phase1/baseline.txt). No passing initial
whole-run baseline is claimed.

Before runtime edits, the new initial 26 authored wording cases reproduced 18
wrong decisions; the initial new test file produced **18 failed / 57 passed**.
See [reproduction.txt](verification/repair-phase1/reproduction.txt).

After resolving the socket restriction for offline tests, a retrospective
baseline replay removed only this repair's objective/fallback edits **in memory**
from current source. It did not use an archived implementation or reset files.
The two requested existing files contributed **32 passing tests**. Adding the
older Stage 4 and Phase 2 files produced **52 passed / 12 failed**: five Stage 4
and seven Phase 2 transport/accounting tests fail before validation, at durable
admission (`budget_unavailable`). Their fake-transport expectations predate the
current fail-closed admission behavior. Admission was not weakened to satisfy
them. See [replay script](verification/repair-phase1/replay_baseline.py) and
[output](verification/repair-phase1/replayed-baseline.txt). This replay is
retrospective evidence, distinct from the blocked initial run.

## Exact changes

- `backend/app/assessment/objectives.py`: for `ml.fundamentals.baselines` and
  `ml.evaluation.metrics`, topic-name/alias presence no longer bypasses technical
  checks. Content and selected scenario produce separate rejection reasons.
  Other topics retain their existing validation behavior.
- `backend/app/interviews/quality.py`: baseline questions require a reference
  predictor plus either a prediction-rule relationship or a model comparison
  tied to an assessment outcome. Metrics require a metric, a task/error outcome
  and reasoning about their relationship. Canonical precision/false-positive
  paraphrases are recognized. Presentation/CPU probes do not qualify merely by
  mentioning ML terms. Concrete reviewed edge conditions and changed constraints
  are checked separately; saying “edge case” alone is insufficient.
- `backend/app/interviews/fallbacks.py`: render explicit normal, edge and changed
  conditions for both topics across all four evidence methods. The existing
  two-argument caller remains compatible through the default scenario argument.
- `backend/app/application/interviews.py`: pass the selected scenario to fallback
  rendering. Both generated questions and fallbacks continue through independent
  objective and structural/grounding/novelty validation before acceptance.
- `backend/app/learning/transfer.py`: the existing reassessment caller replaced
  scenario-aware fallbacks with a generic transfer case. Render fresh explicit
  non-normal conditions for these two topics, preserving published catalog
  constants, learning formulas, saved plans and interview history.
- `tests/test_phase1_question_validation.py`: source-reviewed authored positives,
  negatives, paraphrases, incidental-label and scenario-drift cases; independent
  method/shape checks; fabricated technology, project identity, rubric disclosure
  and duplicate rejection; 48 combinations of topic × method × scenario × project
  for usable deterministic fallbacks. A restaurant ML forecasting question is a
  positive case, so restaurant context itself is not treated as irrelevant.

These changes do more than broaden acceptable words: they remove the permissive
topic-label shortcut, require complementary technical relationships, and enforce
the selected scenario independently. The checks remain inspectable lexical
contracts and do not prove semantic entailment.

## Final verification

| Check | Result |
| --- | --- |
| Final affected regression run, final runtime source | **225 passed**, 1 dependency deprecation warning |
| Originally requested existing tests, included above | **32 passed** |
| Final authored wording fixtures | **29/29 correct**, 0 false acceptances, 0 false rejections |
| Deterministic fallback matrix, included above | **48/48 passed**, including duplicate rejection |
| Existing Stage 4.1 catalog fallback coverage, included above | **576/576 passed** |
| Affected PostgreSQL checks | Not run; no PostgreSQL changes |
| Ruff check and format check on changed source/tests/evidence scripts | Passed |
| mypy | Passed, 100 source files |

The final 225-test command covered `test_objectives_revision`,
`test_stage41_quality`, `test_phase1_question_validation`, `test_stage41_replays`,
`test_answer_adaptation_repair`, `test_batch2_adaptation`,
`test_dynamic_interviews`, `test_learning_execution`, `test_pre_stage8_repairs`
and `test_stage8a_quality`. See
[verified.txt](verification/repair-phase1/verified.txt).

Reproduce from the repository root in PowerShell:

```powershell
$env:INTERVIEWFORGE_DATABASE_URL='sqlite://'
$env:INTERVIEWFORGE_OPENROUTER_API_KEY=''
.venv-checkpoint\Scripts\python.exe -m pytest tests/test_objectives_revision.py tests/test_stage41_quality.py tests/test_phase1_question_validation.py tests/test_stage41_replays.py tests/test_answer_adaptation_repair.py tests/test_batch2_adaptation.py tests/test_dynamic_interviews.py tests/test_learning_execution.py tests/test_pre_stage8_repairs.py tests/test_stage8a_quality.py -q -p no:cacheprovider --basetemp .tmp-phase1-rerun
$env:PYTHONPATH='backend'
.venv-checkpoint\Scripts\python.exe docs/verification/repair-phase1/measure.py
```

Tests use disposable SQLite and mocked model adapters. No hosted requests, normal
candidate database access, resets, new infrastructure, model changes, scoring
changes, PostgreSQL changes, inference-budget changes, frontend styling,
historical-record changes, commits, pushes or deployment occurred.

## Remaining false decisions and limits

These are **measured residual errors**, recorded separately from passing repair
fixtures in [decisions.json](verification/repair-phase1/decisions.json):

1. False rejection: “With two positive labels among ten thousand training
   examples, how does a majority-class predictor hide missed positives?” passes
   the technical check but its verbal class-count description is not recognized
   by the bounded scenario contract, so it fails
   `does_not_test_selected_scenario`.
2. False acceptance: “How would you compare a simple predictor and a complex
   classifier on held-out predictions to choose names for restaurant dishes?”
   satisfies the lexical technical contract despite the irrelevant final task.
   The renderer does not produce this question, but generated wording with
   deliberately stuffed technical terms can still pass.

The 29 passing cases are development regressions reviewed against executable
topic evidence definitions; they are not independent human labels, a frozen
unseen quality evaluation, calibration evidence or a model-quality estimate.
Scenario enforcement is scoped to the two requested ML topics; other topics
retain the old scenario limitation. Normal operation imposes no exceptional
condition. Evidence-method detection remains phrase-based. Existing project
grounding and novelty checks remain conservative heuristics; they do not prove
that every project assertion is true or every paraphrase is semantically novel.
Difficulty is not semantically estimated by this repair.

The wider legacy adapter tests remain non-green as documented above. No full
backend-suite or production-readiness claim is made. Phase 1 is stopped here;
the Evaluator is unchanged.
