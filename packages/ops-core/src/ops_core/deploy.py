"""S17 Deploy card contracts (Spec 2.1 §6.8, Decisions 11-12 as recorded in §19a): pure functions, no I/O except the
journal and the undo store.

* ``ops-deploy-inventory/1``: one Mac's Homebrew inventory (formulae and casks with versions, parsed with SSHush
  1.1.2's read-only ``sshush.ops.brew`` module when it is available), the current value of every candidate setting
  and the file hash of every HUDdy theme file. Validated and refused whole when it carries anything secret-like, a
  private address or a house ``.local`` name.
* ``ops-deploy-plan/1``: every Deploy action is **dry-run, plan, typed approval, journal**. A plan lists every item
  (each package, each setting, each theme file) and is bound to its sha256; the phrase carries the first 8 hex.
  Homebrew installs never remove anything; ``brew bundle cleanup`` has its own plan kind and phrase, and a plan that
  mixes install and cleanup is refused. Settings plans need an acknowledgement of **every** listed item (Decision 12:
  David approves each setting item by item, every time) before the phrase is accepted. Every apply records an undo
  plan; Undo restores every previous value / byte.
* ``DeployJournal``: one scrubbed JSON line per event, ``0600`` in a ``0700`` folder; secret-like entries are refused.

The theme reference ("current") is the shipped HUDdy Themes 1.1 pack vendored byte-for-byte under
``ops_core/data/huddy-pack/`` (``PACK.sha256``); it is not regenerated here.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import tomllib
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from importlib.resources import files
from pathlib import Path
from typing import Any

from .scrub import scan_obj, scrub_obj

INVENTORY_SCHEMA = "ops-deploy-inventory/1"
FLEET_SCHEMA = "ops-deploy-fleet/1"
PLAN_SCHEMA = "ops-deploy-plan/1"
JOURNAL_NAME = "deploy.jsonl"
MAX_PACKAGES = 800
NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9@+_.-]{0,80}$")  # a Homebrew token (same rule as sshush.ops.brew)
TAP = re.compile(r"^[A-Za-z0-9_-]{1,40}/[A-Za-z0-9_-]{1,60}$")
HOST = re.compile(r"^[a-z0-9][a-z0-9-]{0,40}$")
PRIVATE = re.compile(
    r"\b(?:10\.\d{1,3}|192\.168|172\.(?:1[6-9]|2\d|3[01]))\.\d{1,3}\.\d{1,3}\b|\b169\.254\.\d{1,3}\.\d{1,3}\b"
    r"|\b[a-z0-9-]+\.local\b",
    re.I,
)
REAL_HOSTS = ("airhub", "alphapro", "airclient", "botmachine", "mediaserver")
NEVER = (
    "keychains",
    ".ssh",
    "cookies",
    "login data",
    "safari",
    "google/chrome",
    "firefox",
    ".gnupg",
    "tokens",
    "accounts",
    "mobile documents",
    "app store",
)


class DeployRefused(ValueError):
    """A Deploy plan, approval or document was refused; nothing was changed."""


# ---- candidate settings (v1: only these; §6.8 list) ----------------------------------------------------------------
@dataclass(frozen=True)
class Setting:
    id: str
    label: str
    kind: str  # defaults | line
    where: str  # defaults domain, or a file path relative to HOME
    key: str
    vtype: str  # int | bool | float | enum | string | path
    allowed: tuple[Any, ...] = ()
    restart: str = ""  # Dock | Finder | ""
    quoted: bool = False


SETTINGS: tuple[Setting, ...] = (
    Setting("dock.tilesize", "Dock size", "defaults", "com.apple.dock", "tilesize", "int", (16, 128), "Dock"),
    Setting("dock.autohide", "Dock autohide", "defaults", "com.apple.dock", "autohide", "bool", (), "Dock"),
    Setting(
        "dock.orientation",
        "Dock position",
        "defaults",
        "com.apple.dock",
        "orientation",
        "enum",
        ("left", "bottom", "right"),
        "Dock",
    ),
    Setting(
        "finder.extensions",
        "Finder: all extensions",
        "defaults",
        "NSGlobalDomain",
        "AppleShowAllExtensions",
        "bool",
        (),
        "Finder",
    ),
    Setting("finder.pathbar", "Finder path bar", "defaults", "com.apple.finder", "ShowPathbar", "bool", (), "Finder"),
    Setting(
        "finder.view",
        "Finder default view",
        "defaults",
        "com.apple.finder",
        "FXPreferredViewStyle",
        "enum",
        ("Nlsv", "icnv", "clmv", "glyv"),
        "Finder",
    ),
    Setting("keyboard.repeat", "Key repeat", "defaults", "NSGlobalDomain", "KeyRepeat", "int", (1, 120)),
    Setting("keyboard.delay", "Key repeat delay", "defaults", "NSGlobalDomain", "InitialKeyRepeat", "int", (10, 120)),
    Setting("trackpad.tap", "Tap to click", "defaults", "com.apple.AppleMultitouchTrackpad", "Clicking", "bool"),
    Setting(
        "trackpad.speed",
        "Tracking speed",
        "defaults",
        "NSGlobalDomain",
        "com.apple.trackpad.scaling",
        "float",
        (0.0, 3.0),
    ),
    Setting(
        "screenshot.format",
        "Screenshot format",
        "defaults",
        "com.apple.screencapture",
        "type",
        "enum",
        ("png", "jpg", "heic", "pdf", "tiff"),
    ),
    Setting("screenshot.location", "Screenshot folder", "defaults", "com.apple.screencapture", "location", "path"),
    Setting("clock.format", "Menu-bar clock", "defaults", "com.apple.menuextra.clock", "DateFormat", "string"),
    Setting("ghostty.theme", "Ghostty theme", "line", ".config/ghostty/config", "theme", "string"),
    Setting("btop.theme", "btop theme", "line", ".config/btop/btop.conf", "color_theme", "string", quoted=True),
)
SETTING = {s.id: s for s in SETTINGS}
ZSH_DIR = ".config/zsh/ops-shared"  # where a fragment marked shareable is written (as <name>.zsh)
ZSH_MARK = "# ops-shareable: yes"
MANUAL: tuple[tuple[str, str], ...] = (
    ("Full Disk Access", "System Settings > Privacy & Security > Full Disk Access: add the app yourself."),
    ("Screen Recording", "System Settings > Privacy & Security > Screen & System Audio Recording."),
    ("FileVault", "System Settings > Privacy & Security > FileVault: turn it on; keep the recovery key offline."),
    ("Firewall", "System Settings > Network > Firewall."),
    ("Login Items", "System Settings > General > Login Items & Extensions: approve each item yourself."),
)
MANUAL_IDS = ("privacy.full-disk-access", "privacy.screen-recording", "filevault", "firewall", "login-items")

# ---- HUDdy theme files ("current" = the vendored HUDdy Themes 1.1 pack) --------------------------------------------
THEME_FILES: tuple[tuple[str, str, str], ...] = (  # (app, pack file, target relative to HOME; {vault} = Obsidian vault)
    ("ghostty", "ghostty/HUDdy", ".config/ghostty/themes/HUDdy"),
    ("btop", "btop/huddy.theme", ".config/btop/themes/huddy.theme"),
    ("vscode", "vscode/package.json", ".vscode/extensions/davidprush.huddy-theme-1.0.1/package.json"),
    (
        "vscode",
        "vscode/HUDdy-color-theme.json",
        ".vscode/extensions/davidprush.huddy-theme-1.0.1/themes/HUDdy-color-theme.json",
    ),
    ("obsidian", "obsidian/theme.css", "{vault}/.obsidian/themes/HUDdy/theme.css"),
    ("obsidian", "obsidian/manifest.json", "{vault}/.obsidian/themes/HUDdy/manifest.json"),
)
THEME_APPS = ("ghostty", "btop", "vscode", "obsidian")


def now_z(now: datetime | None = None) -> str:
    return (now or datetime.now(UTC)).astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def canonical(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def pack_files() -> dict[str, bytes]:
    """The vendored HUDdy pack: pack file name -> bytes (stored byte-for-byte as ``<name>.pack`` package data)."""
    base = files("ops_core").joinpath("data", "huddy-pack")
    return {pf: base.joinpath(*(pf + ".pack").split("/")).read_bytes() for _, pf, _ in THEME_FILES}


def theme_targets(vault: str = "Obsidian") -> list[tuple[str, str, str]]:
    v = vault.strip("/") or "Obsidian"
    if v.startswith(("/", "..")) or ".." in v.split("/"):
        raise DeployRefused("Obsidian vault must be a folder under HOME")
    return [(app, pf, t.replace("{vault}", v)) for app, pf, t in THEME_FILES]


def safe_rel(rel: str) -> str:
    """A target path under HOME that the Deploy engine may write. Keychains, ssh keys, tokens, sign-ins, App Store and
    browser data are never touched."""
    low = rel.lower()
    if rel.startswith("/") or ".." in rel.split("/") or any(n in low for n in NEVER) or "desktop" in low.split("/"):
        raise DeployRefused(f"target refused: {rel}")
    return rel


# ---- documents -----------------------------------------------------------------------------------------------------
def leak_reason(obj: Any) -> str:
    """Why a document may not be shown or stored (secret-like text, private address, house .local name), or ``""``."""
    if scan_obj(obj):
        return "secret-like content"
    text = canonical(obj)
    if PRIVATE.search(text):
        return "private address or .local name"
    return ""


def parse_brew_list(text: str) -> dict[str, str]:
    """Fallback for a Mac without SSHush: ``brew list --versions`` lines, same rules as ``sshush.ops.brew.parse_list``
    (first token a Homebrew name, version the second token or ``unknown``)."""
    out: dict[str, str] = {}
    for raw in text.splitlines():
        parts = raw.strip().split()
        if not parts or raw.lstrip().startswith(("Error", "Warning")) or not NAME.match(parts[0]):
            continue
        ver = parts[1] if len(parts) > 1 and len(parts[1]) <= 80 else "unknown"
        out[parts[0]] = ver
    return out


def _pkgs(obj: Any, what: str) -> dict[str, str]:
    if not isinstance(obj, dict) or len(obj) > MAX_PACKAGES:
        raise DeployRefused(f"{what}: not a package map")
    for k, v in obj.items():
        if not isinstance(k, str) or not NAME.match(k) or not isinstance(v, str) or len(v) > 80:
            raise DeployRefused(f"{what}: bad entry")
    return {str(k): str(v) for k, v in sorted(obj.items())}


def build_inventory(
    host: str,
    brew: Mapping[str, Any],
    settings: Mapping[str, Any],
    themes: Mapping[str, Any],
    now: datetime | None = None,
    zsh: Sequence[str] = (),
) -> dict[str, Any]:
    doc = {
        "schema": INVENTORY_SCHEMA,
        "host": host,
        "collected_at": now_z(now),
        "brew": dict(brew),
        "settings": dict(settings),
        "themes": dict(themes),
        "zsh_shareable": list(zsh),
    }
    return validate_inventory(doc)


def validate_inventory(doc: Any) -> dict[str, Any]:
    """A checked inventory, or :class:`DeployRefused` (the document is not shown, nothing from it is used)."""
    if not isinstance(doc, dict) or doc.get("schema") != INVENTORY_SCHEMA:
        raise DeployRefused("not an ops-deploy-inventory/1 document")
    why = leak_reason(doc)
    if why:
        raise DeployRefused(f"inventory refused: {why}")
    host = doc.get("host")
    if not isinstance(host, str) or not HOST.match(host):
        raise DeployRefused("inventory host is not a fleet member name")
    b = doc.get("brew")
    if not isinstance(b, dict) or b.get("state") not in ("ok", "unavailable"):
        raise DeployRefused("inventory brew section malformed")
    brew: dict[str, Any] = {"state": b["state"], "parser": str(b.get("parser") or "")[:60]}
    if b["state"] == "ok":
        brew.update(formulae=_pkgs(b.get("formulae"), "formulae"), casks=_pkgs(b.get("casks"), "casks"))
    else:
        brew["reason"] = str(b.get("reason") or "")[:120]
    s = doc.get("settings")
    if not isinstance(s, dict) or any(k not in SETTING for k in s):
        raise DeployRefused("inventory settings must use candidate keys only")
    settings = {k: s.get(k) for k in SETTING if k in s}
    for k, v in settings.items():
        if v is not None and not isinstance(v, str | int | float | bool):
            raise DeployRefused(f"setting {k}: bad value")
    t = doc.get("themes")
    if not isinstance(t, dict):
        raise DeployRefused("inventory themes malformed")
    themes: dict[str, str | None] = {}
    for k, v in t.items():
        if not isinstance(k, str) or (v is not None and not (isinstance(v, str) and re.fullmatch(r"[0-9a-f]{64}", v))):
            raise DeployRefused("inventory theme hash malformed")
        themes[safe_rel(k)] = v
    z = doc.get("zsh_shareable") or []
    if not isinstance(z, list) or not all(isinstance(x, str) and NAME.match(x) for x in z):
        raise DeployRefused("zsh_shareable malformed")
    return {
        "schema": INVENTORY_SCHEMA,
        "host": host,
        "collected_at": str(doc.get("collected_at") or "")[:20],
        "brew": brew,
        "settings": settings,
        "themes": themes,
        "zsh_shareable": list(z),
    }


def load_fleet(doc: Any) -> dict[str, Any]:
    """The collector's ``deploy.json`` (``ops-deploy-fleet/1``): every host re-validated; a refused host shows its
    reason only."""
    hosts: dict[str, Any] = {}
    if isinstance(doc, dict) and doc.get("schema") == FLEET_SCHEMA and isinstance(doc.get("hosts"), dict):
        for h, inv in doc["hosts"].items():
            try:
                hosts[str(h)[:40]] = validate_inventory(inv)
            except DeployRefused as exc:
                hosts[str(h)[:40]] = {"schema": INVENTORY_SCHEMA, "invalid": str(exc)[:120]}
    return {
        "schema": FLEET_SCHEMA,
        "updated_at": str((doc or {}).get("updated_at") or "")[:20] if isinstance(doc, dict) else "",
        "hosts": hosts,
    }


# ---- profiles ------------------------------------------------------------------------------------------------------
BREWFILE_LINE = re.compile(r'^\s*(brew|cask|tap)\s+"([^"]+)"')


def parse_brewfile(text: str) -> dict[str, list[str]]:
    """``brew``, ``cask`` and ``tap`` entries of a Brewfile (other lines are ignored; bad tokens refused)."""
    out: dict[str, list[str]] = {"brew": [], "cask": [], "tap": []}
    if scan_obj(text):
        raise DeployRefused("Brewfile refused: secret-like content")
    for line in text.splitlines():
        m = BREWFILE_LINE.match(line)
        if not m:
            continue
        kind, name = m.group(1), m.group(2)
        if not (TAP.match(name) if kind == "tap" else NAME.match(name.rsplit("/", 1)[-1])):
            raise DeployRefused(f"Brewfile refused: bad {kind} name")
        if name not in out[kind]:
            out[kind].append(name)
    return out


def render_brewfile(formulae: Iterable[str], casks: Iterable[str], title: str = "") -> str:
    head = f"# {title}\n" if title else ""
    return head + "".join(f'brew "{n}"\n' for n in sorted(formulae)) + "".join(f'cask "{n}"\n' for n in sorted(casks))


def parse_settings_profile(text: str) -> tuple[dict[str, Any], list[str]]:
    """``settings-*.toml``: ``[settings]`` candidate key = wanted value, ``[zsh] shareable = [names]``."""
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as exc:
        raise DeployRefused(f"settings profile is not TOML: {exc}") from exc
    s = data.get("settings") or {}
    if not isinstance(s, dict):
        raise DeployRefused("settings profile: [settings] must be a table")
    wanted: dict[str, Any] = {}
    for k, v in s.items():
        if k in MANUAL_IDS:
            raise DeployRefused(f"{k} is manual only (macOS does not let a script grant it)")
        if k not in SETTING:
            raise DeployRefused(f"{k} is not a candidate setting")
        wanted[k] = check_value(SETTING[k], v)
    z = (data.get("zsh") or {}).get("shareable") or []
    if not isinstance(z, list) or not all(isinstance(x, str) and NAME.match(x) for x in z):
        raise DeployRefused("settings profile: [zsh] shareable must be a list of names")
    return wanted, list(z)


def check_value(s: Setting, v: Any) -> Any:
    """``v`` as the setting's type, or :class:`DeployRefused`. A screenshot folder is never the desktop folder."""
    if s.vtype == "bool":
        if not isinstance(v, bool):
            raise DeployRefused(f"{s.id}: true or false")
        return v
    if s.vtype in ("int", "float"):
        if isinstance(v, bool) or not isinstance(v, int | float):
            raise DeployRefused(f"{s.id}: a number")
        lo, hi = s.allowed
        if not lo <= v <= hi:
            raise DeployRefused(f"{s.id}: between {lo} and {hi}")
        return int(v) if s.vtype == "int" else float(v)
    if not isinstance(v, str) or not v or len(v) > 120 or "\n" in v:
        raise DeployRefused(f"{s.id}: a short text value")
    if s.vtype == "enum" and v not in s.allowed:
        raise DeployRefused(f"{s.id}: one of {', '.join(map(str, s.allowed))}")
    if s.vtype == "path":
        parts = v.replace("\\", "/").split("/")
        if not v.startswith("~/") or ".." in parts or any(p.lower() == "desktop" for p in parts):
            raise DeployRefused(f"{s.id}: a folder under ~ that is not the desktop folder")
    if scan_obj(v):
        raise DeployRefused(f"{s.id}: secret-like value")
    return v


def example_profiles() -> dict[str, str]:
    """The shipped example profiles (fake fleet; David replaces them in ``~/.config/ops-centre/deploy/profiles``)."""
    base = files("ops_core").joinpath("data", "deploy-profiles")
    return {p.name: p.read_text(encoding="utf-8") for p in base.iterdir() if p.is_file() and not p.name.startswith(".")}


# ---- plans ---------------------------------------------------------------------------------------------------------
KINDS = ("brew-make", "brew-diff", "brew-install", "brew-cleanup", "settings", "themes", "undo")


def brew_diff(ref: Mapping[str, str], other: Mapping[str, str]) -> dict[str, list[str]]:
    """Same keys as ``sshush.ops.brew.diff_inventory``."""
    return {
        "only_reference": sorted(set(ref) - set(other)),
        "only_other": sorted(set(other) - set(ref)),
        "version_differs": sorted(n for n in set(ref) & set(other) if ref[n] != other[n]),
    }


def _inv_brew(inv: Mapping[str, Any]) -> tuple[dict[str, str], dict[str, str]]:
    b = inv.get("brew") or {}
    if b.get("state") != "ok":
        raise DeployRefused(f"{inv.get('host')}: no Homebrew inventory ({b.get('reason') or 'unavailable'})")
    return dict(b["formulae"]), dict(b["casks"])


def phrase_for(plan: Mapping[str, Any]) -> str:
    k, h, n, s8 = plan["kind"], plan["host"], len(plan["items"]), str(plan["sha256"])[:8]
    words = {
        "brew-make": f"APPROVE BREWFILE {h}",
        "brew-diff": f"APPROVE BREW DIFF {h} {plan.get('other', '')}",
        "brew-install": f"APPROVE BREW INSTALL {h} {n}",
        "brew-cleanup": f"APPROVE BREW CLEANUP {h} {n}",
        "settings": f"APPROVE SETTINGS {h} {n}",
        "themes": f"APPROVE THEMES {h} {n}",
        "undo": f"APPROVE UNDO {h} {plan.get('undo_of', '')[:8]}",
    }[k]
    return f"{words} {s8}"


def plan_sha(plan: Mapping[str, Any]) -> str:
    return hashlib.sha256(
        canonical({k: v for k, v in plan.items() if k not in ("sha256", "phrase")}).encode()
    ).hexdigest()


def seal(body: dict[str, Any], now: datetime | None = None) -> dict[str, Any]:
    """Scrub-check, stamp, hash and phrase a plan body."""
    if body["kind"] not in KINDS:
        raise DeployRefused(f"unknown deploy plan kind {body['kind']!r}")
    ops = [o.get("op") for o in body.get("ops", [])]
    if "brew-bundle-install" in ops and "brew-bundle-cleanup" in ops:
        raise DeployRefused("a plan may not mix install and cleanup: cleanup needs its own removal plan")
    if body["kind"] == "brew-install" and any(o in ("brew-bundle-cleanup", "brew-uninstall") for o in ops):
        raise DeployRefused("an install plan never removes anything")
    if not body.get("items"):
        raise DeployRefused("nothing to do: the plan would list no items")
    body = {"schema": PLAN_SCHEMA, **body, "created_at": now_z(now)}
    why = leak_reason(body)
    if why:
        raise DeployRefused(f"plan refused: {why}")
    body["sha256"] = plan_sha(body)
    body["phrase"] = phrase_for(body)
    return body


def _pkg_items(
    formulae: Iterable[str], casks: Iterable[str], ver: Mapping[str, str] | None = None
) -> list[dict[str, Any]]:
    v = ver or {}
    return [{"id": f"brew:{n}", "label": n, "prev": None, "new": v.get(n, "formula")} for n in sorted(formulae)] + [
        {"id": f"cask:{n}", "label": n, "prev": None, "new": v.get(n, "cask")} for n in sorted(casks)
    ]


def plan_brew_make(inv: Mapping[str, Any], name: str = "", now: datetime | None = None) -> dict[str, Any]:
    """ "Make Brewfile from <Mac>": every formula and cask that Mac has, written as a profile."""
    f, c = _inv_brew(inv)
    host = str(inv["host"])
    fname = name or f"Brewfile.{host}"
    _profile_name(fname)
    text = render_brewfile(f, c, f"Brewfile made from {host}")
    return seal(
        {
            "kind": "brew-make",
            "host": host,
            "profile": fname,
            "preview_only": False,
            "items": _pkg_items(f, c, {**f, **c}),
            "dry_run": [f"would write profile {fname}: {len(f)} formulae, {len(c)} casks"],
            "ops": [{"op": "profile-write", "name": fname, "text": text}],
        },
        now,
    )


def plan_brew_diff(inv: Mapping[str, Any], other: Mapping[str, Any], now: datetime | None = None) -> dict[str, Any]:
    """ "Diff with <Mac>": what ``other`` lacks against ``inv`` (and the reverse), saved as a profile that "Install
    missing on <other>" can use."""
    f1, c1 = _inv_brew(inv)
    f2, c2 = _inv_brew(other)
    host, oh = str(inv["host"]), str(other["host"])
    df, dc = brew_diff(f1, f2), brew_diff(c1, c2)
    fname = f"Brewfile.{oh}.missing-from-{host}"
    _profile_name(fname)
    items = (
        [{"id": f"brew:{n}", "label": n, "prev": None, "new": f"only on {host}"} for n in df["only_reference"]]
        + [{"id": f"cask:{n}", "label": n, "prev": None, "new": f"only on {host}"} for n in dc["only_reference"]]
        + [
            {"id": f"other:{n}", "label": n, "prev": f"only on {oh}", "new": None}
            for n in df["only_other"] + dc["only_other"]
        ]
        + [
            {"id": f"ver:{n}", "label": n, "prev": f2.get(n) or c2.get(n), "new": f1.get(n) or c1.get(n)}
            for n in df["version_differs"] + dc["version_differs"]
        ]
    )
    text = render_brewfile(df["only_reference"], dc["only_reference"], f"on {host}, missing on {oh}")
    return seal(
        {
            "kind": "brew-diff",
            "host": host,
            "other": oh,
            "profile": fname,
            "preview_only": False,
            "items": items,
            "dry_run": [
                f"{len(df['only_reference']) + len(dc['only_reference'])} missing on {oh}, "
                f"{len(df['only_other']) + len(dc['only_other'])} only on {oh}, "
                f"{len(df['version_differs']) + len(dc['version_differs'])} versions differ"
            ],
            "ops": [{"op": "profile-write", "name": fname, "text": text}],
        },
        now,
    )


def plan_brew_install(
    inv: Mapping[str, Any],
    profile: str,
    text: str,
    dry_run: Sequence[str] = (),
    now: datetime | None = None,
    preview_only: bool = False,
) -> dict[str, Any]:
    """ "Install missing on <Mac>": profile entries the Mac lacks. Never removes anything."""
    f, c = _inv_brew(inv)
    want = parse_brewfile(text)
    mf = [n for n in want["brew"] if n.rsplit("/", 1)[-1] not in f]
    mc = [n for n in want["cask"] if n not in c]
    host = str(inv["host"])
    file_text = "".join(f'tap "{t}"\n' for t in want["tap"]) + render_brewfile(mf, mc)
    return seal(
        {
            "kind": "brew-install",
            "host": host,
            "profile": profile,
            "preview_only": preview_only,
            "items": _pkg_items(mf, mc),
            "dry_run": list(dry_run)[:40],
            "ops": [{"op": "brew-bundle-install", "file_text": file_text, "formulae": sorted(mf), "casks": sorted(mc)}],
        },
        now,
    )


def plan_brew_cleanup(
    inv: Mapping[str, Any], profile: str, text: str, dry_run: Sequence[str] = (), now: datetime | None = None
) -> dict[str, Any]:
    """The separate removal plan: what ``brew bundle cleanup --file=<profile>`` would remove (every package listed)."""
    f, c = _inv_brew(inv)
    want = parse_brewfile(text)
    keep_f = {n.rsplit("/", 1)[-1] for n in want["brew"]}
    rf = [n for n in f if n not in keep_f]
    rc = [n for n in c if n not in set(want["cask"])]
    items = [{"id": f"brew:{n}", "label": n, "prev": f[n], "new": None} for n in sorted(rf)] + [
        {"id": f"cask:{n}", "label": n, "prev": c[n], "new": None} for n in sorted(rc)
    ]
    return seal(
        {
            "kind": "brew-cleanup",
            "host": str(inv["host"]),
            "profile": profile,
            "preview_only": False,
            "items": items,
            "dry_run": list(dry_run)[:40],
            "ops": [
                {
                    "op": "brew-bundle-cleanup",
                    "file_text": text,
                    "formulae": sorted(rf),
                    "casks": sorted(rc),
                    "versions": {**{n: f[n] for n in rf}, **{n: c[n] for n in rc}},
                }
            ],
        },
        now,
    )


def plan_settings(
    inv: Mapping[str, Any],
    wanted: Mapping[str, Any],
    profile: str = "",
    zsh: Mapping[str, str] | None = None,
    now: datetime | None = None,
    preview_only: bool = False,
) -> dict[str, Any]:
    """One row per setting (previous -> new). Every row needs its own acknowledgement before the phrase counts."""
    cur = inv.get("settings") or {}
    items, ops = [], []
    for sid in [s.id for s in SETTINGS if s.id in wanted]:
        s = SETTING[sid]
        new = check_value(s, wanted[sid])
        if cur.get(sid) == new:
            continue  # already the wanted value: not in the plan
        items.append({"id": sid, "label": s.label, "prev": cur.get(sid), "new": new})
        ops.append({"op": "setting-write", "id": sid, "value": new})
    for name, frag in sorted((zsh or {}).items()):
        if not NAME.match(name) or not frag.startswith(ZSH_MARK):
            raise DeployRefused(f"zsh fragment {name}: not marked shareable ({ZSH_MARK!r} first line)")
        items.append(
            {"id": f"zsh:{name}", "label": f"zsh fragment {name}", "prev": None, "new": f"{ZSH_DIR}/{name}.zsh"}
        )
        ops.append({"op": "zsh-write", "name": name, "text": frag})
    for k in wanted:
        if k not in SETTING:
            raise DeployRefused(f"{k} is not a candidate setting")
    return seal(
        {
            "kind": "settings",
            "host": str(inv["host"]),
            "profile": profile,
            "preview_only": preview_only,
            "items": items,
            "dry_run": [
                f"{len(items)} value(s) would change (unchanged keys left out); every row needs its own acknowledgement"
            ],
            "restart": sorted(
                {SETTING[i["id"]].restart for i in items if i["id"] in SETTING and SETTING[i["id"]].restart}
            ),
            "ops": ops,
        },
        now,
    )


def plan_themes(
    inv: Mapping[str, Any], vault: str = "Obsidian", now: datetime | None = None, preview_only: bool = False
) -> dict[str, Any]:
    """ "Bring to current": theme files whose hash differs from the vendored HUDdy pack (hash diff = the dry-run)."""
    cur = inv.get("themes") or {}
    pack = pack_files()
    items, ops = [], []
    for app, pf, rel in theme_targets(vault):
        want = sha256_bytes(pack[pf])
        have = cur.get(rel)
        if have != want:
            items.append(
                {
                    "id": f"theme:{rel}",
                    "label": f"{app} {rel.rsplit('/', 1)[-1]}",
                    "prev": (have or "absent")[:12],
                    "new": want[:12],
                }
            )
            ops.append({"op": "theme-write", "app": app, "pack": pf, "target": safe_rel(rel), "sha256": want})
    return seal(
        {
            "kind": "themes",
            "host": str(inv["host"]),
            "preview_only": preview_only,
            "items": items,
            "dry_run": [f"{len(items)} file(s) would change: " + ", ".join(i["label"] for i in items)],
            "ops": ops,
        },
        now,
    )


def plan_undo(applied: Mapping[str, Any], record: Mapping[str, Any], now: datetime | None = None) -> dict[str, Any]:
    """Undo an applied plan from its undo record (captured before anything was written)."""
    ops = [dict(o) for o in record.get("ops") or [] if isinstance(o, dict)]

    def back(o: Mapping[str, Any]) -> Any:
        if o.get("op") in ("file-restore", "profile-restore"):
            return "previous bytes" if o.get("restore") is not None else "absent"
        if o.get("op") == "brew-uninstall":
            return "uninstalled"
        return o.get("restore")

    items = [
        {
            "id": f"undo:{i}:{o.get('id') or o.get('target') or o.get('name') or o.get('op')}",
            "label": SETTING[str(o["id"])].label if str(o.get("id")) in SETTING else str(o.get("label") or o.get("op")),
            "prev": o.get("now"),
            "new": back(o),
        }
        for i, o in enumerate(ops)
    ]
    return seal(
        {
            "kind": "undo",
            "host": str(applied["host"]),
            "undo_of": str(applied["sha256"]),
            "undo_kind": str(applied["kind"]),
            "preview_only": False,
            "items": items,
            "dry_run": [f"restores {len(items)} item(s) changed by plan {str(applied['sha256'])[:8]}"],
            "ops": ops,
        },
        now,
    )


def _profile_name(name: str) -> str:
    if not re.fullmatch(r"(Brewfile|settings)[A-Za-z0-9._-]{0,80}", name) or ".." in name:
        raise DeployRefused("profile names are Brewfile.<name> or settings-<name>.toml")
    return name


check_profile_name = _profile_name

ALLOWED_OPS: dict[str, frozenset[str]] = {
    "brew-make": frozenset({"profile-write"}),
    "brew-diff": frozenset({"profile-write"}),
    "brew-install": frozenset({"brew-bundle-install"}),
    "brew-cleanup": frozenset({"brew-bundle-cleanup"}),
    "settings": frozenset({"setting-write", "zsh-write"}),
    "themes": frozenset({"theme-write"}),
    "undo": frozenset({"profile-restore", "file-restore", "setting-write", "brew-uninstall", "brew-install"}),
}


def check_ops(plan: Mapping[str, Any]) -> None:
    """Every step is one this plan kind may run, on a candidate key / safe path / valid name (before anything runs)."""
    allowed = ALLOWED_OPS.get(str(plan.get("kind")), frozenset())
    for op in plan.get("ops") or []:
        k = op.get("op")
        if k not in allowed:
            raise DeployRefused(f"step {k!r} is not allowed in a {plan.get('kind')} plan")
        if k == "setting-write":
            if op.get("id") not in SETTING:
                raise DeployRefused(f"{op.get('id')!r} is not a candidate setting")
            if plan.get("kind") != "undo" or op.get("value") is not None:
                check_value(SETTING[str(op["id"])], op.get("value"))
        elif k in ("profile-write", "profile-restore"):
            _profile_name(str(op.get("name")))
        elif k in ("file-restore", "theme-write"):
            safe_rel(str(op.get("target")))
        elif k == "zsh-write" and not NAME.match(str(op.get("name"))):
            raise DeployRefused("zsh fragment name refused")
        elif k in ("brew-install", "brew-uninstall") and not NAME.match(str(op.get("name"))):
            raise DeployRefused("package name refused")


def check_approval(plan: Mapping[str, Any], typed: str, acks: Iterable[str] = ()) -> None:
    """The phrase must equal this unchanged plan's phrase; a settings plan also needs every item acknowledged."""
    if (
        plan.get("schema") != PLAN_SCHEMA
        or plan_sha(plan) != plan.get("sha256")
        or phrase_for(plan) != plan.get("phrase")
    ):
        raise DeployRefused("plan changed since it was previewed: preview again")
    if plan.get("preview_only"):
        raise DeployRefused("preview only: live-fleet Deploy plans are never applied from here")
    if plan["kind"] == "settings" or plan.get("undo_kind") == "settings":
        missing = [i["id"] for i in plan["items"] if i["id"] not in set(acks)]
        if missing:
            raise DeployRefused(f"acknowledge every item first ({len(missing)} not acknowledged); nothing was written")
    if not typed or typed != plan.get("phrase"):
        raise DeployRefused("typed approval does not match the plan's phrase; nothing was changed")


# ---- journal -------------------------------------------------------------------------------------------------------
class DeployJournal:
    """The Deploy journal: one scrubbed JSON line per event (plan sha256, phrase, item ids, outcome), file ``0600`` in
    a ``0700`` folder. Previous bytes and values live in the undo store, never in the journal."""

    def __init__(self, folder: str | Path) -> None:
        self.folder = Path(folder)
        self.path = self.folder / JOURNAL_NAME

    def write(
        self, event: str, plan: Mapping[str, Any] | None = None, now: datetime | None = None, **extra: Any
    ) -> dict[str, Any]:
        entry: dict[str, Any] = {"ts": now_z(now), "event": event}
        if plan is not None:
            entry.update(
                {
                    "kind": plan.get("kind"),
                    "host": plan.get("host"),
                    "plan_sha256": plan.get("sha256"),
                    "phrase": plan.get("phrase"),
                    "items": [i["id"] for i in plan.get("items") or []][:60],
                }
            )
        entry.update({k: v for k, v in list(extra.items())[:8]})
        clean, found = scrub_obj(entry)
        if found or PRIVATE.search(canonical(clean)):
            clean = {"ts": entry["ts"], "event": event, "note": "entry withheld: secret-like or private content"}
        self.folder.mkdir(parents=True, exist_ok=True)
        os.chmod(self.folder, 0o700)
        fd = os.open(self.path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
        try:
            os.fchmod(fd, 0o600)
            os.write(fd, (canonical(clean) + "\n").encode())
        finally:
            os.close(fd)
        return dict(clean)

    def entries(self) -> list[dict[str, Any]]:
        if not self.path.exists():
            return []
        return [json.loads(ln) for ln in self.path.read_text(encoding="utf-8").splitlines() if ln.strip()]
