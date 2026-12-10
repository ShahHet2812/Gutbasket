from datetime import datetime
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
REPO_ROOT = BACKEND_DIR.parent

ProviderName = Literal["gemini", "openai", "mock"]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env", env_file_encoding="utf-8", extra="ignore"
    )

    app_env: Literal["development", "test", "production"] = "development"
    database_url: str = f"sqlite:///{BACKEND_DIR / 'daily_brew.db'}"
    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]
    auto_seed: bool = True
    log_level: str = "INFO"

    data_dir: Path = REPO_ROOT / "data"
    kb_dir: Path = REPO_ROOT / "kb"
    results_dir: Path = REPO_ROOT / "results"
    eval_dir: Path = REPO_ROOT / "eval"
    pricing_file: Path = REPO_ROOT / "config" / "model_pricing.json"

    # Fixed "now" for the delayed-shipment flag. The sample data is a snapshot,
    # so pinning the clock keeps the demo reproducible. Unset = real clock.
    as_of_date: datetime | None = None
    delayed_threshold_days: int = Field(default=7, ge=1)

    llm_provider: ProviderName = "mock"
    llm_model: str = "gemini-2.5-flash-lite"
    gemini_api_key: SecretStr | None = None
    openai_api_key: SecretStr | None = None
    openai_base_url: str = "https://api.openai.com/v1"
    llm_timeout_seconds: float = Field(default=20.0, gt=0)
    llm_max_output_tokens: int = Field(default=400, ge=16)
    llm_temperature: float = Field(default=0.2, ge=0, le=2)

    retrieval_top_k: int = Field(default=3, ge=1, le=5)
    retrieval_min_k: int = Field(default=2, ge=1, le=5)
    retrieval_min_score: float = Field(default=3.0, ge=0)
    retrieval_relative_cutoff: float = Field(default=0.3, ge=0, le=1)
    cache_enabled: bool = True
    cache_max_entries: int = Field(default=256, ge=1)

    enable_eval_api: bool = False

    @property
    def api_key_configured(self) -> bool:
        if self.llm_provider == "mock":
            return True
        key = self.gemini_api_key if self.llm_provider == "gemini" else self.openai_api_key
        return bool(key and key.get_secret_value().strip())


@lru_cache
def get_settings() -> Settings:
    return Settings()
