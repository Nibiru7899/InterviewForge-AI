# ADR 002 — Frozen targets and source-backed answer context

Status: implemented in Batch 2, stages 2–3. No later-stage approval implied.

Use nullable resume references for role assessments, retaining genuine resume/project requirements for project modes. Dummy resumes would conceal missing context and contaminate profile caching, privacy and provenance. Additive migration 0014 preserves existing references; reversal cannot safely manufacture missing resumes.

Freeze candidate-reviewed JD mappings in existing encrypted session metadata. Recomputing priorities from future aliases would change the meaning of a historical target. The optional digest adds stale-review detection while retaining older clients with an explicit legacy-submission status. The same three role namespaces remain; shared concept links express semantic relationships without merging assessed mastery.

Store answer context in a separate normalized table (0015), with exact source spans, turn/hash version, encryption and eligibility. Reusing mastery/evidence rows for mentions would conflate claims with observed ability. A single opaque rolling prompt would lose correction history and exact source accountability. Evaluator proposals are optional, validated independently, and need no additional agent call; conservative local matching preserves useful operation when models fail.

The deterministic selector enforces integrity and breadth before optional familiarity. Maintain the incumbent weight default until comparative evidence establishes a reliable advantage. New ratio variants are bounded preferences; the small synthetic comparison did not distinguish them. Separate ordinary and contradiction diagnostic limits preserve explicit reconciliation while bounding follow-up work.

Existing SQL state, unique keys, durable operations and commit fencing remain authoritative. End Evaluator read/retry transactions before network waits, then persist evidence and context through the existing fenced update. No second gateway, checkpointer, database service or duplicate usage ledger is justified.

Trade-offs: conservative aliases miss paraphrases; finite source windows can reject long clauses; bounded preferences can leave some context unexplored. Target depths are software policy rather than calibrated human difficulty. Real model usage/quality and PostgreSQL concurrency remain unverified. Revisit with reviewed candidate examples, expert ratings, consented free-provider token/latency measurements and disposable PostgreSQL recovery tests. Never use normal candidate data to fill these evidence gaps.
