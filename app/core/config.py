from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 15
    refresh_token_expire_days: int = 7
    smtp_user: str
    smtp_password: str
    domain: str = "http://localhost:8001"
    frontend_url: str = "http://localhost:5173"
    secret_key: str = "supersecretkeythatisatleast32chars!"

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")


settings = Settings()
