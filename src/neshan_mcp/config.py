"""Runtime configuration read from the environment (and an optional .env file)."""

from __future__ import annotations

import os
from dataclasses import dataclass, field

from dotenv import load_dotenv

load_dotenv()

from neshan_mcp.constants import BASE_URL  # noqa: E402


@dataclass(frozen=True)
class Settings:
    base_url: str = BASE_URL
    timeout: float = field(default_factory=lambda: float(os.getenv("NESHAN_TIMEOUT", "15")))
    max_retries: int = field(default_factory=lambda: int(os.getenv("NESHAN_MAX_RETRIES", "2")))
    log_level: str = field(default_factory=lambda: os.getenv("NESHAN_LOG_LEVEL", "INFO").upper())


settings = Settings()
