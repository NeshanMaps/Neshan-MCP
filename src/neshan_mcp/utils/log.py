"""Logging setup."""

from __future__ import annotations

import logging

from neshan_mcp.config import settings


def configure_logging() -> None:
    logging.basicConfig(level=settings.log_level)
    # httpx logs every request URL at INFO; static map URLs carry the key as ?key=.
    logging.getLogger("httpx").setLevel(logging.WARNING)


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(name)
