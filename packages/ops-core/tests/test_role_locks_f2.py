"""Stage F2: live-relocation role locks come from the role files, with the built-in defaults unchanged."""

from __future__ import annotations

import json
import subprocess
import sys

import pytest

from ops_core import relocate, rolelocks


def role_toml(rid: str, extra: str = "") -> str:
    return (f'schema = "ops-role/1"\nid = "{rid}"\napp = "{rid}"\nclass = "service"\n'
            f'allowed_hosts = ["airhub"]\n{extra}')


@pytest.fixture(autouse=True)
def _fresh(tmp_path, monkeypatch):
    monkeypatch.setenv(rolelocks.ROLES_ENV, str(tmp_path / "roles"))
    rolelocks._CACHE.clear()
    rolelocks._WARNED.clear()
    return tmp_path / "roles"


def test_defaults_are_the_pre_f2_values():
    assert tuple(relocate.LIVE_ROLES) == ("ops-collector",)
    assert dict(relocate.LIVE_LOCKED_ROLES) == {"nuzehub-server": "S23"}
    assert relocate.LIVE_LOCKED_ROLES == {"nuzehub-server": "S23"}
    assert relocate.live_role_refusal("ops-collector") is None
    assert relocate.live_role_refusal("nuzehub-server") == (
        "live relocation of nuzehub-server is locked until S23 (needs David's explicit go); "
        "dry-run plans on the fake fleet stay available")
    assert relocate.live_role_refusal("wiki-library") == (
        "role wiki-library is not enabled for live relocation in S14 (live roles: ops-collector)")


def test_missing_roles_dir_and_role_file_without_keys(_fresh):
    assert rolelocks.live_locked_roles() == {"nuzehub-server": "S23"}
    _fresh.mkdir()
    (_fresh / "nuzehub-server.toml").write_text(role_toml("nuzehub-server"))
    (_fresh / "ops-collector.toml").write_text("")
    assert relocate.live_role_refusal("nuzehub-server") is not None
    assert "nuzehub-server" in relocate.LIVE_LOCKED_ROLES
    assert relocate.live_role_refusal("ops-collector") is None


def test_role_file_can_override(_fresh):
    _fresh.mkdir()
    (_fresh / "nuzehub-server.toml").write_text(role_toml("nuzehub-server", 'live_move = "enabled"\n'))
    (_fresh / "feed-server.toml").write_text(role_toml("feed-server", 'live_move = "locked"\nlive_locked_until = "S99"\n'))
    assert "nuzehub-server" not in relocate.LIVE_LOCKED_ROLES
    assert relocate.live_role_refusal("nuzehub-server") is None
    assert relocate.LIVE_LOCKED_ROLES["feed-server"] == "S99"
    assert "locked until S99" in (relocate.live_role_refusal("feed-server") or "")
    (_fresh / "ops-collector.toml").write_text(role_toml("ops-collector", 'live_move = "off"\n'))
    assert "ops-collector" not in relocate.LIVE_ROLES
    assert "not enabled" in (relocate.live_role_refusal("ops-collector") or "")


@pytest.mark.parametrize("extra", ['live_move = "maybe"\n', 'live_move = "locked"\n',
                                   'live_move = "enabled"\nlive_locked_until = "S1"\n', 'live_locked_until = "S1"\n'])
def test_bad_lock_keys_fail_loudly_and_fall_back(_fresh, capsys, extra):
    _fresh.mkdir()
    (_fresh / "nuzehub-server.toml").write_text(role_toml("nuzehub-server", extra))
    with pytest.raises(rolelocks.RoleLockError):
        rolelocks.role_file_lock("nuzehub-server", strict=True)
    assert relocate.LIVE_LOCKED_ROLES == {"nuzehub-server": "S23"}
    assert relocate.live_role_refusal("nuzehub-server") is not None
    err = capsys.readouterr().err
    assert err.count("ERROR role file is malformed") == 1


def test_not_toml_or_wrong_role_falls_back(_fresh, capsys):
    _fresh.mkdir()
    (_fresh / "nuzehub-server.toml").write_text("FIXTURE-DUMMY")
    (_fresh / "ops-collector.toml").write_text(role_toml("other-role", 'live_move = "off"\n'))
    assert relocate.LIVE_LOCKED_ROLES == {"nuzehub-server": "S23"}
    assert relocate.live_role_refusal("ops-collector") is None
    assert capsys.readouterr().err.count("ERROR role file is malformed") == 2


def test_schema_accepts_the_optional_keys():
    import tomllib

    from ops_core.role import role_errors
    ok = tomllib.loads(role_toml("nuzehub-server", 'live_move = "locked"\nlive_locked_until = "S23"\n'))
    assert role_errors(ok) == []
    assert role_errors(tomllib.loads(role_toml("nuzehub-server"))) == []


def test_malformed_role_file_does_not_break_the_web_import(_fresh):
    import os
    _fresh.mkdir()
    (_fresh / "nuzehub-server.toml").write_text("= broken")
    env = dict(os.environ)
    r = subprocess.run([sys.executable, "-c", "import ops_web.actions as a; from ops_core.relocate import LIVE_LOCKED_ROLES;"
                        " print(dict(LIVE_LOCKED_ROLES))"], capture_output=True, text=True, env=env, timeout=60)
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip() == "{'nuzehub-server': 'S23'}"
    assert "ERROR role file is malformed" in r.stderr
    json.loads("{}")
