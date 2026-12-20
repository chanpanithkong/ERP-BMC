from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    APP_NAME: str = "ICT BMC SME-ERP"
    APP_VERSION: str = "1.0.0"
    SRS_ID: str = "ICTBMC-ERP-SRS-2026-001"
    APP_ENV: str = "development"
    API_V1_PREFIX: str = "/api/v1"
    DEFAULT_TZ: str = "Asia/Phnom_Penh"

    DATABASE_URL: str = "postgresql+asyncpg://erp_app:erp_secret_change_me@localhost:5432/sme_erp_prod"
    REDIS_URL: str = "redis://:redis_secret_change_me@localhost:6379/0"

    MINIO_ENDPOINT: str = "localhost:9000"
    MINIO_ACCESS_KEY: str = "minioadmin"
    MINIO_SECRET_KEY: str = "minioadmin_change_me"
    MINIO_BUCKET: str = "sme-erp-docs"
    MINIO_SECURE: bool = False

    JWT_SECRET_KEY: str = "dev_jwt_secret_key_change_in_production_32chars_min"
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_TTL_MIN: int = 15
    JWT_REFRESH_TTL_DAYS: int = 7
    MFA_ENCRYPTION_KEY: str = ""

    LOGIN_MAX_FAILED_ATTEMPTS: int = 5
    LOGIN_LOCKOUT_MINUTES: int = 15
    IDLE_SESSION_TIMEOUT_MIN: int = 30

    CORS_ORIGINS: list[str] = [
        "http://localhost",
        "http://127.0.0.1",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ]
    CORS_ORIGIN_REGEX: str = r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$"

    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM: str = "noreply@ictbmc.com"
    TELEGRAM_BOT_TOKEN: str = ""
    SMS_API_URL: str = ""
    SMS_API_KEY: str = ""
    BAKONG_API_URL: str = "https://api-bakong.nbc.gov.kh"
    BAKONG_MERCHANT_ID: str = ""
    BAKONG_API_TOKEN: str = ""
    BAKONG_WEBHOOK_HMAC_SECRET: str = ""
    CLAMAV_HOST: str = ""
    CLAMAV_PORT: int = 3310
    OIDC_ISSUER_URL: str = ""
    OIDC_CLIENT_ID: str = ""
    CAMINVOICE_API_URL: str = ""
    CAMINVOICE_API_TOKEN: str = ""


@lru_cache
def get_settings() -> Settings:
    return Settings()
