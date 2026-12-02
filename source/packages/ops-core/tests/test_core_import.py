"""Importing ops-core starts nothing (no threads, sockets or writes), and the installed sources are clean."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

import ops_core

SUBMODULES = ["ops_core", "ops_core.argv", "ops_core.backend", "ops_core.cite", "ops_core.constants",
              "ops_core.health", "ops_core.hostmap", "ops_core.log", "ops_core.machine", "ops_core.manifest",
              "ops_core.models", "ops_core.relocate", "ops_core.role", "ops_core.schemas", "ops_core.scrub", "ops_core.shared", "ops_core.timefmt",
              "ops_core.validate"]

PROBE = r'''
import importlib, json, os, sys, threading
events = {"sockets": 0, "writes": [], "subprocess": 0}
WRITE_FLAGS = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_APPEND | os.O_TRUNC
def hook(event, args):
    if event in ("socket.__new__", "socket.connect", "socket.bind", "socket.getaddrinfo"):
        events["sockets"] += 1
    elif event in ("subprocess.Popen", "os.system", "os.posix_spawn", "os.exec", "os.fork"):
        events["subprocess"] += 1
    elif event == "open":
        path, mode, flags = args
        if (isinstance(mode, str) and any(c in mode for c in "wax+")) or (isinstance(flags, int) and flags & WRITE_FLAGS):
            events["writes"].append(str(path)[-40:])
sys.addaudithook(hook)
before = threading.active_count()
for name in json.loads(sys.argv[1]):
    importlib.import_module(name)
import logging
events["threads"] = threading.active_count() - before
events["root_handlers"] = len(logging.getLogger().handlers)
print(json.dumps(events))
'''


def test_import_starts_nothing(tmp_path):
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", HOME=str(tmp_path))
    r = subprocess.run([sys.executable, "-c", PROBE, json.dumps(SUBMODULES)], capture_output=True, text=True,
                       timeout=60, env=env, cwd=tmp_path)
    assert r.returncode == 0, r.stderr[-400:]
    ev = json.loads(r.stdout.strip().splitlines()[-1])
    assert ev == {"sockets": 0, "writes": [], "subprocess": 0, "threads": 0, "root_handlers": 0}
    assert list(tmp_path.iterdir()) == []


def test_installed_from_wheel():
    """The tests run against the installed wheel, not the source tree."""
    path = Path(ops_core.__file__).resolve()
    assert "site-packages" in path.parts
    assert ops_core.__version__ == "0.10.3"
    from importlib.metadata import version

    assert version("ops-core") == "0.10.3"


def test_schemas_ship_in_the_wheel():
    from importlib.resources import files

    names = sorted(p.name for p in files("ops_core.schemas").iterdir() if p.name.endswith(".json"))
    assert names == ["ops-action-plan-1.json", "ops-app-1.json", "ops-app-2.json", "ops-health-1.json",
                     "ops-hostmap-1.json", "ops-machine-1.json", "ops-models-1.json", "ops-reloc-event-1.json",
                     "ops-reloc-plan-1.json",
                     "ops-replica-plan-1.json", "ops-research-plan-1.json", "ops-role-1.json", "ops-shared-1.json"]
    for n in names:
        doc = json.loads(files("ops_core.schemas").joinpath(n).read_text(encoding="utf-8"))
        assert doc["$schema"] == "https://json-schema.org/draft/2020-12/schema"


def test_installed_sources_clean():
    """No private addresses, personal paths or machine-local paths in what ships."""
    root = Path(ops_core.__file__).resolve().parent
    texts = [p.read_text(encoding="utf-8") for p in sorted(root.rglob("*")) if p.suffix in (".py", ".json", ".typed")]
    assert texts
    blob = "\n".join(texts)
    assert ops_core.private_addresses(texts) == []
    # S18: the one shared drop-box root (DEFAULT_EXCHANGE, test-overridable) is allowed; no personal paths
    assert not re.search(r"/Users/|/home/|Desktop|/Volumes/", blob.replace("/Users/Shared/GrokExchange", ""))
    assert not re.search(r"dirlume", blob, re.I)
    assert not ops_core.scan(blob)
