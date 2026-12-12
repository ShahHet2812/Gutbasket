from datetime import datetime
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
REPO_ROOT = BACKEND_DIR.parent

ProviderName = Literal["gemini", "openai", "mock"]
AppEnv = Literal["demo", "test", "production"]
AuthMode = Literal["none", "gateway"]


class Settings(BaseSettings):
    """All configuration comes from the environment (or backend/.env). See docs/RUNBOOK.md."""

    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env", env_file_encoding="utf-8", extra="ignore"
    )

    # demo: local offline console with fixture data. test: automated tests.
    # production: real data, real clock, staff gateway; unsafe settings refuse to start.
    app_env: AppEnv = "demo"
    database_url: str = f"sqlite:///{BACKEND_DIR / 'daily_brew.db'}"
    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]
    auto_seed: bool = True
    # Demo convenience: migrate on startup. Production runs scripts/db.py upgrade as a release step.
    auto_migrate: bool = True
    log_level: str = "INFO"
    frontend_dist_dir: Path | None = None

    data_dir: Path = REPO_ROOT / "data"
    kb_dir: Path = REPO_ROOT / "kb"
    results_dir: Path = REPO_ROOT / "results"
    eval_dir: Path = REPO_ROOT / "eval"
    pricing_file: Path = REPO_ROOT / "config" / "model_pricing.json"

    # Fixed "now" (India local time) for the demo. The sample data is a snapshot, so pinning
    # the clock keeps the delayed flag reproducible. Unset = real clock.
    as_of_date: datetime | None = None
    delayed_threshold_days: int = Field(default=7, ge=1)
    market: str = "IN"
    locale: str = "en-IN"

    llm_provider: ProviderName = "mock"
    llm_model: str = "gemini-2.5-flash-lite"
    gemini_api_key: SecretStr | None = None
    openai_api_key: SecretStr | None = None
    openai_base_url: str = "https://api.openai.com/v1"
    llm_timeout_seconds: float = Field(default=20.0, gt=0, le=120)
    llm_max_output_tokens: int = Field(default=400, ge=16, le=4096)
    llm_temperature: float = Field(default=0.2, ge=0, le=2)
    llm_max_concurrency: int = Field(default=4, ge=1, le=64)
    # Daily allowance for live chat, including in-flight reservations.
    llm_daily_budget_inr: float = Field(default=50.0, ge=0, allow_inf_nan=False)
    chat_rate_limit_per_minute: int = Field(default=20, ge=1)

    retrieval_top_k: int = Field(default=3, ge=1, le=5)
    retrieval_min_k: int = Field(default=2, ge=1, le=5)
    retrieval_min_score: float = Field(default=3.0, ge=0)
    retrieval_relative_cutoff: float = Field(default=0.3, ge=0, le=1)
    cache_enabled: bool = True
    cache_max_entries: int = Field(default=256, ge=1)

    enable_eval_api: bool = False

    # Staff access. "gateway": an identity-aware proxy (e.g. oauth2-proxy, Google IAP,
    # Cloudflare Access) authenticates staff and forwards identity headers plus a shared secret.
    auth_mode: AuthMode = "none"
    auth_gateway_secret: SecretStr | None = None
    auth_user_header: str = "X-Forwarded-Email"
    auth_groups_header: str = "X-Forwarded-Groups"
    auth_agent_group: str = "support-agents"
    auth_admin_group: str = "support-admins"
    # Where the console's "Sign out" sends staff (e.g. /oauth2/sign_out). Unset in the demo.
    auth_logout_url: str | None = None

    @field_validator("app_env", mode="before")
    @classmethod
    def _development_means_demo(cls, value: object) -> object:
        # Earlier .env files used APP_ENV=development.
        return "demo" if value == "development" else value

    @property
    def api_key_configured(self) -> bool:
        if self.llm_provider == "mock":
            return True
        key = self.gemini_api_key if self.llm_provider == "gemini" else self.openai_api_key
        return bool(key and key.get_secret_value().strip())

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"

    def production_problems(self) -> list[str]:
        """Reasons this configuration must not serve real customers. Empty = OK."""
        problems = []
        if self.llm_provider == "mock":
            problems.append("LLM_PROVIDER=mock (offline simulation)")
        elif not self.api_key_configured:
            problems.append(f"no API key for LLM_PROVIDER={self.llm_provider}")
        if self.auto_seed:
            problems.append("AUTO_SEED=true (would load demo CSV data)")
        if self.auto_migrate:
            problems.append("AUTO_MIGRATE=true (migrate as a release step, not at startup)")
        if self.as_of_date is not None:
            problems.append("AS_OF_DATE is set (pinned demo clock)")
        if self.enable_eval_api:
            problems.append("ENABLE_EVAL_API=true (evaluation endpoints must be off)")
        if self.auth_mode != "gateway":
            problems.append("AUTH_MODE must be 'gateway'")
        elif not (self.auth_gateway_secret and self.auth_gateway_secret.get_secret_value().strip()):
            problems.append("AUTH_GATEWAY_SECRET is empty")
        if self.database_url.startswith("sqlite") and "daily_brew.db" in self.database_url:
            problems.append("DATABASE_URL points at the local demo database")
        if any(origin == "*" for origin in self.cors_origins):
            problems.append("CORS_ORIGINS contains '*'")
        if self.llm_daily_budget_inr <= 0:
            problems.append("LLM_DAILY_BUDGET_INR=0 (no spend ceiling)")
        return problems


@lru_cache
def get_settings() -> Settings:
    return Settings()
