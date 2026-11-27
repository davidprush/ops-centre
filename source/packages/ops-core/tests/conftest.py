from __future__ import annotations

import json
import tomllib
from pathlib import Path

import pytest

FIXTURES = Path(__file__).parent / "fixtures"


def _planted() -> dict[str, str]:
    """Fake secrets, assembled at run time so the source itself holds no key-shaped string."""
    return {
        "api-key": "sk-" + "Q7xR2m" * 4,
        "ssh-block": "-----BEGIN OPENSSH " + "PRIVATE KEY-----\n" + "b3BlbnNzaC1rZXktdjEAAAAABG5vbmU" * 2
        + "\n-----END OPENSSH " + "PRIVATE KEY-----",
        "pkcs8-key": "-----BEGIN " + "PRIVATE KEY-----\nMIIEvQIBADANBgkqhkiG9w0BAQEFAASC\n-----END " + "PRIVATE KEY-----",
        "query-url": "https://example.test/v1/feed" + chr(63) + "key=" + "Zy9Wq3" * 3,
        "bearer": "Bearer " + "t0kEnA1b2C3d4E5f6G",
    }


@pytest.fixture
def planted() -> dict[str, str]:
    return _planted()


@pytest.fixture
def secret_values(planted) -> list[str]:
    """The distinctive part of each planted secret (what must never appear in any output)."""
    return ["Q7xR2mQ7xR2m", "b3BlbnNzaC1rZXktdjEAAAAABG5vbmU", "MIIEvQIBADANBgkqhkiG9w0BAQEFAASC", "Zy9Wq3Zy9Wq3",
            "t0kEnA1b2C3d4E5f6G"]


@pytest.fixture
def app_good() -> dict:
    return tomllib.loads((FIXTURES / "app-good-2.toml").read_text(encoding="utf-8"))


@pytest.fixture
def app_good_v1() -> dict:
    return tomllib.loads((FIXTURES / "app-good-1.toml").read_text(encoding="utf-8"))


@pytest.fixture
def role_good() -> dict:
    return tomllib.loads((FIXTURES / "role-good.toml").read_text(encoding="utf-8"))


@pytest.fixture
def machine_good() -> dict:
    return json.loads((FIXTURES / "machine-good.json").read_text(encoding="utf-8"))


@pytest.fixture
def hostmap_good() -> dict:
    return json.loads((FIXTURES / "hostmap-good.json").read_text(encoding="utf-8"))


@pytest.fixture
def health_good() -> dict:
    from ops_core.health import build_health

    return build_health(app="sample-app", version="1.2.3", host="botmachine", summary="3 up, 1 warn",
                        theme_id="huddy", theme_source="huddy-theme 0.1.0", swap_used_mb=0.0, rss_mb=41.2,
                        models={"ollama": "answering", "lmstudio": "not-installed"},
                        checks=[{"id": "index", "status": "ok", "detail": "12 items"}],
                        counters={"items": 12, "stale": False})
