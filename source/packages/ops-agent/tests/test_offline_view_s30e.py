"""0.11.2 (Ops Centre 0.13.7): the offline local view formats memory and swap for people, and the Work / Models
drives are read from the mount table (a privacy-refused ismount() no longer reads as absent); bridge0 is reported."""

from __future__ import annotations

import pytest

from ops_agent import probes, sample
from ops_agent.localview import memory_text, render, swap_text

MOUNT = """/dev/disk3s1s1 on / (apfs, sealed, local, read-only, journaled)
/dev/disk5s1 on /Volumes/Work (apfs, local, nodev, nosuid, journaled, noowners)
/dev/disk6s1 on /Volumes/Models (apfs, local, read-only, nodev, nosuid, journaled, noowners)
"""


class _R:
    def __init__(self, out: str) -> None:
        self.stdout, self.returncode = out, 0


def test_memory_and_swap_text() -> None:
    assert memory_text({"used_mb": 17628.0, "total_mb": 24576.0}) == "17.2 / 24 GB"
    assert memory_text({}) == "0 / 0 GB"
    assert swap_text(0) == "0 MB" and swap_text(512.4) == "512 MB" and swap_text(1331) == "1.3 GB"


def test_offline_view_has_no_big_raw_numbers() -> None:
    page = render({"host": "alphapro", "ram": {"used_mb": 17628.0, "total_mb": 24576.0}, "swap_used_mb": 0.0}, None)
    assert "17.2 / 24 GB" in page and "17628" not in page and "MB" in page
    assert "OFFLINE \u00b7 last seen never" in page


def test_mount_table_decides_even_when_ismount_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(probes.subprocess, "run", lambda *a, **k: _R(MOUNT))
    monkeypatch.setattr(probes.os.path, "ismount", lambda p: False)  # what macOS privacy made it say
    monkeypatch.setattr(probes.os, "access", lambda p, m: False)
    assert probes.volume_path("Work", None) == "/Volumes/Work"
    assert probes.volume_state("/Volumes/Work") == "mounted-writable"
    assert probes.volume_state("/Volumes/Models") == "mounted-readonly"
    assert probes.volume_state("/Volumes/Gone") == "not-mounted" and probes.volume_state(None) == "not-mounted"


def test_volume_disks_uses_the_mount_table(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(probes, "mounted_paths", lambda: ["/", "/Volumes/Work"])
    monkeypatch.setattr(probes.os.path, "ismount", lambda p: False)

    class _U:
        free = 2_000_000_000_000

    monkeypatch.setattr(probes.shutil, "disk_usage", lambda p: _U())
    assert probes.volume_disks({"Work": "/Volumes/Work", "Models": None}) == [{"volume": "Work", "free_gb": 2000.0}]


def test_bridge_address_only_when_up_and_unconfigured(monkeypatch: pytest.MonkeyPatch) -> None:
    from ops_agent.config import AgentConfig

    monkeypatch.setattr(probes, "run", lambda argv, timeout=1.0: "169.254.10.20\n")
    monkeypatch.setattr(probes, "bridge_link", lambda: "up")  # 0.14.1 item 13: the live link decides
    cfg = AgentConfig()
    cfg.link = "docked"
    assert sample.tb_address(cfg, {"bridge0"}) == "169.254.10.20"
    cfg.link = "undocked"
    assert sample.tb_address(cfg, {"bridge0"}) is None
    monkeypatch.setattr(probes, "run", lambda argv, timeout=1.0: "not an address")
    cfg.link = "docked"
    assert sample.tb_address(cfg, {"bridge0"}) is None
