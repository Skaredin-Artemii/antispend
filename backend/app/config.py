from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    APP_ENV: str = "dev"
    APP_BASE_URL: str = "http://localhost:3000"
    API_BASE_URL: str = "http://localhost:8000"
    CORS_ORIGINS: str = "http://localhost:3000"

    DATABASE_URL: str
    REDIS_URL: str = "redis://redis:6379/0"

    JWT_SECRET: str = "change-me"
    JWT_ALG: str = "HS256"
    JWT_TTL_MINUTES: int = 60 * 24 * 7
    MAGIC_LINK_TTL_MINUTES: int = 15

    ADMIN_EMAILS: str = ""
    RATE_LIMIT_STORAGE: str = "memory://"

    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM: str = ""
    SMTP_STARTTLS: bool = True
    SMTP_TLS: bool = False
    VAPID_PUBLIC_KEY: str = ""
    VAPID_PRIVATE_KEY: str = ""
    VAPID_SUBJECT: str = ""
    REMINDER_CRON_SECRET: str = ""
    REMINDER_TIMEZONE: str = "Europe/Moscow"

    OLLAMA_ENABLED: bool = False
    OLLAMA_URL: str = "http://ollama:11434"
    OLLAMA_MODEL: str = "qwen2.5-coder:3b"

    PDF_ENABLED: bool = False
    S3_ENDPOINT_URL: str = "http://minio:9000"
    S3_REGION: str = "us-east-1"
    S3_BUCKET: str = "antispend-imports"
    S3_ACCESS_KEY_ID: str = ""
    S3_SECRET_ACCESS_KEY: str = ""
    CLAMAV_HOST: str = "clamav"
    CLAMAV_PORT: int = 3310

    @model_validator(mode="after")
    def require_production_secret(self):
        if self.APP_ENV in {"prod", "production"} and (
            len(self.JWT_SECRET) < 32 or self.JWT_SECRET.startswith("dev-secret-change-me")
        ):
            raise ValueError("Set a strong JWT_SECRET in production")
        return self

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def admin_emails_list(self) -> list[str]:
        return [e.strip().lower() for e in self.ADMIN_EMAILS.split(",") if e.strip()]


settings = Settings()