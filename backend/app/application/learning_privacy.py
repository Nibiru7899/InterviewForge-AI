"""Privacy traversal for learning execution records, including pending outbox work."""

import json

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.infrastructure.crypto import decrypt_bound
from app.infrastructure.models import (
    LearningActivity,
    LearningAttempt,
    LearningCycle,
    LearningJourney,
    LearningPlanRevision,
    LearningReplanEvent,
    LearningTask,
    User,
)


def export_execution(db: Session, user: User) -> dict[str, object]:
    journeys = list(db.scalars(select(LearningJourney).where(LearningJourney.user_id == user.id)))
    jids = [j.id for j in journeys]
    tasks = list(db.scalars(select(LearningTask).where(LearningTask.journey_id.in_(jids))))
    tids = [t.id for t in tasks]
    return {
        "cycles": [
            {
                "id": c.id,
                "weekly_minutes": c.weekly_minutes,
                "active": bool(c.active_slot),
                "created_at": c.created_at,
            }
            for c in db.scalars(select(LearningCycle).where(LearningCycle.user_id == user.id))
        ],
        "journeys": [
            {
                "id": j.id,
                "cycle_id": j.cycle_id,
                "root_plan_id": j.root_plan_id,
                "current_plan_id": j.current_plan_id,
                "active": bool(j.active_slot),
            }
            for j in journeys
        ],
        "tasks": [
            {
                "id": t.id,
                "journey_id": t.journey_id,
                "action_key": t.action_key,
                "origin_plan_id": t.origin_plan_id,
                "state": t.state,
                "spent_minutes": t.spent_minutes,
                "reserved_minutes": t.reserved_minutes,
                "revision": t.revision,
            }
            for t in tasks
        ],
        "activity": [
            {
                "id": a.id,
                "task_id": a.task_id,
                "plan_id": a.plan_id,
                "kind": a.kind,
                "minutes_delta": a.minutes_delta,
                "reference_id": a.reference_id,
                "created_at": a.created_at,
                "notes": decrypt_bound(a.encrypted_notes, f"learning-activity:{user.id}:{a.id}"),
            }
            for a in db.scalars(select(LearningActivity).where(LearningActivity.user_id == user.id))
        ],
        "attempts": [
            {
                "id": a.id,
                "task_id": a.task_id,
                "plan_id": a.plan_id,
                "session_id": a.session_id,
                "purpose": a.purpose,
                "context": json.loads(
                    decrypt_bound(a.encrypted_context, f"learning-attempt:{user.id}:{a.id}")
                ),
            }
            for a in db.scalars(select(LearningAttempt).where(LearningAttempt.task_id.in_(tids)))
        ],
        "replan_events": [
            {
                "id": e.id,
                "journey_id": e.journey_id,
                "session_id": e.session_id,
                "status": e.status,
                "result_plan_id": e.result_plan_id,
            }
            for e in db.scalars(
                select(LearningReplanEvent).where(LearningReplanEvent.journey_id.in_(jids))
            )
        ],
        "plan_revisions": [
            {
                "plan_id": r.plan_id,
                "previous_plan_id": r.previous_plan_id,
                "trigger_session_id": r.trigger_session_id,
                "changes": json.loads(
                    decrypt_bound(r.encrypted_changes, f"learning-changes:{user.id}:{r.plan_id}")
                ),
            }
            for r in db.scalars(
                select(LearningPlanRevision).where(LearningPlanRevision.journey_id.in_(jids))
            )
        ],
    }


def delete_execution(db: Session, user: User) -> None:
    jids = select(LearningJourney.id).where(LearningJourney.user_id == user.id)
    tids = select(LearningTask.id).where(LearningTask.journey_id.in_(jids))
    db.execute(delete(LearningActivity).where(LearningActivity.user_id == user.id))
    db.execute(delete(LearningAttempt).where(LearningAttempt.task_id.in_(tids)))
    db.execute(delete(LearningReplanEvent).where(LearningReplanEvent.journey_id.in_(jids)))
    db.execute(delete(LearningPlanRevision).where(LearningPlanRevision.journey_id.in_(jids)))
    db.execute(delete(LearningTask).where(LearningTask.journey_id.in_(jids)))
    db.execute(delete(LearningJourney).where(LearningJourney.user_id == user.id))
    db.execute(delete(LearningCycle).where(LearningCycle.user_id == user.id))
