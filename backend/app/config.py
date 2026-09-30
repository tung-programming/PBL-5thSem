from functools import lru_cache
from pathlib import Path
from urllib.parse import quote, quote_plus

from pydantic import field_validator
from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL


class Settings(BaseSettings):
    app_name: str = "Software Dependency Archaeology API"
    app_env: str = "development"
    debug: bool = False
    api_prefix: str = "/api/v1"
    database_url: str | None = None
    mongodb_uri: str | None = None
    postgres_host: str | None = None
    postgres_port: int | None = None
    postgres_db: str | None = None
    postgres_user: str | None = None
    postgres_password: str | None = None
    mongodb_host: str | None = None
    mongodb_port: int | None = None
    mongodb_database: str | None = None
    mongodb_username: str | None = None
    mongodb_password: str | None = None
    jwt_secret_key: str = "unsafe-development-secret-change-me"
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 30
    cors_origins: list[str] = ["http://localhost:3000"]
    log_level: str = "INFO"
    auto_vulnerability_sync: bool = True
    vulnerability_sync_interval_hours: int = 24

    model_config = SettingsConfigDict(env_file=Path(__file__).resolve().parents[2] / ".env", env_file_encoding="utf-8", extra="ignore")

    @field_validator("debug", mode="before")
    @classmethod
    def parse_debug_flag(cls, value):
        # Some deployments use APP_ENV-style labels in DEBUG. Treat release/prod
        # labels as false rather than failing application startup.
        if isinstance(value, str) and value.strip().lower() in {"release", "production", "prod", "off", "no"}:
            return False
        if isinstance(value, str) and value.strip().lower() in {"development", "dev", "on", "yes"}:
            return True
        return value

    @field_validator("cors_origins", mode="before")
    @classmethod
    def parse_cors_origins(cls, value):
        if isinstance(value, str):
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        return value

    @field_validator("jwt_secret_key")
    @classmethod
    def require_safe_secret_in_non_dev(cls, value, info):
        if info.data.get("app_env", "development").lower() not in {"development", "test"} and (
            len(value) < 32 or value == "unsafe-development-secret-change-me"
        ):
            raise ValueError("JWT_SECRET_KEY must be at least 32 characters outside development")
        return value

    @model_validator(mode="after")
    def build_local_connection_uris(self):
        # When component credentials are present, build URLs with correct escaping.
        # This also handles local .env files whose generated URI contains reserved characters.
        if all((self.postgres_host, self.postgres_port, self.postgres_db, self.postgres_user, self.postgres_password)):
            self.database_url = URL.create(
                "postgresql+psycopg", username=self.postgres_user, password=self.postgres_password,
                host=self.postgres_host, port=self.postgres_port, database=self.postgres_db,
            ).render_as_string(hide_password=False)
        if all((self.mongodb_host, self.mongodb_port, self.mongodb_database, self.mongodb_username, self.mongodb_password)):
            username = quote_plus(self.mongodb_username)
            password = quote_plus(self.mongodb_password)
            database = quote(self.mongodb_database, safe="")
            self.mongodb_uri = f"mongodb://{username}:{password}@{self.mongodb_host}:{self.mongodb_port}/{database}?authSource=admin"
        if not self.database_url:
            raise ValueError("Set DATABASE_URL or all POSTGRES_* connection variables")
        if not self.mongodb_uri:
            raise ValueError("Set MONGODB_URI or all MONGODB_* connection variables")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
