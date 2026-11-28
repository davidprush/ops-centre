"""ops-collector 0.7.0 (S16.1): leaving loopback needs the explicit ``--real-fleet`` opt-in (CLI and plist)."""

from __future__ import annotations

import plistlib
from pathlib import Path
from typing import Any

import pytest

from ops_collector import cli


def test_plist_carries_real_fleet_only_when_asked(capsys: pytest.CaptureFixture[str]) -> None:
    assert cli.main(["plist"]) == 0
    plain = plistlib.loads(capsys.readouterr().out.encode())
    assert cli.main(["plist", "--real-fleet"]) == 0
    real = plistlib.loads(capsys.readouterr().out.encode())
    assert plain["Label"] == real["Label"] == "net.secondbrain.ops-collector"
    assert "--real-fleet" not in plain["ProgramArguments"]
    assert real["ProgramArguments"][-2:] == ["run", "--real-fleet"]


@pytest.mark.parametrize("flag,want", [([], True), (["--real-fleet"], False)])
def test_run_forces_loopback_without_the_flag(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, flag: list[str],
                                              want: bool) -> None:
    cfgf = tmp_path / "collector.toml"
    cfgf.write_text(f'hostmap = "{tmp_path / "hm.json"}"\nstate_dir = "{tmp_path / "st"}"\nnotify = false\n'
                    "loopback_only = false\n")
    seen: dict[str, Any] = {}

    class Fake:
        def __init__(self, cfg: Any, notifier: Any) -> None:
            seen["loopback_only"] = cfg.loopback_only

        def run(self, cycles: int = 0) -> None:
            seen["cycles"] = cycles

    import ops_collector.collector as col

    monkeypatch.setattr(col, "Collector", Fake)
    assert cli.main(["--config", str(cfgf), "run", "--once", *flag]) == 0
    assert seen == {"loopback_only": want, "cycles": 1}
