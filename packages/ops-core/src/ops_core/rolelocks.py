"""Role locks for live relocation, read from the role files (Stage F2).

Interface:
- Built-in defaults ship as ``ops_core/data/role-locks.json`` (schema ``ops-role-locks/1``): the roles that may move
  live, and the roles whose live move is locked (with the stage named in the refusal). Same values as before F2.
- A role file (``ops-role/1``, ``<roles dir>/<role>.toml``) may override its own entry with two optional keys:
  ``live_move = "enabled" | "locked" | "off"`` and ``live_locked_until = "<stage>"`` (only with ``"locked"``).
  The roles directory is ``$OPS_CENTRE_ROLES`` or ``~/.config/ops-centre/roles``.
- A missing or empty role file, or one without these keys, keeps the built-in defaults. A malformed role file (not
  TOML, wrong schema or id, bad lock keys) is reported once on stderr and the built-in defaults are used, so nothing
  that serves a page breaks. ``strict=True`` raises ``RoleLockError`` instead.
"""

from __future__ import annotations

import json
import os
import re
import sys
import tomllib
from pathlib import Path
from typing import Any

SCHEMA = "ops-role-locks/1"
ROLES_ENV = "OPS_CENTRE_ROLES"
DEFAULT_ROLES_DIR = "~/.config/ops-centre/roles"
DEFAULTS_FILE = Path(__file__).resolve().parent / "data" / "role-locks.json"
MODES = ("enabled", "locked", "off")
_ID = re.compile(r"[a-z0-9-]{1,64}")
_STAGE = re.compile(r"[A-Za-z0-9._-]{1,32}")


class RoleLockError(ValueError):
    """A role file or the built-in role-locks file is not valid."""


def default_role_locks() -> dict[str, Any]:
    data = json.loads(DEFAULTS_FILE.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("schema") != SCHEMA or not isinstance(data.get("live_roles"), list) \
            or not isinstance(data.get("live_locked_roles"), dict):
        raise RoleLockError("built-in role-locks.json is not " + SCHEMA)
    return data


def roles_dir() -> Path:
    return Path(os.environ.get(ROLES_ENV) or DEFAULT_ROLES_DIR).expanduser()


_WARNED: set[str] = set()
_CACHE: dict[tuple[str, str, int, int], tuple[str, str] | None] = {}


def _warn(msg: str, strict: bool) -> None:
    if strict:
        raise RoleLockError(msg)
    if msg not in _WARNED:
        _WARNED.add(msg)
        sys.stderr.write(f"ops-centre: ERROR role file is malformed: {msg}; using the built-in role locks\n")


def role_file_lock(role_id: str, strict: bool = False) -> tuple[str, str] | None:
    """(mode, stage) from the role file, or None when the file or the keys are absent (defaults apply)."""
    if not _ID.fullmatch(role_id or ""):
        return None
    p = roles_dir() / f"{role_id}.toml"
    try:
        st = p.stat()
    except OSError:
        return None
    key = (str(p), role_id, st.st_mtime_ns, st.st_size)
    if not strict and key in _CACHE:
        return _CACHE[key]
    result: tuple[str, str] | None = None
    try:
        text = p.read_text(encoding="utf-8")
        if text.strip():
            try:
                data = tomllib.loads(text)
            except tomllib.TOMLDecodeError:
                raise RoleLockError(f"{p}: not valid TOML") from None
            if data.get("schema") != "ops-role/1" or data.get("id") != role_id:
                raise RoleLockError(f"{p}: not the ops-role/1 file of {role_id}")
            if "live_move" in data or "live_locked_until" in data:
                mode = data.get("live_move")
                if mode not in MODES:
                    raise RoleLockError(f"{p}: live_move must be one of {', '.join(MODES)}")
                stage = data.get("live_locked_until", "")
                if mode == "locked" and (not isinstance(stage, str) or not _STAGE.fullmatch(stage)):
                    raise RoleLockError(f"{p}: live_locked_until must name the stage when live_move is locked")
                if mode != "locked" and "live_locked_until" in data:
                    raise RoleLockError(f"{p}: live_locked_until is only allowed with live_move = locked")
                result = (str(mode), str(stage))
    except RoleLockError as exc:
        _warn(str(exc), strict)
        result = None
    except (OSError, UnicodeDecodeError) as exc:
        _warn(f"{p}: cannot read ({exc.__class__.__name__})", strict)
        result = None
    if not strict:
        _CACHE[key] = result
    return result


def _ids() -> list[str]:
    d = default_role_locks()
    ids = [str(x) for x in d["live_roles"]] + [str(x) for x in d["live_locked_roles"]]
    rd = roles_dir()
    try:
        ids += [f.stem for f in rd.glob("*.toml")] if rd.is_dir() else []
    except OSError:
        pass
    return sorted(set(ids))


def live_roles() -> tuple[str, ...]:
    d = default_role_locks()
    base = [str(x) for x in d["live_roles"]]
    locked = {str(k) for k in d["live_locked_roles"]}
    out = []
    for rid in _ids():
        ov = role_file_lock(rid)
        if ov is None:
            if rid in base:
                out.append(rid)
        elif ov[0] == "enabled":
            out.append(rid)
    order = [r for r in base if r in out] + [r for r in out if r not in base]
    del locked
    return tuple(order)


def live_locked_roles() -> dict[str, str]:
    d = default_role_locks()
    base = {str(k): str(v) for k, v in d["live_locked_roles"].items()}
    out: dict[str, str] = {}
    for rid in _ids():
        ov = role_file_lock(rid)
        if ov is None:
            if rid in base:
                out[rid] = base[rid]
        elif ov[0] == "locked":
            out[rid] = ov[1]
    return {k: out[k] for k in list(base) + sorted(out) if k in out}


class LiveRoles(tuple):  # type: ignore[type-arg]
    """Read-only view of the live-movable roles; re-read from the role files on every use."""

    def __new__(cls) -> LiveRoles:
        return super().__new__(cls, live_roles())

    def __iter__(self):  # type: ignore[no-untyped-def]
        return iter(live_roles())

    def __contains__(self, x: object) -> bool:
        return x in live_roles()

    def __len__(self) -> int:
        return len(live_roles())

    def __eq__(self, other: object) -> bool:
        return tuple(live_roles()) == (tuple(other) if isinstance(other, (tuple, list)) else other)

    def __hash__(self) -> int:  # type: ignore[override]
        return hash(live_roles())

    def __repr__(self) -> str:
        return repr(live_roles())


class LiveLockedRoles(dict):  # type: ignore[type-arg]
    """Read-only view of the locked roles; re-read from the role files on every use."""

    def __init__(self) -> None:
        super().__init__(live_locked_roles())

    def __contains__(self, x: object) -> bool:
        return x in live_locked_roles()

    def __getitem__(self, k: str) -> str:
        return live_locked_roles()[k]

    def get(self, k: str, default: Any = None) -> Any:
        return live_locked_roles().get(k, default)

    def __iter__(self):  # type: ignore[no-untyped-def]
        return iter(live_locked_roles())

    def __len__(self) -> int:
        return len(live_locked_roles())

    def items(self):  # type: ignore[no-untyped-def]
        return live_locked_roles().items()

    def keys(self):  # type: ignore[no-untyped-def]
        return live_locked_roles().keys()

    def values(self):  # type: ignore[no-untyped-def]
        return live_locked_roles().values()

    def __eq__(self, other: object) -> bool:
        return live_locked_roles() == (dict(other) if isinstance(other, dict) else other)

    def __repr__(self) -> str:
        return repr(live_locked_roles())
