"""S19 (0.10.0): the Grok Bot window (Spec 2.1 §5.12, §5.3; Brief S19).

A dedicated page (``/grokbot``, its refresh fragment ``/grokbot/partial``) that Ops.app opens as its own native window
and the Ops page links to from its header area. It shows what ``grokbot-status.json`` holds (weekly usage, reset in
ET, cap state, the bot roster with each task and last activity, this week's top bots, the current stage, recent Page
links and the file's age; an honest "unavailable" when the file is missing, unreadable or stale) and the GrokExchange
drop box (``to-bots/`` with the S18 ``research/`` folder for uploads, ``from-bots/`` for downloads).

Actions (``--grokbot-config``; POST only, loopback + CSRF like every other ops-web action):

* ``upload``: one file into ``to-bots/`` (at most 25 MB, refused from Content-Length before anything is copied; plain
  names only, never a date-first name, never a secret-looking name or body); files 0640 in 0750 folders;
* ``download``: one ``from-bots/`` file copied (0600) into a folder the user picks (default: the Downloads folder in the
  user's home; never the Desktop and never the Work drive);
* ``open``: launch the Grok Bot desktop app (``open -a``; an honest message when it is not installed);
* ``open-page``: open one of the status file's ``https://`` Page links in the default browser;
* ``wake``: one POST to the official routine webhook (200 = a run started). On by default, refused under the cap
  (``no new stages`` / ``hard stop`` / usage at or above a threshold / status unknown), skipped with words when the
  key is missing; the key comes from the Keychain and is never printed, logged, journaled or rendered;
* ``wake-setting``: turn wake off / on (a 0600 settings file).

Nothing here reads a Grok Bot session cookie, the desktop app's gateway, grok-bot-cli or any usage endpoint: usage
comes from the status file only. Names that carry a secret-looking string are shown redacted.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import threading
from collections import deque
from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from html import escape
from pathlib import Path
from typing import Any, BinaryIO

from ops_core.relocate import is_secret_path
from ops_core.scrub import scan, scrub, scrub_obj
from ops_core.status import ET, CapThresholds, GrokbotStatus, cap_verdict, exchange_root, load_status, when_et

from .actions import ActionError

MAX_UPLOAD = 25 * 1024 * 1024
MAX_LIST = 40
NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 ._()+-]{0,120}$")
DATE_FIRST = re.compile(r"^(?:\d{4}[-_. ]?\d{1,2}|\d{1,2}[-_. ]\d{1,2}[-_. ]\d{2,4}|\d{6,8}(?!\d))")
KEYCHAIN_SERVICE = "ops-centre-grokbot-webhook"
OPS = ("upload", "download", "open", "open-page", "wake", "wake-setting")
REDACTED = "[redacted name]"
# S19 web-view test (one, read-only, Nov 29 4:41 PM ET): Grok Bot has no official web chat; its nearest official
# browser surface (X Chat) redirected Ops.app's web view to a sign-in page, so the result is "not clean".
WEBVIEW_NOTE = ("Web-view test (S19): not clean. Grok Bot web chat needs a sign-in inside Ops.app, "
                "so this window keeps the status, drop box, open buttons and wake.")
DASH = "\u2014"
OPEN_BIN = "/usr/bin/open"
BLOCKED_DEST = (str(Path("/Volumes") / "Work"),)  # the Work drive
SEL = ' aria-selected="true"'
CUR = ' aria-current="true"'

Poster = Callable[[str, bytes, Mapping[str, str], float], tuple[int, bytes]]
Runner = Callable[..., "subprocess.CompletedProcess[str]"]


def e(v: Any) -> str:
    return escape(str(v), quote=True)


def name_problem(name: str) -> str:
    """Why a drop-box file name is refused (empty when it is fine)."""
    if not NAME_RE.match(name) or name.startswith(".") or ".." in name:
        return "plain file names only (letters, digits, space . _ ( ) + -)"
    if DATE_FIRST.match(name):
        return "no date-first names (put the date after the subject)"
    if scan(name) or is_secret_path(name):
        return "that name looks like a secret; it is never copied"
    return ""


def shown(name: str) -> str:
    """A listed name as it may appear on screen: redacted when it carries a secret-looking string."""
    return REDACTED if scan(name) or is_secret_path(name) else name[:120]


def _size(n: int) -> str:
    for unit, div in (("MB", 1024 * 1024), ("KB", 1024)):
        if n >= div:
            return f"{n / div:.1f} {unit}"
    return f"{n} B"


def _http_post(url: str, body: bytes, headers: Mapping[str, str], timeout: float) -> tuple[int, bytes]:
    import urllib.error
    import urllib.request

    req = urllib.request.Request(url, data=body, headers=dict(headers), method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310 - URL checked by webhook_url_ok
            return int(resp.status), b""
    except urllib.error.HTTPError as exc:
        return int(exc.code), b""


class GrokbotBackend:
    """The Grok Bot window's data and actions. Paths come from one JSON config (every path test-overridable)."""

    def __init__(self, config: str | Path, clock: Callable[[], datetime] | None = None,
                 key: Callable[[], str | None] | None = None, post: Poster | None = None,
                 run: Runner | None = None) -> None:
        try:
            cfg = json.loads(Path(config).read_text(encoding="utf-8"))
            if not isinstance(cfg, dict):
                raise ValueError("not a JSON object")
            self.thresholds = CapThresholds.from_any(cfg.get("thresholds")) if cfg.get("thresholds") else None
            self.root = exchange_root(cfg.get("exchange_root"))
        except (OSError, ValueError, TypeError) as exc:
            raise ActionError(f"grokbot config refused: {exc}") from exc
        self.cfg: dict[str, Any] = cfg
        self.clock = clock or (lambda: datetime.now(UTC))
        base = Path.home() / ".config" / "ops-centre" / "grokbot"
        self.status_file = Path(cfg.get("status_file") or self.root / "grokbot-status.json")
        self.settings_file = Path(cfg.get("settings_file") or base / "settings.json")
        self.journal_dir = Path(cfg.get("journal") or base / "journal")
        self.download_dir = str(cfg.get("download_dir") or Path.home() / "Downloads")
        self.open_bin = str(cfg.get("open_bin") or OPEN_BIN)
        self.app_name = str(cfg.get("app_name") or "Grok Bot")
        self.key = key
        self.post = post
        self.run = run or subprocess.run
        self.last: deque[str] = deque(maxlen=4)
        self._lock = threading.Lock()

    # ---- observe ---------------------------------------------------------------------------------------------------
    def status(self) -> GrokbotStatus:
        return load_status(self.status_file, self.clock(), self.thresholds)

    def wake_on(self) -> bool:
        try:
            doc = json.loads(self.settings_file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            doc = {}
        v = doc.get("wake") if isinstance(doc, dict) else None
        return bool(self.cfg.get("wake", True)) if not isinstance(v, bool) else v

    def box(self, side: str) -> Path:
        return self.root / ("to-bots" if side == "to" else "from-bots")

    def listing(self, side: str) -> list[dict[str, Any]]:
        """Files in ``to-bots/`` or ``from-bots/`` and one folder level below (the S18 ``research/`` folders)."""
        top = self.box(side)
        out: list[dict[str, Any]] = []
        try:
            entries = sorted(top.iterdir(), key=lambda p: p.name)
        except OSError:
            return out
        for p in entries:
            if p.name.startswith(".") or p.is_symlink():
                continue
            kids = [p] if p.is_file() else sorted(c for c in p.iterdir() if c.is_file() and not c.is_symlink()
                                                  and not c.name.startswith(".")) if p.is_dir() else []
            if p.is_dir() and not kids:
                out.append({"rel": p.name + "/", "name": shown(p.name) + "/", "size": "", "when": "", "dir": True})
            for f in kids:
                rel = f.relative_to(top).as_posix()
                st = f.stat()
                out.append({"rel": rel if shown(f.name) != REDACTED else "",
                            "name": "/".join(shown(x) for x in rel.split("/")), "size": _size(st.st_size),
                            "when": datetime.fromtimestamp(st.st_mtime, UTC).astimezone(ET).strftime(
                                "%b %-d, %-I:%M %p ET"), "dir": False})
            if len(out) >= MAX_LIST:
                break
        return out[:MAX_LIST]

    # ---- journal ---------------------------------------------------------------------------------------------------
    def note(self, action: str, words: str, ok: bool) -> str:
        clean, _ = scrub(words)
        line = clean[:200]
        self.last.appendleft(f"{self.clock().astimezone(ET).strftime('%-I:%M %p ET')} · {line}")
        rec, _ = scrub_obj({"at": self.clock().astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"), "action": action,
                            "ok": ok, "words": line})
        try:
            self.journal_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
            path = self.journal_dir / "grokbot.jsonl"
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
            with os.fdopen(fd, "a", encoding="utf-8") as fh:
                fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
        except OSError:
            pass
        return line

    def _done(self, action: str, words: str, ok: bool = True) -> dict[str, Any]:
        return {"ok": ok, "action": action, "result": self.note(action, words, ok)}

    # ---- drop box --------------------------------------------------------------------------------------------------
    def _mkdirs(self, d: Path) -> None:
        for p in (self.root, d):
            if not p.exists():
                p.mkdir(mode=0o750, parents=True)
                os.chmod(p, 0o750)

    def check_upload(self, name: str, length: int) -> str:
        """The refusal for an upload, decided from its name and Content-Length before any byte is read."""
        if length < 0:
            return "refused: no Content-Length"
        if length > MAX_UPLOAD:
            return f"refused before copy: {_size(length)} is over the 25 MB limit"
        why = name_problem(name)
        return f"refused: {why}" if why else ""

    def upload(self, name: str, src: BinaryIO, length: int) -> dict[str, Any]:
        why = self.check_upload(name, length)
        if why:
            return self._done("upload", why, False)
        dest_dir = self.box("to")
        self._mkdirs(dest_dir)
        dest = dest_dir / name
        if dest.exists():
            return self._done("upload", f"refused: to-bots/{name} already exists", False)
        tmp = dest_dir / f".{name}.part"
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o640)
        left, head = length, b""
        try:
            with os.fdopen(fd, "wb") as fh:
                while left > 0:
                    chunk = src.read(min(left, 1024 * 1024))
                    if not chunk:
                        break
                    if len(head) < 65536:
                        head += chunk[: 65536 - len(head)]
                    fh.write(chunk)
                    left -= len(chunk)
            if left:
                raise ValueError("short upload")
            if scan(head.decode("utf-8", "replace")):
                raise PermissionError("secret")
            os.chmod(tmp, 0o640)
            os.replace(tmp, dest)
        except PermissionError:
            tmp.unlink(missing_ok=True)
            return self._done("upload", "refused: the file body looks like it holds a secret; nothing was kept", False)
        except (OSError, ValueError):
            tmp.unlink(missing_ok=True)
            return self._done("upload", "failed: the upload was cut short; nothing was kept", False)
        return self._done("upload", f"uploaded to-bots/{name} ({_size(length)})")

    def dest_problem(self, dest: str) -> str:
        if not dest:
            return "choose a folder"
        p = Path(os.path.expanduser(dest))
        if not p.is_absolute():
            return "the folder must be an absolute path"
        try:
            real = p.resolve()
        except OSError:
            return "that folder cannot be read"
        desk = (Path.home() / "Desktop").resolve()
        if real == desk or desk in real.parents or "Desktop" in p.parts:
            return "not the Desktop: choose another folder"
        if any(str(real) == b or str(real).startswith(b + "/") or str(p).startswith(b) for b in BLOCKED_DEST):
            return "not the Work drive: choose another folder"
        if not real.is_dir():
            return "that folder does not exist"
        return ""

    def download(self, rel: str, dest: str) -> dict[str, Any]:
        parts = [x for x in rel.split("/") if x]
        if not parts or len(parts) > 2 or any(x in (".", "..") or x.startswith(".") for x in parts):
            return self._done("download", "refused: pick a listed from-bots file", False)
        top = self.box("from")
        src = top.joinpath(*parts)
        if shown(src.name) == REDACTED:
            return self._done("download", "refused: that file name looks like a secret", False)
        if not src.is_file() or src.is_symlink() or top.resolve() not in src.resolve().parents:
            return self._done("download", "refused: no such from-bots file", False)
        why = self.dest_problem(dest)
        if why:
            return self._done("download", f"refused: {why}", False)
        out = Path(os.path.expanduser(dest)).resolve() / src.name
        if out.exists():
            return self._done("download", f"refused: {src.name} is already in that folder", False)
        shutil.copyfile(src, out)
        os.chmod(out, 0o600)
        return self._done("download", f"saved from-bots/{'/'.join(parts)} to the chosen folder")

    # ---- open ------------------------------------------------------------------------------------------------------
    def _open(self, args: list[str]) -> int:
        try:
            cp = self.run([self.open_bin, *args], capture_output=True, text=True, timeout=15, check=False)
        except (OSError, subprocess.TimeoutExpired):
            return 127
        return int(cp.returncode)

    def open_app(self) -> dict[str, Any]:
        if self._open(["-Ra", self.app_name]) != 0:
            return self._done("open", f"the {self.app_name} desktop app is not installed on this Mac", False)
        if self._open(["-a", self.app_name]) != 0:
            return self._done("open", f"{self.app_name} did not open", False)
        return self._done("open", f"opened {self.app_name}")

    def open_page(self, index: Any) -> dict[str, Any]:
        pages = self.status().pages
        i = index if isinstance(index, int) and not isinstance(index, bool) else -1
        if not 0 <= i < len(pages):
            return self._done("open-page", "refused: no such Page link", False)
        url = pages[i]["url"]
        if self._open([url]) != 0:
            return self._done("open-page", "the default browser did not open the Page", False)
        return self._done("open-page", f"opened Page: {pages[i]['title']}")

    # ---- wake ------------------------------------------------------------------------------------------------------
    def wake_verdict(self) -> tuple[bool, str]:
        if not self.wake_on():
            return False, "wake is off"
        if not str(self.cfg.get("webhook_url") or ""):
            return False, "no webhook configured"
        return cap_verdict(self.status(), self.thresholds)

    def set_wake(self, on: bool) -> dict[str, Any]:
        self.settings_file.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        tmp = self.settings_file.with_suffix(".tmp")
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump({"wake": bool(on)}, fh)
        os.replace(tmp, self.settings_file)
        return self._done("wake-setting", f"wake turned {'on' if on else 'off'}")

    def wake(self) -> dict[str, Any]:
        from ops_agent.research import keychain_key, webhook_url_ok
        from ops_core.research import ResearchRefused

        if not self.wake_on():
            return self._done("wake", "not sent: wake is off", False)
        ok, why = cap_verdict(self.status(), self.thresholds)
        if not ok:
            return self._done("wake", f"not sent: {why}", False)
        try:
            url = webhook_url_ok(str(self.cfg.get("webhook_url") or ""))
        except ResearchRefused as exc:
            return self._done("wake", f"not sent: {exc}", False)
        secret = (self.key or (lambda: keychain_key(str(self.cfg.get("keychain_service") or KEYCHAIN_SERVICE))))()
        if not secret:
            return self._done("wake", "not sent: no webhook key in the Keychain", False)
        body = json.dumps({"event": "wake", "source": "ops-centre-grokbot-window"}).encode()
        try:
            code, _ = (self.post or _http_post)(url, body, {"Content-Type": "application/json",
                                                            "Authorization": f"Bearer {secret}"}, 15.0)
        except (OSError, ValueError):
            return self._done("wake", "failed: the webhook did not answer", False)
        finally:
            secret = ""
        if code == 200:
            return self._done("wake", "woken: HTTP 200 (a run started; it has not finished)")
        return self._done("wake", f"failed: the webhook answered HTTP {code}", False)

    def act(self, op: str, req: Mapping[str, Any]) -> dict[str, Any]:
        with self._lock:
            if op == "download":
                return self.download(str(req.get("file") or "")[:300], str(req.get("dest") or "")[:300])
            if op == "open":
                return self.open_app()
            if op == "open-page":
                return self.open_page(req.get("i"))
            if op == "wake":
                return self.wake()
            if op == "wake-setting":
                return self.set_wake(bool(req.get("on")))
        raise ActionError(f"no such Grok Bot action {op!r}")


# ---- view ----------------------------------------------------------------------------------------------------------
def grokbot_view(b: GrokbotBackend | None, selected: str = "") -> dict[str, Any]:
    if b is None:
        return {"enabled": False}
    s = b.status()
    ok, why = b.wake_verdict()
    th = b.thresholds or s.thresholds
    v: dict[str, Any] = {
        "enabled": True, "available": s.available, "reason": s.reason, "age": s.age_text(), "stale": s.stale,
        "usage": s.usage_pct, "reset": s.reset_et, "cap": s.cap_state, "stage": s.stage,
        "thresholds": f"{th.no_new_stages:g}% / {th.hard_stop:g}%",
        "bots": [{"name": x["name"], "task": x["task"], "when": when_et(x["last_activity"]),
                  "selected": x["name"] == selected} for x in s.bots],
        "top": list(s.top_bots), "pages": [{"i": i, "title": p["title"]} for i, p in enumerate(s.pages)],
        "wake_on": b.wake_on(), "wake_ok": ok, "wake_why": why,
        "to": b.listing("to"), "from": b.listing("from"), "dest": b.download_dir, "last": list(b.last),
        "selected": selected[:40]}
    clean, _ = scrub_obj(v)
    return dict(clean)


def _usage(v: Mapping[str, Any]) -> str:
    if not v["available"]:
        return (f'<div class="gstats"><div class="gst"><span class="k">Weekly usage</span><span class="v">{DASH}</span>'
                f'</div><div class="gst wide"><span class="k">Status file</span><span class="v warn">'
                f'{e(v["reason"])} · {e(v["age"])}</span></div></div>')
    tone = {"OK": "ok", "no new stages": "warn", "hard stop": "down"}.get(v["cap"], "warn")
    age = f'{e(v["age"])}{" · stale" if v["stale"] else ""}'
    return ('<div class="gstats">'
            f'<div class="gst"><span class="k">Weekly usage</span><span class="v big">{v["usage"]:g}%</span></div>'
            f'<div class="gst"><span class="k">Resets</span><span class="v">{e(v["reset"])}</span></div>'
            f'<div class="gst"><span class="k">Cap state</span><span class="v {tone}">{e(v["cap"])}</span>'
            f'<span class="n">thresholds {e(v["thresholds"])}</span></div>'
            f'<div class="gst"><span class="k">Status file</span><span class="v{" warn" if v["stale"] else ""}">{age}'
            '</span></div></div>')


def _roster(v: Mapping[str, Any]) -> str:
    rows = "".join(f'<tr class="grow" data-gb="{e(x["name"])}" tabindex="0"'
                   f'{SEL if x["selected"] else ""}><td>{e(x["name"])}</td>'
                   f'<td>{e(x["task"] or DASH)}</td><td>{e(x["when"] or DASH)}</td></tr>' for x in v.get("bots") or [])
    if not rows:
        rows = f'<tr><td colspan="3" class="muted">No roster in the status file {DASH} unavailable</td></tr>'
    top = " · ".join(f'{e(t["name"])} {e(t["pct"])}' for t in v.get("top") or []) or DASH
    pages = "".join(f'<li><button class="act gact" data-gact="open-page" data-i="{int(p["i"])}">{e(p["title"])}'
                    '</button></li>' for p in v.get("pages") or []) or f'<li class="muted">{DASH}</li>'
    return ('<section class="gpanel" aria-label="Bots"><h2>Bots</h2><table class="kx gx"><thead><tr><th>Bot</th>'
            f'<th>Task</th><th>Last activity</th></tr></thead><tbody>{rows}</tbody></table>'
            f'<div class="gline"><span class="k">Top bots this week</span> {top}</div>'
            f'<div class="gline"><span class="k">Current stage</span> {e(v.get("stage") or DASH)}</div>'
            f'<div class="gline"><span class="k">Recent Pages</span></div><ul class="gpages">{pages}</ul></section>')


def _actions(v: Mapping[str, Any]) -> str:
    wake_dis = "" if v["wake_ok"] else " disabled"
    why = "ready: " + v["wake_why"] if v["wake_ok"] else "wake refused: " + v["wake_why"]
    last = "".join(f"<li>{e(x)}</li>" for x in v.get("last") or [])
    return ('<section class="gpanel" aria-label="Actions"><h2>Actions</h2><div class="gacts">'
            '<button class="act primary gact" data-gact="open">Open Grok Bot</button>'
            f'<button class="act gact" data-gact="wake"{wake_dis}>Wake</button>'
            f'<button class="act gact" data-gact="wake-setting" data-on="{"0" if v["wake_on"] else "1"}">'
            f'Wake: {"on" if v["wake_on"] else "off"}</button></div>'
            f'<p class="knote gwhy{"" if v["wake_ok"] else " warn"}">{e(why)}</p>'
            f'<ul class="glast" role="status" aria-live="polite">{last}</ul></section>')


def _files(rows: list[dict[str, Any]], save: bool) -> str:
    out = []
    for r in rows:
        btn = (f'<button class="act gact" data-gact="download" data-f="{e(r["rel"])}">Save</button>'
               if save and r["rel"] and not r["dir"] else "")
        out.append(f'<li><span class="gname">{e(r["name"])}</span><span class="gmeta">{e(r["size"])} '
                   f'{e(r["when"])}</span>{btn}</li>')
    return "".join(out) or '<li class="muted">empty</li>'


def _dropbox(v: Mapping[str, Any]) -> str:
    return ('<section class="gpanel gbox" aria-label="Drop box"><h2>Drop box</h2><div class="gcols"><div>'
            '<h3>To bots (upload)</h3><div class="gdrop" tabindex="0" role="button" aria-label="Upload a file to '
            'to-bots: drop it here, or press Enter to choose">Drop a file here or press Enter to choose · 25 MB max'
            ' · no date-first names</div><input type="file" id="gfile" hidden>'
            f'<ul class="gfiles">{_files(v["to"], False)}</ul></div><div><h3>From bots (download)</h3>'
            '<label class="knote" for="gdest">Save to folder</label>'
            f'<input id="gdest" class="kfld" value="{e(v["dest"])}"'
            ' aria-label="Save to folder (not the Desktop)">'
            f'<ul class="gfiles">{_files(v["from"], True)}</ul></div></div></section>')


def window_body(v: Mapping[str, Any], theme: str) -> str:
    from . import __version__, render

    links = "".join(f'<a href="?theme={t}" data-theme-set="{t}"{CUR if t == theme else ""}>'
                    f'{e(n)}</a>' for t, n in render.theme_links(theme))
    head = ('<header class="top"><div><div class="kicker"><span class="live-dot ok"></span>Operations Centre</div>'
            f'<h1>Grok Bot</h1><p class="sub">usage, bots and the drop box · ops-web {e(__version__)} · times in ET'
            f'</p></div><div class="header-right"><nav class="theme-toggle" aria-label="Theme">{links}</nav></div>'
            '</header>')
    if not v.get("enabled"):
        return head + ('<section class="gpanel"><p class="knote">The Grok Bot window is off: start ops-web with '
                       f'--grokbot-config.</p></section><p class="knote gweb">{e(WEBVIEW_NOTE)}</p>')
    return (head + _usage(v) + '<div class="ggrid">' + _roster(v) + _actions(v) + "</div>" + _dropbox(v)
            + f'<p class="knote gweb">{e(WEBVIEW_NOTE)}</p>')


def window_page(v: Mapping[str, Any], theme: str, csrf: str) -> str:
    from .render import REFRESH_MS, THEME_IDS

    theme = theme if theme in THEME_IDS else "huddy"
    meta = f'<meta name="ops-csrf" content="{e(csrf)}">' if csrf else ""
    return ('<!DOCTYPE html>\n'
            f'<html lang="en" data-theme="{theme}" data-refresh-ms="{REFRESH_MS}" data-partial="/grokbot/partial">'
            f'<head><meta charset="utf-8">{meta}<meta name="viewport" content="width=device-width, initial-scale=1">'
            '<meta name="color-scheme" content="dark"><title>Grok Bot \u00b7 Ops Centre</title>'
            '<link rel="stylesheet" href="/static/ops.css"><script src="/static/boot.js"></script>'
            '<script src="/static/grokbot.js" defer></script></head>'
            '<body class="gwin"><div class="canvas"><div class="unreachable" role="status"><span class="tag">ops-web '
            'not answering</span><span>Showing the last view. Retrying every 10 s.</span></div>'
            f'<div class="frame"><div id="ops-root">{window_body(v, theme)}</div></div></div></body></html>\n')
