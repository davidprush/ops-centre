"""Ops Centre 0.14.0 (ops-core 0.11.2): defects 2 and 5."""

import pytest

from ops_core import keys
from ops_core.backend import ModelSettings
from ops_core.swaplimits import MODEL_GUARD_MB, STOP_MB, WARN_MB, bar_pct, fmt_mb, limits_text, tone


@pytest.mark.parametrize("host", ["botmachine", "BotMachine", "botmachine.local", "botmachine-tb", "bot-machine"])
@pytest.mark.parametrize("action", ["keys-install", "keys-remove"])
def test_install_on_host_refuses_botmachine(host: str, action: str) -> None:
    with pytest.raises(keys.KeysRefused) as ex:
        keys.handoff_argv(action, {"host": host, "via": "lan"})
    assert "ops-read installer" in str(ex.value)
    assert "block-ops-read-keydrop-r4.zsh" in str(ex.value)


def test_install_on_host_still_works_for_the_macs() -> None:
    assert keys.handoff_argv("keys-install", {"host": "alphapro", "via": "tb"}) == [
        "mesh", "authkeys", "install", "--to", "alphapro", "--via", "tb"]


def test_one_swap_format() -> None:
    assert [fmt_mb(x) for x in (0, 1.56, 300, 1105.9, 1126.4, 1141, 4096)] == [
        "0 MB", "1.6 MB", "300 MB", "1.08 GB", "1.10 GB", "1.11 GB", "4.00 GB"]


def test_one_threshold_source() -> None:
    assert (WARN_MB, STOP_MB, MODEL_GUARD_MB) == (1024.0, 4096.0, 300.0)
    assert ModelSettings().swap_guard_mb == MODEL_GUARD_MB
    assert [tone(x) for x in (1.5, 1023, 1024, 4095, 4096)] == ["ok", "ok", "warn", "warn", "down"]
    assert limits_text() == "swap alerts at 1.00 GB (amber) / 4.00 GB (red)"


def test_swap_bar_has_a_real_scale() -> None:
    assert bar_pct(1024) == 25 and bar_pct(1141) == 28 and bar_pct(8192) == 100 and bar_pct(0) == 0
