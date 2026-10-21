"""Quality and provenance tests; malformed-input tests are intentionally separate."""

import hashlib
import io
import json

import pytest
from app.evals.resume_challenge import EVIDENCE, run_case
from app.infrastructure.crypto import decrypt_bound, decrypt_text
from app.infrastructure.database import SessionLocal
from app.infrastructure.models import ResumeProfileCache, ResumeSpan, ResumeVersion, User
from app.resumes.service import redact_pii
from app.resumes.structured import CandidateResume, affirmed_technology_names
from docx import Document
from sqlalchemy import select

from tests.conftest import auth_header

DEVELOPMENT = json.loads((EVIDENCE / "challenge/development.json").read_text())


@pytest.mark.parametrize("case", DEVELOPMENT, ids=lambda case: case["id"])
def test_development_quality_axes_and_deterministic_profile(case):
    row = run_case(case)
    if not case["supported"]:
        assert not row["supported"] and row["http_status"] == 422
        assert "OCR_REQUIRED" in row["error"]
        return
    assert row["supported"]
    assert row["skill_fp"] == row["skill_fn"] == 0
    assert row["exact_provenance"] and row["profile_cache_provenance"]
    assert row["project_titles_correct"] and row["reading_order_correct"]
    assert not row["attribution_missing"] and not row["unsupported_attributions"]
    assert row["outbound_model_requests"] == 0
    assert row["profile_source"] == "deterministic"


def test_frozen_corpus_and_incumbent_source_hashes():
    manifest = json.loads((EVIDENCE / "challenge/manifest.json").read_text())
    assert manifest["development_count"] == 12 and manifest["holdout_count"] == 6
    for name, digest in manifest["files"].items():
        assert hashlib.sha256((EVIDENCE / "challenge" / name).read_bytes()).hexdigest() == digest
    initial = json.loads((EVIDENCE / "start-manifest.json").read_text())
    for name in ("service", "structured", "projects"):
        assert (
            hashlib.sha256((EVIDENCE / "incumbent" / (name + ".py")).read_bytes()).hexdigest()
            == initial[f"backend/app/resumes/{name}.py"]
        )


@pytest.mark.parametrize(
    "text,expected",
    [
        ("No Docker experience. I built Python tools.", ["Python"]),
        ("I used Python but not Docker.", ["Python"]),
        ("No Docker or Kubernetes experience.", []),
        ("Not only Python but Docker.", ["Python", "Docker"]),
        ("Exposure to PyTorch in coursework.", ["PyTorch"]),
    ],
)
def test_mention_polarity_retains_exposure_without_asserting_ownership(text, expected):
    assert affirmed_technology_names(text) == expected


def test_redaction_preserves_year_ranges_but_removes_phone_and_email():
    text = "Degree 2023-2027; internship 2019-2021. test@example.com +1 415 555 0123"
    result = redact_pii(text)
    assert "2023-2027" in result and "2019-2021" in result
    assert "test@example.com" not in result and "415 555" not in result
    assert "[EMAIL REDACTED]" in result and "[PHONE REDACTED]" in result


def test_corrections_encryption_cache_and_historical_versions_preserve_provenance(client):
    from app.application.profiles import confirmed_profile

    headers = auth_header(client)
    doc = Document()
    for line in [
        "synthetic@example.test +1 415 555 0123",
        "Skills",
        "Python",
        "Projects",
        "Atlas | FastAPI",
        "I implemented validation.",
    ]:
        doc.add_paragraph(line)
    output = io.BytesIO()
    doc.save(output)
    uploaded = client.post(
        "/api/resumes",
        headers=headers,
        files={
            "file": (
                "synthetic.docx",
                output.getvalue(),
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
    ).json()
    rid = uploaded["id"]
    first = client.post(
        f"/api/resumes/{rid}/confirm",
        headers=headers,
        json={"corrected_redacted_text": uploaded["redacted_text"]},
    ).json()["version_id"]
    before = client.get(f"/api/resumes/{rid}/structure", headers=headers).json()
    assert any(block["original_source_id"] for block in before["blocks"])
    skill = next(item for item in before["items"] if item["displayed_name"] == "Python")
    original_ids, original_raw = skill["source_span_ids"][:], skill["raw_text"]
    skill["displayed_name"] = "Python candidate correction"
    skill["confirmed"] = True
    saved = client.patch(f"/api/resumes/{rid}/structure", headers=headers, json=before)
    assert saved.status_code == 200
    added = next(item for item in saved.json()["items"] if item["id"] == skill["id"])
    assert added["source_type"] == "USER_CONFIRMED_ADDITION"
    assert added["raw_text"] == original_raw and added["source_span_ids"] == original_ids
    with SessionLocal() as db:
        version = db.get(ResumeVersion, first)
        old_ciphertext = version.encrypted_structure
        text = decrypt_text(version.encrypted_redacted_text)
        user = db.scalar(select(User))
        profile, _ = confirmed_profile(db, user, version)
        db.commit()
        cache = db.get(ResumeProfileCache, first).encrypted_payload
        again, _ = confirmed_profile(db, user, version)
        assert profile == again
        for span in db.scalars(select(ResumeSpan).where(ResumeSpan.resume_version_id == first)):
            assert text[span.start_offset : span.end_offset] == next(
                block["text"] for block in before["blocks"] if block["id"] == span.id
            )
    corrected = uploaded["redacted_text"].replace("Python", "TypeScript")
    second = client.post(
        f"/api/resumes/{rid}/confirm", headers=headers, json={"corrected_redacted_text": corrected}
    ).json()["version_id"]
    assert first != second
    latest = client.get(f"/api/resumes/{rid}/structure", headers=headers).json()
    assert any("coordinates were not reused" in warning for warning in latest["warnings"])
    assert all(block["original_source_id"] is None for block in latest["blocks"])
    with SessionLocal() as db:
        old = db.get(ResumeVersion, first)
        assert old.encrypted_structure == old_ciphertext
        assert db.get(ResumeProfileCache, first).encrypted_payload == cache
        restored = CandidateResume.model_validate_json(
            decrypt_bound(old.encrypted_structure, f"resume:{user.id}:{first}:structure")
        )
        assert (
            restored.revision == 1
            and restored.blocks == CandidateResume.model_validate(before).blocks
        )


def test_legacy_serialized_profile_keeps_original_parser_and_claims():
    # Historical stored structures are loaded, not silently re-extracted by the new parser.
    baseline = json.loads((EVIDENCE / "baseline-development.json").read_text())
    row = next(row for row in baseline["rows"] if row["id"] == "dev05_negated_list")
    value = CandidateResume(source_version="legacy", parser="pypdf.layout", blocks=row["blocks"])
    assert CandidateResume.model_validate_json(value.model_dump_json()) == value
