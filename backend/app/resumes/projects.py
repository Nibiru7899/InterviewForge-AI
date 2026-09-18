import json
import re

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.contracts import CandidateProfileOutput
from app.infrastructure.crypto import decrypt_text, encrypt_text
from app.infrastructure.models import Resume, ResumeProject, ResumeSpan, ResumeVersion, User, now


def _technology_names(text: str) -> list[str]:
    known = (
        "Python",
        "FastAPI",
        "React",
        "TypeScript",
        "JavaScript",
        "Java",
        "SQL",
        "PostgreSQL",
        "Docker",
        "AWS",
        "Azure",
        "GCP",
        "Kubernetes",
        "PyTorch",
        "TensorFlow",
        "LangChain",
        "LangGraph",
        "Redis",
        "MongoDB",
        "GitHub Actions",
    )
    return [name for name in known if re.search(rf"\b{re.escape(name)}\b", text, re.I)]


def create_project_candidates(db: Session, version: ResumeVersion, text: str) -> None:
    if db.scalar(
        select(ResumeProject).where(
            ResumeProject.resume_version_id == version.id,
            ResumeProject.is_confirmed.is_(False),
        )
    ):
        return
    spans = list(
        db.scalars(
            select(ResumeSpan)
            .where(ResumeSpan.resume_version_id == version.id)
            .order_by(ResumeSpan.start_offset)
        )
    )
    section_headers = {
        "projects",
        "project experience",
        "academic projects",
        "personal projects",
        "professional projects",
    }
    other_headers = {
        "education",
        "experience",
        "work experience",
        "skills",
        "technical skills",
        "certifications",
        "achievements",
        "publications",
    }
    project_lines: list[tuple[str, str]] = []
    in_projects = False
    for span in spans:
        line = text[span.start_offset : span.end_offset].strip(" -•\t")
        normalized = re.sub(r"[^a-z ]", "", line.lower()).strip()
        if normalized in section_headers:
            in_projects = True
            continue
        if in_projects and normalized in other_headers:
            break
        if in_projects and line:
            project_lines.append((line, span.id))

    candidates: list[tuple[str, str, list[str]]] = []
    current: list[tuple[str, str]] = []
    for line, span_id in project_lines:
        starts_project = (
            not current
            or bool(re.search(r"\s(?:\||—|–)\s", line))
            or (":" in line and len(line.split(":", 1)[0].split()) <= 8)
        )
        if starts_project and current:
            block = " ".join(item[0] for item in current)
            candidates.append(
                (
                    current[0][0].split("|", 1)[0].split(":", 1)[0].strip()[:120],
                    block,
                    [item[1] for item in current],
                )
            )
            current = []
        current.append((line, span_id))
    if current:
        block = " ".join(item[0] for item in current)
        candidates.append(
            (
                current[0][0].split("|", 1)[0].split(":", 1)[0].strip()[:120],
                block,
                [item[1] for item in current],
            )
        )
    candidates = candidates[:6]
    existing_names = {
        str(project_payload(item)["name"]).casefold()
        for item in db.scalars(
            select(ResumeProject).where(ResumeProject.resume_version_id == version.id)
        )
    }
    for name, description, span_ids in candidates:
        if name.casefold() in existing_names:
            continue
        payload = {
            "name": name,
            "description": description,
            "technologies": _technology_names(description),
            "contribution": "",
            "architecture": "",
            "outcomes": [],
            "metrics": [],
            "uncertainties": ["Review and confirm these extracted details before interviewing."],
        }
        db.add(
            ResumeProject(
                resume_version_id=version.id,
                encrypted_payload=encrypt_text(json.dumps(payload)),
                source_span_ids=span_ids,
                extraction_source="deterministic",
                extraction_validation={"grounded": True, "span_count": len(span_ids)},
            )
        )


def replace_unconfirmed_with_profile_projects(
    db: Session,
    version: ResumeVersion,
    text: str,
    profile: CandidateProfileOutput,
) -> int:
    spans = {
        item.id: item
        for item in db.scalars(select(ResumeSpan).where(ResumeSpan.resume_version_id == version.id))
    }
    confirmed_names = {
        str(project_payload(item)["name"]).casefold()
        for item in db.scalars(
            select(ResumeProject).where(
                ResumeProject.resume_version_id == version.id,
                ResumeProject.is_confirmed.is_(True),
            )
        )
    }
    for item in list(
        db.scalars(
            select(ResumeProject).where(
                ResumeProject.resume_version_id == version.id,
                ResumeProject.is_confirmed.is_(False),
            )
        )
    ):
        db.delete(item)
    added = 0
    seen = set(confirmed_names)
    for candidate in profile.projects:
        span_ids = list(dict.fromkeys(candidate.span_ids))
        if not span_ids or any(span_id not in spans for span_id in span_ids):
            continue
        source_text = " ".join(
            text[spans[span_id].start_offset : spans[span_id].end_offset] for span_id in span_ids
        ).casefold()
        claims = [
            candidate.name,
            candidate.description,
            candidate.contribution,
            candidate.architecture,
            *candidate.technologies,
            *candidate.outcomes,
            *candidate.metrics,
        ]
        meaningful_claims = [claim for claim in claims if claim.strip()]
        if not meaningful_claims or any(
            not any(
                token in source_text for token in re.findall(r"[a-z0-9+#.-]{4,}", claim.casefold())
            )
            for claim in meaningful_claims
        ):
            continue
        normalized_name = candidate.name.strip().casefold()
        if not normalized_name or normalized_name in seen:
            continue
        seen.add(normalized_name)
        payload = candidate.model_dump(exclude={"span_ids"})
        db.add(
            ResumeProject(
                resume_version_id=version.id,
                encrypted_payload=encrypt_text(json.dumps(payload)),
                source_span_ids=span_ids,
                extraction_source="model",
                extraction_validation={"grounded": True, "span_count": len(span_ids)},
            )
        )
        added += 1
    return added


def owned_project(db: Session, user: User, project_id: str) -> ResumeProject:
    project = db.get(ResumeProject, project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found")
    version = db.get(ResumeVersion, project.resume_version_id)
    resume = db.get(Resume, version.resume_id) if version else None
    if resume is None or resume.user_id != user.id:
        raise HTTPException(status_code=404, detail="Project not found")
    return project


def project_payload(project: ResumeProject) -> dict[str, object]:
    value = json.loads(decrypt_text(project.encrypted_payload))
    return {
        "id": project.id,
        **value,
        "source_span_ids": project.source_span_ids,
        "is_confirmed": project.is_confirmed,
        "extraction_source": project.extraction_source,
    }


def update_project(project: ResumeProject, payload: dict[str, object]) -> None:
    current = json.loads(decrypt_text(project.encrypted_payload))
    current.update(payload)
    project.encrypted_payload = encrypt_text(json.dumps(current))
    project.is_confirmed = False
    project.confirmed_at = None


def confirm_project(project: ResumeProject) -> None:
    project.is_confirmed = True
    project.confirmed_at = now()
