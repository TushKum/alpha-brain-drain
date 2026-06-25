"""Application configuration (12-factor, env-overridable).

All tunable knobs live here. The TVS scoring weights MUST sum to 1.0; a validator
enforces that at startup so a mis-calibrated deploy fails fast.

Persistence and auth settings were added for the production backend:
  * DATABASE_URL  — async SQLAlchemy URL (SQLite by default, Postgres-ready).
  * API_KEYS      — comma-separated keys accepted on write/ingestion endpoints.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Project root = the directory containing the `app` package. We anchor the
# default SQLite file here (absolute) so the path is identical whether the
# process is launched from the project dir (seed/tests) or the workspace root
# (the uvicorn server runs with --app-dir).
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
_DEFAULT_SQLITE = f"sqlite+aiosqlite:///{_PROJECT_ROOT / 'brain_drain.db'}"


class Settings(BaseSettings):
    """Strongly-typed, validated application settings."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    # --- Service metadata ----------------------------------------------------
    app_name: str = "Alpha Brain-Drain Terminal"
    api_prefix: str = "/api/v1"
    environment: str = Field(default="development")

    # --- Persistence ---------------------------------------------------------
    # Default is a local SQLite file (zero-setup). For production set e.g.
    #   DATABASE_URL=postgresql+asyncpg://user:pass@host:5432/braindrain
    database_url: str = Field(default=_DEFAULT_SQLITE)
    db_echo: bool = Field(default=False, description="Log all SQL (debug only).")

    # --- Auth ----------------------------------------------------------------
    # Comma-separated API keys accepted via the `X-API-Key` header on writes.
    # Override in every real environment.
    api_keys: str = Field(default="dev-key-please-change")

    # --- Mock-data / seed defaults ------------------------------------------
    attrition_window_days: int = Field(default=90, ge=7, le=365)
    default_review_count: int = Field(default=500, ge=10, le=5_000)
    seed_review_count: int = Field(default=180, ge=10, le=5_000, description="Reviews per demo company at seed time.")

    # --- TVS scoring weights (must sum to 1.0) ------------------------------
    attrition_weight: float = Field(default=0.45, ge=0.0, le=1.0)
    sentiment_weight: float = Field(default=0.35, ge=0.0, le=1.0)
    distress_weight: float = Field(default=0.20, ge=0.0, le=1.0)

    # --- TVS scoring calibration --------------------------------------------
    attrition_half_life: float = Field(default=0.12, gt=0.0)
    critical_threshold: float = Field(default=80.0, ge=0.0, le=100.0)

    @model_validator(mode="after")
    def _weights_must_sum_to_one(self) -> "Settings":
        total = self.attrition_weight + self.sentiment_weight + self.distress_weight
        if abs(total - 1.0) > 1e-6:
            raise ValueError(
                "TVS weights must sum to 1.0 "
                f"(got {total:.4f}: attrition={self.attrition_weight}, "
                f"sentiment={self.sentiment_weight}, distress={self.distress_weight})"
            )
        return self

    # --- Derived helpers -----------------------------------------------------
    @property
    def api_key_set(self) -> set[str]:
        """The set of accepted API keys (trimmed, non-empty)."""
        return {k.strip() for k in self.api_keys.split(",") if k.strip()}

    @property
    def sync_database_url(self) -> str:
        """A synchronous URL for Alembic (which runs migrations synchronously)."""
        url = self.database_url
        return (
            url.replace("+aiosqlite", "")
            .replace("+asyncpg", "")
            .replace("postgresql://", "postgresql+psycopg2://")
            if "asyncpg" in url
            else url.replace("+aiosqlite", "")
        )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Cached singleton of validated settings."""
    return Settings()
