from fastapi import APIRouter, HTTPException, Query

from app.api.dependencies import CurrentUser
from app.application.coach import CoachResponse, coach_topics
from app.roles.catalog import get_role

router = APIRouter(prefix="/api/learning", tags=["learning"])


@router.get("/coach")
def coach(user: CurrentUser, role_id: str | None = Query(None, max_length=100)) -> CoachResponse:
    if role_id is not None and get_role(role_id) is None:
        raise HTTPException(404, "Role not found")
    return coach_topics(role_id)
