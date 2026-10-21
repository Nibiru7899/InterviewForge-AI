from functools import lru_cache
from pathlib import Path
from typing import Literal
from urllib.parse import unquote, urlsplit

from cryptography.fernet import Fernet
from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

LOCAL_DEVELOPMENT_FERNET_KEY = "lQbDbjIkdiHnODFTe3xfz_WKKlI70OhUo8s1y5v5eWU="
PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_prefix="INTERVIEWFORGE_",
        protected_namespaces=("settings_",),
        hide_input_in_errors=True,
    )

    environment: str = "development"
    allow_paid_models: bool = False
    database_url: str = "sqlite:///./interviewforge.db"
    # Development defaults are deliberately usable only for local scaffolding. Deployments set both.
    fernet_key: str = LOCAL_DEVELOPMENT_FERNET_KEY
    session_secret: str = "local-development-secret-change-me"
    access_token_minutes: int = 480
    allowed_hosts: list[str] = []
    model_timeout_seconds: float = 10.0
    enforce_inference_budget: bool = True
    inference_budget_requests: int = 0
    inference_budget_tokens: int = 0
    inference_budget_micro_usd: int = 0
    inference_candidate_requests: int = 0
    inference_candidate_concurrency: int = 1
    inference_global_concurrency: int = 8
    inference_budget_models: dict[str, dict[str, int | bool]] = {}
    # Exact-model tokenizer/framing bounds require separate certification.
    inference_request_bounds: dict[str, dict[str, int | bool]] = {}
    hosted_slot_recovery_enabled: bool = False
    hosted_quarantine_seconds: int = 900
    hosted_unknown_release_limit: int = 2
    deepseek_api_key: str | None = None
    deepseek_base_url: str = "https://api.deepseek.com"
    # Dated model aliases from DeepSeek's official 2026-10-21 pricing page.
    model_profile: str = "deepseek-flash"
    model_planner: str = "deepseek-v4-pro"
    model_interviewer: str = "deepseek-flash"
    model_evaluator: str = "deepseek-v4-pro"
    model_report: str = "deepseek-flash"
    asr_engine: str = "faster-whisper"
    asr_model: str = "base.en"
    asr_timeout_seconds: float = 30.0
    asr_memory_limit_mb: int = 1024
    candidate_context_policy: Literal["incumbent", "none", "50/50", "70/30", "80/20"] = "incumbent"
    measurement_selector_mode: Literal["off", "shadow"] = "off"
    criterion_targeted_followups: bool = True
    assessment_shadow_mode: Literal["off", "shadow"] = "off"

    @field_validator("hosted_quarantine_seconds")
    @classmethod
    def quarantine_range(cls, value: int) -> int:
        if not 900 <= value <= 604800:
            raise ValueError("Quarantine must be between 15 minutes and seven days")
        return value

    @field_validator("hosted_unknown_release_limit")
    @classmethod
    def unknown_release_range(cls, value: int) -> int:
        if not 0 <= value <= 2:
            raise ValueError("At most two unreconciled slot releases are supported")
        return value

    @field_validator("inference_budget_models", mode="before")
    @classmethod
    def empty_budget_policy(cls, value: object) -> object:
        return {} if value is None else value

    @model_validator(mode="after")
    def validate_asr(self) -> "Settings":
        if self.asr_engine not in {"faster-whisper", "disabled"} or self.asr_model not in {
            "small.en",
            "base.en",
        }:
            raise ValueError("Local ASR supports faster-whisper small.en or base.en only")
        if not 1 <= self.asr_timeout_seconds <= 60:
            raise ValueError("ASR deadline must be between 1 and 60 seconds")
        if not 256 <= self.asr_memory_limit_mb <= 8192:
            raise ValueError("ASR memory limit must be 256–8192 MiB")
        return self

    @model_validator(mode="after")
    def require_runtime_secrets_in_production(self) -> "Settings":
        if self.environment not in {"development", "test", "production"}:
            raise ValueError("Unsupported InterviewForge environment")
        if not self.enforce_inference_budget and self.environment == "production":
            raise ValueError("Production requires AI budget enforcement")
        if self.database_url.startswith("sqlite:///./"):
            database_file = PROJECT_ROOT / self.database_url.removeprefix("sqlite:///./")
            self.database_url = f"sqlite:///{database_file.as_posix()}"
        models = (
            self.model_profile,
            self.model_planner,
            self.model_interviewer,
            self.model_evaluator,
            self.model_report,
        )
        if any(model not in {"deepseek-flash", "deepseek-v4-pro"} for model in models):
            raise ValueError("Each agent requires a supported DeepSeek model ID")
        provider_url = urlsplit(self.deepseek_base_url)
        if (
            provider_url.scheme != "https"
            or provider_url.netloc != "api.deepseek.com"
            or provider_url.username
            or provider_url.password
            or provider_url.query
            or provider_url.fragment
            or provider_url.path.rstrip("/") not in {"", "/v1"}
        ):
            raise ValueError("Provider URL must be the official DeepSeek HTTPS endpoint")
        if self.deepseek_api_key and self.deepseek_api_key.strip() and not self.allow_paid_models:
            raise ValueError("DeepSeek requires explicit INTERVIEWFORGE_ALLOW_PAID_MODELS=true")
        try:
            Fernet(self.fernet_key.encode())
        except ValueError as error:
            if self.environment == "development":
                self.fernet_key = LOCAL_DEVELOPMENT_FERNET_KEY
            else:
                raise ValueError("Production requires a valid INTERVIEWFORGE_FERNET_KEY") from error
        if self.environment == "production" and (
            self.fernet_key == LOCAL_DEVELOPMENT_FERNET_KEY
            or self.session_secret == "local-development-secret-change-me"
        ):
            raise ValueError("Production requires INTERVIEWFORGE_FERNET_KEY and SESSION_SECRET")
        if self.environment == "production" and len(self.session_secret) < 32:
            raise ValueError("Production requires a signing secret of at least 32 characters")
        if self.environment == "production":
            database = urlsplit(self.database_url)
            if (
                database.scheme != "postgresql+psycopg"
                or not database.username
                or not database.hostname
                or not database.path.strip("/")
                or not database.password
                or unquote(database.password).casefold()
                in {"interviewforge", "postgres", "password"}
            ):
                raise ValueError(
                    "Production requires PostgreSQL with non-default database credentials"
                )
            if not self.allowed_hosts or any("*" in host for host in self.allowed_hosts):
                raise ValueError("Production requires explicit INTERVIEWFORGE_ALLOWED_HOSTS")
        return self

    def fernet(self) -> Fernet:
        return Fernet(self.fernet_key.encode())


@lru_cache
def get_settings() -> Settings:
    return Settings()
