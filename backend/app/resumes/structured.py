"""Deterministic section-aware extraction. Exposure is never demonstrated mastery."""

import re
from hashlib import sha256
from typing import Literal

from fastapi import HTTPException
from pydantic import BaseModel, Field

from app.resumes.service import SourceBlock

Section = Literal[
    "SUMMARY",
    "EXPERIENCE",
    "PROJECTS",
    "SKILLS",
    "EDUCATION",
    "CERTIFICATIONS",
    "ACHIEVEMENTS",
    "PUBLICATIONS",
    "OTHER",
]
ALIASES: dict[str, Section] = {
    "summary": "SUMMARY",
    "profile": "SUMMARY",
    "professional summary": "SUMMARY",
    "experience": "EXPERIENCE",
    "work experience": "EXPERIENCE",
    "professional experience": "EXPERIENCE",
    "internships": "EXPERIENCE",
    "projects": "PROJECTS",
    "academic projects": "PROJECTS",
    "personal projects": "PROJECTS",
    "professional projects": "PROJECTS",
    "project experience": "PROJECTS",
    "skills": "SKILLS",
    "technical skills": "SKILLS",
    "technologies": "SKILLS",
    "tools": "SKILLS",
    "core competencies": "SKILLS",
    "skills tools": "SKILLS",
    "selected projects": "PROJECTS",
    "education": "EDUCATION",
    "certifications": "CERTIFICATIONS",
    "achievements": "ACHIEVEMENTS",
    "publications": "PUBLICATIONS",
    "objective": "SUMMARY",
    "career objective": "SUMMARY",
    "about me": "SUMMARY",
    "professional profile": "SUMMARY",
    "internship": "EXPERIENCE",
    "internship experience": "EXPERIENCE",
    "work history": "EXPERIENCE",
    "employment history": "EXPERIENCE",
    "relevant experience": "EXPERIENCE",
    "industry experience": "EXPERIENCE",
    "key projects": "PROJECTS",
    "side projects": "PROJECTS",
    "skills and tools": "SKILLS",
    "key skills": "SKILLS",
    "it skills": "SKILLS",
    "technical proficiencies": "SKILLS",
    "technical expertise": "SKILLS",
    "technologies and tools": "SKILLS",
    "areas of expertise": "SKILLS",
    "academic background": "EDUCATION",
    "academic qualifications": "EDUCATION",
    "educational qualifications": "EDUCATION",
    "education and training": "EDUCATION",
    "certificates": "CERTIFICATIONS",
    "licenses and certifications": "CERTIFICATIONS",
    "certifications and courses": "CERTIFICATIONS",
    "awards": "ACHIEVEMENTS",
    "honors and awards": "ACHIEVEMENTS",
    "honours and awards": "ACHIEVEMENTS",
    "awards and achievements": "ACHIEVEMENTS",
    "achievements and awards": "ACHIEVEMENTS",
}
# Leading list markers (symbols, or a dash followed by a space) and numbered titles.
BULLET = re.compile(r"^[\s ]*(?:[•●◦▪▫■□‣⁃∙·○◆◇➢➤►▶✓✔*]+[\s ]*|[-–—−]+[\s ]+)")
NUMBERED = re.compile(r"^\s*(?:\d{1,2}[.)]|\(\d{1,2}\))\s+")


def is_bullet(line: str) -> bool:
    return bool(BULLET.match(line))


def strip_bullet(line: str) -> str:
    return BULLET.sub("", line, count=1).strip()


SKILL_ALIASES: dict[str, tuple[str, ...]] = {
    "Python": ("python",),
    "FastAPI": ("fastapi", "fast api"),
    "PostgreSQL": ("postgresql", "postgres"),
    "JavaScript": ("javascript", "js"),
    "TypeScript": ("typescript", "ts"),
    "PyTorch": ("pytorch",),
    "React": ("react",),
    "Docker": ("docker",),
    "Kubernetes": ("kubernetes", "k8s"),
    "Whisper": ("whisper",),
    "NLLB": ("nllb",),
    "LoRA": ("lora",),
    "TensorFlow": ("tensorflow",),
    "SQL": ("sql",),
    "Java": ("java",),
    "Redis": ("redis",),
    "MongoDB": ("mongodb",),
    "AWS": ("aws",),
    "Azure": ("azure",),
    "GCP": ("gcp",),
    "LangChain": ("langchain",),
    "LangGraph": ("langgraph",),
    "GitHub Actions": ("github actions",),
}


class ResumeItem(BaseModel):
    id: str
    displayed_name: str = Field(min_length=1, max_length=200)
    raw_text: str = Field(max_length=4000)
    normalized_name: str = ""
    canonical_id: str | None = None
    category: Section
    source_type: Literal["RESUME_EXTRACTED", "USER_CONFIRMED_ADDITION"] = "RESUME_EXTRACTED"
    source_span_ids: list[str] = Field(default_factory=list, max_length=1000)
    explicitly_listed: bool = False
    project_derived: bool = False
    confidence: float = Field(default=0.7, ge=0, le=1)
    confirmed: bool = False


class CandidateResume(BaseModel):
    schema_version: str = "resume.v1"
    source_version: str
    revision: int = 0
    parser: str = "confirmed-text"
    blocks: list[SourceBlock] = Field(default_factory=list)
    sections: dict[str, list[str]] = Field(default_factory=dict)
    items: list[ResumeItem] = Field(default_factory=list, max_length=1500)
    warnings: list[str] = Field(default_factory=list)


def section_name(text: str) -> Section | None:
    return ALIASES.get(" ".join(re.sub(r"[^a-z ]", "", text.casefold()).split()))


def _alias_pattern(aliases: tuple[str, ...]) -> str:
    # "Node.js" / "Vue.js" / "Next.ts" are distinct frameworks, not JavaScript/TypeScript.
    guard = r"(?<![\w.])" if any(alias in {"js", "ts"} for alias in aliases) else r"(?<!\w)"
    return guard + "(?:" + "|".join(map(re.escape, aliases)) + r")(?!\w)"


def technology_names(text: str) -> list[str]:
    return [
        name
        for name, aliases in SKILL_ALIASES.items()
        if re.search(_alias_pattern(aliases), text, re.I)
    ]


NEGATION = re.compile(
    r"\b(?:no|never|not(?!\s+only\b)|without|didn't|haven't|wasn't|isn't|cannot)\b", re.I
)


def affirmed_technology_names(text: str) -> list[str]:
    """Keep positive/exposure mentions, without promoting explicit denials.

    Raw text blocks retain the denials. A positive mention is still a claim,
    never ownership or assessed knowledge.
    """
    names = []
    for name, aliases in SKILL_ALIASES.items():
        for match in re.finditer(_alias_pattern(aliases), text, re.I):
            prefix = re.split(r"[.;\n]|\b(?:but|however)\b", text[: match.start()], flags=re.I)[-1]
            suffix = text[match.end() :]
            if not NEGATION.search(prefix) and not re.match(
                r"\s+(?:(?:was|were|is|has|had)\s+)?(?:not|never)\b", suffix, re.I
            ):
                names.append(name)
                break
    return names


def listed_skill_names(text: str) -> list[str]:
    """Keep literal, unmapped list entries; unknown does not mean unsupported."""
    head, _, tail = text.partition(":")
    # "Python: Expert, Java: Intermediate" lists skills with levels; only a category
    # label ("Databases: ...") is dropped.
    content = tail if tail and not technology_names(head) and len(head.split()) <= 4 else text
    if not tail:
        # "Languages - Python, Java" style category label without a colon.
        labelled = re.match(r"^\s*[A-Za-z][A-Za-z /&+]{1,30}?\s+[-–—]\s+(.+)$", text)
        if labelled and not technology_names(text[: labelled.start(1)]):
            content = labelled[1]
    names = affirmed_technology_names(content)
    for part in re.split(r"[,;|•●◦▪·]|\s{2,}|\t|\s[-–—]\s", content):
        value = strip_bullet(part)
        if ":" in value and len(value.split(":", 1)[0].split()) <= 3:
            value = value.split(":", 1)[0].strip()
        value = value.strip(" -\t.")
        if not value or len(value) > 80 or len(value.split()) > 6 or NEGATION.search(value):
            continue
        # Alias-only entries (including duplicate slash spellings) are already canonicalized.
        segments = [item.strip().casefold() for item in value.split("/")]
        if all(
            any(segment in aliases for aliases in SKILL_ALIASES.values()) for segment in segments
        ):
            continue
        # A long unlisted fragment is a sentence, not a skill ("fine-tuned flow with filters").
        if len(value.split()) > 4 and not re.search(r"[,;|•]", content):
            continue
        if value not in names:
            names.append(value)
    return names


def structure_resume(
    text: str,
    version_id: str,
    layout: list[SourceBlock] | None = None,
    parser: str = "confirmed-text",
) -> CandidateResume:
    if (
        len(text) > 100_000
        or len(text.splitlines()) > 1000
        or any(len(line) > 4000 for line in text.splitlines())
    ):
        raise HTTPException(
            status_code=422, detail="DOCUMENT_TOO_COMPLEX: Shorten the resume text."
        )
    result = CandidateResume(source_version=version_id, parser=parser)
    section: Section = "OTHER"
    cursor = 0
    skills: dict[str, ResumeItem] = {}
    for index, line in enumerate(text.splitlines()):
        start = text.find(line, cursor)
        cursor = start + len(line) + 1
        if not line.strip():
            continue
        source_id = f"{version_id}:line:{index}"
        original = next(
            (b for b in layout or [] if b.start_offset == start and b.text == line), None
        )
        block = SourceBlock(
            id=source_id,
            text=line,
            start_offset=start,
            end_offset=start + len(line),
            page=original.page if original else None,
            kind=original.kind if original else "paragraph",
            original_source_id=original.id if original else None,
        )
        result.blocks.append(block)
        heading = section_name(line)
        inline = re.match(r"^([^:]{1,40}):\s*(.+)$", line)
        if (
            inline
            and section_name(inline[1])
            and not (section == "PROJECTS" and section_name(inline[1]) == "SKILLS")
        ):
            heading = section_name(inline[1])
        if heading:
            section = heading
            if not inline:
                continue
        result.sections.setdefault(section, []).append(source_id)
        names = listed_skill_names(line) if section == "SKILLS" else affirmed_technology_names(line)
        if (
            section == "PROJECTS"
            and inline
            and inline[1].casefold() in {"technologies", "tools", "stack"}
        ):
            names = listed_skill_names(inline[2])
        for name in names:
            key = name.casefold()
            if key not in skills:
                skills[key] = ResumeItem(
                    id="skill:" + key,
                    displayed_name=name,
                    raw_text=line,
                    normalized_name=key,
                    canonical_id=key if name in SKILL_ALIASES else None,
                    category="SKILLS",
                )
            skill = skills[key]
            skill.source_span_ids.append(source_id)
            skill.explicitly_listed |= section == "SKILLS"
            skill.project_derived |= section == "PROJECTS"
        if section != "SKILLS":
            result.items.append(
                ResumeItem(
                    id=sha256(source_id.encode()).hexdigest()[:24],
                    displayed_name=(strip_bullet(line) or line.strip())[:200],
                    raw_text=line,
                    category=section,
                    source_span_ids=[source_id],
                )
            )
    result.items.extend(skills.values())
    if len(result.items) > 1500:
        raise HTTPException(
            status_code=422, detail="DOCUMENT_TOO_COMPLEX: Reduce the number of resume items."
        )
    result.warnings.append(
        "Extracted claims require review; mentions do not demonstrate proficiency or ownership."
    )
    if not result.sections.get("PROJECTS"):
        result.warnings.append(
            "No explicit Projects section found; project detection requires candidate review."
        )
    return result
