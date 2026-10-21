# Stage 6 task and evidence states

Recommendation snapshots never mutate. `LearningTask.state` stores execution facts; the API derives availability, supersession and awaiting-assessment labels from the current plan, dependencies, cycle selection, resource health, budget and independent assessment result.

| Display state | Entry and permitted transitions |
|---|---|
| Planned | Included action blocked by dependency or budget. Becomes available when requirements are met. |
| Available | Active recommendation with usable resources, prerequisites and sufficient remaining allocation. Begin reserves remaining estimated time. |
| In progress | Study begun or active task-linked assessment. Refresh/retry recovers the active attempt. Notes and time corrections do not replace assessment. |
| Completed as activity | Candidate reports study/exercise completion; remaining reservation converts once. No assessment or mastery update. |
| Awaiting assessment | Completed activity has a pending verification action. Underlying activity remains completed. |
| Assessed | Linked session finalized with accepted aggregate evidence. Actual topic outcome can be demonstrated, supported weakness, insufficient or contradictory. A new attempt requires another explicit request; prior attempts remain immutable. |
| Unavailable | Resource unavailable, no valid fresh objective or no accepted evaluation. Never means incorrect. Evaluation failures do not enqueue a successful-evidence replan. |
| Skipped | Explicit candidate decision releases reservation. No ability credit. |
| Superseded | Recommendation or target replaced. Historical activity/report remains; an active assessment remains finishable. |

Resource opening appends an event but changes neither spent time nor ability. Reflections are bound-encrypted and append-only. Time correction appends `new_total - previous_total`, increments revision and adjusts the remaining reservation. Corrections can reveal an overrun; remaining allocation is `max(0, weekly_minutes - spent - reserved)`. A negative correction is not negative learning evidence.

Assessment finalization and its eligible replan event share a transaction. Pending events become `done`, `superseded` or remain pending after rollback. Explicit attachment without accepted evidence becomes `no_evidence`. Successor publication and event completion share a transaction, guarded by candidate ownership, cycle/target selection and a unique fingerprint. Account deletion removes pending work under that same candidate lock.

Each assessment retains its own score/report. The learning projection only composes owner-checked same-role linked evidence. Earlier conclusive evidence survives later inconclusive results. Two numeric estimates alone never imply a semantic contradiction. Historical semantic resolution requires exact validated evidence and appends a resolution reference rather than rewriting the finalized source.
