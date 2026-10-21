"""Regression tests for resume parsing defects found with realistic synthetic resumes."""

import asyncio
import io

import pytest
from app.infrastructure.crypto import encrypt_text
from app.infrastructure.database import SessionLocal
from app.infrastructure.models import Resume, ResumeProject, ResumeSpan, ResumeVersion, User
from app.resumes.projects import create_project_candidates, project_payload
from app.resumes.service import ExtractedDocument, clean_line, extract_document, redact_pii
from app.resumes.structured import (
    affirmed_technology_names,
    listed_skill_names,
    section_name,
    structure_resume,
    technology_names,
)
from docx import Document
from fastapi import UploadFile
from sqlalchemy import select
from starlette.datastructures import Headers

DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


def _docx(lines: list[str]) -> bytes:
    document = Document()
    for line in lines:
        document.add_paragraph(line)
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def _pdf(items: list[tuple[int, int, str]]) -> bytes:
    def escape(value: str) -> str:
        return value.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")

    stream = "BT /F1 10 Tf\n" + "".join(
        f"1 0 0 1 {x} {y} Tm ({escape(text)}) Tj\n" for x, y, text in items
    )
    stream += "ET"
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R "
        b"/Resources << /Font << /F1 5 0 R >> >> >>",
        f"<< /Length {len(stream)} >>\nstream\n{stream}\nendstream".encode("latin-1"),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out, offsets = b"%PDF-1.4\n", []
    for number, body in enumerate(objects, 1):
        offsets.append(len(out))
        out += f"{number} 0 obj\n".encode() + body + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode()
    out += b"".join(f"{offset:010d} 00000 n \n".encode() for offset in offsets)
    out += f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF".encode()
    return out


def _extract(content: bytes, name: str = "resume.docx", mime: str = DOCX) -> ExtractedDocument:
    upload = UploadFile(io.BytesIO(content), filename=name, headers=Headers({"content-type": mime}))
    return asyncio.run(extract_document(upload))


def _projects(document: ExtractedDocument) -> list[dict[str, object]]:
    structure = structure_resume(document.text, "v1", document.blocks, document.parser)
    for block in structure.blocks:  # provenance offsets index the stored redacted text exactly
        assert document.text[block.start_offset : block.end_offset] == block.text
    with SessionLocal() as db:
        user = User(email="parse@example.test", password_hash="x")
        db.add(user)
        db.flush()
        resume = Resume(
            user_id=user.id,
            original_filename="r.docx",
            mime_type=DOCX,
            encrypted_redacted_text=encrypt_text(document.text),
        )
        db.add(resume)
        db.flush()
        version = ResumeVersion(
            id="v1",
            resume_id=resume.id,
            encrypted_redacted_text=encrypt_text(document.text),
            source_hash="h",
        )
        db.add(version)
        db.flush()
        db.add_all(
            ResumeSpan(
                id=b.id,
                resume_version_id="v1",
                start_offset=b.start_offset,
                end_offset=b.end_offset,
            )
            for b in structure.blocks
        )
        db.flush()
        create_project_candidates(db, version, document.text)
        db.flush()
        result = [project_payload(row) for row in db.scalars(select(ResumeProject))]
        db.rollback()
    return result


def test_parenthesised_phone_profile_links_redacted_but_versions_and_ranges_kept():
    text = (
        "Call (415) 555-0123 or 555-0199. linkedin.com/in/jane-doe github.com/janedoe "
        "https://www.linkedin.com/in/jane-doe/ Python 3.11.2024 2021-2025 "
        "repo github.com/janedoe/project-x"
    )
    result = redact_pii(text)
    assert "415" not in result and "555-0123" not in result and "555-0199" not in result
    assert "(" not in result.split("[PHONE REDACTED]")[0][-3:]
    assert "jane-doe" not in result and "github.com/janedoe " not in result
    assert result.count("[LINK REDACTED]") == 3
    assert "3.11.2024" in result and "2021-2025" in result
    assert "github.com/janedoe/project-x" in result  # repository links remain readable


def test_ligatures_soft_hyphens_and_control_characters_are_normalized():
    soft, fi, fl = chr(0xAD), chr(0xFB01), chr(0xFB02)
    document = _extract(
        _docx(
            [
                "SKILLS",
                "Python, Docker",
                "PROJECTS",
                "Log Tool",
                f"{fi}ne-tuned {fl}ow with Re{soft}dis",
            ]
        )
    )
    assert "fine-tuned flow with Redis" in document.text
    assert soft not in document.text
    assert clean_line(f"a{chr(0)}b{chr(31)}c{fi}") == "abcfi"


def test_hyphenated_line_wrap_is_rejoined_only_for_wrapped_lines():
    wrapped = "Designed and operated a distributed job scheduling system with automatic fail-"
    document = _extract(_docx(["EXPERIENCE", wrapped, "over handling for workers", "Go-", "tools"]))
    assert "automatic fail-over handling" not in document.text  # drops hyphen: "failover"
    assert "failover handling for workers" in document.text
    assert "Go-\ntools" in document.text  # short fragment is left untouched


def test_overlong_paragraph_is_split_instead_of_rejecting_the_resume():
    paragraph = "Built reliable services. " * 400
    document = _extract(_docx(["SUMMARY", paragraph]))
    assert all(len(block.text) <= 4000 for block in document.blocks)
    for block in document.blocks:
        assert document.text[block.start_offset : block.end_offset] == block.text


def test_node_js_is_not_javascript_and_other_dotted_names_are_not_misread():
    assert technology_names("Used Node.js and Express.js") == []
    assert technology_names("JavaScript and TS") == ["JavaScript", "TypeScript"]
    assert affirmed_technology_names("Chat Platform | Node.js, Redis") == ["Redis"]


@pytest.mark.parametrize(
    ("line", "expected"),
    [
        ("Languages - Python, Java, C", ["Python", "Java", "C"]),
        ("Python\tDocker\tKubernetes", ["Python", "Docker", "Kubernetes"]),
        ("Python: Expert, Java: Intermediate", ["Python", "Java"]),
        ("Databases: PostgreSQL; MongoDB | Redis", ["PostgreSQL", "MongoDB", "Redis"]),
        ("Frameworks: Spring Boot, Node.js", ["Spring Boot", "Node.js"]),
    ],
)
def test_skill_lists_split_labels_tabs_and_levels(line, expected):
    assert sorted(listed_skill_names(line)) == sorted(expected)


def test_sentence_fragments_in_skills_are_not_skills():
    assert listed_skill_names("designed scalable pipelines for streaming data") == []


@pytest.mark.parametrize(
    "heading",
    [
        "Skills & Tools",
        "OBJECTIVE",
        "Work History",
        "Awards",
        "Technical Expertise",
        "Certificates",
    ],
)
def test_more_heading_wordings_are_recognized(heading):
    assert section_name(heading) is not None


def test_mixed_bullets_numbering_and_separators_split_projects_correctly():
    document = _extract(
        _docx(
            [
                "Priya Sharma",
                "priya@gmail.com | (415) 555-0123 | linkedin.com/in/priya-sharma",
                "TECHNICAL SKILLS",
                "Languages: Python, Java | JavaScript",
                "ACADEMIC PROJECTS",
                "• Smart Resume Analyzer – FastAPI, React",
                "  ◦ Built an NLP pipeline that parsed 2,000 resumes with 92% accuracy",
                "  ◦ Deployed on AWS using Docker",
                "● Chat Platform | Node.js, MongoDB, Redis",
                "  – Implemented websocket server handling 5k concurrent users",
                "  – Reduced latency by 35%",
                "▪ Image Classifier",
                "Technologies: PyTorch, TensorFlow",
                "Trained a ResNet model reaching 94% accuracy.",
                "INTERNSHIPS",
                "Software Intern, Acme | Jun 2024 - Aug 2024",
                "- Developed REST APIs in Java",
                "EDUCATION",
                "B.Tech, 2021-2025",
            ]
        )
    )
    assert "priya@gmail" not in document.text and "415" not in document.text
    assert "priya-sharma" not in document.text
    projects = {str(p["name"]): p for p in _projects(document)}
    assert list(projects) == ["Smart Resume Analyzer", "Chat Platform", "Image Classifier"]
    assert projects["Smart Resume Analyzer"]["technologies"] == [
        "FastAPI",
        "React",
        "AWS",
        "Docker",
    ] or set(projects["Smart Resume Analyzer"]["technologies"]) == {
        "FastAPI",
        "React",
        "AWS",
        "Docker",
    }
    assert "JavaScript" not in projects["Chat Platform"]["technologies"]  # Node.js is not JS
    assert projects["Chat Platform"]["technologies"] == ["Redis", "MongoDB"] or set(
        projects["Chat Platform"]["technologies"]
    ) == {"Redis", "MongoDB"}
    assert set(projects["Chat Platform"]["metrics"]) == {"5k", "35%"}
    assert "Implemented websocket server" in str(projects["Chat Platform"]["contribution"])
    assert set(projects["Image Classifier"]["technologies"]) == {"PyTorch", "TensorFlow"}
    assert "94%" in projects["Image Classifier"]["metrics"]


def test_numbered_and_labelled_student_projects_without_experience_section():
    document = _extract(
        _docx(
            [
                "Rahul Verma",
                "OBJECTIVE",
                "Seeking an internship.",
                "SKILLS",
                "Languages - Python, Java, C",
                "PROJECTS",
                "1. Library Management System",
                "Developed a desktop app in Java with MySQL.",
                "2. Weather App (React, OpenWeather API)",
                "Created a responsive UI; improved load time by 40%.",
                "Project 3: Face Recognition",
                "Used OpenCV and TensorFlow, 97.3% accuracy.",
                "EDUCATION",
                "B.Tech CSE, 2022-2026",
            ]
        )
    )
    structure = structure_resume(document.text, "v1", document.blocks, document.parser)
    assert "EXPERIENCE" not in structure.sections
    assert {i.displayed_name for i in structure.items if i.id.startswith("skill:")} >= {
        "Python",
        "Java",
        "C",
    }
    projects = _projects(document)
    assert [p["name"] for p in projects] == [
        "Library Management System",
        "Weather App",
        "Face Recognition",
    ]
    assert projects[1]["technologies"] == ["React"]
    assert projects[2]["technologies"] == ["TensorFlow"]


def test_spaced_hyphen_titles_in_pdf_columns_split_and_keep_technologies_apart():
    left = ["Skills", "Python, Docker", "Education", "B.Tech CS 2021-2025"]
    right = [
        "Projects",
        "Chat App - Node.js, Redis",
        "- Built websocket server",
        "Log Analyzer - Python",
        "- Parsed 1GB logs daily",
        "Experience",
        "Intern at Bar",
    ]
    items = [(40, 740 - 14 * i, t) for i, t in enumerate(left)]
    items += [(330, 740 - 14 * i, t) for i, t in enumerate(right)]
    document = _extract(_pdf(items), "resume.pdf", "application/pdf")
    projects = {str(p["name"]): p for p in _projects(document)}
    assert list(projects) == ["Chat App", "Log Analyzer"]
    assert projects["Chat App"]["technologies"] == ["Redis"]
    assert projects["Log Analyzer"]["technologies"] == ["Python"]
    assert projects["Log Analyzer"]["metrics"] == ["1GB"]


def test_projects_section_can_resume_after_another_section_and_old_cases_still_hold():
    document = _extract(
        _docx(
            [
                "PROJECTS",
                "Inventory System",
                "Built stock tracker using Python and PostgreSQL.",
                "EXPERIENCE",
                "Backend Developer at Foo (2022 - 2024)",
                "PROJECTS",
                "Chat Bot",
                "Fine-tuned a model with LoRA.",
            ]
        )
    )
    assert [p["name"] for p in _projects(document)] == ["Inventory System", "Chat Bot"]
