from functools import lru_cache

from cryptography.fernet import Fernet
from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_prefix="INTERVIEWFORGE_", protected_namespaces=("settings_",)
    )

    environment: str = "development"
    database_url: str = "sqlite:///./interviewforge.db"
    # Development defaults are deliberately usable only for local scaffolding. Deployments set both.
    fernet_key: str = "lQbDbjIkdiHnODFTe3xfz_WKKlI70OhUo8s1y5v5eWU="
    session_secret: str = "local-development-secret-change-me"
    access_token_minutes: int = 480
    openrouter_api_key: str | None = None
    openrouter_base_url: str = "https://openrouter.ai/api/v1"
    model_profile: str = "google/gemma-4-26b-a4b-it:free"
    model_planner: str = "nex-agi/nex-n2.5-mini:free"
    model_interviewer: str = "inclusionai/ling-3.0-flash-vl:free"
    model_evaluator: str = "nex-agi/nex-n2.5-mini:free"
    model_report: str = "google/gemma-4-26b-a4b-it:free"

    @model_validator(mode="after")
    def require_runtime_secrets_in_production(self) -> "Settings":
        models = (
            self.model_profile,
            self.model_planner,
            self.model_interviewer,
            self.model_evaluator,
            self.model_report,
        )
        if any(not model.endswith(":free") for model in models):
            raise ValueError("InterviewForge permits only OpenRouter :free model IDs")
        if self.environment == "production" and (
            self.fernet_key == "lQbDbjIkdiHnODFTe3xfz_WKKlI70OhUo8s1y5v5eWU="
            or self.session_secret == "local-development-secret-change-me"
        ):
            raise ValueError("Production requires INTERVIEWFORGE_FERNET_KEY and SESSION_SECRET")
        return self

    def fernet(self) -> Fernet:
        return Fernet(self.fernet_key.encode())


@lru_cache
def get_settings() -> Settings:
    return Settings()
