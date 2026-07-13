from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: str = "development"
    app_name: str = "mida-backend"
    api_v1_prefix: str = "/api/v1"
    debug: bool = True

    database_url: str = "postgresql+asyncpg://mida:mida@localhost:5432/mida"
    database_url_sync: str = "postgresql+psycopg2://mida:mida@localhost:5432/mida"

    redis_url: str = "redis://localhost:6379/0"

    celery_broker_url: str = "amqp://mida:mida@localhost:5672//"
    celery_result_backend: str = "redis://localhost:6379/1"

    minio_endpoint: str = "http://localhost:9000"
    # Endpoint used only to *sign* URLs returned to external callers (browser,
    # frontend dev server) — must be reachable from outside the compose
    # network, unlike minio_endpoint which containers use to reach MinIO directly.
    minio_public_endpoint: str = "http://localhost:9000"
    minio_access_key: str = "mida-access-key"
    minio_secret_key: str = "mida-secret-key"
    minio_bucket: str = "mida-media"
    minio_secure: bool = False

    jwt_secret_key: str = "dev-secret-change-me"
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 30
    jwt_refresh_token_expire_days: int = 30

    cors_origins: str = "http://localhost:3000"

    free_trial_image_credits: int = 500

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
