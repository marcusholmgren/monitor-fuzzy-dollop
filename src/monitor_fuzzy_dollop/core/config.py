from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str = "postgresql://postgres:postgres@localhost:5432/monitor_fuzzy_dollop"
    min_pool_size: int = 1
    max_pool_size: int = 10
    storage_path: Path = Path("./storage/uploads")

    # Seconds to wait at startup for the pool to reach min_pool_size before failing.
    pool_open_timeout: float = 30.0

    # Ingestion limits: bound the work a single request can hold a pooled connection for.
    max_batch_size: int = 5_000
    max_metadata_bytes: int = 4_096
    max_request_bytes: int = 10 * 1024 * 1024
    # Zip uploads (POST /api/v1/ingest/files) get their own, larger body limit.
    max_upload_bytes: int = 100 * 1024 * 1024

    host: str = "0.0.0.0"
    port: int = 8000

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
