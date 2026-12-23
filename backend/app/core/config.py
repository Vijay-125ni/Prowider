import os
from functools import lru_cache
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "Prowider"
    ENVIRONMENT: str = "development"
    FRONTEND_ORIGIN: str = "http://localhost:3000"
    CORS_ORIGINS: str = "http://localhost:3000,http://127.0.0.1:3000"

    MONGODB_URI: str = "mongodb://127.0.0.1:27017/?replicaSet=rs0"
    MONGODB_DB_NAME: str = "prowider"

    JWT_SECRET_KEY: str = "dev-only-change-me-prowider-jwt-secret-key-at-least-32-chars"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    COOKIE_SECURE: bool = False
    COOKIE_SAMESITE: str = "lax"
    COOKIE_DOMAIN: str = ""
    ACCESS_COOKIE_NAME: str = "prowider_access_token"
    REFRESH_COOKIE_NAME: str = "prowider_refresh_token"

    PASSWORD_RESET_EXPIRE_MINUTES: int = 30
    EXPOSE_RESET_TOKEN_IN_DEV: bool = True

    WEBHOOK_SECRET: str = "dev-only-change-me-prowider-hmac-webhook-secret"
    SUBSCRIPTION_AMOUNT_INR: int = 2999
    SUBSCRIPTION_CURRENCY: str = "INR"
    DEFAULT_MONTHLY_QUOTA: int = 10

    AUTH_RATE_LIMIT_MAX_ATTEMPTS: int = 15
    AUTH_RATE_LIMIT_WINDOW_SECONDS: int = 300

    ADMIN_FULL_NAME: str = "Platform Administrator"
    ADMIN_EMAIL: str = "admin@prowider.local"
    ADMIN_PHONE: str = "9000000001"
    ADMIN_PASSWORD: str = "Admin@Prowider2026!"

    SEED_PROVIDER_PASSWORD: str = "Provider@Prowider2026!"
    SEED_CUSTOMER_PASSWORD: str = "Customer@Prowider2026!"

    NOTIFICATION_WORKER_INTERVAL_SECONDS: int = 15
    NOTIFICATION_MAX_RETRIES: int = 5

    @property
    def cors_origins_list(self) -> List[str]:
        origins = [o.strip().rstrip("/") for o in self.CORS_ORIGINS.split(",") if o.strip()]
        if self.FRONTEND_ORIGIN:
            fo = self.FRONTEND_ORIGIN.strip().rstrip("/")
            if fo and fo not in origins:
                origins.append(fo)
        for vercel_host in (
            os.getenv("VERCEL_URL"),
            os.getenv("VERCEL_BRANCH_URL"),
            os.getenv("VERCEL_PROJECT_PRODUCTION_URL"),
        ):
            if vercel_host:
                origin = f"https://{vercel_host.strip().rstrip('/')}"
                if origin not in origins:
                    origins.append(origin)
        return origins

    @property
    def effective_cookie_secure(self) -> bool:
        return self.COOKIE_SECURE or os.getenv("VERCEL") == "1" or self.is_production

    @property
    def is_production(self) -> bool:
        return self.ENVIRONMENT.lower() == "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
