from pathlib import Path

from pydantic import AnyHttpUrl, Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ROOT / ".env", env_file_encoding="utf-8-sig",
        env_ignore_empty=True, extra="ignore", hide_input_in_errors=True,
    )

    mongodb_uri: SecretStr = SecretStr("mongodb://127.0.0.1:27017")
    database_name: str = "genetic_rescue_os"
    session_secret: SecretStr | None = None
    demo_ttl_seconds: int = Field(default=7200, ge=1, le=86400)
    max_upload_bytes: int = Field(default=10 * 1024 * 1024, ge=1, le=1024**3)
    worker_timeout_seconds: int = Field(default=60, ge=1, le=3600)
    worker_max_attempts: int = Field(default=3, ge=1, le=10)
    gemini_api_key: SecretStr | None = None
    iucn_api_key: SecretStr | None = None
    ncbi_api_key: SecretStr | None = None
    data_dir: Path = Path("./data")
    storage_dir: Path = Path("./storage")
    mafft_bin: str = "mafft"
    frontend_url: AnyHttpUrl = AnyHttpUrl("http://localhost:5173")
    backend_url: AnyHttpUrl = AnyHttpUrl("http://localhost:8000")

    @field_validator("storage_dir", "data_dir")
    @classmethod
    def anchor_path(cls, value: Path) -> Path:
        path = (ROOT / value).resolve()
        web = (ROOT / "web").resolve()
        if path.is_relative_to(web) or web.is_relative_to(path):
            raise ValueError("Use a private directory separate from web")
        return path

    @model_validator(mode="after")
    def separate_roots(self):
        if self.data_dir.is_relative_to(self.storage_dir) or self.storage_dir.is_relative_to(self.data_dir):
            raise ValueError("DATA_DIR and STORAGE_DIR must be separate trees")
        return self
