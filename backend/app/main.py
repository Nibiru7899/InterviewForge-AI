import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.agents.deepseek import model_readiness
from app.agents.provider import close_default_adapter
from app.api.coach import router as coach_router
from app.api.learning import router as learning_router
from app.api.observability import RequestObservation
from app.api.routes import router
from app.api.security_boundary import SecurityBoundary
from app.api.voice import router as voice_router
from app.application.operations import drain_operations, recover_interrupted_operations
from app.application.transcription import local_voice_capabilities
from app.config import get_settings
from app.infrastructure.database import SessionLocal


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    from app.application.asr_worker import supervisor
    from app.application.voice import housekeeping

    await asyncio.to_thread(housekeeping, True)
    recover_interrupted_operations()
    from app.agents.budget import BudgetDenied
    from app.agents.budget import recover as recover_budget

    try:
        await asyncio.to_thread(recover_budget)
    except BudgetDenied:
        if get_settings().deepseek_api_key:
            logging.getLogger("uvicorn.error").warning(
                '{"event":"budget_recovery","outcome":"unavailable"}'
            )
    from app.application.learning_execution import process_pending

    process_pending()

    async def sweep() -> None:
        while True:
            await asyncio.sleep(30)
            await asyncio.to_thread(housekeeping)
            if get_settings().deepseek_api_key:
                try:
                    await asyncio.to_thread(recover_budget)
                except BudgetDenied:
                    logging.getLogger("uvicorn.error").warning(
                        '{"event":"budget_recovery","outcome":"unavailable"}'
                    )

    task = asyncio.create_task(sweep())
    yield
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        pass
    supervisor.close()
    await asyncio.to_thread(drain_operations)
    await asyncio.to_thread(close_default_adapter)


app = FastAPI(title="InterviewForge", version="1.0.0", lifespan=lifespan)
app.add_middleware(SecurityBoundary)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:5174",
        "http://127.0.0.1:5174",
    ]
    if get_settings().environment != "production"
    else [],
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type", "Idempotency-Key"],
)
app.include_router(router)
app.include_router(coach_router)
app.include_router(learning_router)
app.include_router(voice_router)
app.add_middleware(RequestObservation)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/readiness")
def readiness() -> dict[str, object]:
    database = False
    schema = False
    try:
        with SessionLocal() as db:
            db.execute(text("SELECT 1"))
            database = True
            schema = db.execute(
                text("SELECT version_num FROM alembic_version")
            ).scalar_one_or_none() in {"0020_inference_budgets", "0021_inference_slot_releases"}
    except Exception:
        pass  # Never return connection strings or database errors.
    return {
        "application": "alive",
        "database": "available" if database else "unavailable",
        "hosted": model_readiness(),
        "asr": {**local_voice_capabilities(), "model_availability": "unverified", "optional": True},
        "schema": "compatible" if schema else "upgrade_required",
        "ready": database and schema,
        "environment": get_settings().environment,
    }
