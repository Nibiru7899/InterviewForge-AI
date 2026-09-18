import hashlib

from fastapi import APIRouter, HTTPException, UploadFile, status
from sqlalchemy import select

from app.agents.contracts import CandidateProfileOutput
from app.agents.openrouter import AgentRole, model_readiness
from app.agents.provider import get_agent_adapter
from app.agents.services import profile_resume
from app.api.dependencies import CurrentUser, DbSession
from app.api.schemas import (
    AnswerRequest,
    AuthResponse,
    ClarificationRequest,
    ClarificationResponse,
    CompetencyResponse,
    ConsentRequest,
    ConsentResponse,
    CreateSessionRequest,
    DeleteAccountRequest,
    LiveSessionResponse,
    LoginRequest,
    ProgressResponse,
    ProjectResponse,
    ProjectUpdateRequest,
    RegisterRequest,
    ReportResponse,
    ResumeConfirmationRequest,
    ResumeConfirmationResponse,
    ResumeResponse,
    RoleResponse,
    SessionResponse,
    UserResponse,
)
from app.application.interviews import (
    clarify_interview,
    current_interview,
    finish_interview,
    pause_interview,
    start_or_resume_interview,
    submit_answer,
)
from app.application.privacy import delete_candidate_account, export_candidate_data
from app.application.reports import ensure_report, progress_payload, report_payload
from app.application.sessions import create_assessment_session
from app.auth.security import create_access_token, hash_password, verify_password
from app.infrastructure.crypto import decrypt_text, encrypt_text
from app.infrastructure.models import (
    AgentCall,
    AssessmentSession,
    Consent,
    Resume,
    ResumeProject,
    ResumeSpan,
    ResumeVersion,
    User,
)
from app.resumes.projects import (
    confirm_project,
    create_project_candidates,
    owned_project,
    project_payload,
    replace_unconfirmed_with_profile_projects,
    update_project,
)
from app.resumes.service import extract_and_redact, redact_pii
from app.roles.catalog import get_active_roles

router = APIRouter(prefix="/api")


def _extract_projects(db: DbSession, user: User, version: ResumeVersion, text: str) -> None:
    spans = list(
        db.scalars(
            select(ResumeSpan)
            .where(ResumeSpan.resume_version_id == version.id)
            .order_by(ResumeSpan.start_offset)
        )
    )
    span_payload = [
        {"id": item.id, "start_offset": item.start_offset, "end_offset": item.end_offset}
        for item in spans
    ]
    allowed = {item.id for item in spans}
    consent = db.scalar(select(Consent).where(Consent.user_id == user.id))
    added = 0
    if consent and consent.hosted_processing:
        result = profile_resume(get_agent_adapter(), text, span_payload)
        db.add(
            AgentCall(
                resume_version_id=version.id,
                agent_role=AgentRole.PROFILE.value,
                model_id=result.model_id,
                outcome=result.outcome,
                failure_code=result.failure_code,
                latency_ms=result.latency_ms,
            )
        )
        profile = result.payload if isinstance(result.payload, CandidateProfileOutput) else None
        if profile and all(
            all(span_id in allowed for span_id in project.span_ids) for project in profile.projects
        ):
            added = replace_unconfirmed_with_profile_projects(db, version, text, profile)
    if not added:
        create_project_candidates(db, version, text)


def _user_response(user: User) -> UserResponse:
    return UserResponse(id=user.id, email=user.email)


@router.post("/auth/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: DbSession) -> AuthResponse:
    email = str(payload.email).lower()
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(status_code=409, detail="An account with that email already exists")
    user = User(email=email, password_hash=hash_password(payload.password))
    db.add(user)
    db.commit()
    db.refresh(user)
    return AuthResponse(access_token=create_access_token(user.id))


@router.post("/auth/login", response_model=AuthResponse)
def login(payload: LoginRequest, db: DbSession) -> AuthResponse:
    user = db.scalar(select(User).where(User.email == str(payload.email).lower()))
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    return AuthResponse(access_token=create_access_token(user.id))


@router.get("/auth/me", response_model=UserResponse)
def me(user: CurrentUser) -> UserResponse:
    return _user_response(user)


@router.put("/consent", response_model=ConsentResponse)
def update_consent(payload: ConsentRequest, user: CurrentUser, db: DbSession) -> ConsentResponse:
    consent = db.scalar(select(Consent).where(Consent.user_id == user.id))
    if consent is None:
        consent = Consent(user_id=user.id)
        db.add(consent)
    consent.hosted_processing = payload.hosted_processing
    consent.long_term_memory = payload.long_term_memory
    db.commit()
    db.refresh(consent)
    return ConsentResponse(
        hosted_processing=consent.hosted_processing,
        long_term_memory=consent.long_term_memory,
        updated_at=consent.updated_at,
    )


@router.get("/consent", response_model=ConsentResponse)
def get_consent(user: CurrentUser, db: DbSession) -> ConsentResponse:
    consent = db.scalar(select(Consent).where(Consent.user_id == user.id))
    if consent is None:
        consent = Consent(user_id=user.id)
        db.add(consent)
        db.commit()
        db.refresh(consent)
    return ConsentResponse(
        hosted_processing=consent.hosted_processing,
        long_term_memory=consent.long_term_memory,
        updated_at=consent.updated_at,
    )


@router.post("/resumes", response_model=ResumeResponse, status_code=status.HTTP_201_CREATED)
async def upload_resume(user: CurrentUser, db: DbSession, file: UploadFile) -> ResumeResponse:
    redacted_text, _ = await extract_and_redact(file)
    resume = Resume(
        user_id=user.id,
        original_filename=file.filename or "resume",
        mime_type=file.content_type or "",
        encrypted_redacted_text=encrypt_text(redacted_text),
    )
    db.add(resume)
    db.commit()
    db.refresh(resume)
    return ResumeResponse(
        id=resume.id,
        original_filename=resume.original_filename,
        redacted_text=redacted_text,
        is_confirmed=False,
    )


@router.get("/resumes", response_model=list[ResumeResponse])
def list_resumes(user: CurrentUser, db: DbSession) -> list[ResumeResponse]:
    resumes = list(
        db.scalars(
            select(Resume).where(Resume.user_id == user.id).order_by(Resume.created_at.desc())
        )
    )
    responses: list[ResumeResponse] = []
    for item in resumes:
        version = (
            db.get(ResumeVersion, item.confirmed_version_id) if item.confirmed_version_id else None
        )
        encrypted_text = (
            version.encrypted_redacted_text if version else item.encrypted_redacted_text
        )
        responses.append(
            ResumeResponse(
                id=item.id,
                original_filename=item.original_filename,
                redacted_text=decrypt_text(encrypted_text),
                is_confirmed=version is not None,
            )
        )
    return responses


@router.post("/resumes/{resume_id}/confirm", response_model=ResumeConfirmationResponse)
def confirm_resume(
    resume_id: str, payload: ResumeConfirmationRequest, user: CurrentUser, db: DbSession
) -> ResumeConfirmationResponse:
    resume = db.get(Resume, resume_id)
    if resume is None or resume.user_id != user.id:
        raise HTTPException(status_code=404, detail="Resume not found")
    text = redact_pii(payload.corrected_redacted_text.strip())
    version = ResumeVersion(
        resume_id=resume.id,
        encrypted_redacted_text=encrypt_text(text),
        source_hash=hashlib.sha256(text.encode()).hexdigest(),
    )
    db.add(version)
    db.flush()
    cursor = 0
    for index, line in enumerate(text.splitlines()):
        if not line:
            cursor += 1
            continue
        start = text.find(line, cursor)
        end = start + len(line)
        db.add(
            ResumeSpan(
                id=f"{version.id}:line:{index}",
                resume_version_id=version.id,
                start_offset=start,
                end_offset=end,
            )
        )
        cursor = end
    db.flush()
    _extract_projects(db, user, version, text)
    resume.confirmed_version_id = version.id
    db.commit()
    db.refresh(version)
    return ResumeConfirmationResponse(
        resume_id=resume.id, version_id=version.id, confirmed_at=version.confirmed_at
    )


@router.get("/resumes/{resume_id}/projects", response_model=list[ProjectResponse])
def list_resume_projects(resume_id: str, user: CurrentUser, db: DbSession) -> list[ProjectResponse]:
    resume = db.get(Resume, resume_id)
    if resume is None or resume.user_id != user.id:
        raise HTTPException(status_code=404, detail="Resume not found")
    if resume.confirmed_version_id is None:
        raise HTTPException(status_code=409, detail="Resume must be confirmed first")
    projects = list(
        db.scalars(
            select(ResumeProject).where(
                ResumeProject.resume_version_id == resume.confirmed_version_id
            )
        )
    )
    return [ProjectResponse.model_validate(project_payload(item)) for item in projects]


@router.post("/resumes/{resume_id}/projects/extract", response_model=list[ProjectResponse])
def extract_resume_projects(
    resume_id: str, user: CurrentUser, db: DbSession
) -> list[ProjectResponse]:
    resume = db.get(Resume, resume_id)
    if resume is None or resume.user_id != user.id:
        raise HTTPException(status_code=404, detail="Resume not found")
    version = (
        db.get(ResumeVersion, resume.confirmed_version_id) if resume.confirmed_version_id else None
    )
    if version is None:
        raise HTTPException(status_code=409, detail="Resume must be confirmed first")
    text = decrypt_text(version.encrypted_redacted_text)
    for item in list(
        db.scalars(
            select(ResumeProject).where(
                ResumeProject.resume_version_id == version.id,
                ResumeProject.is_confirmed.is_(False),
            )
        )
    ):
        db.delete(item)
    db.flush()
    _extract_projects(db, user, version, text)
    db.commit()
    return list_resume_projects(resume_id, user, db)


@router.patch("/resumes/{resume_id}/projects/{project_id}", response_model=ProjectResponse)
def edit_resume_project(
    resume_id: str,
    project_id: str,
    payload: ProjectUpdateRequest,
    user: CurrentUser,
    db: DbSession,
) -> ProjectResponse:
    project = owned_project(db, user, project_id)
    version = db.get(ResumeVersion, project.resume_version_id)
    if version is None or version.resume_id != resume_id:
        raise HTTPException(status_code=404, detail="Project not found")
    update_project(project, payload.model_dump())
    db.commit()
    return ProjectResponse.model_validate(project_payload(project))


@router.post("/resumes/{resume_id}/projects/{project_id}/confirm", response_model=ProjectResponse)
def confirm_resume_project(
    resume_id: str, project_id: str, user: CurrentUser, db: DbSession
) -> ProjectResponse:
    project = owned_project(db, user, project_id)
    version = db.get(ResumeVersion, project.resume_version_id)
    if version is None or version.resume_id != resume_id:
        raise HTTPException(status_code=404, detail="Project not found")
    confirm_project(project)
    db.commit()
    return ProjectResponse.model_validate(project_payload(project))


def _session_project_name(db: DbSession, session: AssessmentSession) -> str | None:
    if session.selected_project_id is None:
        return None
    project = db.get(ResumeProject, session.selected_project_id)
    return str(project_payload(project)["name"]) if project else None


def _session_response(db: DbSession, session: AssessmentSession) -> SessionResponse:
    role = next((item for item in get_active_roles() if item.id == session.role_id), None)
    project_name = _session_project_name(db, session)
    return SessionResponse(
        id=session.id,
        role_id=session.role_id,
        role_name=role.name if role else None,
        role_version=session.role_version,
        display_title=project_name or (role.name if role else "Project Deep Dive"),
        status=session.status,
        mode=session.mode or "adaptive_role",
        project_name=project_name,
        parent_session_id=session.parent_session_id,
        target_competency_names=[
            item.name for item in role.competencies if item.id in session.target_competency_ids
        ]
        if role
        else [],
        competency_count=len(session.skill_states),
        created_at=session.created_at,
    )


@router.get("/roles", response_model=list[RoleResponse])
def list_roles(user: CurrentUser) -> list[RoleResponse]:
    return [
        RoleResponse(
            id=role.id,
            name=role.name,
            version=role.version,
            competencies=[
                CompetencyResponse(
                    id=item.id,
                    name=item.name,
                    definition=item.definition,
                    importance=item.importance,
                    version=item.version,
                )
                for item in role.competencies
            ],
        )
        for role in get_active_roles()
    ]


@router.post("/sessions", response_model=SessionResponse, status_code=status.HTTP_201_CREATED)
def create_session(
    payload: CreateSessionRequest, user: CurrentUser, db: DbSession
) -> SessionResponse:
    session, _ = create_assessment_session(
        db,
        user,
        payload.resume_id,
        payload.role_id,
        payload.policy,
        payload.mode,
        payload.project_id,
    )
    return _session_response(db, session)


@router.get("/sessions/{session_id}", response_model=SessionResponse)
def get_session(session_id: str, user: CurrentUser, db: DbSession) -> SessionResponse:
    session = db.get(AssessmentSession, session_id)
    if session is None or session.user_id != user.id:
        raise HTTPException(status_code=404, detail="Session not found")
    return _session_response(db, session)


@router.get("/sessions", response_model=list[SessionResponse])
def list_sessions(user: CurrentUser, db: DbSession) -> list[SessionResponse]:
    sessions = list(
        db.scalars(
            select(AssessmentSession)
            .where(AssessmentSession.user_id == user.id)
            .order_by(AssessmentSession.created_at.desc())
        )
    )
    return [_session_response(db, item) for item in sessions]


@router.post("/sessions/{session_id}/start", response_model=LiveSessionResponse)
def start_interview(session_id: str, user: CurrentUser, db: DbSession) -> LiveSessionResponse:
    return LiveSessionResponse.model_validate(start_or_resume_interview(db, user, session_id))


@router.get("/sessions/{session_id}/live", response_model=LiveSessionResponse)
def get_live_interview(session_id: str, user: CurrentUser, db: DbSession) -> LiveSessionResponse:
    return LiveSessionResponse.model_validate(current_interview(db, user, session_id))


@router.post("/sessions/{session_id}/answers", response_model=LiveSessionResponse)
def answer_interview(
    session_id: str, payload: AnswerRequest, user: CurrentUser, db: DbSession
) -> LiveSessionResponse:
    return LiveSessionResponse.model_validate(
        submit_answer(db, user, session_id, payload.answer, payload.idempotency_key)
    )


@router.post("/sessions/{session_id}/pause", response_model=LiveSessionResponse)
def pause_live_interview(session_id: str, user: CurrentUser, db: DbSession) -> LiveSessionResponse:
    return LiveSessionResponse.model_validate(pause_interview(db, user, session_id))


@router.post("/sessions/{session_id}/resume", response_model=LiveSessionResponse)
def resume_live_interview(session_id: str, user: CurrentUser, db: DbSession) -> LiveSessionResponse:
    return LiveSessionResponse.model_validate(start_or_resume_interview(db, user, session_id))


@router.post("/sessions/{session_id}/finish", response_model=LiveSessionResponse)
def finish_live_interview(session_id: str, user: CurrentUser, db: DbSession) -> LiveSessionResponse:
    return LiveSessionResponse.model_validate(finish_interview(db, user, session_id))


@router.post("/sessions/{session_id}/clarifications", response_model=ClarificationResponse)
def clarify_live_interview(
    session_id: str, payload: ClarificationRequest, user: CurrentUser, db: DbSession
) -> ClarificationResponse:
    return ClarificationResponse.model_validate(
        clarify_interview(db, user, session_id, payload.request)
    )


@router.get("/sessions/{session_id}/report", response_model=ReportResponse)
def get_report(session_id: str, user: CurrentUser, db: DbSession) -> ReportResponse:
    session = db.get(AssessmentSession, session_id)
    if session is None or session.user_id != user.id:
        raise HTTPException(status_code=404, detail="Session not found")
    report = ensure_report(db, user, session)
    db.commit()
    return ReportResponse.model_validate(report_payload(report))


@router.get("/sessions/{session_id}/skill-gaps")
def get_skill_gaps(session_id: str, user: CurrentUser, db: DbSession) -> dict[str, object]:
    session = db.get(AssessmentSession, session_id)
    if session is None or session.user_id != user.id:
        raise HTTPException(status_code=404, detail="Session not found")
    report = ensure_report(db, user, session)
    payload = report_payload(report)
    return {
        "skill_gaps": payload["skill_gaps"],
        "coverage_limitations": payload["coverage_limitations"],
        "practice_roadmap": payload["practice_roadmap"],
    }


@router.post(
    "/sessions/{session_id}/skill-gaps/{competency_id}/practice",
    response_model=SessionResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_gap_practice(
    session_id: str, competency_id: str, user: CurrentUser, db: DbSession
) -> SessionResponse:
    parent = db.get(AssessmentSession, session_id)
    if parent is None or parent.user_id != user.id:
        raise HTTPException(status_code=404, detail="Session not found")
    report = ensure_report(db, user, parent)
    gaps = report_payload(report)["skill_gaps"]
    if not isinstance(gaps, list) or not any(
        isinstance(item, dict) and item.get("competency_id") == competency_id for item in gaps
    ):
        raise HTTPException(status_code=409, detail="This competency is not a verified skill gap")
    version = db.get(ResumeVersion, parent.resume_version_id)
    if version is None:
        raise HTTPException(status_code=409, detail="Resume version is unavailable")
    session, role = create_assessment_session(
        db,
        user,
        version.resume_id,
        parent.role_id,
        parent.policy,
        "skill_gap_focus",
        parent_session_id=parent.id,
        target_competency_ids=[competency_id],
    )
    if role is None:
        raise HTTPException(status_code=409, detail="Role catalog version is unavailable")
    target_name = next(item.name for item in role.competencies if item.id == competency_id)
    return SessionResponse(
        id=session.id,
        role_id=role.id,
        role_name=role.name,
        role_version=role.version,
        display_title=target_name,
        status=session.status,
        mode=session.mode,
        project_name=None,
        parent_session_id=parent.id,
        target_competency_names=[target_name],
        competency_count=len(role.competencies),
        created_at=session.created_at,
    )


@router.get("/progress", response_model=list[ProgressResponse])
def get_progress(user: CurrentUser, db: DbSession) -> list[ProgressResponse]:
    return [ProgressResponse.model_validate(item) for item in progress_payload(db, user)]


@router.get("/privacy/export")
def export_privacy_data(user: CurrentUser, db: DbSession) -> dict[str, object]:
    return export_candidate_data(db, user)


@router.delete("/privacy/account", status_code=status.HTTP_204_NO_CONTENT)
def delete_account(payload: DeleteAccountRequest, user: CurrentUser, db: DbSession) -> None:
    if not delete_candidate_account(db, user, payload.password):
        raise HTTPException(status_code=401, detail="Password is incorrect")


@router.get("/models/readiness")
def get_model_readiness(user: CurrentUser) -> dict[str, object]:
    del user
    return model_readiness()
