from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    project_name: str = "man-in-the-middle"
    app_env: str = "dev"
    app_host: str = "127.0.0.1"
    app_port: int = 8000
    public_base_url: str = "http://localhost:8000"
    database_url: str = "postgresql+psycopg://postgres:postgres@localhost:5432/man_in_the_middle"
    redis_url: str = "redis://localhost:6379/0"
    object_storage_bucket: str = "man-in-the-middle-assets"
    serpapi_api_key: str = ""
    llm_api_key: str = ""
    youtube_client_id: str = ""
    youtube_client_secret: str = ""
    youtube_redirect_uri: str = "http://localhost:8000/auth/youtube/callback"
    db_echo: bool = False

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
