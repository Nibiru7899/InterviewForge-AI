"""Authenticated local smoke test. Creates and deletes its own candidate account."""

from difflib import SequenceMatcher
from io import BytesIO
from uuid import uuid4

import httpx
from docx import Document


def main() -> None:
    base = "http://127.0.0.1:8000/api"
    password = f"Smoke-{uuid4()}"
    email = f"smoke-{uuid4()}@example.com"
    # One answer can involve evaluator, planner, and interviewer calls. Free endpoints may queue.
    client = httpx.Client(timeout=120)
    token = (
        client.post(f"{base}/auth/register", json={"email": email, "password": password})
        .raise_for_status()
        .json()["access_token"]
    )
    headers = {"Authorization": f"Bearer {token}"}
    client.put(
        f"{base}/consent",
        headers=headers,
        json={"hosted_processing": True, "long_term_memory": False},
    ).raise_for_status()
    document = Document()
    document.add_paragraph("Projects")
    document.add_paragraph("Atlas | FastAPI, PostgreSQL")
    document.add_paragraph(
        "Built authenticated FastAPI endpoints, validated requests, and stored transactional "
        "results in PostgreSQL using SQLAlchemy. I designed the API and database boundaries."
    )
    document.add_paragraph(
        "Added pytest integration tests and measured a 35 percent reduction in median response "
        "time after fixing repeated queries. Diagnosed failures using structured request logs."
    )
    document.add_paragraph("Education")
    payload = BytesIO()
    document.save(payload)
    resume = (
        client.post(
            f"{base}/resumes",
            headers=headers,
            files={
                "file": (
                    "smoke-resume.docx",
                    payload.getvalue(),
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                )
            },
        )
        .raise_for_status()
        .json()
    )
    client.post(
        f"{base}/resumes/{resume['id']}/confirm",
        headers=headers,
        json={"corrected_redacted_text": resume["redacted_text"]},
    ).raise_for_status()
    projects = client.get(f"{base}/resumes/{resume['id']}/projects", headers=headers)
    projects.raise_for_status()
    assert projects.json()
    project = projects.json()[0]
    client.patch(
        f"{base}/resumes/{resume['id']}/projects/{project['id']}",
        headers=headers,
        json={
            key: value
            for key, value in project.items()
            if key
            in {
                "name",
                "description",
                "technologies",
                "contribution",
                "architecture",
                "outcomes",
                "metrics",
                "uncertainties",
            }
        },
    ).raise_for_status()
    project = (
        client.patch(
            f"{base}/resumes/{resume['id']}/projects/{project['id']}",
            headers=headers,
            json={
                "name": "Atlas API Platform",
                "description": "An authenticated API that stores transactional results.",
                "technologies": ["FastAPI", "PostgreSQL", "SQLAlchemy", "pytest"],
                "contribution": (
                    "Designed the API and database boundaries and implemented endpoints."
                ),
                "architecture": "FastAPI service with SQLAlchemy persistence in PostgreSQL.",
                "outcomes": ["Reduced median response time by 35 percent"],
                "metrics": ["35 percent median response-time reduction"],
                "uncertainties": [],
            },
        )
        .raise_for_status()
        .json()
    )
    client.post(
        f"{base}/resumes/{resume['id']}/projects/{project['id']}/confirm", headers=headers
    ).raise_for_status()
    session = (
        client.post(
            f"{base}/sessions",
            headers=headers,
            json={
                "resume_id": resume["id"],
                "mode": "project_deep_dive",
                "project_id": project["id"],
            },
        )
        .raise_for_status()
        .json()
    )
    session_id = session["id"]
    assert session["role_id"] is None and session["display_title"] == project["name"]
    live = client.post(f"{base}/sessions/{session_id}/start", headers=headers)
    live.raise_for_status()
    current = live.json()
    assert "mastery" not in live.text and "uncertainty" not in live.text
    questions: list[str] = []
    generation_states: list[str] = []
    answers = [
        "I personally designed the FastAPI request boundary and SQLAlchemy transaction layer. "
        "A request was authenticated, validated into a typed schema, handled by a service, and "
        "committed to PostgreSQL. I added integration tests for rollback behavior.",
        "I separated HTTP validation from business rules so database changes remained atomic. "
        "At ten times the traffic, repeated PostgreSQL queries would fail first; I would confirm "
        "that with query latency and connection-pool metrics before adding indexes or caching.",
        "I chose PostgreSQL over a document store because the workflow needed transactions and "
        "relational constraints. The trade-off was stricter migrations, which I accepted because "
        "consistency mattered more than schema flexibility.",
        "A latency regression appeared only on list endpoints. Structured logs isolated repeated "
        "queries, an integration test reproduced them, and eager loading removed them. Median "
        "response time then fell by 35 percent on the same fixture.",
        "I verified authentication failures, schema validation, transaction rollback, and the "
        "main success path with pytest. I compared median response time on an identical local "
        "fixture before and after the query fix; production-scale load remains unverified.",
        "FastAPI dependency injection constructs request-scoped dependencies and validates typed "
        "inputs before the handler. I kept transaction ownership in the service boundary so a "
        "failed write could roll back without coupling domain logic to HTTP responses.",
        "Today I would add load tests and database telemetry earlier. The existing 35 percent "
        "measurement is useful but does not establish behavior under concurrent production load.",
    ]
    for answer in answers:
        if current["status"] == "completed" or current["turn"] is None:
            break
        question = current["turn"]["question"]
        questions.append(question)
        generation_states.append(current["generation_state"])
        response = client.post(
            f"{base}/sessions/{session_id}/answers",
            headers=headers,
            json={"answer": answer, "idempotency_key": str(uuid4())},
        )
        response.raise_for_status()
        current = response.json()
    if current["status"] != "completed":
        current = client.post(f"{base}/sessions/{session_id}/finish", headers=headers).json()
    unique_questions = len({question.casefold() for question in questions}) == len(questions)
    semantically_distinct = all(
        all(
            SequenceMatcher(None, question.casefold(), previous.casefold()).ratio() < 0.82
            for previous in questions[:index]
        )
        for index, question in enumerate(questions)
    )
    report = client.get(f"{base}/sessions/{session_id}/report", headers=headers)
    report.raise_for_status()
    assert report.json()["role_id"] is None
    client.get(f"{base}/privacy/export", headers=headers).raise_for_status()
    deleted = client.request(
        "DELETE", f"{base}/privacy/account", headers=headers, json={"password": password}
    )
    deleted.raise_for_status()
    assert len(questions) >= 4
    assert unique_questions
    assert semantically_distinct
    print("Authenticated adaptive project interview passed.")
    print(f"Questions: {len(questions)}; generation states: {generation_states}")
    for index, question in enumerate(questions, start=1):
        print(f"Q{index}: {question}")


if __name__ == "__main__":
    main()
