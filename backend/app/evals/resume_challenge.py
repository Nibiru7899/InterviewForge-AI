"""Controlled resume-quality comparison; separate from security and human quality.

Explicit test configuration is required before imports. Incumbent modules load
from the frozen source snapshot in this disposable process only.
"""

import argparse
import asyncio
import ctypes
import hashlib
import importlib.util
import io
import json
import os
import statistics
import sys
import time
import tracemalloc
from pathlib import Path
from typing import Any, cast

ROOT = Path(__file__).resolve().parents[3]
EVIDENCE = ROOT / "docs/verification/resume-intelligence"


def worker_peak_rss() -> int | None:
    if sys.platform != "win32":
        import resource

        return int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024)

    class Counters(ctypes.Structure):
        _fields_ = [("cb", ctypes.c_ulong), ("faults", ctypes.c_ulong)] + [
            (key, ctypes.c_size_t)
            for key in (
                "peak",
                "working",
                "paged_peak",
                "paged",
                "nonpaged_peak",
                "nonpaged",
                "pagefile",
                "pagefile_peak",
            )
        ]

    data = Counters()
    data.cb = ctypes.sizeof(data)
    kernel = ctypes.windll.kernel32
    kernel.GetCurrentProcess.restype = ctypes.c_void_p
    query = ctypes.windll.psapi.GetProcessMemoryInfo
    query.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_ulong]
    return (
        int(data.peak) if query(kernel.GetCurrentProcess(), ctypes.byref(data), data.cb) else None
    )


def bootstrap(incumbent: bool) -> None:
    if (
        os.environ.get("INTERVIEWFORGE_ENVIRONMENT") != "test"
        or os.environ.get("INTERVIEWFORGE_DATABASE_URL") != "sqlite:///:memory:"
        or os.environ.get("INTERVIEWFORGE_DEEPSEEK_API_KEY")
    ):
        raise RuntimeError(
            "Requires explicit test environment, in-memory database and no hosted key"
        )
    if incumbent:
        for name in ("service", "structured", "projects"):
            module_name = "app.resumes." + name
            spec = importlib.util.spec_from_file_location(
                module_name, EVIDENCE / "incumbent" / (name + ".py")
            )
            assert spec and spec.loader
            module = importlib.util.module_from_spec(spec)
            sys.modules[module_name] = module
            spec.loader.exec_module(module)


def run_case(case: dict[str, Any]) -> dict[str, Any]:
    from fastapi import HTTPException, UploadFile
    from sqlalchemy import create_engine, select
    from sqlalchemy.orm import Session
    from starlette.datastructures import Headers

    from app.application.profiles import confirmed_profile
    from app.infrastructure.crypto import encrypt_text
    from app.infrastructure.database import Base
    from app.infrastructure.models import (
        AgentCall,
        Resume,
        ResumeProject,
        ResumeSpan,
        ResumeVersion,
        User,
    )
    from app.resumes.projects import create_project_candidates, project_payload
    from app.resumes.service import extract_document
    from app.resumes.structured import CandidateResume, structure_resume

    content = (EVIDENCE / "challenge" / case["file"]).read_bytes()
    assert hashlib.sha256(content).hexdigest() == case["sha256"], "Frozen input changed"
    mime = (
        "application/pdf"
        if case["file"].endswith(".pdf")
        else "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    )

    def extract() -> Any:
        return asyncio.run(
            extract_document(
                UploadFile(
                    io.BytesIO(content),
                    filename=case["file"],
                    headers=Headers({"content-type": mime}),
                )
            )
        )

    times = []
    try:
        for _ in range(3):
            started = time.perf_counter()
            document = extract()
            times.append((time.perf_counter() - started) * 1000)
    except HTTPException as error:
        return {
            "id": case["id"],
            "split": case["split"],
            "supported": False,
            "expected_supported": case["supported"],
            "error": str(error.detail),
            "http_status": error.status_code,
            "parse_ms_samples": times,
            "outbound_model_requests": 0,
        }
    tracemalloc.start()
    extract()
    _, allocation_peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    structured = structure_resume(document.text, "challenge-v1", document.blocks, document.parser)
    roundtrip = CandidateResume.model_validate_json(structured.model_dump_json())
    engine = create_engine("sqlite://")
    try:
        Base.metadata.create_all(engine)
        with Session(engine) as db:
            user = User(email="synthetic@example.test", password_hash="synthetic-not-authenticated")
            db.add(user)
            db.flush()
            resume = Resume(
                user_id=user.id,
                original_filename=case["file"],
                mime_type=mime,
                encrypted_redacted_text=encrypt_text(document.text),
            )
            db.add(resume)
            db.flush()
            version = ResumeVersion(
                id="challenge-v1",
                resume_id=resume.id,
                encrypted_redacted_text=encrypt_text(document.text),
                source_hash=document.source_hash,
            )
            db.add(version)
            db.flush()
            db.add_all(
                [
                    ResumeSpan(
                        id=block.id,
                        resume_version_id=version.id,
                        start_offset=block.start_offset,
                        end_offset=block.end_offset,
                    )
                    for block in structured.blocks
                ]
            )
            db.flush()
            create_project_candidates(db, version, document.text)
            db.flush()
            projects = [
                cast(dict[str, Any], project_payload(row))
                for row in db.scalars(select(ResumeProject))
            ]
            started = time.perf_counter()
            profile, source = confirmed_profile(db, user, version)
            profile_ms = (time.perf_counter() - started) * 1000
            started = time.perf_counter()
            cached, _ = confirmed_profile(db, user, version)
            cache_ms = (time.perf_counter() - started) * 1000
            assert cached == profile
            calls = list(db.scalars(select(AgentCall)))
            spans = {block.id: block.text for block in structured.blocks}
            profile_provenance = all(
                fact.span_ids
                and all(ref in spans for ref in fact.span_ids)
                and fact.text in [spans[ref] for ref in fact.span_ids]
                for fact in profile.facts
            )
    finally:
        engine.dispose()
    actual = {item.displayed_name for item in structured.items if item.category == "SKILLS"}
    expected = set(case["skills"])
    names = {str(project["name"]) for project in projects}
    references = {block.id for block in roundtrip.blocks}
    provenance = (
        all(
            document.text[block.start_offset : block.end_offset] == block.text
            for block in document.blocks + roundtrip.blocks
        )
        and all(set(item.source_span_ids) <= references for item in roundtrip.items)
        and all(set(project["source_span_ids"]) <= references for project in projects)
    )
    missing_contributions: list[str] = []
    for name, expected_lines in case["contributions"].items():
        value = next((str(p.get("contribution", "")) for p in projects if p["name"] == name), "")
        missing_contributions.extend(line for line in expected_lines if line not in value)
    claims = "\n".join(
        str(p.get("contribution", "")) + "\n" + "\n".join(p.get("claimed_contributions", []))
        for p in projects
    )
    unsupported = [line for line in case["forbidden_contributions"] if line in claims]
    cursor = 0
    ordered = True
    for token in case["order"]:
        position = document.text.find(token, cursor)
        if position < 0:
            ordered = False
            break
        cursor = position + len(token)
    return {
        "id": case["id"],
        "split": case["split"],
        "supported": True,
        "expected_supported": case["supported"],
        "parser": document.parser,
        "text": document.text,
        "blocks": [b.model_dump() for b in roundtrip.blocks],
        "skills": sorted(actual),
        "expected_skills": sorted(expected),
        "skill_tp": len(actual & expected),
        "skill_fp": len(actual - expected),
        "skill_fn": len(expected - actual),
        "projects": [{k: v for k, v in p.items() if k != "id"} for p in projects],
        "project_titles_correct": names == set(case["projects"]),
        "exact_provenance": provenance,
        "profile_cache_provenance": profile_provenance,
        "reading_order_correct": ordered,
        "attribution_missing": missing_contributions,
        "unsupported_attributions": unsupported,
        "negation_correct": not (actual - expected) if "negat" in case["id"] else None,
        "correction_actions_proxy": len(actual - expected)
        + len(expected - actual)
        + len(missing_contributions)
        + len(unsupported)
        + int(names != set(case["projects"]))
        + int(not ordered),
        "parse_ms_samples": times,
        "parse_median_ms": statistics.median(times),
        "python_allocation_peak_bytes": allocation_peak,
        "worker_lifetime_peak_rss_bytes": worker_peak_rss(),
        "profile_ms": profile_ms,
        "profile_cache_ms": cache_ms,
        "profile_source": source,
        "outbound_model_requests": sum(call.request_count for call in calls),
        "provider_input_tokens": None,
        "provider_output_tokens": None,
        "provider_retries": 0,
        "live_profile_semantic_quality": "not measured; hosted processing disabled",
    }


def summarize(rows: list[dict[str, Any]]) -> dict[str, Any]:
    supported = [row for row in rows if row["supported"]]
    tp, fp, fn = (
        sum(row[key] for row in supported) for key in ("skill_tp", "skill_fp", "skill_fn")
    )
    return {
        "documents": len(rows),
        "parsed": len(supported),
        "unsupported": [row["id"] for row in rows if not row["supported"]],
        "skill_precision": tp / max(1, tp + fp),
        "skill_recall": tp / max(1, tp + fn),
        "exact_provenance_pass": sum(row["exact_provenance"] for row in supported),
        "cache_provenance_pass": sum(row["profile_cache_provenance"] for row in supported),
        "project_titles_pass": sum(row["project_titles_correct"] for row in supported),
        "attribution_missing": sum(len(row["attribution_missing"]) for row in supported),
        "unsupported_attributions": sum(len(row["unsupported_attributions"]) for row in supported),
        "reading_order_pass": sum(row["reading_order_correct"] for row in supported),
        "negation_cases": [
            {"id": row["id"], "pass": row["negation_correct"]}
            for row in supported
            if row["negation_correct"] is not None
        ],
        "correction_actions_proxy": sum(row["correction_actions_proxy"] for row in supported),
        "median_document_parse_ms": statistics.median(row["parse_median_ms"] for row in supported)
        if supported
        else None,
        "outbound_model_requests": sum(row["outbound_model_requests"] for row in rows),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--incumbent", action="store_true")
    parser.add_argument("--split", choices=["development", "holdout"], required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--seal", action="store_true")
    args = parser.parse_args()
    bootstrap(args.incumbent)
    manifest = json.loads((EVIDENCE / "challenge/manifest.json").read_text())
    for name, digest in manifest["files"].items():
        assert hashlib.sha256((EVIDENCE / "challenge" / name).read_bytes()).hexdigest() == digest, (
            "Frozen challenge changed"
        )
    rows = [
        run_case(case)
        for case in json.loads((EVIDENCE / "challenge" / (args.split + ".json")).read_text())
    ]
    result = {
        "strategy": "incumbent" if args.incumbent else "improved-native",
        "split": args.split,
        "summary": summarize(rows),
        "rows": rows,
        "limits": [
            "Authored synthetic pilot, not human-reviewed real resumes",
            "Six holdouts are preliminary regression evidence, not population accuracy",
            "Correction actions are a labelled repair-count proxy, not measured human effort",
            "RSS is worker lifetime peak; allocations measured separately from latency",
            "Profile model semantics/tokens/billing unverified; no inference",
        ],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    if args.output.exists():
        raise RuntimeError("Refusing to overwrite recorded benchmark")
    args.output.write_text(json.dumps(result, indent=2))
    print(
        json.dumps(
            {
                "sealed": str(args.output),
                "sha256": hashlib.sha256(args.output.read_bytes()).hexdigest(),
            }
            if args.seal
            else result["summary"],
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
