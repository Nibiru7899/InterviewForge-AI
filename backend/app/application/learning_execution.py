"""Transactional learning execution. Activity is never assessment evidence."""

import json
from datetime import UTC

from fastapi import HTTPException
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.application.learning import get_plan, owned_session, register_catalog
from app.infrastructure.crypto import decrypt_bound, encrypt_bound
from app.infrastructure.models import (
    AssessmentReport,
    AssessmentSession,
    CompetencyEvidence,
    InterviewTurn,
    LearningActivity,
    LearningAttempt,
    LearningCycle,
    LearningJourney,
    LearningPlan,
    LearningPlanAction,
    LearningPlanRevision,
    LearningReplanEvent,
    LearningTask,
    User,
    new_id,
)
from app.learning.catalog import RESOURCES, VERSION, digest, nodes, snapshot
from app.learning.evidence import project
from app.learning.execution_schemas import (
    ActivateRequest,
    ActivityRequest,
    ActivityView,
    AssessmentTaskRequest,
    JourneyView,
    TaskView,
)
from app.learning.planner import plan
from app.learning.schemas import Knowledge
from app.roles.catalog import get_role


def required[T](db: Session, model: type[T], identity: str) -> T:
    value = db.get(model, identity)
    assert value is not None, "Learning foreign-key invariant"
    return value


def lock_user(db: Session, user: User) -> None:
    if db.scalar(select(User.id).where(User.id == user.id).with_for_update()) is None:
        raise HTTPException(404, "Account unavailable")


def owned_journey(db: Session, user: User, jid: str) -> LearningJourney:
    row = db.scalar(
        select(LearningJourney).where(LearningJourney.id == jid, LearningJourney.user_id == user.id)
    )
    if row is None:
        raise HTTPException(404, "Learning journey not found")
    return row


def request_marker(db: Session, user: User, key: str, body: object) -> LearningActivity | None:
    existing = db.scalar(
        select(LearningActivity).where(
            LearningActivity.user_id == user.id, LearningActivity.request_key == key
        )
    )
    if existing and existing.request_hash != digest(body):
        raise HTTPException(409, "This request key was used for different learning activity")
    return existing


def record(
    db: Session,
    user: User,
    journey: LearningJourney,
    key: str,
    body: object,
    kind: str,
    task: LearningTask | None = None,
    delta: int = 0,
    notes: str = "",
    reference: str | None = None,
) -> LearningActivity:
    row_id = new_id()
    row = LearningActivity(
        id=row_id,
        user_id=user.id,
        task_id=task.id if task else None,
        cycle_id=journey.cycle_id,
        plan_id=journey.current_plan_id,
        request_key=key,
        request_hash=digest(body),
        kind=kind,
        minutes_delta=delta,
        encrypted_notes=encrypt_bound(notes, f"learning-activity:{user.id}:{row_id}"),
        reference_id=reference,
    )
    db.add(row)
    return row


def budget(db: Session, cycle: LearningCycle) -> tuple[int, int, int]:
    spent = int(
        db.scalar(
            select(func.coalesce(func.sum(LearningActivity.minutes_delta), 0)).where(
                LearningActivity.cycle_id == cycle.id
            )
        )
        or 0
    )
    reserved = int(
        db.scalar(
            select(func.coalesce(func.sum(LearningTask.reserved_minutes), 0))
            .join(LearningJourney, LearningTask.journey_id == LearningJourney.id)
            .where(LearningJourney.cycle_id == cycle.id)
        )
        or 0
    )
    return spent, reserved, max(0, cycle.weekly_minutes - spent - reserved)


def synchronize_tasks(db: Session, journey: LearningJourney) -> None:
    current = get_plan(db, required(db, User, journey.user_id), journey.current_plan_id)
    existing = {
        t.action_key: t
        for t in db.scalars(select(LearningTask).where(LearningTask.journey_id == journey.id))
    }
    for action in current.actions:
        if action.id not in existing:
            db.add(
                LearningTask(journey_id=journey.id, origin_plan_id=current.id, action_key=action.id)
            )
    db.flush()


def activate(db: Session, user: User, plan_id: str, request: ActivateRequest) -> JourneyView:
    lock_user(db, user)
    source = get_plan(db, user, plan_id)
    predecessor = (
        db.scalar(
            select(LearningJourney).where(
                LearningJourney.user_id == user.id,
                LearningJourney.current_plan_id == plan_id,
            )
        )
        if request.new_week
        else None
    )
    body = {"plan_id": plan_id, **request.model_dump(exclude={"idempotency_key"})}
    marker = request_marker(db, user, request.idempotency_key, body)
    if marker:
        return journey_view(db, user, str(marker.reference_id))
    cycle = db.scalar(
        select(LearningCycle).where(
            LearningCycle.user_id == user.id, LearningCycle.active_slot == 1
        )
    )
    if request.new_week or cycle is None:
        if cycle:
            if budget(db, cycle)[1]:
                raise HTTPException(409, "Finish or skip reserved work before starting a new week")
            cycle.active_slot = None
            db.flush()
        cycle = LearningCycle(user_id=user.id, weekly_minutes=source.weekly_minutes)
        db.add(cycle)
        db.flush()
    journey = db.scalar(
        select(LearningJourney).where(
            LearningJourney.cycle_id == cycle.id, LearningJourney.root_plan_id == plan_id
        )
    )
    old = db.scalar(
        select(LearningJourney).where(
            LearningJourney.cycle_id == cycle.id, LearningJourney.active_slot == 1
        )
    )
    if old and (journey is None or old.id != journey.id):
        old.active_slot = None
        db.flush()
    if journey is None:
        journey = LearningJourney(
            user_id=user.id, cycle_id=cycle.id, root_plan_id=plan_id, current_plan_id=plan_id
        )
        db.add(journey)
        db.flush()
        if predecessor:
            # Carry self-reported completion, never old time or assessment credit.
            for prior in db.scalars(
                select(LearningTask).where(
                    LearningTask.journey_id == predecessor.id,
                    LearningTask.state == "completed_as_activity",
                )
            ):
                db.add(
                    LearningTask(
                        journey_id=journey.id,
                        origin_plan_id=prior.origin_plan_id,
                        action_key=prior.action_key,
                        state="completed_as_activity",
                    )
                )
            db.flush()
        # A distinct immutable cycle-specific version is always published.
        publish(db, user, journey, None)
    else:
        journey.active_slot = 1
        publish(db, user, journey, None)
    record(
        db,
        user,
        journey,
        request.idempotency_key,
        body,
        "week_started" if request.new_week else "plan_activated",
        reference=journey.id,
    )
    db.commit()
    return journey_view(db, user, journey.id)


def evidence_scope(db: Session, journey: LearningJourney) -> list[str]:
    root = required(db, LearningPlan, journey.root_plan_id)
    inputs = json.loads(
        decrypt_bound(root.encrypted_snapshot, f"learning:{journey.user_id}:{root.id}:snapshot")
    ).get("inputs", {})
    ids = list(inputs.get("scope", []))
    if not ids and root.assessment_id:
        ids.append(root.assessment_id)
    ids += list(
        db.scalars(
            select(LearningReplanEvent.session_id)
            .where(LearningReplanEvent.journey_id == journey.id)
            .order_by(LearningReplanEvent.created_at, LearningReplanEvent.id)
        )
    )
    return list(
        db.scalars(
            select(AssessmentSession.id)
            .join(AssessmentReport, AssessmentReport.session_id == AssessmentSession.id)
            .where(
                AssessmentSession.id.in_(list(dict.fromkeys(ids))),
                AssessmentSession.user_id == journey.user_id,
            )
            .order_by(
                func.coalesce(AssessmentSession.completed_at, AssessmentReport.created_at),
                AssessmentSession.id,
            )
        )
    )


def projected_knowledge(db: Session, user: User, journey: LearningJourney) -> list[Knowledge]:
    root = get_plan(db, user, journey.root_plan_id)
    role = get_role(root.role_id)
    if role is None:
        raise HTTPException(409, "Target role is no longer available")
    current = {k.topic_id: k for k in root.knowledge}
    # Scope is explicit and ordered. Never query unrelated candidate evidence.
    for sid in evidence_scope(db, journey):
        session = owned_session(db, user, sid)
        if session.role_id != role.id or session.status != "completed":
            continue
        report = db.scalar(select(AssessmentReport).where(AssessmentReport.session_id == sid))
        if report is None:
            continue
        for item in project(db, sid, role, report.facts):
            old = current.get(item.topic_id)
            if not old or not item.evidence_ids and item.state == "not_assessed":
                continue
            if old.state in {
                "demonstrated",
                "supported_weakness",
            } and item.state in {
                "not_assessed",
                "evaluation_unavailable",
                "insufficient_evidence",
            }:
                old.limitations = list(
                    dict.fromkeys(
                        [
                            *old.limitations,
                            "Later inconclusive evidence retained the earlier conclusive result.",
                        ]
                    )
                )
                continue
            if old.state == "contradictory" and item.state != "contradictory":
                from app.application.learning_context import resolved_conflicts
                from app.infrastructure.models import EvidenceContradiction

                competency_id = str(nodes()[item.topic_id]["competency_id"])
                conflicts = list(
                    db.scalars(
                        select(EvidenceContradiction).where(
                            EvidenceContradiction.session_id.in_(evidence_scope(db, journey)),
                            EvidenceContradiction.competency_id == competency_id,
                        )
                    )
                )
                resolved = resolved_conflicts(db, journey.id)
                if not conflicts or not all(
                    c.status == "RESOLVED" or c.id in resolved for c in conflicts
                ):
                    old.limitations.append(
                        "Historical conflict requires an exact validated reconciliation."
                    )
                    continue
            item.evidence_ids = sorted(set(item.evidence_ids + old.evidence_ids))
            item.turn_ids = sorted(set(item.turn_ids + old.turn_ids))
            if old.state == "demonstrated" and item.state == "supported_weakness":
                item.limitations.append(
                    "Earlier strong evidence is retained; repeated later "
                    "weak evidence supports a current remediation need."
                )
            current[item.topic_id] = item
    return list(current.values())


def journey_view(db: Session, user: User, jid: str) -> JourneyView:
    journey = owned_journey(db, user, jid)
    cycle = required(db, LearningCycle, journey.cycle_id)
    current = get_plan(db, user, journey.current_plan_id)
    tasks = {
        t.action_key: t
        for t in db.scalars(select(LearningTask).where(LearningTask.journey_id == jid))
    }
    spent, reserved, remaining = budget(db, cycle)
    views = []
    actions = {a.id: a for a in current.actions}
    for task in tasks.values():
        if task.action_key not in actions:
            origin = get_plan(db, user, task.origin_plan_id)
            old_action = next((a for a in origin.actions if a.id == task.action_key), None)
            if old_action:
                actions[task.action_key] = old_action
    for action in actions.values():
        task = tasks[action.id]
        attempt = db.scalar(
            select(LearningAttempt)
            .where(LearningAttempt.task_id == task.id)
            .order_by(LearningAttempt.created_at.desc(), LearningAttempt.id.desc())
        )
        session = db.get(AssessmentSession, attempt.session_id) if attempt else None
        reason = None
        if not journey.active_slot or not cycle.active_slot:
            reason = "This journey or week is no longer selected"
        elif action.resource_id and not any(
            r.id == action.resource_id and r.available for r in RESOURCES
        ):
            reason = "Resource is currently unavailable"
        elif any(
            dep not in tasks
            or tasks[dep].state not in {"completed_as_activity", "awaiting_assessment", "assessed"}
            for dep in action.depends_on
        ):
            reason = "Complete the preceding task before starting this action"
        elif any(
            dep in tasks
            and dep in actions
            and actions[dep].kind == "planned_reassessment"
            and tasks[dep].state == "assessed"
            and next(
                (k.state for k in current.knowledge if k.topic_id == actions[dep].topic_id),
                "not_assessed",
            )
            != "demonstrated"
            for dep in action.depends_on
        ):
            reason = "The prerequisite assessment did not establish the required foundation"
        elif not task.reserved_minutes and task.state in {
            "available",
            "unavailable",
            "in_progress",
            "assessed",
        }:
            needed = (
                15
                if action.kind in {"diagnostic", "planned_reassessment"}
                else max(0, action.minutes - task.spent_minutes)
            )
            if remaining < needed:
                reason = "Weekly time is insufficient to start this task"
        state = task.state
        if state == "completed_as_activity" and any(
            a.topic_id == action.topic_id
            and a.kind == "planned_reassessment"
            and tasks[a.id].state != "assessed"
            for a in current.actions
        ):
            state = "awaiting_assessment"
        if action.id not in {a.id for a in current.actions} and state == "available":
            state = "superseded"
            reason = "This action is no longer recommended in the current plan"
        if reason and state == "available":
            state = "unavailable" if "Resource" in reason else "planned"
        if not journey.active_slot and state not in {"in_progress", "assessed"}:
            state = "superseded"
        outcome = None
        if session and session.status == "completed":
            report = db.scalar(
                select(AssessmentReport).where(AssessmentReport.session_id == session.id)
            )
            if report:
                role = get_role(current.role_id)
                assert role is not None
                scope = project(db, session.id, role, report.facts)
                outcome = next(
                    (k.state for k in scope if k.topic_id == action.topic_id),
                    "evaluation_unavailable",
                )
        views.append(
            TaskView(
                id=task.id,
                action=action,
                state=state,
                revision=task.revision,
                spent_minutes=task.spent_minutes,
                reserved_minutes=task.reserved_minutes,
                session_id=session.id if session else None,
                session_status=session.status if session else None,
                assessment_outcome=outcome,
                eligible=reason is None,
                blocked_reason=reason,
                source_session_ids=sorted(
                    set(
                        db.scalars(
                            select(CompetencyEvidence.session_id)
                            .join(
                                AssessmentSession,
                                CompetencyEvidence.session_id == AssessmentSession.id,
                            )
                            .where(
                                CompetencyEvidence.id.in_(action.evidence_ids),
                                AssessmentSession.user_id == user.id,
                            )
                        )
                    )
                ),
            )
        )
    revision = db.get(LearningPlanRevision, current.id)
    changes = (
        json.loads(
            decrypt_bound(revision.encrypted_changes, f"learning-changes:{user.id}:{current.id}")
        )
        if revision
        else {}
    )
    pending = (
        db.scalar(
            select(func.count())
            .select_from(LearningReplanEvent)
            .where(LearningReplanEvent.journey_id == jid, LearningReplanEvent.status == "pending")
        )
        or 0
    )
    return JourneyView(
        id=jid,
        root_plan_id=journey.root_plan_id,
        plan_history=[
            journey.root_plan_id,
            *list(
                db.scalars(
                    select(LearningPlanRevision.plan_id).where(
                        LearningPlanRevision.journey_id == jid
                    )
                )
            ),
        ],
        cycle_id=cycle.id,
        active=bool(journey.active_slot and cycle.active_slot),
        plan=current,
        weekly_minutes=cycle.weekly_minutes,
        spent_minutes=spent,
        reserved_minutes=reserved,
        remaining_minutes=remaining,
        overrun_minutes=max(0, spent - cycle.weekly_minutes),
        tasks=views,
        changes=changes,
        pending_replans=pending,
    )


def owned_task(db: Session, user: User, tid: str) -> tuple[LearningTask, LearningJourney, TaskView]:
    task = db.get(LearningTask, tid)
    if task is None:
        raise HTTPException(404, "Learning task not found")
    journey = owned_journey(db, user, task.journey_id)
    view = next((v for v in journey_view(db, user, journey.id).tasks if v.id == tid), None)
    if view is None:
        raise HTTPException(409, "Task has been superseded; review the latest plan")
    return task, journey, view


def activity(db: Session, user: User, tid: str, request: ActivityRequest) -> JourneyView:
    lock_user(db, user)
    body = {"task_id": tid, **request.model_dump(exclude={"idempotency_key"})}
    marker = request_marker(db, user, request.idempotency_key, body)
    task, journey, view = owned_task(db, user, tid)
    if marker:
        return journey_view(db, user, journey.id)
    if request.expected_revision != task.revision:
        raise HTTPException(409, "Task changed; reload before recording activity")
    action = view.action
    if request.kind == "resource_opened" and not action.resource_url:
        raise HTTPException(422, "This task has no external resource")
    if request.kind == "began" and not view.eligible:
        raise HTTPException(409, view.blocked_reason)
    if (
        view.session_id
        and view.session_status != "completed"
        and request.kind not in {"reflection", "resource_opened", "time_correction"}
    ):
        raise HTTPException(
            409, "Finish or pause the linked assessment; activity cannot replace it"
        )
    delta = 0
    if request.kind == "time_correction":
        if request.minutes is None:
            raise HTTPException(422, "Enter total minutes actually spent on this task")
        delta = request.minutes - task.spent_minutes
        task.spent_minutes = request.minutes
        if task.state == "in_progress":
            if view.session_id and view.session_status != "completed":
                started = db.scalar(
                    select(LearningActivity).where(
                        LearningActivity.reference_id == view.session_id,
                        LearningActivity.kind == "assessment_started",
                        LearningActivity.user_id == user.id,
                    )
                )
                baseline = (
                    json.loads(
                        decrypt_bound(
                            started.encrypted_notes, f"learning-activity:{user.id}:{started.id}"
                        )
                    )["spent_at_start"]
                    if started
                    else 0
                )
                task.reserved_minutes = min(15, max(0, baseline + 15 - request.minutes))
            else:
                task.reserved_minutes = max(0, action.minutes - request.minutes)
    elif request.kind == "began":
        if action.kind in {"diagnostic", "planned_reassessment"}:
            raise HTTPException(409, "Use Start diagnostic or Reassess")
        if task.state not in {"available", "in_progress"}:
            raise HTTPException(409, "Task is already completed or skipped")
        if not task.reserved_minutes:
            cycle = required(db, LearningCycle, journey.cycle_id)
            needed = max(0, action.minutes - task.spent_minutes)
            if budget(db, cycle)[2] < needed:
                raise HTTPException(
                    409, "Not enough weekly time; adjust activity or start a new week"
                )
            task.reserved_minutes = needed
        task.state = "in_progress"
    elif request.kind in {"completed", "exercise_attempted"}:
        if action.kind in {"diagnostic", "planned_reassessment"}:
            raise HTTPException(409, "Assessment completion must come from the linked interview")
        if task.state in {"completed_as_activity", "awaiting_assessment", "assessed", "skipped"}:
            raise HTTPException(409, "Activity already recorded; use a time correction")
        total = (
            max(task.spent_minutes, action.minutes) if request.minutes is None else request.minutes
        )
        delta = total - task.spent_minutes
        task.spent_minutes = total
        task.reserved_minutes = 0
        task.state = "completed_as_activity"
    elif request.kind == "skipped":
        task.state, task.reserved_minutes = "skipped", 0
    task.revision += 1
    record(
        db, user, journey, request.idempotency_key, body, request.kind, task, delta, request.notes
    )
    db.commit()
    return journey_view(db, user, journey.id)


def start_assessment(
    db: Session, user: User, tid: str, request: AssessmentTaskRequest
) -> JourneyView:
    lock_user(db, user)
    body = {"task_id": tid, "assessment": True, **request.model_dump(exclude={"idempotency_key"})}
    marker = request_marker(db, user, request.idempotency_key, body)
    task, journey, view = owned_task(db, user, tid)
    if marker:
        return journey_view(db, user, journey.id)
    if view.session_id and view.session_status != "completed":
        record(
            db,
            user,
            journey,
            request.idempotency_key,
            body,
            "assessment_resumed",
            task,
            reference=view.session_id,
        )
        db.commit()
        return journey_view(db, user, journey.id)
    if task.revision != request.expected_revision:
        raise HTTPException(409, "Task changed; reload before starting assessment")
    if not view.eligible:
        raise HTTPException(409, view.blocked_reason)
    if view.action.kind not in {"diagnostic", "planned_reassessment"}:
        raise HTTPException(409, "Select the diagnostic or planned reassessment task")
    cycle = required(db, LearningCycle, journey.cycle_id)
    if budget(db, cycle)[2] < 15:
        raise HTTPException(
            409, "Fifteen estimated minutes are required; start a new week or adjust time"
        )
    from app.application.interviews import _create_next_turn
    from app.application.sessions import create_assessment_session

    current = get_plan(db, user, journey.current_plan_id)
    topic = view.action.topic_id
    purpose = "learning_diagnostic" if view.action.kind == "diagnostic" else "learning_reassessment"
    session, _ = create_assessment_session(
        db,
        user,
        None,
        current.role_id,
        "optimized_adaptive",
        target_competency_ids=[str(nodes()[topic]["competency_id"])],
        commit=False,
    )
    setattr(session, "_learning_metadata_cache", {"purpose": purpose, "topic_id": topic})
    session.question_budget, session.time_budget_seconds = 4, 720
    db.flush()
    study = [a.instructions for a in current.actions if a.topic_id == topic]
    for prior_task in db.scalars(
        select(LearningTask).where(
            LearningTask.journey_id == journey.id,
            LearningTask.state.in_(["completed_as_activity", "awaiting_assessment"]),
        )
    ):
        origin = get_plan(db, user, prior_task.origin_plan_id)
        study.extend(
            a.instructions
            for a in origin.actions
            if a.id == prior_task.action_key and a.topic_id == topic
        )
    context: dict[str, object] = {
        "topic_id": topic,
        "purpose": purpose,
        "plan_id": current.id,
        "action_id": view.action.id,
        "role_id": current.role_id,
        "competency_id": str(nodes()[topic]["competency_id"]),
        "catalog_version": current.catalog_version,
        "learning_content": [a.model_dump() for a in current.actions if a.topic_id == topic],
        "source_session_ids": evidence_scope(db, journey),
        "study_instructions": list(dict.fromkeys(study)),
    }
    from app.learning.catalog import EDGES

    required_topics = {e.prerequisite for e in EDGES if e.dependent == topic and e.kind == "hard"}
    demonstrated = {
        k.topic_id for k in projected_knowledge(db, user, journey) if k.state == "demonstrated"
    }
    context["demonstrated_prerequisites"] = sorted(required_topics & demonstrated)
    context["prerequisites_met"] = required_topics <= demonstrated
    context["graph_version"] = VERSION
    attempt_id = new_id()
    db.add(
        LearningAttempt(
            id=attempt_id,
            task_id=tid,
            plan_id=current.id,
            session_id=session.id,
            purpose=purpose,
            encrypted_context=encrypt_bound(
                json.dumps(context), f"learning-attempt:{user.id}:{attempt_id}"
            ),
        )
    )
    db.flush()
    # Validate a real objective/fallback before committing any empty assessment.
    nested = db.begin_nested()
    try:
        _create_next_turn(db, session, False)
        db.flush()
        valid = db.scalar(select(InterviewTurn.id).where(InterviewTurn.session_id == session.id))
    except HTTPException as error:
        if error.status_code != 409:
            raise
        valid = None
    finally:
        nested.rollback()
    if not valid:
        db.rollback()
        lock_user(db, user)
        task, journey, _ = owned_task(db, user, tid)
        task.state = "unavailable"
        task.revision += 1
        record(
            db,
            user,
            journey,
            request.idempotency_key,
            body,
            "assessment_unavailable",
            task,
            notes="No valid fresh reviewed objective is available; no empty session was created.",
        )
        db.commit()
        return journey_view(db, user, journey.id)
    task.state, task.reserved_minutes = "in_progress", 15
    task.revision += 1
    record(
        db,
        user,
        journey,
        request.idempotency_key,
        body,
        "assessment_started",
        task,
        notes=json.dumps({"spent_at_start": task.spent_minutes}),
        reference=session.id,
    )
    db.commit()
    return journey_view(db, user, journey.id)


def assessment_finalized(db: Session, session: AssessmentSession, report: AssessmentReport) -> None:
    attempt = db.scalar(select(LearningAttempt).where(LearningAttempt.session_id == session.id))
    if attempt is None:
        return
    task = required(db, LearningTask, attempt.task_id)
    journey = required(db, LearningJourney, task.journey_id)
    user = required(db, User, journey.user_id)
    lock_user(db, user)
    key = "assessment-finalized:" + session.id
    if request_marker(db, user, key, {"session_id": session.id}):
        return
    accepted = db.scalar(
        select(CompetencyEvidence.id).where(
            CompetencyEvidence.session_id == session.id,
            CompetencyEvidence.criterion_id == "aggregate",
            CompetencyEvidence.reliability > 0,
        )
    )
    delta = task.reserved_minutes
    task.spent_minutes += delta
    task.reserved_minutes = 0
    task.state = "assessed" if accepted else "unavailable"
    task.revision += 1
    record(
        db,
        user,
        journey,
        key,
        {"session_id": session.id},
        "assessment_completed",
        task,
        delta,
        reference=session.id,
    )
    if accepted:
        enqueue(db, journey, session, report)
    db.flush()


def enqueue(
    db: Session, journey: LearningJourney, session: AssessmentSession, report: AssessmentReport
) -> None:
    fingerprint = digest({"session": session.id, "facts": report.facts})
    if (
        db.scalar(
            select(LearningReplanEvent.id).where(
                LearningReplanEvent.journey_id == journey.id,
                LearningReplanEvent.fingerprint == fingerprint,
            )
        )
        is None
    ):
        accepted = db.scalar(
            select(CompetencyEvidence.id).where(
                CompetencyEvidence.session_id == session.id,
                CompetencyEvidence.reliability > 0,
                CompetencyEvidence.criterion_id == "aggregate",
            )
        )
        db.add(
            LearningReplanEvent(
                journey_id=journey.id,
                session_id=session.id,
                fingerprint=fingerprint,
                status="pending" if accepted else "no_evidence",
            )
        )


def frozen_target(db: Session, user: User, plan_id: str) -> dict[str, object]:
    row = required(db, LearningPlan, plan_id)
    inputs = json.loads(
        decrypt_bound(row.encrypted_snapshot, f"learning:{user.id}:{row.id}:snapshot")
    ).get("inputs", {})
    return dict(inputs.get("target", {}))


def target_importance(db: Session, user: User, plan_id: str, role_id: str) -> dict[str, float]:
    role = get_role(role_id)
    assert role is not None
    importance = {t.id: c.importance for c in role.competencies for t in c.subtopics}
    jd = frozen_target(db, user, plan_id).get("jd")
    if isinstance(jd, dict):
        for requirement in jd.get("requirements", []):
            if isinstance(requirement, dict) and requirement.get("kind") in {
                "required",
                "preferred",
            }:
                for topic_id in requirement.get("topic_ids", []):
                    if topic_id in importance:
                        importance[topic_id] *= 1.35 if requirement["kind"] == "required" else 1.15
    return importance


def publish(db: Session, user: User, journey: LearningJourney, trigger: str | None) -> str:
    register_catalog(db, snapshot())
    root = get_plan(db, user, journey.root_plan_id)
    old = get_plan(db, user, journey.current_plan_id)
    cycle = required(db, LearningCycle, journey.cycle_id)
    spent, reserved, remaining = budget(db, cycle)
    knowledge = projected_knowledge(db, user, journey)
    completed = {
        t.action_key
        for t in db.scalars(
            select(LearningTask).where(
                LearningTask.journey_id == journey.id,
                LearningTask.state.in_(
                    ["completed_as_activity", "awaiting_assessment", "assessed"]
                ),
            )
        )
    }
    fingerprint = digest(
        {
            "journey": journey.id,
            "cycle": cycle.id,
            "knowledge": [k.model_dump() for k in knowledge],
            "scope": evidence_scope(db, journey),
            "remaining": remaining,
            "completed": sorted(completed),
            "policy": "weekly-execution.v3",
        }
    )
    previous = db.scalar(
        select(LearningPlan).where(
            LearningPlan.user_id == user.id, LearningPlan.input_fingerprint == fingerprint
        )
    )
    if previous:
        journey.current_plan_id = previous.id
        synchronize_tasks(db, journey)
        return previous.id
    content = plan(
        root.role_id,
        knowledge,
        max(15, remaining),
        target_importance(db, user, journey.root_plan_id, root.role_id),
        execution=True,
        completed_actions=completed,
        available_minutes=remaining,
    )
    content.policy_version = "weekly-execution.v3"
    content.weekly_minutes = cycle.weekly_minutes
    if remaining == 0:
        content.actions = []
        content.estimated_minutes = 0
        content.limitations.append("Weekly budget exhausted; start a new week explicitly.")
    content.limitations.append(
        f"Recorded {spent} minutes; reserved {reserved}; "
        f"{remaining} minutes available in this weekly cycle."
    )
    old_ids, new_ids = {a.id for a in old.actions}, {a.id for a in content.actions}
    changes = {
        "trigger_session_id": trigger,
        "retained": sorted(old_ids & new_ids),
        "completed": sorted(completed),
        "no_longer_recommended": sorted(old_ids - new_ids - completed),
        "added": sorted(new_ids - old_ids),
        "unassessed": [
            k.topic_id
            for k in knowledge
            if k.state in {"not_assessed", "insufficient_evidence", "evaluation_unavailable"}
        ],
        "supported_weaknesses": [k.topic_id for k in knowledge if k.state == "supported_weakness"],
        "unmet": [u.model_dump() for u in content.unmet],
    }
    row_id = new_id()
    stored = {
        "content": content.model_dump(exclude={"actions"}),
        "target_description": root.target_description,
        "inputs": {
            "scope": evidence_scope(db, journey),
            "root_plan_id": root.id,
            "cycle_id": cycle.id,
            "knowledge": [k.model_dump() for k in knowledge],
            "target": frozen_target(db, user, journey.root_plan_id),
        },
    }
    row = LearningPlan(
        id=row_id,
        user_id=user.id,
        catalog_version=VERSION,
        policy_version=content.policy_version,
        input_fingerprint=fingerprint,
        assessment_id=root.assessment_id,
        target_session_id=root.target_session_id,
        weekly_minutes=cycle.weekly_minutes,
        encrypted_snapshot=encrypt_bound(
            json.dumps(stored), f"learning:{user.id}:{row_id}:snapshot"
        ),
    )
    db.add(row)
    db.flush()
    for ordinal, action in enumerate(content.actions):
        db.add(
            LearningPlanAction(
                plan_id=row_id,
                ordinal=ordinal,
                encrypted_payload=encrypt_bound(
                    action.model_dump_json(), f"learning:{user.id}:{row_id}:action:{ordinal}"
                ),
            )
        )
    db.add(
        LearningPlanRevision(
            plan_id=row_id,
            journey_id=journey.id,
            previous_plan_id=old.id,
            trigger_session_id=trigger,
            encrypted_changes=encrypt_bound(
                json.dumps(changes), f"learning-changes:{user.id}:{row_id}"
            ),
        )
    )
    journey.current_plan_id = row_id
    db.flush()
    synchronize_tasks(db, journey)
    return row_id


def process_pending() -> None:
    from app.infrastructure.database import SessionLocal

    with SessionLocal() as db:
        ids = list(
            db.scalars(
                select(LearningReplanEvent.id)
                .where(LearningReplanEvent.status == "pending")
                .order_by(LearningReplanEvent.created_at)
            )
        )
    for event_id in ids:
        with SessionLocal() as db:
            event = db.get(LearningReplanEvent, event_id)
            journey = db.get(LearningJourney, event.journey_id) if event else None
            user = db.get(User, journey.user_id) if journey else None
            if user is None:
                continue
            if db.scalar(select(User.id).where(User.id == user.id).with_for_update()) is None:
                continue
            assert event is not None and journey is not None
            db.refresh(journey)
            db.refresh(event)
            if event.status != "pending":
                continue
            cycle = required(db, LearningCycle, journey.cycle_id)
            if journey.active_slot and cycle.active_slot:
                event.result_plan_id = publish(db, user, journey, event.session_id)
                event.status = "done"
            else:
                event.status = "superseded"
            db.commit()


def activity_history(
    db: Session, user: User, jid: str, limit: int, offset: int
) -> list[ActivityView]:
    journey = owned_journey(db, user, jid)
    task_ids = select(LearningTask.id).where(LearningTask.journey_id == journey.id)
    plan_ids = select(LearningPlanRevision.plan_id).where(
        LearningPlanRevision.journey_id == journey.id
    )
    rows = db.scalars(
        select(LearningActivity)
        .where(
            LearningActivity.user_id == user.id,
            or_(LearningActivity.task_id.in_(task_ids), LearningActivity.plan_id.in_(plan_ids)),
        )
        .order_by(LearningActivity.created_at.desc(), LearningActivity.id)
        .limit(limit)
        .offset(offset)
    )
    return [
        ActivityView(
            id=r.id,
            task_id=r.task_id,
            plan_id=r.plan_id,
            kind=r.kind,
            minutes_delta=r.minutes_delta,
            notes=decrypt_bound(r.encrypted_notes, f"learning-activity:{user.id}:{r.id}"),
            reference_id=r.reference_id,
            created_at=r.created_at.replace(tzinfo=UTC).isoformat(),
        )
        for r in rows
    ]
