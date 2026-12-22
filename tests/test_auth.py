"""Key resolution: NESHAN_KEY_<SERVICE> overrides NESHAN_API_KEY."""

from __future__ import annotations

import pytest

from neshan_mcp.auth import configured_services, resolve_key
from neshan_mcp.constants import SERVICES, service_key_env


def test_no_key_configured_returns_empty():
    assert resolve_key("search") == ""


def test_global_key_used_for_every_service(global_key):
    assert {resolve_key(s) for s in SERVICES} == {global_key}


def test_service_key_overrides_global_only_for_that_service(monkeypatch, global_key):
    monkeypatch.setenv("NESHAN_KEY_STATIC", "static-key")
    assert resolve_key("static") == "static-key"
    assert resolve_key("static_arc") == global_key
    assert resolve_key("search") == global_key


def test_service_key_works_without_global_key(monkeypatch):
    monkeypatch.setenv("NESHAN_KEY_ROUTING", "routing-key")
    assert resolve_key("routing") == "routing-key"
    assert resolve_key("matrix") == ""


@pytest.mark.parametrize("blank", ["", "   "])
def test_blank_service_key_falls_back_to_global(monkeypatch, global_key, blank):
    monkeypatch.setenv("NESHAN_KEY_VRP", blank)
    assert resolve_key("vrp") == global_key


def test_key_is_stripped(monkeypatch):
    monkeypatch.setenv("NESHAN_API_KEY", "  padded \n")
    assert resolve_key("point") == "padded"


def test_env_is_read_on_every_call(monkeypatch):
    assert resolve_key("tsp") == ""
    monkeypatch.setenv("NESHAN_API_KEY", "late")
    assert resolve_key("tsp") == "late"


def test_unknown_service_is_rejected(global_key):
    with pytest.raises(KeyError):
        resolve_key("not-a-service")


def test_configured_services_reports_source(monkeypatch):
    assert set(configured_services().values()) == {"missing"}
    monkeypatch.setenv("NESHAN_API_KEY", "g")
    monkeypatch.setenv("NESHAN_KEY_TRAFFIC", "t")
    sources = configured_services()
    assert sources["traffic"] == "service"
    assert {v for k, v in sources.items() if k != "traffic"} == {"global"}


def test_service_key_env_names():
    assert service_key_env("map_matching") == "NESHAN_KEY_MAP_MATCHING"
    assert set(SERVICES) == {
        "search",
        "geocoding",
        "routing",
        "historical",
        "matrix",
        "tsp",
        "map_matching",
        "isochrone",
        "static",
        "static_arc",
        "traffic",
        "vrp",
        "point",
    }
