# InterviewForge

InterviewForge is a privacy-conscious, evidence-led interview preparation workspace. It supports adaptive role interviews, role-free confirmed-project deep dives, evidence-backed reports, focused skill-gap practice, consented progress history, export, and account deletion.

## Run locally

1. Copy `.env.example` to `.env` and replace both secrets. The OpenRouter key is optional.
2. Run `docker compose up --build`.
3. Open `http://localhost:5173`; API documentation is at `http://localhost:8000/docs`.

For local Python checks, install `pip install -e .[dev]`, then run `python -m pytest`, `python -m ruff check .`, `python -m ruff format --check .`, and `python -m mypy`.

## Persistence decision

PostgreSQL/SQLAlchemy normalized records are authoritative. Resume review text is encrypted with Fernet before persistence. Role definitions and project dimensions are versioned source data. Role sessions store their selected role version; project sessions store no role and initialize six project-dimension states.

## Runtime design

The backend is a modular FastAPI monolith. Alembic owns the normalized PostgreSQL schema. Sensitive resume, question, answer, clarification, profile, blueprint, and report narrative data is encrypted at the application boundary. The deterministic assessment package owns eligibility, ranking, scoring updates, uncertainty, budgets, and stopping.

The five consent-gated agent roles use independently configurable free OpenRouter model IDs. An absent key, rate limit, timeout, malformed output, or unavailable model always falls back safely. Tests never require the network. During a live interview the API/UI never exposes mastery, uncertainty, rubrics, ranking utility, model IDs, or diagnostics.

Run `python -m app.evals.runner` with `PYTHONPATH=backend` for the deterministic fixed/heuristic/adaptive fixture comparison. See `docs/OPERATIONS.md` for all verification commands.
