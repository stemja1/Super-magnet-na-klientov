"""Application configuration loaded from environment variables.

All sensitive values (JWT secret, DB URL, model path) are read from the
environment so the same image runs locally, in Docker Compose, or packaged
via Tauri without code changes.
"""
from __future__ import annotations

import os
import secrets
from dotenv import load_dotenv
from app.private import key
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


load_dotenv(BASE_DIR / ".env")


def jwt_secret():
    value = os.getenv("JWT_SECRET")
    if value is None:
        return key(os.getenv("JWT_KEY_FILE", ".jwt.key"), lambda: secrets.token_urlsafe(48).encode()).decode()
    if len(value.encode()) < 32:
        raise ValueError("JWT_SECRET needs at least 32 bytes. Unset it for automatic generation.")
    return value


class Settings:
    APP_ENV: str = os.getenv("APP_ENV", "development")
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")

    # Data layer (MVP default: SQLite; switch to Postgres via DATABASE_URL).
    DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite:///./app.db")

    # Background jobs.
    REDIS_URL: str = os.getenv("REDIS_URL", "redis://localhost:6379/0")

    # LLM runtime.
    LLM_MODEL_PATH: str = os.getenv("LLM_MODEL_PATH", "")
    LLM_GPU_LAYERS: int = int(os.getenv("LLM_GPU_LAYERS", "-1"))  # -1 = auto to GPU
    LLM_THREADS = int(os.getenv("LLM_THREADS", str(min(4, os.cpu_count() or 1))))
    LLM_CONTEXT = int(os.getenv("LLM_CONTEXT", "4096"))
    if not (1 <= LLM_THREADS <= 256 and 1024 <= LLM_CONTEXT <= 32768 and LLM_GPU_LAYERS >= -1):
        raise ValueError("Invalid LLM_THREADS, LLM_CONTEXT or LLM_GPU_LAYERS")
    LLM_DEFAULT_HINT: str = os.getenv("LLM_DEFAULT_HINT", "7b")

    # Auth (Sprint 1) — placeholder so imports are stable.
    JWT_SECRET: str = jwt_secret()
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "1440"))

    # CORS.
    CORS_ORIGINS: list[str] = [v.strip() for v in os.getenv(
        "CORS_ORIGINS", "http://localhost:1420,http://127.0.0.1:1420,tauri://localhost,https://tauri.localhost"
    ).split(",")]
    if "*" in CORS_ORIGINS:
        raise ValueError("Specify trusted CORS origins")

    # Local encrypted-at-rest store (Sprint 1).
    ENCRYPTION_KEY_FILE: str = os.getenv("ENCRYPTION_KEY_FILE", "./.enc_key")


    if not 1 <= ACCESS_TOKEN_EXPIRE_MINUTES <= 10080:
        raise ValueError("Invalid token lifetime")


settings = Settings()
