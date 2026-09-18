# Operations

Copy `.env.example` to `.env`, generate a Fernet key and a long session secret, then run `docker compose up --build`. The Fernet placeholder is not a valid key; generate one with `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"` before storing candidate data. Open `http://localhost:5173`. The backend applies Alembic migrations before Uvicorn starts. OpenRouter is optional; leave its key empty for completely offline deterministic operation.

Backend verification from the repository root:

```powershell
python -m pytest
python -m ruff check .
python -m ruff format --check .
python -m mypy
alembic upgrade head --sql
$env:PYTHONPATH="backend"; python -m app.evals.runner
```

Frontend verification from `frontend`:

```powershell
npm run types:generate
npx tsc --noEmit
npm run lint
npm test
npm run build
```

The live provider smoke test is intentionally opt-in and should only run when a rotated `INTERVIEWFORGE_OPENROUTER_API_KEY` is present. Sanitized results may include agent role, outcome, failure category, latency, and schema validity only. Never print or commit `.env`, candidate exports, raw responses, transcripts, or keys. Free endpoints may return `rate_limited`; this is a successful fallback-path check, not a model-quality result.
