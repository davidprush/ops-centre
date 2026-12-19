"""The view model: one plain, JSON-ready dict built from the layout and a cache snapshot, then scrubbed.

Everything a person sees (and everything ``/api/state`` returns) comes from :func:`build_view`, and the whole dict
goes through ``ops_core.scrub.scrub_obj`` before it is rendered, so no secret-like value can reach HTML or JSON.
Times shown are ET. Minecraft shows a player **count** only; names are never read into the view.

Ops Centre 0.14.0 (ops-web 0.14.0): every Mac's status is worked out once (:func:`host_status`) and the card badge,
the Live system status row, the header count and Oversight all read that one record; swap uses ops_core.swaplimits
(one threshold source, one unit format, a 4 GB bar scale); Thunderbolt alerts come only from the link strip's own
state; BotMachine's key hint points to the ops-read installer; empty address rows are left out; the Library tile is
one fact per row; the Dirlume tile shows the Work SSD and the index age the collector reads.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

from ops_core.scrub import scrub_obj
from ops_core.swaplimits import STOP_MB, WARN_MB, bar_pct, fmt_mb
from ops_core.swaplimits import tone as swap_tone

from . import __version__
from .layout import Layout, Machine
from .models_card import models_view
from .relocation_card import relocation_view, replica_rows
from .state import LOCAL_NETWORK_HELP, LOCAL_NETWORK_TITLE, Snapshot, parse_time

ET = ZoneInfo("America/New_York")
ONLINE_STATES = ("ok", "undocked")
ALERT_FILTERS = ("all", "red", "warn")
DASH = "n/a"
MAX_ALERTS = 12
MAX_APPS = 6


def et_time(when: datetime | None) -> str:
    """``2:14 PM ET``."""
    if when is None:
        return "never"
    return when.astimezone(ET).strftime("%I:%M %p ET").lstrip("0")


def et_when(when: datetime | None, now: datetime | None) -> str:
    """0.13.7: ``2:14 PM ET`` for today (ET), ``Dec 2, 4:00 PM ET`` for another day."""
    if when is None or now is None:
        return et_time(when)
    return et_time(when) if when.astimezone(ET).date() == now.astimezone(ET).date() else et_stamp(when)


def et_stamp(when: datetime | None) -> str:
    """``Nov 27, 2:14 PM ET``."""
    if when is None:
        return "never"
    w = when.astimezone(ET)
    return f"{w.strftime('%b')} {w.day}, {et_time(w)}"


def uptime(seconds: Any) -> str:
    if not isinstance(seconds, (int, float)) or seconds < 0:
        return "n/a"
    s = int(seconds)
    d, h, m = s // 86400, (s % 86400) // 3600, (s % 3600) // 60
    if d:
        return f"up {d}d {h}h"
    return f"up {h}h {m}m" if h else f"up {m}m"


def age(seconds: Any) -> str:
    if not isinstance(seconds, (int, float)) or seconds < 0:
        return "n/a"
    s = int(seconds)
    if s < 120:
        return f"{s}s ago"
    if s < 7200:
        return f"{s // 60}m ago"
    if s < 172800:
        return f"{s // 3600}h ago"
    return f"{s // 86400}d ago"


SWAP_WARN_MB = WARN_MB  # 0.14.0: ops_core.swaplimits is the one source (amber 1 GB, red 4 GB)
SWAP_DOWN_MB = STOP_MB


def swap_label(mb: float) -> str:
    """0.14.0: the one swap format (``300 MB``, ``1.08 GB``)."""
    return fmt_mb(mb)


def _dict(v: Any) -> dict[str, Any]:
    return v if isinstance(v, dict) else {}


def _num(v: Any) -> float | None:
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def _pct_tone(pct: float) -> str:
    return "down" if pct >= 90 else "warn" if pct >= 70 else "mid"


def metrics(sample: dict[str, Any] | None) -> list[dict[str, Any]]:
    """CPU / RAM / swap / temp rows: label, bar width (0-100), value text and tone."""
    dash: dict[str, Any] = {"width": 0, "value": DASH, "tone": "none"}
    if not isinstance(sample, dict):  # 0.13.11: no Temp row without a reading (see TEMP_NOTE)
        return [{"label": k, **dash} for k in ("CPU", "RAM", "Swap")]
    rows: list[dict[str, Any]] = []
    cpu = _num(sample.get("cpu_pct"))
    rows.append({"label": "CPU", **(dash if cpu is None else {
        "width": round(min(100.0, max(0.0, cpu))), "value": f"{cpu:.0f}%", "tone": _pct_tone(cpu)})})
    ram = _dict(sample.get("ram"))
    used, total = _num(ram.get("used_mb")), _num(ram.get("total_mb"))
    if used is None or not total:
        rows.append({"label": "RAM", **dash})
    else:
        pct = 100.0 * used / total
        rows.append({"label": "RAM", "width": round(min(100.0, pct)), "value": f"{pct:.0f}%", "tone": _pct_tone(pct)})
    swap = _num(sample.get("swap_used_mb"))
    if swap is None:
        rows.append({"label": "Swap", **dash})
    else:
        # 0.14.0: the bar's full width is the 4 GB red line (1 GB of swap is a quarter bar, not a full one)
        rows.append({"label": "Swap", "width": bar_pct(swap), "value": fmt_mb(swap), "tone": swap_tone(swap)})
    temp = _dict(sample.get("temperature"))
    c = _num(temp.get("celsius", temp.get("c")))
    if c is None:  # 0.13.11: hidden (TEMP_NOTE says why) instead of a dash on every Mac
        pass
    else:
        rows.append({"label": "Temp", "width": round(min(100.0, max(0.0, c))), "value": f"{c:.0f}\u00b0C",
                     "tone": "down" if c >= 90 else "warn" if c >= 75 else "mid"})
    return rows


CONN_BADGES = {"hostkey-untrusted": ("Host key untrusted", "down"), "key-refused": ("Key not installed", "warn"),
               "no-dns": ("Name unresolved", "down"), "unreachable": ("Unreachable", "down"),
               "no-forced-command": ("Forced cmd not run", "down")}
KEY_HINT = ("ops-read key not installed on {name}. To fix: open SSHush \u203a Install on host \u203a {name}, paste the "
            "install block SSHush prepares into Terminal on {name}, then wait for the next check.")
# 0.14.0: BotMachine is never an SSHush Install on host target; its ops-read lines come from the ops-read installer
BOT_KEY_HINT = ("BotMachine did not accept the ops-read key. To fix: run the ops-read installer (paste "
                "block-ops-read-keydrop-r4.zsh through its wrapper on this Mac; ops-read-install-grokbot-r4.py then "
                "runs as grokbot on BotMachine), then wait for the next check. Not SSHush Install on host.")
BOT_KEY_TEXT = "ops-read key not accepted (install it with the ops-read installer, never SSHush Install on host)"


def key_hint(mid: str, name: str) -> str:
    return BOT_KEY_HINT if mid == "botmachine" else KEY_HINT.format(name=name)
TEMP_NOTE = ("Temp is hidden: macOS gives temperature sensors to root only, and ops-agent never runs as root, so "
             "no Mac reports one.")
# 0.13.11: the drive model carries one of four canonical states; the page shows its label (exact UI words)
DRIVE_LABELS = {"mounted-writable": "mounted", "mounted-readonly": "read-only", "not-mounted": "not mounted",
                "check-failed": "check failed"}
DRIVE_TITLES = {"mounted-writable": "in this Mac's mount table, writable (ops-agent, last sample)",
                "mounted-readonly": "in this Mac's mount table, read-only (ops-agent, last sample)",
                "not-mounted": ("not in this Mac's mount table at the last sample (ops-agent looks for a volume with "
                                "this name)"),
                "check-failed": ("ops-agent could not read this Mac's mount table at the last sample, so it cannot "
                                 "say whether the drive is mounted")}
NO_SAMPLE_TITLE = "no fresh sample from this Mac, so the drive could not be checked"
ODD_STATE_TITLE = "the agent sent a drive state this page does not know, so it could not be checked"


def badge(host: dict[str, Any] | None, snap: Snapshot) -> tuple[str, str]:
    """(label, tone) of a machine's health badge."""
    if snap.status == "offline" or host is None:
        return ("No data", "muted")
    state = str(host.get("state") or "unknown")
    apps = _dict(host.get("apps"))
    if state == "ok":
        if apps.get("down"):
            return ("App down", "down")
        if apps.get("warn") or apps.get("unknown"):
            return ("Warning", "warn")
        return ("Healthy", "ok")
    if state == "undocked":
        return ("Undocked", "warn")
    if state == "timeout":
        return ("Timeout", "down")
    if state in CONN_BADGES:  # S25: the honest reason a Mac cannot be read
        return CONN_BADGES[state]
    if state == "silent":
        return ("Down", "down")
    if host.get("reason") == "invalid-health":
        return ("Invalid reply", "warn")
    return ("Unknown", "warn")


def link_chip(m: Machine, host: dict[str, Any] | None, snap: Snapshot, tb_up: bool = False,
              tb_down: bool = False) -> tuple[str, str]:
    """(label, tone): ``ETHERNET`` for Ethernet machines, else the path. 0.13.11: a Mac whose Thunderbolt Bridge
    segment is up on the link strip (the samples' own bridge state) says ``Via TB`` too, so card and strip agree.
    0.14.0: a Mac that did not answer this check has no path (never the path of the attempt that failed)."""
    if m.link == "ethernet":
        return ("Ethernet", "lan")
    if host is not None and str(host.get("state") or "") not in ONLINE_STATES:
        return ("No path", "muted")
    endpoint = host.get("endpoint") if host and snap.status != "offline" else None
    if (endpoint == "thunderbolt" and not tb_down) or (tb_up and snap.status != "offline"):
        return ("Via TB", "tb")  # 0.14.1: a stale TB session never outvotes the Mac's own live "down"
    if endpoint == "thunderbolt":
        return ("Via Wi-Fi", "wifi")
    if endpoint == "wifi":
        return ("Via Wi-Fi", "wifi")
    if endpoint == "local":
        return ("Local", "lan")
    return ("No path", "muted")


def addresses(m: Machine, addr: dict[str, Any], sample: dict[str, Any] | None = None,
              seg_state: str = "") -> list[dict[str, str]]:
    """0.14.0: no row without a value (no lone dash); the TB row without an address says the link strip's state."""
    lan = addr.get("lan_address") or addr.get("local_name")
    rows = [{"label": "ETH" if m.link == "ethernet" else "LAN", "value": str(lan)}] if lan else []
    if m.link == "thunderbolt":
        # 0.13.11: the Mac's own sample (network.thunderbolt, the source of the link strip) first, then the map
        tbs = _dict(_dict(sample.get("network")).get("thunderbolt")) if isinstance(sample, dict) else {}
        tb = tbs.get("address") or addr.get("thunderbolt_address")
        link = seg_state or tb_state(sample)
        rows.append({"label": "TB", "value": str(tb) if tb and link != "down" else "link up" if link == "up" else
                     "link down" if link == "down" else "link not confirmed"})
    else:
        rows.append({"label": "LINK", "value": "Ethernet"})
    return rows


def tb_state(sample: dict[str, Any] | None) -> str:
    if not isinstance(sample, dict):
        return "unknown"
    net = _dict(sample.get("network"))
    tb = _dict(net.get("thunderbolt"))
    link = tb.get("link")
    return str(link) if link in ("up", "down") else "unknown"


def app_rows(health: dict[str, Any], host_id: str) -> list[dict[str, str]]:
    h = _dict(health.get(host_id))
    out: list[dict[str, str]] = []
    for p in h.get("apps", []) if isinstance(h.get("apps"), list) else []:
        if not isinstance(p, dict):
            continue
        status = p.get("status") if p.get("status") in ("ok", "warn", "down") else "unknown"
        if p.get("summary") == "invalid-health" and p.get("app") == "unknown":  # 0.14.0 (REVIEW R3)
            chk = p.get("checks") if isinstance(p.get("checks"), list) else []
            det = str(chk[0].get("detail") or "") if chk and isinstance(chk[0], dict) else ""
            out.append({"app": "health check " + ("timed out" if "timed out" in det else "reply not readable"),
                        "version": "", "status": "unknown", "summary": "", "fail": "1"})
            continue
        if p.get("summary") == "na" and p.get("status") == "ok":  # Stage 1: optional app stopped or not installed
            out.append({"app": str(p.get("app", "unknown"))[:40], "version": "n/a",
                        "status": "na", "summary": "n/a"})
            continue
        out.append({"app": str(p.get("app", "unknown"))[:40], "version": str(p.get("version") or "")[:20],
                    "status": str(status), "summary": str(p.get("summary") or "")[:60]})
    return out[:MAX_APPS]


def drive_rows(m: Machine, sample: dict[str, Any] | None) -> list[dict[str, str]]:
    """The 0.13.10 drive rows, kept as they were for the paused ops-tui (it imports this function and shows these
    words). The web page uses drive_states."""
    vols = _dict(sample.get("volumes")) if isinstance(sample, dict) else {}
    raw = sample.get("disks") if isinstance(sample, dict) else None
    disks: list[Any] = raw if isinstance(raw, list) else []
    free = {str(x.get("volume")): x.get("free_gb") for x in disks if isinstance(x, dict)}
    words = {"mounted-writable": "mounted", "mounted-readonly": "read-only", "absent": "absent"}
    rows = []
    for d in m.drives:
        state = words.get(str(vols.get(d.volume, "unknown")), "unknown")
        gb = free.get(d.volume.capitalize())
        known = isinstance(gb, (int, float)) and not isinstance(gb, bool)
        note = f"{gb:.0f} GB free" if state != "absent" and known else ""
        rows.append({"name": d.name, "state": state, "kind": d.kind, "free": note})
    return rows


def drive_states(m: Machine, sample: dict[str, Any] | None) -> list[dict[str, str]]:
    vols = _dict(sample.get("volumes")) if isinstance(sample, dict) else {}
    raw = sample.get("disks") if isinstance(sample, dict) else None
    disks: list[Any] = raw if isinstance(raw, list) else []
    free = {str(x.get("volume")): x.get("free_gb") for x in disks if isinstance(x, dict)}
    rows = []
    for d in m.drives:
        raw_state = vols.get(d.volume)
        if raw_state is None:
            state, why = "check-failed", NO_SAMPLE_TITLE  # no sample, or no state for the drive: not checked
        else:
            state = {"absent": "not-mounted"}.get(str(raw_state), str(raw_state))  # absent: ops-agent <= 0.11.2
            why = DRIVE_TITLES.get(state, ODD_STATE_TITLE)
            if state not in DRIVE_LABELS:
                state = "check-failed"
        gb = free.get(d.volume.capitalize())
        known = isinstance(gb, (int, float)) and not isinstance(gb, bool)
        note = f"{gb:.0f} GB free" if state in ("mounted-writable", "mounted-readonly") and known else ""
        rows.append({"name": d.name, "state": state, "label": DRIVE_LABELS[state], "kind": d.kind, "free": note,
                     "title": why})
    return rows


def link_segments(layout: Layout, samples: dict[str, dict[str, Any] | None], snap: Snapshot) -> list[dict[str, Any]]:
    """The real cabling as positioned segments (column centres in % of the card row)."""
    n = len(layout.machines)

    def centre(mid: str) -> float:
        return round((layout.index(mid) + 0.5) * 100.0 / n, 3)

    names = {m.id: m.name for m in layout.machines}
    segs: list[dict[str, Any]] = []
    for a, b in layout.thunderbolt:
        ends = [tb_state(samples.get(a)), tb_state(samples.get(b))]
        state = "unknown" if snap.status == "offline" or "unknown" in ends else "up" if ends == ["up", "up"] else "down"
        x1, x2 = sorted((centre(a), centre(b)))
        left, right = sorted((a, b), key=layout.index)
        segs.append({"kind": "tb", "from": left, "to": right, "x1": x1, "x2": x2, "state": state,
                     "label": f"TB \u00b7 {names[left]} \u2014 {names[right]}"})
    if layout.lan:
        xs = sorted(centre(x) for x in layout.lan)
        segs.append({"kind": "lan", "from": layout.lan[0], "to": layout.lan[-1], "x1": xs[0], "x2": xs[-1],
                     "state": "lan", "label": "Ethernet / LAN"})
    return segs


def bridge_note(layout: Layout, segs: list[dict[str, Any]], names: dict[str, str]) -> str:
    """0.13.1: two Macs with no cable of their own but a Thunderbolt Bridge hub in common (AirHub and AirClient through
    AlphaPro) are on one bridge network: the route is via the hub, Wi-Fi only when a segment is not confirmed."""
    state = {frozenset((str(s["from"]), str(s["to"]))): str(s["state"]) for s in segs if s["kind"] == "tb"}
    notes: list[str] = []
    for hub in (m.id for m in layout.machines):
        ends = sorted((p for p in layout.tb_peers(hub)), key=layout.index)
        for i, a in enumerate(ends):
            for b in ends[i + 1:]:
                if frozenset((a, b)) in state:
                    continue
                up = state.get(frozenset((hub, a))) == "up" and state.get(frozenset((hub, b))) == "up"
                pair = f"{names[a]} \u2014 {names[b]}"
                notes.append(f"{pair} via {names[hub]} (Thunderbolt Bridge)" if up else
                             f"{pair}: the Thunderbolt Bridge via {names[hub]} is not confirmed, "
                             "so that path uses Wi-Fi")
    return " \u00b7 ".join(notes)


def key_not_installed(a: dict[str, Any]) -> bool:
    """0.13.8: the ops-read key is not installed on that Mac (rule ``key-refused``). It is fixed with SSHush › Install
    on host (BotMachine: the ops-read installer), so the alert is amber (warn) like the card badge. A red level stored
    by an older collector, whose alert book never lowers a level, is shown amber too. Only an untrusted host key stays
    red."""
    return (a.get("rule") in ("key-refused", "conn-key-refused")
            or "ops-read key not installed" in str(a.get("text") or "")
            or "ops-read key not accepted" in str(a.get("text") or ""))


def alert_rows(snap: Snapshot, segs: list[dict[str, Any]], names: dict[str, str], now: datetime | None = None,
               observe: set[str] | frozenset[str] = frozenset(),
               status: dict[str, dict[str, Any]] | None = None) -> list[dict[str, Any]]:
    """0.13.7: an observe-only Mac's alerts are neutral (``muted``, tag ``Observe``), never red or warn; a time that
    is not today (ET) carries its date.

    0.14.0: one source of truth. A Thunderbolt alert from the collector is not shown (the OK / Link row below is the
    link strip's own state); a connection alert of a Mac that answered this check is not shown (an older collector's
    leftover); a swap alert is re-read against the one threshold source with the Mac's current swap (and dropped when
    it is under the amber line); BotMachine's key alert names the ops-read installer."""
    rows: list[dict[str, Any]] = []
    status = status or {}
    for a in snap.alerts:
        host = str(a.get("host") or "")
        rule = str(a.get("rule") or "")
        st = status.get(host) or {}
        text = str(a.get("text") or "")
        if rule == "link" or str(a.get("key") or "").startswith("link:"):
            continue
        if str(a.get("key") or "").startswith("conn:") and st.get("online"):
            continue
        if rule == "swap" and st:
            mb = st.get("swap_mb")
            if isinstance(mb, (int, float)):
                if mb < WARN_MB:
                    continue
                a = dict(a, level="red" if mb >= STOP_MB else "warn")
                text = (f"{host} swap {fmt_mb(mb)} (" + (f"red from {fmt_mb(STOP_MB)}" if mb >= STOP_MB else
                                                          f"amber from {fmt_mb(WARN_MB)}") + ")")
        if host == "botmachine" and key_not_installed(a):
            text = f"botmachine: {BOT_KEY_TEXT}"
        level = "red" if a.get("level") == "red" else "warn"
        if level == "red" and key_not_installed(a):  # 0.13.8: amber like the "Key not installed" badge
            level = "warn"
        if str(a.get("host") or "") in observe:
            level = "muted"
        last = parse_time(a.get("last_seen"))
        first = parse_time(a.get("first_seen"))
        if snap.updated_at is not None:  # 0.13.1: a check time can never be later than the cache's own update time
            last = min(last, snap.updated_at) if last is not None else None
        if first is not None and last is not None:
            first = min(first, last)
        tag = {"red": "Red", "warn": "Warn"}.get(level, "Observe")
        rows.append({"level": level, "tag": tag, "text": text[:160],
                     "host": names.get(host, host)[:32],
                     "when": f"{et_when(first, now)} \u00b7 last {et_when(last, now)}",
                     "acked": bool(a.get("acked"))})
    if snap.status != "offline":
        tb = [s for s in segs if s["kind"] == "tb"]
        up = [s for s in tb if s["state"] == "up"]
        if tb and len(up) == len(tb):
            rows.append({"level": "info", "tag": "OK", "text": "Thunderbolt Bridge links are up: "
                         + ", ".join(s["label"].removeprefix("TB \u00b7 ") for s in tb), "host": "fleet",
                         "when": f"Checked {et_time(snap.updated_at)}", "acked": False})
        elif tb:
            down = [s["label"].removeprefix("TB \u00b7 ") for s in tb if s["state"] != "up"]
            rows.append({"level": "info-warn", "tag": "Link", "text": "Thunderbolt Bridge not confirmed: "
                         + ", ".join(down) + " (traffic falls back to Wi-Fi)", "host": "fleet",
                         "when": f"Checked {et_time(snap.updated_at)}", "acked": False})
    return rows


def tiles_view(tiles: dict[str, Any], names: dict[str, str]) -> dict[str, list[dict[str, str]]]:
    """Library, Backups, Minecraft (count only) and Dirlume rows. Missing data -> one calm "no data yet" row."""
    none = [{"k": "Status", "v": "no data yet", "tone": "muted"}]

    def sect(key: str) -> dict[str, Any]:
        v = tiles.get(key)
        return v if isinstance(v, dict) else {}

    out: dict[str, list[dict[str, str]]] = {}
    lib = sect("library")
    rows: list[dict[str, str]] = []
    prim = lib.get("primary") if isinstance(lib.get("primary"), dict) else None
    if prim:  # 0.14.0: one fact per row, so nothing wraps unevenly
        rows.append({"k": "Primary", "v": names.get(str(prim.get("host")), str(prim.get("host", "?"))), "tone": ""})
        rows.append({"k": "Last change", "v": age(prim.get("age_s")), "tone": ""})
        if isinstance(prim.get("notes"), int):
            rows.append({"k": "Notes", "v": str(int(prim["notes"])), "tone": ""})
        rows.append({"k": "Checksum", "v": str(prim.get("checksum") or DASH)[:12], "tone": ""})
    for r in lib.get("replicas", []) if isinstance(lib.get("replicas"), list) else []:
        if isinstance(r, dict):
            rows.append({"k": f"Replica \u00b7 {names.get(str(r.get('host')), str(r.get('host', '?')))}",
                         "v": f"{age(r.get('age_s'))} \u00b7 {str(r.get('checksum') or DASH)[:12]}",
                         "tone": "warn" if r.get("match") is False else ""})
    out["library"] = rows[:7] or none
    bk = sect("backups")
    out["backups"] = backup_rows(bk) if bk else none
    mc = sect("minecraft")
    if mc:
        players = mc.get("players")
        count = len(players) if isinstance(players, list) else int(players) if isinstance(players, int) else None
        state = str(mc.get("state") or "unknown")[:12]
        out["minecraft"] = [
            {"k": "Server", "v": state, "tone": "ok" if state == "up" else "down" if state == "down" else "warn"},
            {"k": "Version", "v": str(mc.get("version") or "n/a")[:16], "tone": ""},
            {"k": "Players", "v": "n/a" if count is None else str(count), "tone": ""},
        ]
    else:
        out["minecraft"] = none
    dl = sect("dirlume")
    status_keys = ("state", "index_age_s", "pending", "plan_approved", "undo_journals", "work_ssd", "index")
    if dl and all(dl.get(k) in (None, "", "unknown") for k in status_keys):  # 0.13.7: no dashes without a reason
        out["dirlume"] = ([{"k": "Version", "v": str(dl["version"])[:16], "tone": ""}] if dl.get("version") else []) + [
            {"k": "Status", "v": "not reported", "tone": "muted"},
            {"k": "", "v": "Dirlume has not written a status file yet; only its installed version is known.",
             "tone": "muted", "note": "1"}]
    elif dl:
        approved = dl.get("plan_approved")
        out["dirlume"] = ([{"k": "Version", "v": str(dl["version"])[:16], "tone": ""}] if dl.get("version") else []) + [
            {"k": "State", "v": str(dl.get("state") or "unknown")[:16], "tone": "warn" if dl.get("state") == "paused"
             else ""},
            {"k": "Index", "v": age(dl.get("index_age_s")) if isinstance(dl.get("index_age_s"), (int, float))
             else "no index yet" if dl.get("index") == "none" else "not reported",
             "tone": "" if isinstance(dl.get("index_age_s"), (int, float)) else "muted"},
            # 0.14.1: a value Dirlume did not report says "not reported" (muted), never a lone dash
            {"k": "Pending plan items", "v": str(dl["pending"])[:8] if dl.get("pending") not in (None, "") else
             "not reported", "tone": "" if dl.get("pending") not in (None, "") else "muted"},
            {"k": "Plan hash approved", "v": "yes" if approved is True else "no" if approved is False else
             "not reported", "tone": "" if isinstance(approved, bool) else "muted"},
            {"k": "Undo journals", "v": str(dl["undo_journals"])[:8] if dl.get("undo_journals") not in (None, "")
             else "not reported", "tone": "" if dl.get("undo_journals") not in (None, "") else "muted"},
            {"k": "Work SSD", "v": str(dl.get("work_ssd"))[:32] if dl.get("work_ssd") else "not reported",
             "tone": ("ok" if str(dl.get("work_ssd")).startswith("mounted") else "warn") if dl.get("work_ssd")
             else "muted"},
        ]
    else:
        out["dirlume"] = none
    return out


BACKUP_NOTES = {
    "not mounted": "The backup disk is not mounted now, so the last snapshot cannot be read without mounting it "
                   "(this page never mounts anything).",
    "check failed": "The mount table could not be read, so the backup disk state is not known.",
    "no access": "Time Machine needs Full Disk Access for the collector to read the last snapshot.",
}


def backup_rows(bk: dict[str, Any]) -> list[dict[str, str]]:
    """0.13.11: the Backups tile says why there is no snapshot age (not mounted / check failed / no access)."""
    check = str(bk.get("check") or "")
    snap_age = bk.get("last_snapshot_age_s")
    src = str(bk.get("last_snapshot_source") or "")
    last = age(snap_age) if snap_age is not None else "not readable" if check in BACKUP_NOTES else age(None)
    rows = [{"k": "Last snapshot", "v": last + (" (TM settings)" if src == "prefs" and snap_age is not None else ""),
             "tone": "muted" if snap_age is None and check in BACKUP_NOTES else ""},
            {"k": "Check", "v": (check or "n/a")[:16],
             "tone": "ok" if check == "ok" else "warn" if check else ""},
            {"k": "Tool", "v": str(bk.get("tool") or "restic")[:16], "tone": ""}]
    if check in BACKUP_NOTES:
        rows.append({"k": "", "v": BACKUP_NOTES[check], "tone": "muted", "note": "1"})
    return rows


def with_replicas(tiles: dict[str, list[dict[str, str]]], reloc: dict[str, Any],
                  names: dict[str, str]) -> dict[str, list[dict[str, str]]]:
    """S14: the Library tile also lists replica status from ``relocation.json`` (added / removed, set aside)."""
    extra = replica_rows(reloc, names) if isinstance(reloc, dict) else []
    if extra:
        lib = [r for r in tiles.get("library", []) if r.get("v") != "no data yet"]
        tiles["library"] = (lib + extra)[:7]
    return tiles


def host_status(m: Machine, host: dict[str, Any] | None, snap: Snapshot) -> dict[str, Any]:
    """0.14.0: a Mac's status, worked out once from its one fleet.json entry. The card badge, the Live system status
    row, the header's "N of 5 online" and Oversight's "Online now" all read this record, so they cannot disagree."""
    state = str(host.get("state") or "unknown") if host else "offline"
    raw = host.get("sample") if host and state in ONLINE_STATES else None
    sample = raw if isinstance(raw, dict) else None
    observe = m.observe_only or bool(host and host.get("status") == "observe-only")
    label, tone = badge(host, snap)
    if observe and tone in ("warn", "down"):  # 0.13.7: observe-only (MediaServer) is never a red or amber alert
        tone = "muted"
    return {"state": state, "sample": sample, "observe": observe, "label": label if host else "offline",
            "badge": label, "tone": tone, "online": state in ONLINE_STATES,
            "uptime": uptime(sample.get("uptime_s")) if sample else "n/a",
            "swap_mb": _num(sample.get("swap_used_mb")) if sample else None}


def live_word(state: str) -> str:
    """0.14.1: the Live row's right-hand words for a Mac with no uptime (never a lone dash)."""
    return "reachable, key not pinned" if state == "hostkey-untrusted" else "no reading"


def fleet_count(online: int, total: int, status: dict[str, dict[str, Any]]) -> str:
    """0.14.1: the header's and Oversight's count. A Mac whose host key is not trusted answered, so it is not
    "offline": while one is, the count says "trusted", which is what the Live row and its card say."""
    if any(st["state"] == "hostkey-untrusted" for st in status.values()):
        return f"{online} of {total} trusted"
    return f"{online} of {total} online"


def build_view(layout: Layout, snap: Snapshot, now: datetime, alerts_filter: str = "all",
               plan: dict[str, str] | None = None, move: str = "", this_mac: str = "") -> dict[str, Any]:
    """The whole page as data, scrubbed (inputs are scrubbed before any truncation, and the result again)."""
    clean_in, _ = scrub_obj({"hosts": snap.hosts, "health": snap.health, "alerts": snap.alerts, "tiles": snap.tiles,
                             "addresses": snap.addresses, "models": snap.models,
                             "relocation": snap.relocation})
    snap = replace(snap, hosts=clean_in["hosts"], health=clean_in["health"], alerts=clean_in["alerts"],
                   tiles=clean_in["tiles"], addresses=clean_in["addresses"], models=clean_in["models"],
                   relocation=clean_in["relocation"])
    hosts = {str(h.get("id")): h for h in snap.hosts}
    names = {m.id: m.name for m in layout.machines}
    cards: list[dict[str, Any]] = []
    live: list[dict[str, Any]] = []
    status = {m.id: host_status(m, hosts.get(m.id) if snap.status != "offline" else None, snap)
              for m in layout.machines}  # 0.14.0: the one status record per Mac
    samples: dict[str, dict[str, Any] | None] = {mid: st["sample"] for mid, st in status.items()}
    online = sum(1 for st in status.values() if st["online"])
    segs = link_segments(layout, samples, snap)
    tb_up = {str(s[x]) for s in segs if s["kind"] == "tb" and s["state"] == "up" for x in ("from", "to")}
    pair_state = {frozenset((str(s["from"]), str(s["to"]))): str(s["state"]) for s in segs if s["kind"] == "tb"}
    seg_of: dict[str, str] = {}
    for s in segs:  # a Mac's TB row says its own segments' state: up when one is up, down when one is down
        if s["kind"] == "tb":
            for x in (str(s["from"]), str(s["to"])):
                cur = seg_of.get(x, "")
                seg_of[x] = "up" if "up" in (cur, s["state"]) else "down" if "down" in (cur, s["state"]) else "unknown"
    for m in layout.machines:
        host = hosts.get(m.id) if snap.status != "offline" else None
        st = status[m.id]
        state, sample, observe, label, tone = st["state"], st["sample"], st["observe"], st["badge"], st["tone"]
        chip, chip_tone = link_chip(m, host, snap, m.id in tb_up, tb_state(sample) == "down")
        endpoint = str(host.get("endpoint") or "") if host else ""
        chip_title = ("Thunderbolt Bridge up (the link strip's state from both Macs' samples)"
                      + ("; the collector's last poll went over Wi-Fi" if endpoint == "wifi" else "")
                      if m.id in tb_up and m.link == "thunderbolt" and snap.status != "offline" else "")
        up = st["uptime"]
        role_tone = "muted" if tone == "muted" else tone if tone in ("warn", "down") else "ok"
        cards.append({
            "id": m.id, "name": m.name, "glyph": m.glyph, "model": m.model, "badge": label, "tone": tone,
            "observe_only": observe, "link": chip, "link_tone": chip_tone, "link_title": chip_title, "state": state,
            "reason": (key_hint(m.id, m.name) if state == "key-refused"
                       else str(host.get("reason") or "")[:80] if host else ""),
            "addresses": addresses(m, snap.addresses.get(m.id, {}), sample,
                                   seg_of.get(m.id, "") if snap.status != "offline" else ""),
            # S25: a Mac in a connection state has no sample: no empty bars, the state and its reason say it all
            "metrics": [] if state in CONN_BADGES else metrics(sample), "uptime": up,
            "roles": [{"name": r.name, "class": r.cls, "glyph": r.glyph, "pinned": r.pinned, "tone": role_tone}
                      for r in m.roles],
            "drives": drive_states(m, sample), "apps": app_rows(snap.health, m.id) if snap.status != "offline" else [],
            "tb_peers": [names[p] for p in layout.tb_peers(m.id)],
            # 0.14.1 (item 13): the page's TB-to line drops a peer whose segment is DOWN (either Mac's live link);
            # tb_peers stays the cabling, so card and strip keep agreeing in the model
            "tb_live_peers": [names[p] for p in layout.tb_peers(m.id)
                              if pair_state.get(frozenset((m.id, p))) != "down"],
        })
        live.append({"id": m.id, "name": m.name, "tone": tone, "state": st["label"],
                     "uptime": up if up != DASH else live_word(state)})
    alerts = alert_rows(snap, segs, names, now, frozenset(c["id"] for c in cards if c["observe_only"]), status)
    link_note = bridge_note(layout, segs, names)
    counts = {"all": len(alerts), "red": sum(a["level"] == "red" for a in alerts),
              "warn": sum(a["level"] == "warn" for a in alerts)}
    filt = alerts_filter if alerts_filter in ALERT_FILTERS else "all"
    shown = [a for a in alerts if filt == "all" or a["level"] == filt][:MAX_ALERTS]
    banner = None
    if snap.mirror_blocked and snap.status in ("offline", "stale"):
        since = (f"Last known {et_stamp(snap.last_known)}." if snap.status == "offline"
                 else f"Last update {et_stamp(snap.updated_at)}; showing last-known values.")
        banner = {"kind": snap.status, "title": LOCAL_NETWORK_TITLE, "text": f"{LOCAL_NETWORK_HELP} {since}"}
    elif snap.status == "offline":
        banner = {"kind": "offline", "title": "Collector offline",
                  "text": f"Last known {et_stamp(snap.last_known)} \u00b7 {snap.reason} \u00b7 showing the layout "
                          "only; nothing is lost, and this page keeps checking."}
    elif snap.status == "stale":
        banner = {"kind": "stale", "title": "Collector stale",
                  "text": f"Last update {et_stamp(snap.updated_at)} \u00b7 {snap.reason} \u00b7 showing last-known "
                          "values; this page keeps checking."}
    total = len(layout.machines)
    count = fleet_count(online, total, status)
    view: dict[str, Any] = {
        "schema": "ops-web-view/1", "version": __version__, "read_only": True, "status": snap.status,
        "generated_et": et_stamp(now), "banner": banner,
        "header": {"kicker": "Operations Centre \u00b7 Live", "title": "Operations Centre",
                   "subtitle": "Fleet overview \u00b7 read-only", "fleet": f"Fleet \u00b7 {total} computers",
                   "online": count if snap.status != "offline" else f"n/a of {total} online",
                   "last_check": et_time(snap.updated_at) if snap.updated_at else "never"},
        "cards": cards, "links": segs, "link_note": link_note, "live": live,
        "temp_note": TEMP_NOTE if not any(m["label"] == "Temp" for c in cards for m in c["metrics"]) else "",
        "alerts": {"filter": filt, "counts": counts, "items": shown},
        "oversight": {"last_check": et_time(snap.updated_at) if snap.updated_at else "never",
                      "fleet_uptime": count,
                      "cadence": f"{snap.cadence_s:g} s" if snap.cadence_s else "n/a",
                      "mode": "Read-only"},
        "tiles": with_replicas(tiles_view(snap.tiles, names), snap.relocation, names),
        "models": models_view(snap.models, names, snap.status == "offline", plan or {}, this_mac),
        "relocation": relocation_view(snap.relocation, move, snap.status == "offline"),
    }
    clean, _ = scrub_obj(view)
    result: dict[str, Any] = clean
    return result
