"""Explicit synthetic end-to-end experiment; never reads candidate rows or prints secrets."""

import argparse
import io
import json
import subprocess
import tempfile
import time
from pathlib import Path
from uuid import uuid4

import httpx
from docx import Document


def run(client: object, live: bool, restart_docker: bool = False) -> dict[str, object]:
    # TestClient and httpx.Client share this interface.
    from typing import Any, cast

    api = cast(Any, client)
    registration = api.post(
        "/api/auth/register",
        json={
            "email": f"synthetic-{uuid4().hex}@example.com",
            "password": "synthetic-only-password-123",
        },
    )
    registration.raise_for_status()
    headers = {"Authorization": f"Bearer {registration.json()['access_token']}"}
    api.put("/api/consent", headers=headers, json={"hosted_processing": live}).raise_for_status()
    document = Document()
    document.add_paragraph("Synthetic development fixture. Python, FastAPI, PostgreSQL.")
    document.add_paragraph("Projects")
    document.add_paragraph("Atlas | FastAPI, PostgreSQL")
    document.add_paragraph(
        "Implemented resource ownership, request validation and idempotent API retries."
    )
    stream = io.BytesIO()
    document.save(stream)
    upload = api.post(
        "/api/resumes",
        headers=headers,
        files={
            "file": (
                "synthetic.docx",
                stream.getvalue(),
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            ),
        },
    )
    upload.raise_for_status()
    resume = upload.json()
    api.post(
        f"/api/resumes/{resume['id']}/confirm",
        headers=headers,
        json={
            "corrected_redacted_text": resume["redacted_text"],
        },
    ).raise_for_status()
    created = api.post(
        "/api/sessions",
        headers=headers,
        json={
            "resume_id": resume["id"],
            "role_id": "backend-engineer",
            "job_description": "Required Python and PostgreSQL. Nice to have observability.",
        },
    )
    created.raise_for_status()
    session_id = created.json()["id"]
    path = f"/api/sessions/{session_id}"
    elapsed: list[dict[str, object]] = []

    def operation(kind: str, answer: str | None = None) -> dict[str, object]:
        start = time.perf_counter()
        response = api.post(
            path + "/operations",
            headers=headers,
            json={
                "kind": kind,
                "answer": answer,
                "idempotency_key": uuid4().hex,
            },
        )
        response.raise_for_status()
        state = response.json()
        deadline = time.monotonic() + 65
        while state["status"] not in {"ready", "failed"} and time.monotonic() < deadline:
            time.sleep(0.25)
            response = api.get(path + f"/operations/{state['id']}", headers=headers)
            response.raise_for_status()
            state = response.json()
        if state["status"] != "ready":
            raise RuntimeError(f"Synthetic {kind} did not reach ready: {state['status']}")
        elapsed.append(
            {"kind": kind, "measured_elapsed_ms": round((time.perf_counter() - start) * 1000)}
        )
        response = api.get(path + "/live", headers=headers)
        response.raise_for_status()
        return cast(dict[str, object], response.json())

    current = operation("start")
    recovered = False
    if restart_docker:
        api.post(path + "/pause", headers=headers).raise_for_status()
        subprocess.run(
            [
                "docker",
                "compose",
                "-p",
                "interviewforge-phase3-validation",
                "-f",
                "compose.yaml",
                "-f",
                "compose.phase3-validation.yaml",
                "restart",
                "backend",
            ],
            check=True,
        )
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            try:
                recovery = api.get(path + "/live", headers=headers)
                if recovery.status_code == 200:
                    assert recovery.json()["status"] == "paused"
                    assert (
                        recovery.json()["turn"]["id"]
                        == cast(dict[str, object], current["turn"])["id"]
                    )
                    recovered = True
                    break
            except httpx.HTTPError:
                pass
            time.sleep(0.5)
        if not recovered:
            raise RuntimeError("Paused session did not recover after Docker restart")
        current = operation("start")
    generations = [current["generation_state"]]
    for answer in (
        (
            "I validate inputs and check resource ownership before writes. I used a database "
            "unique constraint on request keys and one transaction, so retries return the "
            "original result without duplicate side effects. I tested concurrent retries "
            "and rolled back on failure."
        ),
        (
            "I inspect the query plan before adding an index. A composite index follows the "
            "filtering and sorting order. I measured latency with representative data, "
            "checked write overhead, and tested concurrent transactions at the required "
            "isolation level."
        ),
        (
            "I profile the slow path before optimizing. I isolate request-local mutable "
            "state, use bounded timeouts for external calls, preserve idempotency on retry, "
            "and compare correctness and p95 latency under a reproducible workload."
        ),
    ):
        if current["status"] == "completed":
            break
        current = operation("answer", answer)
        generations.append(current["generation_state"])
    if current["status"] != "completed":
        operation("finish")
    report = api.get(path + "/report", headers=headers)
    report.raise_for_status()
    study = api.get(path + "/research-export", headers=headers)
    study.raise_for_status()
    # Exercise read recovery and privacy deletion rather than leave synthetic accounts behind.
    api.get(path + "/live", headers=headers).raise_for_status()
    api.get("/api/privacy/export", headers=headers).raise_for_status()
    results = {
        "scope": "Synthetic authenticated application run; no human-quality ratings.",
        "hosted_enabled": live,
        "generation_states": generations,
        "operations": elapsed,
        "completed": True,
        "docker_restart_recovery": recovered if restart_docker else None,
        "metrics": study.json()["metrics"],
        "calls": study.json()["calls"],
        "resume_stage_calls": study.json().get("resume_stage_calls", []),
        "report_statuses": [item["presentation_status"] for item in report.json()["competencies"]],
    }
    api.request(
        "DELETE",
        "/api/privacy/account",
        headers=headers,
        json={
            "password": "synthetic-only-password-123",
        },
    ).raise_for_status()
    return results


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--live",
        action="store_true",
        help="Retired: paid live runs require a separate bounded harness",
    )
    parser.add_argument("--url", help="Use an explicitly provided running backend/proxy")
    parser.add_argument("--restart-validation-docker", action="store_true")
    args = parser.parse_args()
    if args.restart_validation_docker and args.url != "http://127.0.0.1:15139":
        parser.error("Restart testing is limited to the isolated validation proxy on port 15139")
    if args.live:
        parser.error(
            "This historical live harness is retired. DeepSeek is paid; use a separately "
            "authorized bounded run with reviewed billing policy."
        )
    if args.url:
        with httpx.Client(base_url=args.url, timeout=70) as client:
            print(json.dumps(run(client, args.live, args.restart_validation_docker), indent=2))
        return
    from fastapi.testclient import TestClient
    from sqlalchemy import create_engine

    from app.infrastructure.database import Base, SessionLocal, engine
    from app.main import app

    with tempfile.TemporaryDirectory(prefix="interviewforge-synthetic-") as directory:
        test_engine = create_engine(f"sqlite:///{Path(directory) / 'synthetic.db'}")
        Base.metadata.create_all(test_engine)
        SessionLocal.configure(bind=test_engine)
        try:
            with TestClient(app) as client:
                print(json.dumps(run(client, args.live), indent=2))
        finally:
            SessionLocal.configure(bind=engine)
            test_engine.dispose()


if __name__ == "__main__":
    main()
