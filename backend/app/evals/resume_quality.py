"""Native-parser synthetic fixture benchmark. No private resumes or model calls."""

import asyncio
import io
import json
from pathlib import Path
from typing import Any

from docx import Document
from fastapi import UploadFile
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from starlette.datastructures import Headers

from app.infrastructure.crypto import encrypt_text
from app.infrastructure.database import Base
from app.infrastructure.models import Resume, ResumeSpan, ResumeVersion, User
from app.resumes.projects import create_project_candidates, project_payload
from app.resumes.service import ExtractedDocument, extract_document
from app.resumes.structured import structure_resume, technology_names

FIXTURES = Path(__file__).parent / "fixtures" / "resume_quality.json"


def fixture_document(fixture: dict[str, Any]) -> tuple[bytes, str, str]:
    output = io.BytesIO()
    lines = fixture["lines"]
    if fixture["format"] == "pdf":
        writer = PdfWriter()
        page = writer.add_blank_page(width=612, height=792)
        font = DictionaryObject(
            {
                NameObject("/Type"): NameObject("/Font"),
                NameObject("/Subtype"): NameObject("/Type1"),
                NameObject("/BaseFont"): NameObject("/Helvetica"),
            }
        )
        page[NameObject("/Resources")] = DictionaryObject(
            {NameObject("/Font"): DictionaryObject({NameObject("/F1"): writer._add_object(font)})}
        )
        commands = ["BT /F1 10 Tf 30 750 Td 14 TL"]
        for line in lines:
            safe = line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
            commands.append(f"({safe}) Tj T*")
        commands.append("ET")
        stream = DecodedStreamObject()
        stream.set_data("\n".join(commands).encode())
        page[NameObject("/Contents")] = writer._add_object(stream)
        writer.write(output)
        return output.getvalue(), "fixture.pdf", "application/pdf"
    document = Document()
    if fixture["format"] == "table":
        table = document.add_table(rows=len(lines), cols=1)
        for row, line in zip(table.rows, lines, strict=True):
            row.cells[0].text = line
    else:
        for line in lines:
            document.add_paragraph(line)
    document.save(output)
    return (
        output.getvalue(),
        "fixture.docx",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )


def extract_fixture(fixture: dict[str, Any]) -> ExtractedDocument:
    content, name, mime = fixture_document(fixture)
    return asyncio.run(
        extract_document(
            UploadFile(io.BytesIO(content), filename=name, headers=Headers({"content-type": mime}))
        )
    )


def run() -> dict[str, object]:
    fixtures = json.loads(FIXTURES.read_text())
    runs = []
    explicit_tp = explicit_fp = explicit_fn = project_tp = project_fp = project_fn = (
        section_hits
    ) = section_total = 0
    for fixture in fixtures:
        document = extract_fixture(fixture)
        result = structure_resume(document.text, "synthetic", document.blocks, document.parser)
        engine = create_engine("sqlite://")
        try:
            Base.metadata.create_all(engine)
            with Session(engine) as db:
                user = User(email="synthetic@example.com", password_hash="not-a-real-password")
                db.add(user)
                db.flush()
                resume = Resume(
                    user_id=user.id,
                    original_filename="fixture",
                    mime_type="synthetic",
                    encrypted_redacted_text=encrypt_text(document.text),
                )
                db.add(resume)
                db.flush()
                version = ResumeVersion(
                    resume_id=resume.id,
                    encrypted_redacted_text=encrypt_text(document.text),
                    source_hash=document.source_hash,
                )
                db.add(version)
                db.flush()
                grounded = structure_resume(document.text, version.id)
                db.add_all(
                    [
                        ResumeSpan(
                            id=b.id,
                            resume_version_id=version.id,
                            start_offset=b.start_offset,
                            end_offset=b.end_offset,
                        )
                        for b in grounded.blocks
                    ]
                )
                db.flush()
                create_project_candidates(db, version, document.text)
                db.flush()
                from app.infrastructure.models import ResumeProject

                project_names = [
                    str(project_payload(p)["name"]) for p in db.scalars(select(ResumeProject))
                ]
        finally:
            engine.dispose()
        actual = {
            item.displayed_name
            for item in result.items
            if item.category == "SKILLS" and item.explicitly_listed
        }
        expected = set(fixture["explicit"])
        project_actual = {
            item.displayed_name
            for item in result.items
            if item.category == "SKILLS" and item.project_derived
        }
        project_expected = set(fixture["project_technologies"])
        explicit_tp += len(actual & expected)
        explicit_fp += len(actual - expected)
        explicit_fn += len(expected - actual)
        project_tp += len(project_actual & project_expected)
        project_fp += len(project_actual - project_expected)
        project_fn += len(project_expected - project_actual)
        section_hits += len(set(result.sections) & set(fixture["sections"]))
        section_total += len(fixture["sections"])
        # Literal title checks are separate from DB project-candidate count.
        title_hits = sum(title in document.text for title in fixture["titles"])
        unsupported = [
            item.displayed_name
            for item in result.items
            if item.category == "SKILLS"
            and item.displayed_name not in technology_names(document.text)
        ]
        runs.append(
            {
                "fixture": fixture["name"],
                "parser": document.parser,
                "explicit_actual": sorted(actual),
                "explicit_expected": sorted(expected),
                "project_actual": sorted(project_actual),
                "project_expected": sorted(project_expected),
                "project_titles_actual": project_names,
                "project_titles_expected": fixture["titles"],
                "project_count_correct": len(project_names) == len(fixture["titles"]),
                "project_titles_correct": set(project_names) == set(fixture["titles"]),
                "title_text_hits": title_hits,
                "unsupported_skills": unsupported,
            }
        )
    return {
        "scope": "9 synthetic native PDF/DOCX fixtures, not production quality or human validation",
        "section_recall": section_hits / section_total,
        "explicit_skill_precision": explicit_tp / max(1, explicit_tp + explicit_fp),
        "explicit_skill_recall": explicit_tp / max(1, explicit_tp + explicit_fn),
        "project_technology_precision": project_tp / max(1, project_tp + project_fp),
        "project_technology_recall": project_tp / max(1, project_tp + project_fn),
        "project_count_accuracy": sum(r["project_count_correct"] for r in runs) / len(runs),
        "project_title_accuracy": sum(r["project_titles_correct"] for r in runs) / len(runs),
        "unsupported_known_skill_count": sum(len(r["unsupported_skills"]) for r in runs),
        "runs": runs,
        "limitations": [
            "Two-column recovery handles recognized aligned headings only, not arbitrary layouts",
            "No OCR; scanned documents are rejected explicitly",
            "Unsupported-fact measure checks known technology aliases only",
        ],
    }


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
