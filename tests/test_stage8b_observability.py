import json
import logging

import pytest
from app.api.observability import RequestObservation
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError


@pytest.fixture(autouse=True)
def observe_logger(monkeypatch):
    # Alembic fileConfig in earlier tests disables existing application loggers.
    logger = logging.getLogger("uvicorn.error")
    monkeypatch.setattr(logger, "disabled", False)
    monkeypatch.setattr(logger, "propagate", True)


@pytest.mark.parametrize("database", [False, True])
def test_request_log_and_failure_do_not_expose_candidate_content(caplog, database):
    app = FastAPI()
    app.add_middleware(RequestObservation)
    private = "synthetic-private-answer-password-connection-string"

    @app.post("/items/{item_id}")
    def fail(item_id: str):
        if database:
            raise OperationalError(private, {"secret": private}, Exception(private))
        raise ValueError(private)

    with caplog.at_level(logging.INFO, logger="uvicorn.error"):
        response = TestClient(app).post(
            f"/items/{private}?secret={private}",
            json={"answer": private},
            headers={"Authorization": private, "X-Request-ID": private},
        )
    assert response.status_code == 500
    assert private not in response.text
    assert private not in caplog.text
    row = json.loads(caplog.records[-1].message)
    assert row["route"] == "/items/{item_id}"
    assert row["status"] == 500
    assert row["failure"] == ("database_failure" if database else "internal_error")
    assert row["duration_ms"] >= 0
    assert row["request_id"] == response.headers["x-request-id"]
    assert len(row["request_id"]) == 32


def test_http_status_and_unmatched_path_are_observable_without_path_content(caplog):
    app = FastAPI()
    app.add_middleware(RequestObservation)
    with caplog.at_level(logging.INFO, logger="uvicorn.error"):
        response = TestClient(app).get("/synthetic-secret-not-a-route")
    assert response.status_code == 404
    row = json.loads(caplog.records[-1].message)
    assert row["route"] == "unmatched"
    assert row["status"] == 404
    assert "synthetic-secret" not in caplog.text
