from pathlib import Path
from typing import Literal

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables or defaults."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "AI Dataset Intelligence Platform"
    app_env: str = "development"
    api_v1_prefix: str = "/api/v1"
    max_upload_size_mb: int = 50
    cors_origins: list[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]
    storage_dir: Path = Path(__file__).resolve().parents[2] / "storage"
    allowed_extensions: tuple[str, ...] = (".csv", ".xlsx", ".xls")
    default_preview_rows: int = 100
    max_preview_rows: int = 500
    llm_provider: Literal["gemini", "disabled"] = "gemini"
    llm_api_key: SecretStr | None = None
    llm_model: str = "gemini-helium"

    @property
    def max_upload_size_bytes(self) -> int:
        return self.max_upload_size_mb * 1024 * 1024

    @property
    def datasets_dir(self) -> Path:
        return self.storage_dir / "datasets"


settings = Settings()
