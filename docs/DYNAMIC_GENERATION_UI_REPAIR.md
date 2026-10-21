# Dynamic generation and workspace repair

## Scope

Targeted generation diagnostics, grounding and presentation repair. Assessment formulas,
objective ranking, evidence independence, stopping, encryption and historical answers
remain unchanged. No migration is required.

## Findings and repairs

- A hosted question rejected by validation can cause another objective to be searched
  locally. That local search previously overwrote the original cause with `hosted_disabled`.
  The original generation failure is now retained.
- The live UI previously described every fallback as dynamic generation being unavailable.
  It now distinguishes quality rejection, a slow request, unsuccessful generation and
  historical questions prepared without hosted processing. These messages do not expose
  model IDs, internal validation codes or assessment data.
- The interviewer prompt now receives explicit wording constraints aligned with the
  existing objective validator, including the selected subtopic and evidence-probe terms.
  Validation has not been relaxed to accept irrelevant questions.
- Confirmed hyphenated project names are tokenized consistently with the named-claim
  checker. An unsupported named technology remains rejected.
- Live categories use catalog display names rather than internal competency IDs.
- The workspace now uses consistent line icons, charcoal surfaces, compact typography,
  restrained actions and a resume-readiness row. Recent interviews remain recoverable.
  Existing answer drafts, operations, revision and completed reports are preserved.

## Verification on 2026-10-04

- Backend: 94 tests passed; Ruff check, Ruff format check and mypy passed.
- Frontend: 28 tests passed; ESLint, TypeScript and production build passed.
- OpenAPI types regenerated after the additive `generation_message` response field.
- Confirmed-project grounding and fallback-cause preservation have regression tests.
- A standalone free-provider question passed objective validation in approximately
  1.72 seconds. This is not a quality benchmark or an availability guarantee.
- An isolated authenticated live run completed start, three answers, finish, report,
  export and synthetic-account deletion. All four displayed questions used fallback:
  provider success did not guarantee question acceptance, and timeout/rate-limit
  outcomes were also observed. A follow-up instrumented run returned an interviewer
  timeout and then rate-limit responses. No real candidate answers were submitted.

## Remaining limits

Free-provider availability is not controlled by the application. HTTP 429 responses and
timeouts still require a reference question. The full live run has not demonstrated an
all-dynamic interview; the standalone valid response does not establish that result.
Previously stored questions and historical assessment facts are not regenerated or
rescored by this repair. Prompt changes apply when the next question is prepared.
