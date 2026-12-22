"""Resolve the Neshan API key for a service from the environment.

Order: NESHAN_KEY_<SERVICE> (per-service override) -> NESHAN_API_KEY (global key).
Values are read on every call, so a changed env is picked up without a restart
of the resolver, and an empty value counts as unset.
"""

from __future__ import annotations

import os

from ..constants import DEFAULT_KEY_ENV, SERVICES, service_key_env


def resolve_key(service: str) -> str:
    if service not in SERVICES:
        raise KeyError(f"unknown Neshan service: {service!r}")
    return (os.getenv(service_key_env(service)) or os.getenv(DEFAULT_KEY_ENV) or "").strip()


def configured_services() -> dict[str, str]:
    """For each service, where its key comes from: 'service', 'global' or 'missing'."""
    has_global = bool((os.getenv(DEFAULT_KEY_ENV) or "").strip())
    result = {}
    for service in SERVICES:
        if (os.getenv(service_key_env(service)) or "").strip():
            result[service] = "service"
        elif has_global:
            result[service] = "global"
        else:
            result[service] = "missing"
    return result
