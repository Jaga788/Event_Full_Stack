
from pathlib import Path
from decimal import Decimal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    DATABASE_URL: str
    JWT_SECRET_KEY: SecretStr | None = None
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(default=30, gt=0)
    VENDOR_COMMISSION_PERCENT: Decimal = Field(
        default=Decimal("10"), ge=0, le=100
    )
    OPENAI_API_KEY: SecretStr | None = None
    OPENAI_MODEL: str = "gpt-4o-mini"
    UPLOAD_DIR: Path = Path("uploads")
    CORS_ORIGINS: str = (
        "https://event-full-stack-sigma.vercel.app,http://localhost:5173"
    )

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore"
    )

settings = Settings()
