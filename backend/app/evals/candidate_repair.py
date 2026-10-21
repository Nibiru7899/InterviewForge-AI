"""Explicit synthetic HTTP journeys for Checkpoint 6, never a model-quality benchmark.

Run only against a disposable server/database. Hosted processing remains disabled.
Controlled evaluator regressions are separate tests; this checks real API recovery.
"""

import argparse
import io
import json
import time
from pathlib import Path
from typing import Any
from uuid import uuid4

import httpx
from docx import Document


def run(url: str, audio: Path | None) -> dict[str, object]:
    results: list[dict[str, object]] = []
    voice: dict[str, object] = {"skipped": "No synthetic WAV supplied"}
    with httpx.Client(base_url=url, timeout=60) as client:

        def request(method: str, path: str, **kwargs: Any) -> Any:
            response = client.request(method, "/api" + path, **kwargs)
            response.raise_for_status()
            return response.json() if response.content else None

        def candidate() -> tuple[dict[str, str], str, str]:
            registered = request(
                "POST",
                "/auth/register",
                json={
                    "email": f"checkpoint6-{uuid4().hex}@example.com",
                    "password": "synthetic-checkpoint6-only-password",
                },
            )
            headers = {"Authorization": f"Bearer {registered['access_token']}"}
            request("PUT", "/consent", headers=headers, json={"hosted_processing": False})
            document = Document()
            for paragraph in (
                "Synthetic candidate. Python, FastAPI, PostgreSQL, Docker, Linux, PyTorch.",
                "Projects",
                "Atlas | FastAPI, PostgreSQL, Docker",
                "Implemented resource ownership and idempotent request handling.",
                "Validated cross-user denial and duplicate requests with integration tests.",
            ):
                document.add_paragraph(paragraph)
            buffer = io.BytesIO()
            document.save(buffer)
            resume = request(
                "POST",
                "/resumes",
                headers=headers,
                files={
                    "file": (
                        "synthetic.docx",
                        buffer.getvalue(),
                        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    )
                },
            )
            rid = resume["id"]
            request(
                "POST",
                f"/resumes/{rid}/confirm",
                headers=headers,
                json={"corrected_redacted_text": resume["redacted_text"]},
            )
            projects = request("GET", f"/resumes/{rid}/projects", headers=headers)
            assert projects, "Synthetic project extraction failed"
            project = request(
                "POST", f"/resumes/{rid}/projects/{projects[0]['id']}/confirm", headers=headers
            )
            return headers, rid, project["id"]

        def operation(
            headers: dict[str, str], sid: str, kind: str, answer: str | None = None
        ) -> tuple[dict[str, Any], int]:
            started = time.perf_counter()
            payload = {"kind": kind, "idempotency_key": uuid4().hex}
            if answer is not None:
                payload["answer"] = answer
            op = request("POST", f"/sessions/{sid}/operations", headers=headers, json=payload)
            deadline = time.monotonic() + 60
            while op["status"] not in {"ready", "failed"}:
                assert time.monotonic() < deadline, "Operation exceeded audit deadline"
                time.sleep(0.1)
                op = request("GET", f"/sessions/{sid}/operations/{op['id']}", headers=headers)
            assert op["status"] == "ready", op
            live = request("GET", f"/sessions/{sid}/live", headers=headers)
            assert not {"mastery", "uncertainty", "rubric", "model_id", "utility"} & live.keys()
            return live, round((time.perf_counter() - started) * 1000)

        shared = candidate()
        journeys = (
            ("strong_ai_ml", "ai-ml-engineer", "adaptive_role", 4),
            ("weak_devops", "devops-sre-engineer", "adaptive_role", 4),
            ("contradictory_backend_combined", "backend-engineer", "combined_adaptive", 4),
            ("cross_role_backend", "backend-engineer", "adaptive_role", 4),
            ("cross_role_devops", "devops-sre-engineer", "adaptive_role", 4),
            ("project_deep_dive", None, "project_deep_dive", 7),
            ("jd_ai_ml", "ai-ml-engineer", "adaptive_role", 4),
            ("offline_provider_failure", "backend-engineer", "adaptive_role", 4),
        )
        for name, role, mode, count in journeys:
            headers, rid, pid = shared if name.startswith("cross_role") else candidate()
            payload = {"resume_id": rid, "mode": mode}
            if role:
                payload["role_id"] = role
            if mode != "adaptive_role":
                payload["project_id"] = pid
            if name == "jd_ai_ml":
                payload["job_description"] = (
                    "Required: Python, PyTorch, model evaluation. Preferred: LLMs, Docker."
                )
            session = request("POST", "/sessions", headers=headers, json=payload)
            sid = session["id"]
            live, start_ms = operation(headers, sid, "start")
            assert live["turn"], (name, live)
            turns = []
            if name == "strong_ai_ml" and audio:
                voice = request(
                    "POST",
                    f"/sessions/{sid}/transcriptions",
                    headers={**headers, "Content-Type": "audio/wav"},
                    content=audio.read_bytes(),
                )
                assert voice["text"] and "score" not in voice
                request("POST", f"/sessions/{sid}/pause", headers=headers)
                live = request("POST", f"/sessions/{sid}/resume", headers=headers)
            for index in range(count):
                if live["status"] == "completed":
                    break
                question = live["turn"]["question"]
                answer = (
                    "I don't know how this works; I have not tested it."
                    if name == "weak_devops"
                    else "The server checks ownership before accessing a resource."
                    if name == "contradictory_backend_combined" and index == 0
                    else "I trust the client owner ID and do not check ownership server-side."
                    if name == "contradictory_backend_combined" and index == 1
                    else "I inspect the boundary with a controlled example, compare the expected "
                    "and observed result, and test a failure case against an independent baseline. "
                    "For training I split held-out groups before fitting transforms "
                    "and record versions."
                )
                source = live["generation_state"]
                live, elapsed = operation(headers, sid, "answer", answer)
                turns.append(
                    {
                        "question": question,
                        "source": source,
                        "answer": answer,
                        "answer_operation_ms": elapsed,
                    }
                )
            if live["status"] != "completed":
                live, _ = operation(headers, sid, "finish")
            report = request("GET", f"/sessions/{sid}/report", headers=headers)
            results.append(
                {
                    "journey": name,
                    "mode": mode,
                    "start_ms": start_ms,
                    "turns": turns,
                    "stopping_reason": report["stopping_reason"],
                    "competencies": [
                        {
                            "name": item["name"],
                            "status": item["status"],
                            "evaluation_state": item.get("evaluation_state"),
                        }
                        for item in report["competencies"]
                    ],
                    "question_audit": report["question_audit"],
                    "skill_gaps": report["skill_gaps"],
                }
            )
            if not name.startswith("cross_role"):
                request(
                    "DELETE",
                    "/privacy/account",
                    headers=headers,
                    json={"password": "synthetic-checkpoint6-only-password"},
                )
        request(
            "DELETE",
            "/privacy/account",
            headers=shared[0],
            json={"password": "synthetic-checkpoint6-only-password"},
        )
    return {
        "scope": "Real HTTP, synthetic candidates, offline consent; not live AI scoring quality",
        "journeys": results,
        "local_asr": voice,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", required=True)
    parser.add_argument("--audio", type=Path)
    arguments = parser.parse_args()
    print(json.dumps(run(arguments.url, arguments.audio), indent=2))
