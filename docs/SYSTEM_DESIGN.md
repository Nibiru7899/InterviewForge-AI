# System design

InterviewForge is a modular monolith. FastAPI handles authenticated use cases, SQLAlchemy persists normalized records, Alembic is the only runtime schema authority, React provides persistent candidate routes, and Nginx serves production assets while proxying `/api`.

The execution loop is: confirmed redacted resume → validated profile → bounded blueprint → deterministic eligibility/ranking → approved question wording → encrypted answer → validated criterion evidence → deterministic state update → stopping → immutable report facts. LangGraph records the five typed logical stages but stores no business state.

Authorization, consent, persistence, assessment math, budgets, stopping, report facts, privacy export, and deletion remain deterministic application responsibilities. Hosted models can only propose typed content. All sensitive candidate content is encrypted before persistence.
