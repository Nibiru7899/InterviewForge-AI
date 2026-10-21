import hashlib
from datetime import date

from fastapi import APIRouter, HTTPException, Query, Request, UploadFile, status
from sqlalchemy import select, update

from app.agents.deepseek import model_readiness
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
    JobTargetRequest,
    LiveSessionResponse,
    LoginRequest,
    OperationRequest,
    OperationResponse,
    ProgressResponse,
    ProjectResponse,
    ProjectUpdateRequest,
    RegisterRequest,
    ReportResponse,
    ResumeConfirmationRequest,
    ResumeConfirmationResponse,
    ResumeResponse,
    RevisionAttemptRequest,
    RevisionBookmarkRequest,
    RevisionQuestionResponse,
    RoleResponse,
    SessionResponse,
    TranscriptionResponse,
    UserResponse,
)
from app.application.interviews import (
    clarify_interview,
    current_interview,
    pause_interview,
)
from app.application.job_targeting import map_job_description
from app.application.operations import (
    create_operation,
    current_operation,
    dispatch,
    operation_payload,
    owned_operation,
    require_idle,
    run_operation,
)
from app.application.privacy import delete_candidate_account, export_candidate_data
from app.application.profiles import confirmed_profile
from app.application.reports import ensure_report, progress_payload, report_payload
from app.application.research import study_export
from app.application.revision import (
    bookmark_question,
    list_revision,
    owned_turn,
    revision_payload,
    save_attempt,
)
from app.application.sessions import create_assessment_session, delete_assessment_session
from app.application.transcription import transcribe
from app.auth.security import create_access_token, hash_password, verify_password
from app.infrastructure.crypto import decrypt_bound, decrypt_text, encrypt_bound, encrypt_text
from app.infrastructure.models import (
    AssessmentSession,
    InterviewTurn,
    Resume,
    ResumeProject,
    ResumeSpan,
    ResumeVersion,
    User,
    new_id,
)
from app.resumes.projects import (
    confirm_project,
    create_project_candidates,
    owned_project,
    project_payload,
    replace_unconfirmed_with_profile_projects,
    update_project,
)
from app.resumes.service import ExtractedDocument, extract_document, redact_pii
from app.resumes.structured import SKILL_ALIASES, CandidateResume, structure_resume
from app.roles.catalog import get_active_roles, get_role

router = APIRouter(prefix="/api")


@router.get("/sessions/{session_id}/research-export")
def export_study(session_id: str, user: CurrentUser, db: DbSession) -> dict[str, object]:
    return study_export(db, user, session_id)


@router.post("/job-targeting/preview")
def preview_job_target(payload: JobTargetRequest, user: CurrentUser) -> dict[str, object]:
    role = get_role(payload.role_id)
    if role is None:
        raise HTTPException(status_code=422, detail="Select an active role")
    return map_job_description(redact_pii(payload.text), role)


@router.post("/sessions/{session_id}/transcriptions", response_model=TranscriptionResponse)
async def transcribe_answer(
    session_id: str, request: Request, user: CurrentUser, db: DbSession
) -> dict[str, object]:
    from app.application.voice import transcribe_request

    return await transcribe_request(request, db, user.id, session_id, transcribe)


@router.post("/sessions/{session_id}/operations", response_model=OperationResponse, status_code=202)
def begin_operation(
    session_id: str, payload: OperationRequest, user: CurrentUser, db: DbSession
) -> OperationResponse:
    if payload.kind != "answer" and payload.answer is not None:
        raise HTTPException(status_code=422, detail="Only answer operations accept an answer")
    operation = create_operation(
        db, user, session_id, payload.kind, payload.idempotency_key, payload.answer
    )
    response = OperationResponse.model_validate(operation_payload(operation))
    if operation.active_slot == 1:
        dispatch(operation.id)
    return response


@router.get("/sessions/{session_id}/operations/current", response_model=OperationResponse | None)
def latest_operation(session_id: str, user: CurrentUser, db: DbSession) -> OperationResponse | None:
    operation = current_operation(db, user, session_id)
    return OperationResponse.model_validate(operation_payload(operation)) if operation else None


@router.get("/sessions/{session_id}/operations/{operation_id}", response_model=OperationResponse)
def operation_status(
    session_id: str, operation_id: str, user: CurrentUser, db: DbSession
) -> OperationResponse:
    return OperationResponse.model_validate(
        operation_payload(owned_operation(db, user, session_id, operation_id))
    )


@router.post(
    "/sessions/{session_id}/operations/{operation_id}/retry",
    response_model=OperationResponse,
    status_code=202,
)
def retry_operation(
    session_id: str, operation_id: str, user: CurrentUser, db: DbSession
) -> OperationResponse:
    previous = owned_operation(db, user, session_id, operation_id)
    if previous.kind == "transcribe":
        raise HTTPException(status_code=409, detail="Record again or use a text answer")
    turn = db.get(InterviewTurn, previous.turn_id) if previous.turn_id else None
    operation = create_operation(
        db,
        user,
        session_id,
        previous.kind,
        previous.idempotency_key,
        decrypt_text(turn.encrypted_answer) if turn and turn.encrypted_answer else None,
    )
    response = OperationResponse.model_validate(operation_payload(operation))
    if operation.active_slot == 1:
        dispatch(operation.id)
    return response


@router.get("/revision/questions", response_model=list[RevisionQuestionResponse])
def revision_questions(
    user: CurrentUser,
    db: DbSession,
    session_id: str | None = None,
    role_id: str | None = None,
    project_id: str | None = None,
    topic: str | None = None,
    since: date | None = None,
    until: date | None = None,
    bookmarked: bool = False,
    limit: int = Query(default=30, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> list[RevisionQuestionResponse]:
    return list_revision(
        db, user, session_id, role_id, project_id, topic, since, until, bookmarked, limit, offset
    )


@router.get("/revision/questions/{turn_id}", response_model=RevisionQuestionResponse)
def revision_question(turn_id: str, user: CurrentUser, db: DbSession) -> RevisionQuestionResponse:
    turn, session = owned_turn(db, user, turn_id)
    return revision_payload(db, turn, session)


@router.patch("/revision/questions/{turn_id}", response_model=RevisionQuestionResponse)
def revision_bookmark(
    turn_id: str, payload: RevisionBookmarkRequest, user: CurrentUser, db: DbSession
) -> RevisionQuestionResponse:
    return bookmark_question(db, user, turn_id, payload.bookmarked)


@router.post("/revision/questions/{turn_id}/attempts", response_model=RevisionQuestionResponse)
def revision_attempt(
    turn_id: str, payload: RevisionAttemptRequest, user: CurrentUser, db: DbSession
) -> RevisionQuestionResponse:
    if not payload.answer.strip():
        raise HTTPException(status_code=422, detail="Write an answer before saving")
    return save_attempt(db, user, turn_id, payload.answer, payload.idempotency_key)


def _extract_projects(db: DbSession, user: User, version: ResumeVersion, text: str) -> None:
    profile, _ = confirmed_profile(db, user, version)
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
    from app.application.consent import save_consent

    consent = save_consent(
        db, user.id, payload.hosted_processing, payload.long_term_memory, payload.expected_revision
    )
    return ConsentResponse(
        hosted_processing=consent.hosted_processing,
        long_term_memory=consent.long_term_memory,
        updated_at=consent.updated_at,
        revision=consent.revision,
    )


@router.get("/consent", response_model=ConsentResponse)
def get_consent(user: CurrentUser, db: DbSession) -> ConsentResponse:
    from app.application.consent import save_consent

    consent = save_consent(db, user.id)
    return ConsentResponse(
        hosted_processing=consent.hosted_processing,
        long_term_memory=consent.long_term_memory,
        updated_at=consent.updated_at,
        revision=consent.revision,
    )


@router.post("/resumes", response_model=ResumeResponse, status_code=status.HTTP_201_CREATED)
async def upload_resume(user: CurrentUser, db: DbSession, file: UploadFile) -> ResumeResponse:
    document = await extract_document(file)
    redacted_text = document.text
    resume = Resume(
        id=new_id(),
        user_id=user.id,
        original_filename=file.filename or "resume",
        mime_type=file.content_type or "",
        encrypted_redacted_text=encrypt_text(redacted_text),
    )
    resume.encrypted_extraction = encrypt_bound(
        document.model_dump_json(), f"resume:{user.id}:{resume.id}:extraction"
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
    extraction = (
        ExtractedDocument.model_validate_json(
            decrypt_bound(resume.encrypted_extraction, f"resume:{user.id}:{resume.id}:extraction")
        )
        if resume.encrypted_extraction
        else None
    )
    structure = structure_resume(
        text,
        version.id,
        extraction.blocks if extraction and extraction.text == text else None,
        extraction.parser if extraction else "confirmed-text",
    )
    if extraction and extraction.text != text:
        structure.warnings.append(
            "Candidate corrected text; page/layout coordinates were not reused."
        )
    version.encrypted_structure = encrypt_bound(
        structure.model_dump_json(), f"resume:{user.id}:{version.id}:structure"
    )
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


def _owned_resume_version(resume_id: str, user: User, db: DbSession) -> ResumeVersion:
    resume = db.get(Resume, resume_id)
    if resume is None or resume.user_id != user.id:
        raise HTTPException(status_code=404, detail="Resume not found")
    version = (
        db.get(ResumeVersion, resume.confirmed_version_id) if resume.confirmed_version_id else None
    )
    if version is None:
        raise HTTPException(status_code=409, detail="Confirm the redacted text first")
    return version


@router.get("/resumes/{resume_id}/structure", response_model=CandidateResume)
def get_resume_structure(resume_id: str, user: CurrentUser, db: DbSession) -> CandidateResume:
    version = _owned_resume_version(resume_id, user, db)
    if version.encrypted_structure:
        return CandidateResume.model_validate_json(
            decrypt_bound(version.encrypted_structure, f"resume:{user.id}:{version.id}:structure")
        )
    return structure_resume(decrypt_text(version.encrypted_redacted_text), version.id)


@router.patch("/resumes/{resume_id}/structure", response_model=CandidateResume)
def review_resume_structure(
    resume_id: str, payload: CandidateResume, user: CurrentUser, db: DbSession
) -> CandidateResume:
    version = _owned_resume_version(resume_id, user, db)
    current = get_resume_structure(resume_id, user, db)
    if payload.source_version != version.id or payload.revision != current.revision:
        raise HTTPException(status_code=409, detail="Resume review changed. Reload before saving.")
    existing = {item.id: item for item in current.items}
    if len({item.id for item in payload.items}) != len(payload.items):
        raise HTTPException(status_code=422, detail="Duplicate resume item IDs")
    for item in payload.items:
        prior = existing.get(item.id)
        if prior:
            if item.source_span_ids != prior.source_span_ids or item.raw_text != prior.raw_text:
                raise HTTPException(status_code=422, detail="Original provenance cannot be changed")
            if item.category != prior.category:
                raise HTTPException(status_code=422, detail="Extracted category cannot be changed")
            item.confidence = prior.confidence
            if item.displayed_name != prior.displayed_name:
                item.source_type = "USER_CONFIRMED_ADDITION"
                item.explicitly_listed, item.project_derived = False, False
            else:
                item.source_type = prior.source_type
                item.explicitly_listed = prior.explicitly_listed
                item.project_derived = prior.project_derived
        else:
            if item.category != "SKILLS":
                raise HTTPException(status_code=422, detail="Only skill additions are supported")
            item.source_type, item.source_span_ids = "USER_CONFIRMED_ADDITION", []
            item.explicitly_listed, item.project_derived = False, False
            item.raw_text, item.confidence = "", 1.0
        item.displayed_name = redact_pii(item.displayed_name)
        item.raw_text = redact_pii(item.raw_text)
        item.normalized_name = item.displayed_name.casefold().strip()
        item.canonical_id = next(
            (
                name.casefold()
                for name, aliases in SKILL_ALIASES.items()
                if item.normalized_name in aliases
            ),
            None,
        )
    # Source blocks, sections and parser are server-owned, not client claims.
    current.items, current.revision = payload.items, current.revision + 1
    encrypted = encrypt_bound(current.model_dump_json(), f"resume:{user.id}:{version.id}:structure")
    changed = db.execute(
        update(ResumeVersion)
        .where(
            ResumeVersion.id == version.id,
            ResumeVersion.encrypted_structure == version.encrypted_structure,
        )
        .values(encrypted_structure=encrypted)
    )
    if changed.rowcount != 1:  # type: ignore[attr-defined]
        db.rollback()
        raise HTTPException(status_code=409, detail="Resume review changed. Reload before saving.")
    db.commit()
    return current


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
    from app.application.project_context import session_project

    project = session_project(db, session)
    return str(project["name"]) if project else None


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
        job_description=redact_pii(payload.job_description) if payload.job_description else None,
        job_target_digest=payload.job_target_digest,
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


@router.delete("/sessions/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_session(session_id: str, user: CurrentUser, db: DbSession) -> None:
    delete_assessment_session(db, user, session_id)


@router.post("/sessions/{session_id}/start", response_model=LiveSessionResponse)
def start_interview(session_id: str, user: CurrentUser, db: DbSession) -> LiveSessionResponse:
    return _legacy_operation(db, user, session_id, "start", new_id())


@router.get("/sessions/{session_id}/live", response_model=LiveSessionResponse)
def get_live_interview(session_id: str, user: CurrentUser, db: DbSession) -> LiveSessionResponse:
    return LiveSessionResponse.model_validate(current_interview(db, user, session_id))


@router.post("/sessions/{session_id}/answers", response_model=LiveSessionResponse)
def answer_interview(
    session_id: str, payload: AnswerRequest, user: CurrentUser, db: DbSession
) -> LiveSessionResponse:
    return _legacy_operation(
        db, user, session_id, "answer", payload.idempotency_key, payload.answer
    )


@router.post("/sessions/{session_id}/pause", response_model=LiveSessionResponse)
def pause_live_interview(session_id: str, user: CurrentUser, db: DbSession) -> LiveSessionResponse:
    require_idle(db, session_id, user)
    return LiveSessionResponse.model_validate(pause_interview(db, user, session_id))


@router.post("/sessions/{session_id}/resume", response_model=LiveSessionResponse)
def resume_live_interview(session_id: str, user: CurrentUser, db: DbSession) -> LiveSessionResponse:
    return _legacy_operation(db, user, session_id, "start", new_id())


@router.post("/sessions/{session_id}/finish", response_model=LiveSessionResponse)
def finish_live_interview(session_id: str, user: CurrentUser, db: DbSession) -> LiveSessionResponse:
    return _legacy_operation(db, user, session_id, "finish", new_id())


def _legacy_operation(
    db: DbSession, user: User, session_id: str, kind: str, key: str, answer: str | None = None
) -> LiveSessionResponse:
    operation = create_operation(db, user, session_id, kind, key, answer)
    if operation.active_slot == 1:
        run_operation(operation.id)
    db.expire_all()
    db.refresh(operation)
    if operation.status != "ready":
        raise HTTPException(status_code=503, detail="Processing was interrupted. Retry safely.")
    return LiveSessionResponse.model_validate(current_interview(db, user, session_id))


@router.post("/sessions/{session_id}/clarifications", response_model=ClarificationResponse)
def clarify_live_interview(
    session_id: str, payload: ClarificationRequest, user: CurrentUser, db: DbSession
) -> ClarificationResponse:
    require_idle(db, session_id, user)
    return ClarificationResponse.model_validate(
        clarify_interview(db, user, session_id, payload.request)
    )


@router.get("/sessions/{session_id}/report", response_model=ReportResponse)
def get_report(session_id: str, user: CurrentUser, db: DbSession) -> ReportResponse:
    session = db.get(AssessmentSession, session_id)
    if session is None or session.user_id != user.id:
        raise HTTPException(status_code=404, detail="Session not found")
    require_idle(db, session_id, user)
    report = ensure_report(db, user, session)
    db.commit()
    return ReportResponse.model_validate(report_payload(report))


@router.get("/sessions/{session_id}/skill-gaps")
def get_skill_gaps(session_id: str, user: CurrentUser, db: DbSession) -> dict[str, object]:
    session = db.get(AssessmentSession, session_id)
    if session is None or session.user_id != user.id:
        raise HTTPException(status_code=404, detail="Session not found")
    require_idle(db, session_id, user)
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
    require_idle(db, session_id, user)
    report = ensure_report(db, user, parent)
    gaps = report_payload(report)["skill_gaps"]
    if not isinstance(gaps, list) or not any(
        isinstance(item, dict)
        and item.get("competency_id") == competency_id
        and item.get("kind") == "verified_gap"
        for item in gaps
    ):
        raise HTTPException(status_code=409, detail="This competency is not a verified skill gap")
    version = db.get(ResumeVersion, parent.resume_version_id) if parent.resume_version_id else None
    if parent.resume_version_id and version is None:
        raise HTTPException(status_code=409, detail="Resume version is unavailable")
    session, role = create_assessment_session(
        db,
        user,
        version.resume_id if version else None,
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
