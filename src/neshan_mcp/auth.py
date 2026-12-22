"""Resolve the Neshan API key for a service from the environment.

Order: NESHAN_KEY_<SERVICE> (per-service override) -> NESHAN_API_KEY (global key).
Values are read on every call, so a changed env is picked up without a restart
of the resolver, and an empty or whitespace-only value counts as unset.
"""

from __future__ import annotations

import os

from neshan_mcp.constants import DEFAULT_KEY_ENV, SERVICES, service_key_env


def _env(name: str) -> str:
    """Env value with surrounding whitespace removed; blank counts as unset."""
    return (os.getenv(name) or "").strip()


def resolve_key(service: str) -> str:
    if service not in SERVICES:
        raise KeyError(f"unknown Neshan service: {service!r}")
    return _env(service_key_env(service)) or _env(DEFAULT_KEY_ENV)


def configured_services() -> dict[str, str]:
    """For each service, where its key comes from: 'service', 'global' or 'missing'."""
    has_global = bool(_env(DEFAULT_KEY_ENV))
    result = {}
    for service in SERVICES:
        if _env(service_key_env(service)):
            result[service] = "service"
        elif has_global:
            result[service] = "global"
        else:
            result[service] = "missing"
    return result
