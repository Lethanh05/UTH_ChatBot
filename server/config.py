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
    encryption_key: str = os.getenv("PORTAL_ENCRYPTION_KEY", "")
    portal_adapter_url: str = os.getenv("PORTAL_ADAPTER_URL", "").strip()
    portal_adapter_key: str = os.getenv("PORTAL_ADAPTER_KEY", "")
    portal_adapter_source: str = os.getenv("PORTAL_ADAPTER_SOURCE", "").strip().lower()
    gemini_api_key: str = os.getenv("GEMINI_API_KEY", "")
    ai_provider: str = os.getenv("AI_PROVIDER", "off").strip().lower()
    ollama_model: str = os.getenv("OLLAMA_MODEL", "").strip()
    gemini_free_tier_confirmed: bool = os.getenv("GEMINI_FREE_TIER_CONFIRMED", "").lower() == "true"
    ai_requests_per_minute: int = int(os.getenv("AI_REQUESTS_PER_MINUTE", "6"))
    ai_requests_per_day: int = int(os.getenv("AI_REQUESTS_PER_DAY", "60"))
    ai_max_input_chars: int = int(os.getenv("AI_MAX_INPUT_CHARS", "6000"))
    ai_max_output_tokens: int = int(os.getenv("AI_MAX_OUTPUT_TOKENS", "768"))
    ai_retries: int = int(os.getenv("AI_RETRIES", "1"))

    def validate(self):
        if len(self.encryption_key.encode("utf-8")) != 32:
            raise ValueError("PORTAL_ENCRYPTION_KEY must contain exactly 32 UTF-8 bytes")
        if not self.db_name or "`" in self.db_name:
            raise ValueError("DB_NAME must be a non-empty MySQL database name without backticks")
        if self.portal_adapter_source not in {"", "web", "android"}:
            raise ValueError("PORTAL_ADAPTER_SOURCE must be empty, web, or android")
        if self.ai_provider not in {"off", "ollama", "gemini"}:
            raise ValueError("AI_PROVIDER must be off, ollama, or gemini")
        if not 1 <= self.ai_requests_per_minute <= self.ai_requests_per_day <= 10_000:
            raise ValueError("AI request limits must satisfy 1 <= per-minute <= per-day <= 10000")
        if not (1024 <= self.ai_max_input_chars <= 24_000 and 128 <= self.ai_max_output_tokens <= 2048):
            raise ValueError("AI input or output limit is outside the supported range")
        if self.ai_retries not in (0, 1):
            raise ValueError("AI_RETRIES must be 0 or 1")


settings = Settings()
