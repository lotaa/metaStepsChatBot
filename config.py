"""
config.py — centralised settings loaded from .env / environment variables.
Copy .env.example to .env and fill in your values before running.
"""
import os
import sys
import logging
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)


class Config:
    """All application settings resolved at import time."""

    # ── AWS ────────────────────────────────────────────────────────────────
    AWS_REGION: str = os.getenv("AWS_REGION", "us-east-1")
    AWS_ACCESS_KEY_ID: str | None = os.getenv("AWS_ACCESS_KEY_ID")
    AWS_SECRET_ACCESS_KEY: str | None = os.getenv("AWS_SECRET_ACCESS_KEY")
    AWS_SESSION_TOKEN: str | None = os.getenv("AWS_SESSION_TOKEN")

    # Bedrock model identifier
    BEDROCK_MODEL_ID: str = os.getenv(
        "BEDROCK_MODEL_ID",
        "amazon.nova-lite-v1:0",
    )

    # ── Telegram ───────────────────────────────────────────────────────────
    TELEGRAM_BOT_TOKEN: str | None = os.getenv("TELEGRAM_BOT_TOKEN")    # Bot 1 — Web Search
    TELEGRAM_BOT_TOKEN_2: str | None = os.getenv("TELEGRAM_BOT_TOKEN_2")  # Bot 2 — Tutorial
    TELEGRAM_BOT_TOKEN_3: str | None = os.getenv("TELEGRAM_BOT_TOKEN_3")  # Bot 3 — Links

    # ── Search — Tavily is primary (no rate limits); DDG is automatic fallback —
    TAVILY_API_KEY: str | None = os.getenv("TAVILY_API_KEY")

    # ── Agent behaviour ────────────────────────────────────────────────────
    MAX_ITERATIONS: int = int(os.getenv("MAX_ITERATIONS", "6"))
    MODEL_TEMPERATURE: float = float(os.getenv("MODEL_TEMPERATURE", "0.7"))
    MAX_TOKENS: int = int(os.getenv("MAX_TOKENS", "4096"))
    MAX_HISTORY_MESSAGES: int = int(os.getenv("MAX_HISTORY_MESSAGES", "20"))

    # ── Logging ────────────────────────────────────────────────────────────
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")

    # ──────────────────────────────────────────────────────────────────────
    def validate(self) -> None:
        """Raise SystemExit if required settings are missing."""
        errors: list[str] = []

        if not self.TELEGRAM_BOT_TOKEN:
            errors.append("TELEGRAM_BOT_TOKEN is not set (Bot 1 — Web Search).")
        if not self.TELEGRAM_BOT_TOKEN_2:
            errors.append("TELEGRAM_BOT_TOKEN_2 is not set (Bot 2 — Tutorial).")
        if not self.TELEGRAM_BOT_TOKEN_3:
            errors.append("TELEGRAM_BOT_TOKEN_3 is not set (Bot 3 — Links).")
        if not self.AWS_ACCESS_KEY_ID:
            errors.append("AWS_ACCESS_KEY_ID is not set.")
        if not self.AWS_SECRET_ACCESS_KEY:
            errors.append("AWS_SECRET_ACCESS_KEY is not set.")

        if errors:
            for err in errors:
                logger.error(err)
            sys.exit(1)
