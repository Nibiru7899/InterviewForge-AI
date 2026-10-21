from typing import cast

from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import or_, select

from app.api.dependencies import CurrentUser, DbSession
from app.application.learning import catalog_payload, generate, get_plan, owned_session, payload
from app.application.learning_execution import (
    activate,
    activity,
    activity_history,
    enqueue,
    journey_view,
    lock_user,
    owned_journey,
    record,
    request_marker,
    start_assessment,
)
from app.application.operations import dispatch_learning
from app.infrastructure.models import (
    AssessmentReport,
    AssessmentSession,
    LearningJourney,
    LearningPlan,
    LearningPlanRevision,
)
from app.learning.execution_schemas import (
    ActivateRequest,
    ActivityRequest,
    ActivityView,
    AssessmentTaskRequest,
    AttachRequest,
    JourneyView,
    LearningAssessmentPurpose,
    LearningOrigin,
)
from app.learning.schemas import CatalogResponse, LearningTarget, PlanRequest, PlanResponse

router = APIRouter(prefix="/api/learning", tags=["learning"])


@router.get("/sessions/{session_id}/origin")
def session_origin(session_id: str, user: CurrentUser, db: DbSession) -> LearningOrigin | None:
    from app.infrastructure.models import LearningAttempt, LearningTask

    owned_session(db, user, session_id)
    attempt = db.scalar(select(LearningAttempt).where(LearningAttempt.session_id == session_id))
    if attempt is None:
        return None
    task = db.get(LearningTask, attempt.task_id)
    assert task is not None
    owned_journey(db, user, task.journey_id)
    return LearningOrigin(
        journey_id=task.journey_id,
        task_id=task.id,
        plan_id=attempt.plan_id,
        purpose=cast(LearningAssessmentPurpose, attempt.purpose),
    )


@router.post("/plans/{plan_id}/activate")
def activate_plan(
    plan_id: str, request: ActivateRequest, user: CurrentUser, db: DbSession
) -> JourneyView:
    return activate(db, user, plan_id, request)


@router.get("/journeys")
def journeys(
    user: CurrentUser,
    db: DbSession,
    limit: int = Query(20, ge=1, le=50),
    offset: int = Query(0, ge=0),
    plan_id: str | None = None,
) -> list[JourneyView]:
    query = select(LearningJourney.id).where(LearningJourney.user_id == user.id)
    if plan_id:
        query = query.where(
            or_(
                LearningJourney.root_plan_id == plan_id,
                LearningJourney.id.in_(
                    select(LearningPlanRevision.journey_id).where(
                        LearningPlanRevision.plan_id == plan_id
                    )
                ),
            )
        )
    ids = db.scalars(query.order_by(LearningJourney.created_at.desc()).limit(limit).offset(offset))
    return [journey_view(db, user, jid) for jid in ids]


@router.get("/journeys/{journey_id}")
def get_journey(journey_id: str, user: CurrentUser, db: DbSession) -> JourneyView:
    return journey_view(db, user, journey_id)


@router.get("/journeys/{journey_id}/activity")
def get_activity(
    journey_id: str,
    user: CurrentUser,
    db: DbSession,
    limit: int = Query(30, ge=1, le=100),
    offset: int = Query(0, ge=0),
) -> list[ActivityView]:
    return activity_history(db, user, journey_id, limit, offset)


@router.post("/tasks/{task_id}/activity")
def task_activity(
    task_id: str, request: ActivityRequest, user: CurrentUser, db: DbSession
) -> JourneyView:
    return activity(db, user, task_id, request)


@router.post("/tasks/{task_id}/assessments")
def task_assessment(
    task_id: str, request: AssessmentTaskRequest, user: CurrentUser, db: DbSession
) -> JourneyView:
    return start_assessment(db, user, task_id, request)


@router.post("/journeys/{journey_id}/assessments")
def attach_assessment(
    journey_id: str, request: AttachRequest, user: CurrentUser, db: DbSession
) -> JourneyView:
    lock_user(db, user)
    journey = owned_journey(db, user, journey_id)
    session = owned_session(db, user, request.session_id)
    source = get_plan(db, user, journey.root_plan_id)
    if session.role_id != source.role_id:
        raise HTTPException(422, "Only an assessment for this target role can be attached")
    report = db.scalar(select(AssessmentReport).where(AssessmentReport.session_id == session.id))
    if session.status != "completed" or report is None:
        raise HTTPException(409, "Attach only a finalized assessment report")
    body = {"journey_id": journey_id, "session_id": session.id}
    if not request_marker(db, user, request.idempotency_key, body):
        enqueue(db, journey, session, report)
        record(
            db,
            user,
            journey,
            request.idempotency_key,
            body,
            "assessment_attached",
            reference=session.id,
        )
        db.commit()
        dispatch_learning()
    return journey_view(db, user, journey_id)


@router.get("/targets")
def targets(user: CurrentUser, db: DbSession) -> list[LearningTarget]:
    return [
        LearningTarget(
            session_id=s.id,
            role_id=s.role_id,
            label=f"Reviewed JD · {s.created_at.date().isoformat()}",
        )
        for s in db.scalars(
            select(AssessmentSession)
            .where(AssessmentSession.user_id == user.id)
            .order_by(AssessmentSession.created_at.desc())
        )
        if s.role_id and isinstance(s.job_targeting.get("encrypted_review"), str)
    ]


@router.get("/catalog")
def catalog(user: CurrentUser) -> CatalogResponse:
    return catalog_payload()


@router.post("/plans")
def create_plan(request: PlanRequest, user: CurrentUser, db: DbSession) -> PlanResponse:
    return generate(db, user, request)


@router.get("/plans")
def plans(
    user: CurrentUser,
    db: DbSession,
    limit: int = Query(20, ge=1, le=50),
    offset: int = Query(0, ge=0),
) -> list[PlanResponse]:
    rows = db.scalars(
        select(LearningPlan)
        .where(LearningPlan.user_id == user.id)
        .order_by(LearningPlan.created_at.desc(), LearningPlan.id)
        .limit(limit)
        .offset(offset)
    )
    return [payload(db, row) for row in rows]


@router.get("/plans/{plan_id}")
def detail(plan_id: str, user: CurrentUser, db: DbSession) -> PlanResponse:
    return get_plan(db, user, plan_id)
