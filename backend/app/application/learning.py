"""Owner-scoped immutable learning plan generation and retrieval."""

import json
from datetime import UTC

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.application.report_audit import reviewed_targeting
from app.infrastructure.crypto import decrypt_bound, encrypt_bound
from app.infrastructure.models import (
    AssessmentReport,
    AssessmentSession,
    InterviewTurn,
    LearningCatalog,
    LearningPlan,
    LearningPlanAction,
    LearningPlanRequest,
    RevisionAttempt,
    User,
    new_id,
)
from app.learning.catalog import POLICY, RESOURCES, VERSION, digest, snapshot
from app.learning.evidence import project
from app.learning.planner import plan
from app.learning.schemas import (
    CatalogCoverage,
    CatalogResponse,
    LearningAction,
    PlanContent,
    PlanRequest,
    PlanResponse,
)
from app.roles.catalog import get_active_roles, get_role


def register_catalog(db: Session, catalog: dict[str, object]) -> None:
    catalog_row = db.get(LearningCatalog, VERSION)
    if catalog_row and catalog_row.content_hash != digest(catalog):
        raise HTTPException(409, "Catalog changed without a version update")
    if catalog_row is None:
        # Savepoint also handles first-use catalog insertion across accounts.
        try:
            with db.begin_nested():
                db.add(
                    LearningCatalog(version=VERSION, content_hash=digest(catalog), snapshot=catalog)
                )
                db.flush()
        except IntegrityError:
            catalog_row = db.get(LearningCatalog, VERSION)
            if catalog_row is None or catalog_row.content_hash != digest(catalog):
                raise HTTPException(409, "Catalog version conflict") from None


def catalog_payload() -> CatalogResponse:
    data = snapshot()
    covered = {
        t for r in RESOURCES for t in r.topic_ids if r.available and r.review_status == "reviewed"
    }
    coverage = []
    for role in get_active_roles():
        ids = {t.id for c in role.competencies for t in c.subtopics}
        coverage.append(
            CatalogCoverage(
                role_id=role.id,
                covered_topics=len(ids & covered),
                total_topics=len(ids),
                missing_topic_ids=sorted(ids - covered),
            )
        )
    return CatalogResponse(
        version=VERSION, policy_version=POLICY, content_hash=digest(data), coverage=coverage
    )


def owned_session(db: Session, user: User, session_id: str) -> AssessmentSession:
    row = db.scalar(
        select(AssessmentSession).where(
            AssessmentSession.id == session_id, AssessmentSession.user_id == user.id
        )
    )
    if row is None:
        raise HTTPException(404, "Assessment or target not found")
    return row


def get_plan(db: Session, user: User, plan_id: str) -> PlanResponse:
    row = db.scalar(
        select(LearningPlan).where(LearningPlan.id == plan_id, LearningPlan.user_id == user.id)
    )
    if row is None:
        raise HTTPException(404, "Learning plan not found")
    return payload(db, row)


def payload(db: Session, row: LearningPlan) -> PlanResponse:
    stored = json.loads(
        decrypt_bound(row.encrypted_snapshot, f"learning:{row.user_id}:{row.id}:snapshot")
    )
    actions = [
        LearningAction.model_validate_json(
            decrypt_bound(
                a.encrypted_payload, f"learning:{row.user_id}:{row.id}:action:{a.ordinal}"
            )
        )
        for a in db.scalars(
            select(LearningPlanAction)
            .where(LearningPlanAction.plan_id == row.id)
            .order_by(LearningPlanAction.ordinal)
        )
    ]
    content = PlanContent.model_validate({**stored["content"], "actions": actions})
    return PlanResponse(
        **content.model_dump(),
        id=row.id,
        created_at=row.created_at.replace(tzinfo=UTC).isoformat(),
        input_fingerprint=row.input_fingerprint,
        assessment_id=row.assessment_id,
        target_session_id=row.target_session_id,
        target_description=stored["target_description"],
    )


def generate(db: Session, user: User, request: PlanRequest) -> PlanResponse:
    role = get_role(request.role_id)
    if role is None:
        raise HTTPException(422, "Choose an active target role")
    request_hash = digest(request.model_dump(exclude={"idempotency_key"}))
    # The same lock used by account deletion fences generation against deletion
    # and serializes candidate plan writes on PostgreSQL.
    db.scalar(select(User).where(User.id == user.id).with_for_update())
    marker = db.get(LearningPlanRequest, (user.id, request.idempotency_key))
    if marker:
        if marker.request_hash != request_hash:
            raise HTTPException(409, "This request key was used for different plan inputs")
        return get_plan(db, user, marker.plan_id)
    facts: dict[str, object] = {}
    source_id = None
    assessment = None
    if request.assessment_id:
        assessment = owned_session(db, user, request.assessment_id)
        if assessment.status != "completed":
            raise HTTPException(409, "Choose a finalized assessment")
        report = db.scalar(
            select(AssessmentReport).where(AssessmentReport.session_id == assessment.id)
        )
        if report is None:
            raise HTTPException(409, "Finalized assessment report is not available")
        if assessment.role_id == role.id:
            facts = report.facts
            source_id = assessment.id
    target: dict[str, object] = {"role_id": role.id, "version": role.version}
    if request.target_session_id:
        target_session = owned_session(db, user, request.target_session_id)
        if target_session.role_id != role.id:
            raise HTTPException(422, "The target snapshot must match the selected role")
        if not isinstance(target_session.job_targeting.get("encrypted_review"), str):
            raise HTTPException(409, "Choose an explicitly reviewed frozen JD target")
        target["jd"] = reviewed_targeting(target_session, role)
    knowledge = project(db, source_id, role, facts)
    practiced: set[str] = set()
    practice_ids: list[str] = []
    if source_id:
        for attempt, turn in db.execute(
            select(RevisionAttempt, InterviewTurn)
            .join(InterviewTurn, RevisionAttempt.turn_id == InterviewTurn.id)
            .where(InterviewTurn.session_id == source_id, RevisionAttempt.user_id == user.id)
        ):
            topic = turn.assessment_objective.get("subtopic_id")
            if isinstance(topic, str):
                practiced.add(topic)
                practice_ids.append(attempt.id)
    importance = {t.id: c.importance for c in role.competencies for t in c.subtopics}
    jd = target.get("jd")
    if isinstance(jd, dict):
        for requirement in jd.get("requirements", []):
            if isinstance(requirement, dict) and requirement.get("kind") in {
                "required",
                "preferred",
            }:
                for topic_id in requirement.get("topic_ids", []):
                    if topic_id in importance:
                        importance[topic_id] *= 1.35 if requirement["kind"] == "required" else 1.15
    catalog = snapshot()
    inputs = {
        "request": request.model_dump(exclude={"idempotency_key"}),
        "report_hash": digest(facts),
        "target": target,
        "catalog_hash": digest(catalog),
        "knowledge": [k.model_dump() for k in knowledge],
        "practice_ids": sorted(practice_ids),
        "policy_version": POLICY,
    }
    fingerprint = digest(inputs)
    existing = db.scalar(
        select(LearningPlan).where(
            LearningPlan.user_id == user.id, LearningPlan.input_fingerprint == fingerprint
        )
    )
    try:
        register_catalog(db, catalog)
        if existing is None:
            content = plan(role.id, knowledge, request.weekly_minutes, importance, practiced)
            if assessment and source_id is None:
                content.limitations.append(
                    "Selected assessment has a different role; "
                    "no cross-role knowledge transfer was applied."
                )
            if not source_id:
                content.limitations.append(
                    "No applicable finalized assessment; diagnostic-only plan."
                )
            row_id = new_id()
            stored = {
                "inputs": inputs,
                "target_description": role.name + (" · reviewed JD" if jd else " · role target"),
                "content": content.model_dump(exclude={"actions"}),
            }
            existing = LearningPlan(
                id=row_id,
                user_id=user.id,
                catalog_version=VERSION,
                policy_version=POLICY,
                input_fingerprint=fingerprint,
                assessment_id=request.assessment_id,
                target_session_id=request.target_session_id,
                weekly_minutes=request.weekly_minutes,
                encrypted_snapshot=encrypt_bound(
                    json.dumps(stored), f"learning:{user.id}:{row_id}:snapshot"
                ),
            )
            db.add(existing)
            db.flush()
            for ordinal, action in enumerate(content.actions):
                db.add(
                    LearningPlanAction(
                        plan_id=row_id,
                        ordinal=ordinal,
                        encrypted_payload=encrypt_bound(
                            action.model_dump_json(),
                            f"learning:{user.id}:{row_id}:action:{ordinal}",
                        ),
                    )
                )
        db.add(
            LearningPlanRequest(
                user_id=user.id,
                key=request.idempotency_key,
                request_hash=request_hash,
                plan_id=existing.id,
            )
        )
        db.commit()
    except IntegrityError:
        db.rollback()
        marker = db.get(LearningPlanRequest, (user.id, request.idempotency_key))
        if marker:
            if marker.request_hash != request_hash:
                raise HTTPException(
                    409, "This request key was used for different plan inputs"
                ) from None
            return get_plan(db, user, marker.plan_id)
        existing = db.scalar(
            select(LearningPlan).where(
                LearningPlan.user_id == user.id, LearningPlan.input_fingerprint == fingerprint
            )
        )
        if existing is None:
            raise
        db.add(
            LearningPlanRequest(
                user_id=user.id,
                key=request.idempotency_key,
                request_hash=request_hash,
                plan_id=existing.id,
            )
        )
        db.commit()
    return payload(db, existing)
