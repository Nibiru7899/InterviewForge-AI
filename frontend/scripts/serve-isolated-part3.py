"""Disposable browser integration host. No normal database or hosted inference."""

import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from cryptography.fernet import Fernet

root = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(root / "backend"), str(root), str(root / "tests")]

if __name__ == "__main__":
    with TemporaryDirectory(prefix="interviewforge-part3-") as directory:
        os.environ.update(
            INTERVIEWFORGE_ENVIRONMENT="test",
            INTERVIEWFORGE_DATABASE_URL=f"sqlite:///{Path(directory) / 'synthetic.db'}",
            INTERVIEWFORGE_FERNET_KEY=Fernet.generate_key().decode(),
            INTERVIEWFORGE_SESSION_SECRET="isolated-part3-synthetic-signing-secret",
            INTERVIEWFORGE_OPENROUTER_API_KEY="",
        )
        from alembic import command
        from alembic.config import Config

        command.upgrade(Config(str(root / "alembic.ini")), "head")

        from app.agents.provider import set_agent_adapter_factory

        from tests.test_phase2_operations import OperationalAgents

        adapter = OperationalAgents()
        if len(sys.argv) > 1:
            adapter.score = float(sys.argv[1])
            if not 0 <= adapter.score <= 1:
                raise ValueError("Synthetic score must be between zero and one")
        set_agent_adapter_factory(lambda: adapter)

        import uvicorn

        print(
            "Disposable synthetic database migrated to current head; fake agents only.", flush=True
        )
        uvicorn.run("app.main:app", host="127.0.0.1", port=18074, workers=1)
