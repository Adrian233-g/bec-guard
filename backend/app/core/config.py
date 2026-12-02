from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL

ROOT_ENV = Path(__file__).resolve().parents[3] / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT_ENV, env_file_encoding="utf-8", extra="ignore")

    postgres_host: str = "localhost"
    postgres_port: int = Field(default=5432, ge=1, le=65535)
    postgres_db: str = Field(min_length=1)
    postgres_user: str = Field(min_length=1)
    postgres_password: SecretStr = Field(min_length=1)

    @property
    def database_url(self) -> URL:
        # URL.create safely handles passwords containing URL-special characters.
        return URL.create(
            "postgresql+psycopg",
            username=self.postgres_user,
            password=self.postgres_password.get_secret_value(),
            host=self.postgres_host,
            port=self.postgres_port,
            database=self.postgres_db,
        )


class AuthSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT_ENV, extra="ignore", hide_input_in_errors=True)

    jwt_secret_key: SecretStr = Field(min_length=32)
    jwt_access_token_minutes: int = Field(default=30, ge=1, le=1440)
    jwt_algorithm: Literal["HS256"] = "HS256"


class LLMSettings(BaseSettings):
    # Loaded only when analysis is attempted, independently of DB/JWT settings.
    model_config = SettingsConfigDict(env_file=ROOT_ENV, extra="ignore", hide_input_in_errors=True)

    llm_provider: str = ""
    llm_model: str = Field(default="", max_length=200)
    llm_timeout_seconds: float = Field(default=30, ge=1, le=120)
    openai_api_key: SecretStr = SecretStr("")
    google_api_key: SecretStr = SecretStr("")
    groq_api_key: SecretStr = SecretStr("")


class AssistantSettings(BaseSettings):
    """Isolated command classifier; no executable tools and no email content."""

    model_config = SettingsConfigDict(env_file=ROOT_ENV, extra="ignore", hide_input_in_errors=True)

    assistant_enabled: bool = True
    assistant_provider: Literal["google", "groq"] = "google"
    assistant_model: str = Field(default="", max_length=200)
    assistant_timeout_seconds: float = Field(default=20, ge=1, le=120)
    assistant_max_input_chars: int = Field(default=500, ge=1, le=2000)
    assistant_rate_limit_per_minute: int = Field(default=20, ge=1, le=120)
    google_api_key: SecretStr = SecretStr("")
    groq_api_key: SecretStr = SecretStr("")

    def llm_settings(self) -> LLMSettings:
        return LLMSettings(
            _env_file=None,
            llm_provider=self.assistant_provider,
            llm_model=self.assistant_model,
            llm_timeout_seconds=self.assistant_timeout_seconds,
            google_api_key=self.google_api_key,
            groq_api_key=self.groq_api_key,
        )


class TrainedModelSettings(BaseSettings):
    """Local, explicitly pinned inference artifact; never fetched from a request."""

    model_config = SettingsConfigDict(env_file=ROOT_ENV, extra="ignore", hide_input_in_errors=True)

    bec_model_mode: Literal["disabled", "shadow", "assist"] = "disabled"
    bec_model_path: Path | None = None
    bec_model_sha256: str = Field(default="", pattern=r"^$|^[0-9a-f]{64}$")
    bec_model_report_path: Path | None = None
    bec_model_report_sha256: str = Field(default="", pattern=r"^$|^[0-9a-f]{64}$")


class AutomationSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT_ENV, extra="ignore", hide_input_in_errors=True)

    automation_api_key: SecretStr = SecretStr("")
    automation_mailbox_id: str = ""


class N8nSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT_ENV, extra="ignore", hide_input_in_errors=True)

    n8n_api_url: str = "http://n8n:5678"
    n8n_api_key: SecretStr = SecretStr("")
    bec_guard_backend_url: str = "http://backend:8000"
    n8n_workflow_template: Path = (
        Path(__file__).resolve().parents[3] / "n8n/workflows/bec-analysis-webhook.json"
    )
