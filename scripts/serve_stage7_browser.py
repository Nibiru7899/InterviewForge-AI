"""Disposable Stage 7 browser host: synthetic account, deterministic providers only."""

import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT), str(ROOT / "tests")]


def main() -> None:
    with TemporaryDirectory(prefix="interviewforge-stage7-browser-") as directory:
        os.environ.update(
            INTERVIEWFORGE_ENVIRONMENT="test",
            INTERVIEWFORGE_DATABASE_URL=f"sqlite:///{Path(directory) / 'synthetic.db'}",
            INTERVIEWFORGE_FERNET_KEY="lQbDbjIkdiHnODFTe3xfz_WKKlI70OhUo8s1y5v5eWU=",
            INTERVIEWFORGE_SESSION_SECRET="isolated-stage7-browser",
            INTERVIEWFORGE_DEEPSEEK_API_KEY="",
            LANGCHAIN_TRACING_V2="false",
            LANGSMITH_TRACING="false",
        )
        from alembic import command
        from alembic.config import Config

        command.upgrade(Config(str(ROOT / "alembic.ini")), "head")
        from app.application import interviews, profiles, reports
        from app.auth.security import hash_password
        from app.infrastructure.database import SessionLocal
        from app.infrastructure.models import User
        from app.main import app
        from fastapi.responses import FileResponse
        from fastapi.staticfiles import StaticFiles

        from tests.test_learning_execution import activity_fixture
        from tests.test_phase2_operations import OperationalAgents

        fake = OperationalAgents()
        fake.score = 1.0
        for module in (profiles, interviews, reports):
            module.get_agent_adapter = lambda: fake
        with SessionLocal() as db:
            user = User(
                email="stage7-browser@example.com",
                password_hash=hash_password("synthetic-browser-only-password"),
            )
            db.add(user)
            db.commit()
            uid = user.id
        activity_fixture(uid)
        dist = Path(os.environ.get("DEMO_DIST", ROOT / "frontend/dist"))
        app.mount("/assets", StaticFiles(directory=dist / "assets"))

        @app.get("/{path:path}")
        def frontend(path: str) -> FileResponse:
            return FileResponse(dist / "index.html")

        import uvicorn

        port = int(os.environ.get("DEMO_PORT", "18083"))
        uvicorn.run(app, host="127.0.0.1", port=port, workers=1)


if __name__ == "__main__":
    main()
