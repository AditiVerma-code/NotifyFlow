from __future__ import annotations

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str = "sqlite:///./notifyflow_local.db"
    redis_url: str = ""
    jwt_secret: str = "dev-notifyflow-secret-key-minimum-32-bytes"
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 120


settings = Settings()
