# Application Configuration
# 配置管理模块

import os
import secrets
from functools import lru_cache
from pathlib import Path

from pydantic_settings import SettingsConfigDict
from pydantic_settings import BaseSettings


def _load_secret_key() -> str:
    key = os.getenv("SECRET_KEY")
    if key:
        return key
    key_file = Path(__file__).resolve().parents[2] / ".secret_key"
    if key_file.exists():
        return key_file.read_text().strip()
    key = secrets.token_urlsafe(32)
    key_file.write_text(key)
    return key


BACKEND_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DATABASE_PATH = (BACKEND_ROOT / "data.db").as_posix()
DEFAULT_ENV_FILE = BACKEND_ROOT / ".env"


class Settings(BaseSettings):
    """Application settings."""

    model_config = SettingsConfigDict(
        env_file=str(DEFAULT_ENV_FILE),
        case_sensitive=True,
    )

    # Application
    APP_NAME: str = "智能求职辅助系统"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = os.getenv("DEBUG", "false").lower() == "true"

    # Database
    DATABASE_URL: str = f"sqlite:///{DEFAULT_DATABASE_PATH}"

    # Security
    SECRET_KEY: str = _load_secret_key()
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 7 * 24 * 60
    PASSWORD_RESET_TOKEN_EXPIRE_MINUTES: int = 30
    FRONTEND_URL: str = "http://localhost:3000"
    BACKEND_CORS_ORIGINS: list[str] = ["http://localhost:3000"]
    AUTH_RATE_LIMIT_MAX_ATTEMPTS: int = 5
    AUTH_RATE_LIMIT_WINDOW_SECONDS: int = 15 * 60

    # Email / SMTP
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USERNAME: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM_EMAIL: str = ""
    SMTP_FROM_NAME: str = APP_NAME
    SMTP_USE_TLS: bool = True

    # API
    API_V1_STR: str = "/api/v1"

    # Logging
    LOG_LEVEL: str = "INFO"
    LOG_DIR: str = "logs"
    LOG_DAILY: bool = True

    # DeepSeek AI（主链路）
    DEEPSEEK_API_KEY: str = ""
    DEEPSEEK_API_URL: str = "https://api.deepseek.com/chat/completions"
    DEEPSEEK_MODEL: str = "deepseek-chat"

    # 阿里云百炼（fallback 备份链路）
    FALLBACK_API_KEY: str = ""
    FALLBACK_API_URL: str = "https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions"
    FALLBACK_MODEL: str = "deepseek-v4-flash"

    # MinerU
    MINERU_TOKEN: str = ""
    MINERU_API_BASE_URL: str = "https://mineru.net/api/v4"
    MINERU_MODEL_VERSION: str = "vlm"
    MINERU_MAX_POLL_ITERATIONS: int = 20
    MINERU_POLL_INTERVAL_SECONDS: float = 3.0

    # Follow-up
    FOLLOW_UP_TIMEOUT_SECONDS: int = 15
    MAX_FOLLOW_UP_DEPTH: int = 2

@lru_cache()
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()
