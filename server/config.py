"""Load the existing local settings regardless of the launch directory."""

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

SERVER_DIR = Path(__file__).resolve().parent
load_dotenv(SERVER_DIR / ".env")


@dataclass(frozen=True)
class Settings:
    port: int = int(os.getenv("PORT", "3001"))
    db_host: str = os.getenv("DB_HOST", "localhost")
    db_port: int = int(os.getenv("DB_PORT", "3306"))
    db_user: str = os.getenv("DB_USER", "root")
    db_password: str = os.getenv("DB_PASSWORD", "")
    db_name: str = os.getenv("DB_NAME", "uth_chatbot")
    jwt_secret: str = os.getenv("JWT_SECRET", "")
    encryption_key: str = os.getenv("PORTAL_ENCRYPTION_KEY", "")
    gemini_api_key: str = os.getenv("GEMINI_API_KEY", "")

    def validate(self):
        if not self.jwt_secret:
            raise ValueError("JWT_SECRET is required in server/.env")
        if len(self.encryption_key.encode("utf-8")) != 32:
            raise ValueError("PORTAL_ENCRYPTION_KEY must contain exactly 32 UTF-8 bytes")
        if not self.db_name or "`" in self.db_name:
            raise ValueError("DB_NAME must be a non-empty MySQL database name without backticks")


settings = Settings()
