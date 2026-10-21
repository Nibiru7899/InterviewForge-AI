import json
import re

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.contracts import CandidateProfileOutput
from app.infrastructure.crypto import decrypt_text, encrypt_text
from app.infrastructure.models import Resume, ResumeProject, ResumeSpan, ResumeVersion, User, now
from app.resumes.structured import (
    NUMBERED,
    affirmed_technology_names,
    is_bullet,
    section_name,
    strip_bullet,
    technology_names,
)


def _technology_names(text: str) -> list[str]:
    return technology_names(text)


MAX_PROJECTS = 8


_VERBS = (
    r"(?:built|developed|implemented|fine-tuned|finetuned|tested|deployed|used|designed|created|"
    r"wrote|trained|integrated|automated|optimi[sz]ed|managed|led|migrated|achieved|reduced|"
    r"improved|increased|collaborated|engineered|architected|parsed|processed|configured|"
    r"utili[sz]ed|leveraged|applied|conducted|performed|analy[sz]ed|evaluated|measured|"
    r"set up|worked|helped|contributed|responsible|handled|enabled|added|ran|won|ranked)"
)
_VERB_START = re.compile(rf"^(?:I\s+)?(?:personally\s+)?{_VERBS}\b", re.I)
_VERB_ANYWHERE = re.compile(
    r"\b(?:measured|tested|evaluated|achieved|improved|reduced|increased|deployed)\b", re.I
)
_DETAIL_LABELS = {
    "technologies", "technology", "tools", "tech stack", "stack", "contribution", "architecture",
    "evaluation", "results", "result", "metrics", "deployment", "dataset", "impact", "outcome",
    "outcomes", "role", "responsibilities", "features", "key features", "description", "link",
    "links", "github", "demo", "duration", "domain", "summary", "overview", "challenges",
    "environment", "libraries", "languages", "frameworks", "database", "databases", "model",
    "models", "achievements", "highlights", "tech", "tech used", "technologies used",
    "tools used", "built with", "live demo", "github link", "course", "team", "team size", "client",
}  # fmt: skip
_SEPARATOR = re.compile(r"\s(?:\||—|–|-)\s")
_LABEL = re.compile(r"^project(?:\s+(?:name|title))?\s*\d*\s*[:\-–—.]\s*(?=\S)", re.I)
_DATES = re.compile(
    r"\s*[\(\[]?\s*(?:(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s+)?"
    r"(?:19|20)\d{2}\s*[-–—to ]+\s*(?:(?:present|current|ongoing)|"
    r"(?:(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s+)?(?:19|20)\d{2})"
    r"\s*[\)\]]?\s*$",
    re.I,
)
_METRIC = re.compile(
    r"\b\d[\d,]*(?:\.\d+)?\s?%"
    r"|\b\d[\d,]*(?:\.\d+)?\s?(?:k|K|M|ms|GB|MB|TB|x)\b"
    r"|\b\d[\d,]*\+?\s+(?:users|requests|records|resumes|queries|documents|images|customers|"
    r"rows|transactions|students|stars|downloads|endpoints|tests)\b"
)


_TRAILING_YEAR = re.compile(r"(?<!\d)(?:19|20)\d{2}\s*$")


def _title_case_ratio(text: str) -> float:
    words = [word for word in re.findall(r"[A-Za-z][\w.+#-]*", text) if len(word) > 2]
    return sum(word[0].isupper() for word in words) / len(words) if words else 0.0


def _project_title(body: str) -> str:
    """Reduce a project heading line to its name (no bullet, number, label, tech or dates)."""
    value = _LABEL.sub("", NUMBERED.sub("", body, count=1), count=1).strip()
    value = _SEPARATOR.split(value, maxsplit=1)[0]
    value = re.sub(r"\s+[\(\[].*$", "", value)
    if ":" in value and len(value.split(":", 1)[0].split()) <= 8:
        value = value.split(":", 1)[0]
    value = _DATES.sub("", value)
    return value.strip(" \t-–—|:,;.")[:120]


def _starts_project(raw: str, body: str, has_current: bool, previous_open: bool = False) -> bool:
    if not has_current:
        return True
    bullet = is_bullet(raw)
    plain = NUMBERED.sub("", body, count=1)
    if NUMBERED.match(body) or _LABEL.match(body):
        return True
    words = plain.split()
    label = plain.split(":", 1)[0].casefold().strip()
    verb = bool(_VERB_START.match(plain))
    if _SEPARATOR.search(plain) and not verb:
        head = _SEPARATOR.split(plain, maxsplit=1)[0]
        if len(head.split()) <= 8 and not head.rstrip().endswith("."):
            return _title_case_ratio(head) >= (0.6 if bullet else 0.5)
    if (
        not bullet
        and ":" in plain
        and len(plain.split(":", 1)[0].split()) <= 8
        and label not in _DETAIL_LABELS
        and not verb
    ):
        return True
    # A line that continues an unfinished bullet (wrapped PDF text) or begins in lower
    # case is a continuation, not a new project heading, unless it carries a date.
    if (previous_open or plain[:1].islower()) and not (
        _DATES.search(plain) or _TRAILING_YEAR.search(plain)
    ):
        return False
    if verb or _VERB_ANYWHERE.search(plain) or technology_names(plain) or ":" in plain:
        return False
    if plain.endswith("."):
        return False
    if bullet:
        return len(words) <= 6 and _title_case_ratio(plain) >= 0.6
    return len(words) <= 8 or (len(words) <= 12 and _title_case_ratio(plain) >= 0.6)


def _segment_projects(
    spans: list[tuple[int, int, str]], text: str
) -> tuple[list[tuple[str, str, list[str]]], list[tuple[str, str]]]:
    """Group Projects-section lines into candidates: (name, description, span ids)."""
    project_lines: list[tuple[str, str, str]] = []  # (raw, body, span id)
    in_projects = False
    for start, end, span_id in spans:
        raw = text[start:end]
        line = strip_bullet(raw)
        heading = section_name(line)
        if heading == "PROJECTS" and not is_bullet(raw) and not NUMBERED.match(line):
            in_projects = True
            continue
        if in_projects and heading not in {None, "PROJECTS"} and not is_bullet(raw):
            in_projects = False  # a later "Projects" heading may resume the section
            continue
        if in_projects and line:
            project_lines.append((raw, line, span_id))

    groups: list[list[tuple[str, str, str]]] = []
    for item in project_lines:
        previous = groups[-1][-1][1].rstrip() if groups and groups[-1] else ""
        previous_open = len(previous.split()) >= 8 and not previous.endswith((".", "!", "?", ":"))
        if _starts_project(item[0], item[1], bool(groups), previous_open):
            groups.append([])
        groups[-1].append(item)
    return (
        [
            (
                _project_title(group[0][1]),
                " ".join(NUMBERED.sub("", body, count=1) for _, body, _ in group),
                [span_id for _, _, span_id in group],
            )
            for group in groups
            if _project_title(group[0][1])
        ],
        [(body, span_id) for _, body, span_id in project_lines],
    )


def _metrics(description: str) -> list[str]:
    return list(dict.fromkeys(match.group().strip() for match in _METRIC.finditer(description)))[:8]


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
    entries = [(span.start_offset, span.end_offset, span.id) for span in spans]
    candidates, project_lines = _segment_projects(entries, text)
    candidates = candidates[:MAX_PROJECTS]
    existing_names = {
        str(project_payload(item)["name"]).casefold()
        for item in db.scalars(
            select(ResumeProject).where(ResumeProject.resume_version_id == version.id)
        )
    }
    for name, description, span_ids in candidates:
        if name.casefold() in existing_names:
            continue
        contribution_lines = [
            line
            for line, span_id in project_lines
            if span_id in span_ids
            and re.match(
                r"^(?:I\s+)?(?:personally\s+)?(?:built|implemented|developed|fine-tuned|"
                r"designed|integrated|created|trained|deployed|evaluated|optimized|tested|validated)\b",
                line,
                re.I,
            )
        ]
        payload = {
            "name": name,
            "description": description,
            "technologies": affirmed_technology_names(description),
            "contribution": " ".join(contribution_lines),
            "architecture": "",
            "outcomes": [],
            "metrics": _metrics(description),
            "uncertainties": ["Review and confirm these extracted details before interviewing."],
            "claimed_contributions": contribution_lines,
            "methods_models": [
                item
                for item in affirmed_technology_names(description)
                if item in {"Whisper", "NLLB", "LoRA"}
            ],
            "evaluation_metrics": [
                item
                for item in ("BLEU", "WER", "CER", "accuracy", "F1")
                if re.search(rf"\b{item}\b", description, re.I)
            ],
            "links": re.findall(r"https?://[^\s]+", description),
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
            *candidate.outcomes,
            *candidate.metrics,
        ]
        meaningful_claims = [claim for claim in claims if claim.strip()]
        from app.agents.grounding import positive_technology, supported_excerpt

        if not meaningful_claims or any(
            not supported_excerpt(claim, [source_text]) for claim in meaningful_claims
        ):
            continue
        if not all(positive_technology(value, [source_text]) for value in candidate.technologies):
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
    current["source_type"] = "USER_CONFIRMED_ADDITION"
    project.encrypted_payload = encrypt_text(json.dumps(current))
    project.is_confirmed = False
    project.confirmed_at = None


def confirm_project(project: ResumeProject) -> None:
    project.is_confirmed = True
    project.confirmed_at = now()
