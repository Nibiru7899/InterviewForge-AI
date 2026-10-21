import pytest
from app.config import get_settings
from app.infrastructure.database import Base, SessionLocal, engine
from app.main import app
from fastapi.testclient import TestClient
from sqlalchemy import create_engine

from tests.metered_transport import metered_adapter  # noqa: F401


@pytest.fixture(autouse=True)
def isolated_database(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("INTERVIEWFORGE_FERNET_KEY", "lQbDbjIkdiHnODFTe3xfz_WKKlI70OhUo8s1y5v5eWU=")
    monkeypatch.setenv("INTERVIEWFORGE_SESSION_SECRET", "isolated-test-secret")
    monkeypatch.setenv("INTERVIEWFORGE_DEEPSEEK_API_KEY", "")
    monkeypatch.setenv("INTERVIEWFORGE_ALLOW_PAID_MODELS", "true")
    get_settings.cache_clear()
    test_engine = create_engine(f"sqlite:///{tmp_path / 'test.db'}", future=True)
    SessionLocal.configure(bind=test_engine)
    Base.metadata.create_all(test_engine)
    yield
    SessionLocal.remove() if hasattr(SessionLocal, "remove") else None
    test_engine.dispose()
    SessionLocal.configure(bind=engine)
    get_settings.cache_clear()


@pytest.fixture
def client() -> TestClient:
    with TestClient(app) as test_client:
        yield test_client


def auth_header(client: TestClient, email: str = "candidate@example.com") -> dict[str, str]:
    response = client.post(
        "/api/auth/register", json={"email": email, "password": "secure-password-123"}
    )
    assert response.status_code == 201
    return {"Authorization": f"Bearer {response.json()['access_token']}"}
