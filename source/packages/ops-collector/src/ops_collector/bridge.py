"""0.13.2: fill in a Mac's Thunderbolt Bridge address from ``bridge0`` and name BotMachine by its ``.local`` name.

Run on AirHub by the install block (``python -m ops_collector.bridge --config collector.toml``), never printing an
address. For every polled Mac with no ``thunderbolt_address``, each link-local neighbour on ``bridge0`` that no other
Mac uses is tried with the collector's OWN strict ssh policy (the ops-read key, a pinned host key per Mac under
``HostKeyAlias=ops-<mac>``): only the Mac whose pinned host key answers can pass, and its sample must name itself.
That is the host-trust check, so an address of a different Mac, or a Mac that is not trusted yet, is never written.

0.13.6 (Ops Centre 0.13.7): a Mac reached through another Mac's bridge (AirClient through AlphaPro) is often not in
AirHub's ``arp`` table, so ``bridge0`` showed "no unclaimed neighbour". Each Mac's agent now reports its own bridge0
address in its sample (``network.thunderbolt.address``, ops-agent 0.11.2); that address is tried first for that Mac,
with the same pinned-host-key check, then the ``bridge0`` neighbours.

A verified address is written to the host map (``thunderbolt_address``) and, when ``real-fleet.toml`` has a
``[hosts.<mac>]`` table without a ``thunderbolt`` line, as that line (the collector reads it from there in real
mode). BotMachine's ``lan_address`` (host map) and ``wifi`` (real-fleet.toml) become ``botmachine.local`` when they
are missing or a bare IP address. Nothing else is touched; ``--dry-run`` writes nothing.
"""

from __future__ import annotations

import argparse
import ipaddress
import json
import os
import re
import shutil
import subprocess
import sys
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

from .config import CollectorConfig, load_config
from .fleetsrc import load_fleet
from .transport import Transport

ARP = "/usr/sbin/arp"
LINK_LOCAL = re.compile(r"^169\.254\.[0-9]{1,3}\.[0-9]{1,3}$")
BOT_NAME = "botmachine"
BOT_LOCAL = "botmachine.local"


def neighbours(run: Callable[..., Any] = subprocess.run) -> list[str]:
    """Link-local neighbours on bridge0 (``arp -an -i bridge0``), at most eight."""
    try:
        out = run([ARP, "-an", "-i", "bridge0"], capture_output=True, text=True, timeout=4, check=False)
    except (OSError, subprocess.SubprocessError):
        return []
    found: list[str] = []
    for m in re.finditer(r"\(([0-9.]+)\)", str(getattr(out, "stdout", ""))):
        if LINK_LOCAL.match(m.group(1)) and m.group(1) not in found:
            found.append(m.group(1))
    return found[:8]


def reported(state_dir: str | Path) -> dict[str, str]:
    """Mac -> the Thunderbolt Bridge address its own agent reported in the collector's ``fleet.json`` (read only)."""
    try:
        data = json.loads((Path(str(state_dir)).expanduser() / "fleet.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    out: dict[str, str] = {}
    for h in data.get("hosts", []) if isinstance(data, dict) and isinstance(data.get("hosts"), list) else []:
        if not isinstance(h, dict) or not isinstance(h.get("sample"), dict):
            continue
        tb = ((h["sample"].get("network") or {}).get("thunderbolt") or {})
        addr = tb.get("address") if isinstance(tb, dict) else None
        if isinstance(addr, str) and _is_ip(addr) and isinstance(h.get("id"), str):
            out[h["id"]] = addr
    return out


def _is_ip(value: str) -> bool:
    try:
        ipaddress.ip_address(value)
    except ValueError:
        return False
    return True


def _read(path: Path) -> dict[str, Any] | None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) and isinstance(data.get("machines"), list) else None


def _write_atomic(path: Path, text: str) -> None:
    mode = path.stat().st_mode & 0o777 if path.exists() else 0o600
    tmp = path.with_name(path.name + ".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, mode)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(text)
    os.replace(tmp, path)


def _table_span(lines: list[str], mac: str) -> tuple[int, int] | None:
    """(header index, end index) of ``[hosts.<mac>]`` in a TOML text, or None."""
    head = re.compile(rf'^\s*\[hosts\.("?){re.escape(mac)}\1\]\s*(#.*)?$')
    for i, line in enumerate(lines):
        if head.match(line):
            j = i + 1
            while j < len(lines) and not re.match(r"^\s*\[", lines[j]):
                j += 1
            return i, j
    return None


def toml_set(text: str, mac: str, key: str, value: str, only_if: Callable[[str | None], bool]) -> tuple[str, bool]:
    """Set ``key = "value"`` in ``[hosts.<mac>]`` when ``only_if(current value or None)``; no table: unchanged."""
    lines = text.split("\n")
    span = _table_span(lines, mac)
    if span is None:
        return text, False
    i, j = span
    for k in range(i + 1, j):
        m = re.match(rf'^(\s*){re.escape(key)}\s*=\s*"([^"]*)"\s*(#.*)?$', lines[k])
        if m:
            if not only_if(m.group(2)):
                return text, False
            lines[k] = f'{m.group(1)}{key} = "{value}"'
            return "\n".join(lines), True
    if not only_if(None):
        return text, False
    lines.insert(i + 1, f'{key} = "{value}"')
    return "\n".join(lines), True


def run(cfg: CollectorConfig, transport: Transport | None = None, dry: bool = False,
        found: Callable[[], list[str]] = neighbours, backup: Path | None = None,
        self_reported: Callable[[], dict[str, str]] | None = None) -> list[str]:
    """Do the work; the returned lines never hold an address."""
    out: list[str] = []
    hostmap = Path(cfg.hostmap).expanduser()
    hm = _read(hostmap)
    real_path = Path(cfg.real_fleet).expanduser() if cfg.real_fleet else None
    use_real = bool(real_path and real_path.is_file())
    if hm is None:
        return ["host map: not readable, nothing changed"]
    source = load_fleet(cfg.hostmap, cfg.real_fleet, use_real)
    changed_hm = False
    toml_text = real_path.read_text(encoding="utf-8") if use_real and real_path else ""
    toml_new = toml_text
    # ---- BotMachine by name (never an address in the output)
    for m in hm["machines"]:
        if isinstance(m, dict) and m.get("name") == BOT_NAME:
            cur = m.get("lan_address")
            if (not cur or (isinstance(cur, str) and _is_ip(cur))) and cur != BOT_LOCAL:
                m["lan_address"] = BOT_LOCAL
                changed_hm = True
                out.append("botmachine: host map now resolves it as botmachine.local")
    if use_real:
        toml_new, did = toml_set(toml_new, BOT_NAME, "wifi", BOT_LOCAL, lambda cur: cur is None or _is_ip(cur))
        if did:
            out.append("botmachine: real-fleet.toml now resolves it as botmachine.local")
    # ---- Thunderbolt Bridge addresses
    claimed = {str(m.get("thunderbolt_address")) for m in source.machines if m.get("thunderbolt_address")}
    candidates = [a for a in found() if a not in claimed]
    own = {k: v for k, v in (self_reported() if self_reported else reported(cfg.state_path)).items()
           if v not in claimed}
    missing = [m for m in source.machines if not m.get("thunderbolt_address") and m.get("name") != source.this
               and m.get("name") != BOT_NAME and m.get("status") not in ("removed", "observe-only")]
    has_own = any(str(m.get("name")) in own for m in missing)
    if missing and not candidates and not has_own:
        out.append("thunderbolt: no unclaimed neighbour on bridge0 and no bridge address reported by the Macs "
                   "(Thunderbolt Bridge not active or nothing new)")
    if missing and (candidates or has_own):
        if transport is None:
            from .sshsetup import prepare_ssh
            from .transport import SshTransport

            plan = prepare_ssh(cfg, source, cfg.state_path, use_real)
            transport = SshTransport(plan, None, cfg.connect_timeout_s, cfg.command_timeout_s, cfg.loopback_only)
        for m in missing:
            mac = str(m["name"])
            hit = None
            first = [own[mac]] if mac in own else []
            for addr in first + [a for a in candidates if a not in first]:
                probe = {**m, "thunderbolt_address": addr, "lan_address": None, "ssh_alias": None, "ports": {}}
                reply = transport.call(probe, "sample --json")
                if reply.status != "ok":
                    continue
                try:
                    body = json.loads(reply.stdout.decode("utf-8"))
                except (UnicodeDecodeError, ValueError):
                    continue
                if isinstance(body, dict) and body.get("host") in (None, mac):
                    hit = addr
                    break
            if hit is None:
                out.append(f"{mac}: no Thunderbolt Bridge address verified (no pinned host key of {mac} answered "
                           "on any neighbour)")
                continue
            if hit in candidates:
                candidates.remove(hit)
            for hm_m in hm["machines"]:
                if isinstance(hm_m, dict) and hm_m.get("name") == mac:
                    hm_m["thunderbolt_address"] = hit
                    changed_hm = True
            if use_real:
                toml_new, _ = toml_set(toml_new, mac, "thunderbolt", hit, lambda cur: cur is None)
            out.append(f"{mac}: Thunderbolt Bridge address found and verified over ssh (its pinned host key answered)")
    if not out:
        out.append("nothing to change")
    if dry:
        out.append("dry run: nothing written")
        return out
    toml_changed = bool(use_real and real_path and toml_new != toml_text)
    if backup is not None and (changed_hm or toml_changed):
        backup.mkdir(parents=True, exist_ok=True, mode=0o700)
        if changed_hm:
            shutil.copy2(hostmap, backup / "hostmap.json.orig")
            (backup / "hostmap.path").write_text(str(hostmap) + "\n", encoding="utf-8")
        if toml_changed and real_path:
            shutil.copy2(real_path, backup / "real-fleet.toml.orig")
            (backup / "real-fleet.path").write_text(str(real_path) + "\n", encoding="utf-8")
    if changed_hm:
        _write_atomic(hostmap, json.dumps(hm, indent=2) + "\n")
    if toml_changed and real_path:
        _write_atomic(real_path, toml_new)
    return out


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m ops_collector.bridge", description=__doc__.split("\n")[0])
    ap.add_argument("--config", default=None, help="collector.toml (default: the collector's own)")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--backup-dir", default=None, help="keep the originals of the files it changes here (for undo)")
    args = ap.parse_args(argv)
    cfg = load_config(args.config)
    real = bool(cfg.real_fleet and Path(cfg.real_fleet).expanduser().is_file())
    cfg.loopback_only = not real
    try:
        for line in run(cfg, dry=args.dry_run, backup=Path(args.backup_dir) if args.backup_dir else None):
            print(line)
    except (OSError, ValueError) as exc:
        print(f"bridge: {type(exc).__name__}: nothing changed")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
