"""The ``ops`` TUI: Fleet, Detail, Settings and a Library stub, in HUDdy (default) or GitHub Dark.

Frame as NuzeHub TUI 0.2.3 / Template 1.1: menu bar (F10 opens a see-through menu), tabs, round borders, the
``◆◇■□`` glyphs (ASCII ``* + x .``), a one-line activity strip and a status bar with a THEME chip and the last
refresh time in ET. One 10-second refresh timer while live (it also tells the collector a window is open); no
animation. Read-only: Move / Launch / Deploy keys only explain that actions arrive in a later stage.
"""

from __future__ import annotations

import os
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, ClassVar

from rich.text import Text
from textual.app import App, ComposeResult
from textual.binding import Binding, BindingType
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.events import Click
from textual.screen import ModalScreen
from textual.widgets import ContentSwitcher, DataTable, OptionList, Static
from textual.widgets.option_list import Option

import huddy_theme as ht
from huddy_theme.terminal import colour_env
from ops_core.timefmt import et_label, iso_z, parse_iso_z

from . import __version__
from . import data as fleetdata

ON, OFF, SQUARE, EMPTY = "◆", "◇", "■", "□"
ASCII = {ON: "*", OFF: "+", SQUARE: "x", EMPTY: ".", "·": "|", "—": "-", "↑↓": "up/dn", "▲": "!", "→": "->"}
TABS = ("fleet", "detail", "settings", "library")
FALLBACK_SYSTEMS = ("256", "standard")
ANSI16_SYSTEMS = ("standard", "windows")  # 0.13.6: 16-colour terminals get their own bar colours (below)
ANSI16_BAR, ANSI16_LABEL = "#0000aa", "#aaaaaa"  # ANSI blue bar, ANSI white labels: 5.72:1 (was 3.21:1)
RESERVED = {"m": "Move", "L": "Launch", "D": "Deploy"}
HONEST = {  # S30: what the TUI does for each reserved key (no moves or deploys from the TUI)
    "m": "Move: drag the role in Ops.app (plan, typed phrase); the TUI never moves roles. Nothing was changed.",
    "D": "Deploy: use Ops.app's Deploy card (dry-run, acks, typed phrase) or 'ops-agent deploy --local'. "
         "Nothing was changed.",
}


def _spawn(argv: list[str]) -> None:
    import subprocess

    subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                     start_new_session=True)
STATE_LABEL = {"ok": "UP", "undocked": "UNDOCKED", "timeout": "TIMEOUT", "unknown": "UNKNOWN", "invalid": "INVALID",
               "silent": "SILENT",
               "unreachable": "NO LINK", "hostkey-untrusted": "HOST KEY", "key-refused": "KEY REFUSED",
               "no-dns": "NO DNS", "no-forced-command": "NO AGENT"}
REFRESH_S = 10.0


def ascii_text(text: str) -> str:
    for k, v in ASCII.items():
        text = text.replace(k, v)
    return text


def wants_ascii(encoding: str | None) -> bool:
    return "utf" not in (encoding or "").lower().replace("-", "")


def _when(iso: str | None) -> str:
    try:
        return et_label(parse_iso_z(iso)) if iso else "never"
    except ValueError:
        return "never"


class MenuItem(Static):
    def __init__(self, label: str, action: str, **kwargs: Any) -> None:
        classes = " ".join(["menu", str(kwargs.pop("classes", ""))]).strip()
        super().__init__(label, classes=classes, **kwargs)
        self.action = action

    async def on_click(self, event: Click) -> None:
        event.stop()
        await self.app.run_action(self.action)


class PickMenu(ModalScreen[str | None]):
    """A see-through menu: an opaque box of options over the visible screen."""

    BINDINGS: ClassVar[list[BindingType]] = [Binding("escape", "close", "Close"), Binding("f10", "close", show=False)]

    def __init__(self, title: str, options: list[tuple[str, str]], current: str | None, box_id: str,
                 ascii_mode: bool) -> None:
        super().__init__()
        self.title_text, self.options, self.current, self.box_id, self.ascii_mode = (
            title, options, current, box_id, ascii_mode)

    def _t(self, text: str) -> str:
        return ascii_text(text) if self.ascii_mode else text

    def compose(self) -> ComposeResult:
        opts = [Option(self._t(label), id=oid) for oid, label in self.options]
        box = Vertical(OptionList(*opts, classes="menu-options"), id=self.box_id, classes="menu-box")
        box.border_title = self._t(f"{SQUARE} {self.title_text}")
        yield box

    def on_mount(self) -> None:
        ol = self.query_one(OptionList)
        ids = [oid for oid, _ in self.options]
        ol.highlighted = ids.index(self.current) if self.current in ids else 0
        ol.focus()

    def on_option_list_option_selected(self, event: OptionList.OptionSelected) -> None:
        event.stop()
        self.dismiss(event.option.id)

    def on_click(self, event: Click) -> None:
        if event.widget is self:
            self.dismiss(None)

    def action_close(self) -> None:
        self.dismiss(None)


class AlertsDialog(ModalScreen[set[str]]):
    """Alerts with ET times. ``enter`` acknowledges the highlighted one, ``A`` all of them, ``esc`` closes."""

    BINDINGS: ClassVar[list[BindingType]] = [Binding("escape", "close", "Close"), Binding("a", "close", show=False),
                                             Binding("A", "ack_all", "Ack all")]

    def __init__(self, alerts: list[dict[str, Any]], ascii_mode: bool) -> None:
        super().__init__()
        self.alerts = alerts
        self.ascii_mode = ascii_mode
        self.acked: set[str] = set()

    def _line(self, a: dict[str, Any]) -> str:
        mark = "▲" if a.get("level") == "red" else OFF
        done = " · acked" if a.get("acked") or a.get("key") in self.acked else ""
        text = f"{mark} {a.get('first_seen_et', '')}  {a.get('text', '')}{done}"
        return ascii_text(text) if self.ascii_mode else text

    def compose(self) -> ComposeResult:
        if self.alerts:
            body: Any = OptionList(*[Option(self._line(a), id=str(a["key"])) for a in self.alerts],
                                   id="alert-options", classes="menu-options")
        else:
            body = Static("no active alerts", id="alert-empty")
        box = Vertical(body, Static("enter ack · A ack all · esc close", id="alert-hint"), id="alerts-box",
                       classes="menu-box")
        box.border_title = ascii_text(f"{SQUARE} ALERTS") if self.ascii_mode else f"{SQUARE} ALERTS"
        yield box

    def on_option_list_option_selected(self, event: OptionList.OptionSelected) -> None:
        event.stop()
        if event.option.id:
            self.acked.add(event.option.id)
            self._redraw()

    def _redraw(self) -> None:
        ol = self.query_one(OptionList)
        keep = ol.highlighted
        ol.clear_options()
        ol.add_options([Option(self._line(a), id=str(a["key"])) for a in self.alerts])
        ol.highlighted = keep

    def action_ack_all(self) -> None:
        self.acked |= {str(a["key"]) for a in self.alerts}
        if self.alerts:
            self._redraw()

    def on_click(self, event: Click) -> None:
        if event.widget is self:
            self.dismiss(self.acked)

    def action_close(self) -> None:
        self.dismiss(self.acked)


class OpsApp(App[None]):
    CSS = """
    Screen { background: $background; color: $foreground; }
    #menubar { height: 1; background: $panel; }
    #brand { width: auto; padding: 0 1; color: $primary; }
    .menu { width: auto; padding: 0 1; color: $foreground; }
    .menu:hover { background: $selected-tint; }
    #spacer { width: 1fr; }
    #menu-right { width: auto; padding: 0 1; color: $text-muted; }
    #tabs { height: 1; padding: 0 1; }
    .tab { width: auto; padding: 0 1; color: $text-muted; }
    .tab.-active { color: $primary; }
    ContentSwitcher { height: 1fr; }
    .pane { height: 1fr; margin: 0 1; border: round $pane-border; border-title-color: $foreground;
            border-title-style: none; background: $background; }
    .pane:focus-within { border: round $primary; }
    .-ascii .pane { border: ascii $pane-border; }
    .-ascii .pane:focus-within { border: ascii $primary; }
    #banner { height: auto; padding: 0 1; color: $warning; display: none; }
    #banner.-show { display: block; }
    DataTable { height: 1fr; border: none; background: $background; scrollbar-size: 1 1; }
    DataTable:focus { border: none; background-tint: $background 0%; }
    DataTable > .datatable--header { background: $background; color: $text-muted; text-style: none; }
    DataTable > .datatable--cursor { background: $block-cursor-background; color: $block-cursor-foreground;
                                     text-style: none; }
    DataTable:blur > .datatable--cursor { background: $block-cursor-blurred-background;
                                          color: $block-cursor-blurred-foreground; text-style: none; }
    DataTable > .datatable--hover { background: $selected-tint; text-style: none; }
    #alertline { height: 1; padding: 0 1; color: $text-muted; }
    VerticalScroll { background: $background; scrollbar-size: 1 1; }
    .text { padding: 0 1; color: $foreground; }
    #activity { height: 1; padding: 0 2; color: $text-muted; }
    #statusbar { height: 1; padding: 0 1; background: $panel; color: $text-muted; }
    .-ansi16 #menubar, .-ansi16 #statusbar { background: #0000aa; }
    .-ansi16 .menu, .-ansi16 #menu-right, .-ansi16 #statusbar { color: #aaaaaa; }
    PickMenu, AlertsDialog { align: left top; background: transparent; }
    AlertsDialog { align: center middle; }
    .menu-box { height: auto; background: $surface; border: round $primary; border-title-color: $foreground;
                border-title-style: none; }
    .-ascii .menu-box { border: ascii $primary; }
    #main-menu { margin: 1 0 0 1; width: 24; }
    #theme-menu { margin: 1 0 0 1; width: 26; }
    #alerts-box { width: 72; max-width: 95%; padding: 0 1; }
    .menu-options { background: $surface; border: none; padding: 0; height: auto; max-height: 14; }
    .menu-options:focus { border: none; background-tint: $surface 0%; }
    .menu-options > .option-list--option-highlighted { background: $block-cursor-background;
                                                       color: $block-cursor-foreground; text-style: none; }
    #alert-hint { color: $text-muted; margin-top: 1; }
    #alert-empty { color: $foreground; }
    """

    BINDINGS: ClassVar[list[BindingType]] = [
        Binding("t", "next_theme", "Theme"),
        Binding("T", "themes", "Themes"),
        Binding("f10", "menu", "Menu"),
        Binding("1", "tab('fleet')", show=False), Binding("2", "tab('detail')", show=False),
        Binding("3", "tab('settings')", show=False), Binding("4", "tab('library')", show=False),
        Binding("enter", "open_detail", show=False),
        Binding("escape", "tab('fleet')", show=False),
        Binding("a", "alerts", "Alerts"),
        Binding("r", "refresh", "Refresh"),
        Binding("m", "reserved('m')", show=False), Binding("L", "reserved('L')", show=False),
        Binding("D", "reserved('D')", show=False), Binding("O", "launch('ops')", show=False),
        Binding("q", "quit", "Quit"),
    ]
    ENABLE_COMMAND_PALETTE = False

    def __init__(self, theme_id: str | None = None, ascii_mode: bool | None = None, state: str | None = None,
                 now: datetime | None = None, color_system: str | None = None, live: bool = True,
                 select: int | None = None, start: str | None = None, local_sample: Any = None,
                 env_seen: dict[str, str] | None = None, theme_source: str = "default",
                 state_source: str | None = None) -> None:
        super().__init__()
        self.start_theme = ht.get(theme_id).id
        self.theme_source = theme_source
        self.ascii_mode = wants_ascii(getattr(sys.stdout, "encoding", None)) if ascii_mode is None else ascii_mode
        self.state = fleetdata.state_dir(state)
        self.state_source = state_source or ("--state-dir" if state else
                                             "OPS_STATE_DIR" if os.environ.get("OPS_STATE_DIR") else "default")
        self.fixed_now = now
        self.system = color_system or self.console.color_system or "truecolor"
        self.live = live
        self.select = select
        self.start = start
        self.local_sample = local_sample if local_sample is not None else fleetdata.agent_sample
        self.env_seen = env_seen
        self.data = fleetdata.FleetData()
        self.launcher: Any = _spawn  # S30: btop / ops launchers (tests pass a recorder)
        self.refreshed: datetime | None = None
        self.activity = "ready"
        self.acked: set[str] = set()
        self.palettes: dict[str, ht.Palette] = {}
        for p in ht.ALL_PALETTES:  # S24: the opt-in Slate is registered too (used only when asked for)
            pal = ht.fallback_palette(p, self.system) if self.system in FALLBACK_SYSTEMS else p
            self.palettes[p.id] = pal
            self.register_theme(pal.textual())

    def get_theme_variable_defaults(self) -> dict[str, str]:
        defaults = super().get_theme_variable_defaults()
        palettes: dict[str, ht.Palette] | None = getattr(self, "palettes", None)
        defaults.update((palettes[ht.DEFAULT] if palettes else ht.HUDDY).theme_variables())
        return defaults

    # ---- helpers -------------------------------------------------------------------------------------------------
    def t(self, text: str) -> str:
        return ascii_text(text) if self.ascii_mode else text

    def now(self) -> datetime:
        return self.fixed_now or datetime.now(UTC)

    @property
    def palette(self) -> ht.Palette:
        return self.palettes.get(self.theme, self.palettes[ht.DEFAULT])

    def chip(self, label: str, colour: str) -> Text:
        return Text(f" {label} ", style=f"{self.palette.on_accent} on {colour}")

    def state_chip(self, state: str) -> Text:
        p = self.palette
        colour = {"ok": p.success, "undocked": p.warning, "timeout": p.error, "silent": p.error,
                  "unreachable": p.error, "unknown": p.error, "invalid": p.error, "hostkey-untrusted": p.error,
                  "key-refused": p.error, "no-dns": p.error, "no-forced-command": p.error}.get(state, p.muted)
        return self.chip(STATE_LABEL.get(state, state.upper()[:9]), colour)

    def selected_host(self) -> dict[str, Any] | None:
        if not self.data.hosts:
            return None
        table = self.query_one("#fleet", DataTable)
        row = max(0, min(table.cursor_row, len(self.data.hosts) - 1))
        return self.data.hosts[row]

    # ---- layout --------------------------------------------------------------------------------------------------
    def compose(self) -> ComposeResult:
        with Horizontal(id="menubar"):
            yield Static(self.t(f"{SQUARE} OPS"), id="brand")
            yield MenuItem("Menu", "menu", id="menu-main")
            yield MenuItem("Themes", "themes", id="menu-themes")
            yield MenuItem("Alerts", "alerts", id="menu-alerts")
            yield Static("", id="spacer")
            yield Static("", id="menu-right")
        with Horizontal(id="tabs"):
            for tab in TABS:
                yield MenuItem(tab.title(), f"tab('{tab}')", id=f"tab-{tab}", classes="tab")
        with ContentSwitcher(initial="fleet-pane"):
            with Vertical(id="fleet-pane", classes="pane"):
                yield Static("", id="banner")
                yield DataTable(id="fleet", cursor_type="row", zebra_stripes=False)
                yield Static("", id="alertline")
            with VerticalScroll(id="detail", classes="pane"):
                yield Static("", id="detail-text", classes="text")
            with VerticalScroll(id="settings", classes="pane"):
                yield Static("", id="settings-text", classes="text")
            with VerticalScroll(id="library", classes="pane"):
                yield Static("", id="library-text", classes="text")
        yield Static("", id="activity")
        yield Static("", id="statusbar")

    def on_mount(self) -> None:
        if self.ascii_mode:
            self.add_class("-ascii")
        if self.system in ANSI16_SYSTEMS:  # 0.13.6: 16-colour bars (ANSI16_BAR / ANSI16_LABEL), >= 4.5:1
            self.add_class("-ansi16")
        self.theme = self.start_theme
        for pid, title in (("fleet-pane", "FLEET"), ("detail", "DETAIL"), ("settings", "SETTINGS"),
                           ("library", "LIBRARY")):
            self.query_one(f"#{pid}").border_title = self.t(f"{SQUARE} {title}")
        table = self.query_one("#fleet", DataTable)
        for key, label, width in ((" ", " ", 3 if self.ascii_mode else 1), ("machine", "MACHINE", 11),
                                  ("state", "STATE", 10), ("cpu", "CPU", 4), ("ram", "RAM", 4), ("swap", "SWAP", 5),
                                  ("temp", "TEMP", 4), ("link", "LINK", 5)):
            table.add_column(label, key=key.strip() or "mark", width=width)
        table.add_column("NOTE", key="note")
        self.reload()
        table.focus()
        if self.select is not None:
            table.move_cursor(row=max(0, min(self.select, len(self.data.hosts) - 1)))
        self.theme_changed_signal.subscribe(self, lambda _t: self.redraw())
        self._log_env()
        if self.live:
            self.set_interval(REFRESH_S, self.reload)
        if self.start in TABS:
            self.action_tab(self.start)
        elif self.start == "alerts":
            self.action_alerts()
        elif self.start == "themes":
            self.action_themes()
        elif self.start == "menu":
            self.action_menu()

    # ---- data ----------------------------------------------------------------------------------------------------
    def reload(self) -> None:
        self.data = fleetdata.load(self.state, self.local_sample)
        self.refreshed = self.now()
        if self.live:
            fleetdata.touch_heartbeat(self.state)
            try:
                fleetdata.remember(self.state, self.data)
            except OSError:
                pass
        self.query_one("#library-text", Static).update(self.t(f"{SQUARE} " + fleetdata.library_text(
            self.data.tiles, hosts=[] if self.data.offline else self.data.hosts)))
        self.redraw()

    def redraw(self) -> None:
        table = self.query_one("#fleet", DataTable)
        row = table.cursor_row
        table.clear()
        for i, h in enumerate(self.data.hosts):
            table.add_row(*self.fleet_row(h), key=f"h-{i}")
        if self.data.hosts:
            table.move_cursor(row=max(0, min(row, len(self.data.hosts) - 1)))
        banner = self.query_one("#banner", Static)
        if self.data.offline:
            banner.update(self.t(f"OFFLINE · last seen {self.data.last_seen_et()} · collector cache missing; "
                                 "showing this Mac's agent only"))
            banner.add_class("-show")
        else:
            banner.remove_class("-show")
        title = f"{SQUARE} FLEET" + (" · OFFLINE" if self.data.offline else "")
        self.query_one("#fleet-pane").border_title = self.t(title)
        self.query_one("#alertline", Static).update(self.alert_line())
        self.query_one("#detail-text", Static).update(self.detail_text())
        self.query_one("#settings-text", Static).update(self.settings_text())
        self.query_one("#menu-right", Static).update(self.t(f"{self.palette.name} · {__version__}"))
        self.query_one("#activity", Static).update(self.t(self.activity))
        self.query_one("#statusbar", Static).update(self.status_text())
        self._tabs_active()

    def fleet_row(self, h: dict[str, Any]) -> list[Any]:
        p = self.palette
        s = h.get("sample") or {}
        observe = h.get("status") == "observe-only"
        mark = OFF if observe else ON if s else EMPTY
        dash = self.t("—")
        cpu = f"{s['cpu_pct']:.0f}%" if s else dash
        ram = (f"{100 * s['ram']['used_mb'] / max(1, s['ram']['total_mb']):.0f}%") if s else dash
        swap = f"{s['swap_used_mb']:.0f}M" if s else dash
        temp = (f"{s['temperature']['celsius']:.0f}C" if s and s["temperature"]["state"] == "read" else dash)
        link = dash
        if s:
            tb = s["network"]["thunderbolt"]["link"] == "up"
            link = "TB" if tb else "Wi-Fi" if h.get("endpoint") in ("wifi", "alias") else "LAN"
        if observe:
            note: Any = Text(" OBSERVE-ONLY ", style=f"{p.on_accent} on {p.secondary}")
        else:
            a = h.get("apps") or {}
            parts = [f"{a[k]} {k}" for k in ("down", "warn", "unknown", "ok") if a.get(k)]
            note = Text(", ".join(parts[:2]) or (h.get("reason") or ""), style=p.muted)
        state = str(h.get("state", "unknown"))
        if state == "unknown" and h.get("reason") == "invalid-health":
            state = "invalid"
        return [self.t(mark), str(h.get("display_name", h.get("id", "?")))[:11], self.state_chip(state), cpu, ram,
                swap, temp, link, note]

    def alert_line(self) -> Text:
        al = self.data.alerts
        out = Text()
        out.append(self.t(f"{SQUARE} ALERTS  "), style=self.palette.foreground)
        if not al:
            out.append("none")
            return out
        red = sum(1 for a in al if a.get("level") == "red")
        unacked = sum(1 for a in al if not a.get("acked") and a.get("key") not in self.acked)
        out.append(self.t(f"{len(al)} active · "))
        out.append(f"{red} red", style=self.palette.error if red else self.palette.muted)
        out.append(self.t(f" · {unacked} unacked  "))
        out.append("a", style=self.palette.accent)
        out.append(" review")
        return out

    def detail_text(self) -> str:
        h = self.selected_host()
        if h is None:
            return "no machine selected"
        s = h.get("sample")
        lines = [f"{SQUARE} {h.get('display_name')} ({h.get('id')}) · {h.get('status')} · "
                 f"{STATE_LABEL.get(str(h.get('state')), str(h.get('state')).upper())}"
                 + (f" · via {h['endpoint']}" if h.get("endpoint") else ""),
                 f"last seen {_when(h.get('last_seen'))} · checked {_when(h.get('checked_at'))}"]
        if h.get("status") == "observe-only":
            lines.append("observe-only: sampled, never changed (actions and drops are refused)")
        if h.get("reason"):
            lines.append(f"reason: {h['reason']}")
        if s:
            r = s["ram"]
            temp = s["temperature"]
            lines += [
                f"CPU {s['cpu_pct']}% · load {' '.join(str(x) for x in s['load'])}",
                f"RAM {r['used_mb']:.0f} / {r['total_mb']:.0f} MB ({100 * r['used_mb'] / max(1, r['total_mb']):.0f}%)"
                f" · swap {s['swap_used_mb']} MB",
                "temperature " + (f"{temp['celsius']} C ({temp['source']})" if temp["state"] == "read"
                                  else "unknown (not readable without root)"),
                "disks: " + (", ".join(f"{d['volume']} {d['free_gb']} GB free" for d in s["disks"]) or "none"),
                f"work {s['volumes']['work']} · models {s['volumes']['models']}",
                f"uptime {s['uptime_s'] // 86400} d {s['uptime_s'] % 86400 // 3600} h · power {s['power']['source']}"
                + (f" {s['power']['battery_pct']}%" if s["power"].get("battery_pct") is not None else ""),
                f"network: LAN {s['network']['lan']['link']} {s['network']['lan'].get('address') or ''}".rstrip()
                + f" · Thunderbolt {s['network']['thunderbolt']['link']}"
                + (f" {s['network']['thunderbolt']['address']}" if s['network']['thunderbolt'].get('address') else ""),
                f"models: ollama {s['models']['ollama']}" + (
                    f" · lmstudio {s['models']['lmstudio']}" if s["models"]["lmstudio"] == "answering" else ""),
                "apps installed: " + (", ".join(f"{k} {v}" for k, v in sorted(s.get("apps", {}).items())) or "none"),
            ]
        hh = self.data.health.get(str(h.get("id")), {})
        lines.append("")
        lines.append(f"{SQUARE} APP HEALTH · {hh.get('state', 'not checked')} · checked {_when(hh.get('checked_at'))}")
        for p in hh.get("apps", []):
            mark = ON if p.get("status") == "ok" else OFF
            lines.append(f"  {mark} {p.get('app')} {p.get('version')} · {p.get('status')} · {p.get('summary')}")
        if not hh.get("apps"):
            lines.append("  none")
        lines += ["", f"{SQUARE} ROLES · none assigned (roles arrive with onboarding)"]
        return self.t("\n".join(lines))

    def settings_text(self) -> str:
        env = colour_env()
        rows = [
            ("theme", f"{self.palette.name} ({self.theme})", self.theme_source if self.theme == self.start_theme
             else "switched this session"),
            ("colour", self.system, f"COLORTERM={env['COLORTERM']} TERM={env['TERM']}"),
            ("glyphs", "ASCII" if self.ascii_mode else "Unicode", "--ascii / encoding"),
            ("cache", str(self.state), self.state_source),
            ("refresh", f"every {REFRESH_S:.0f} s while open" if self.live else "manual (r)", "built-in"),
            ("collector", f"10 s while open, 60 s otherwise · cache {self.data.updated_at or 'missing'}",
             "ops-collector"),
            ("grokbot status", str(self.data.grokbot.get("state", "unknown")), "collector (missing file = unknown)"),
            ("versions", f"ops {__version__} · huddy-theme {ht.__version__}", "installed wheels"),
        ]
        lines = [f"{SQUARE} SETTINGS (read-only)", ""]
        lines += [f"{k:<15} {v}\n{'':<15} from {src}" for k, v, src in rows]
        lines += ["", "t switches theme for this session. Nothing here changes a machine."]
        return self.t("\n".join(lines))

    def status_text(self) -> Text:
        out = Text()
        out.append(" THEME ", style=f"{self.palette.on_accent} on {self.palette.accent}")
        out.append(f" {self.palette.name}  ")
        when = et_label(self.refreshed) if self.refreshed else "never"
        out.append(f"refreshed {when}  ")
        for i, (key, label) in enumerate((("t", "theme"), ("F10", "menu"), ("a", "alerts"), ("↑↓", "select"),
                                          ("q", "quit"))):
            if i:
                out.append(" ")
            out.append(self.t(key), style=self.palette.accent)
            out.append(f" {label}")
        return out

    def _tabs_active(self) -> None:
        current = self.query_one(ContentSwitcher).current or "fleet"
        cur = "fleet" if current == "fleet-pane" else current
        for tab in TABS:
            w = self.query_one(f"#tab-{tab}", MenuItem)
            w.update(self.t(f"{ON if tab == cur else OFF} {tab.title()}"))
            w.set_class(tab == cur, "-active")

    def _log_env(self) -> None:
        target = os.environ.get("OPS_TUI_ENV_LOG")
        if not target or self.env_seen is None:
            return
        now = colour_env()
        line = (f"{iso_z()} TERM={self.env_seen['TERM']} TERM_PROGRAM={self.env_seen['TERM_PROGRAM']} "
                f"COLORTERM_at_start={self.env_seen['COLORTERM']} COLORTERM_after_force={now['COLORTERM']} "
                f"color_system={self.console.color_system} theme={self.theme} size={self.size.width}x{self.size.height}"
                f" ascii={self.ascii_mode}\n")
        with Path(target).expanduser().open("a", encoding="utf-8") as fh:
            fh.write(line)

    # ---- actions -------------------------------------------------------------------------------------------------
    def action_tab(self, tab: str) -> None:
        if tab not in TABS:
            return
        sw = self.query_one(ContentSwitcher)
        sw.current = "fleet-pane" if tab == "fleet" else tab
        if tab == "detail":
            self.query_one("#detail-text", Static).update(self.detail_text())
        target = self.query_one("#fleet") if tab == "fleet" else self.query_one(f"#{tab}")
        target.focus()
        self._tabs_active()

    def action_open_detail(self) -> None:
        if (self.query_one(ContentSwitcher).current or "fleet-pane") == "fleet-pane":
            self.action_tab("detail")

    def on_data_table_row_selected(self, event: DataTable.RowSelected) -> None:
        event.stop()
        self.action_tab("detail")

    def action_next_theme(self) -> None:
        self.theme = ht.next_theme(self.theme)

    def action_themes(self) -> None:
        if isinstance(self.screen, PickMenu):
            return

        def chosen(theme_id: str | None) -> None:
            if theme_id:
                self.theme = theme_id

        # S24: the default list is unchanged; the opt-in Slate is listed once it is in use (--theme slate).
        shown = [*ht.PALETTES, *(p for p in ht.OPT_IN if p.id in (self.theme, self.start_theme))]
        opts = [(p.id, f"{ON if p.id == self.theme else OFF} {p.name}") for p in shown]
        self.push_screen(PickMenu("THEMES", opts, self.theme, "theme-menu", self.ascii_mode), chosen)

    def action_menu(self) -> None:
        if isinstance(self.screen, PickMenu):
            return
        opts = [("fleet", "Fleet        1"), ("detail", "Detail       2"), ("settings", "Settings     3"),
                ("library", "Library      4"), ("themes", "Themes       T"), ("alerts", "Alerts       a"),
                ("quit", "Quit         q")]

        def chosen(choice: str | None) -> None:
            if choice in TABS:
                self.action_tab(choice)
            elif choice == "themes":
                self.action_themes()
            elif choice == "alerts":
                self.action_alerts()
            elif choice == "quit":
                self.exit()

        self.push_screen(PickMenu("MENU", opts, None, "main-menu", self.ascii_mode), chosen)

    def action_alerts(self) -> None:
        if isinstance(self.screen, AlertsDialog):
            return
        alerts = [dict(a, acked=a.get("acked") or a.get("key") in self.acked) for a in self.data.alerts]

        def done(keys: set[str] | None) -> None:
            if keys:
                self.acked |= keys
                if not self.data.offline and self.state.is_dir():
                    try:
                        fleetdata.write_ack(self.state, keys)
                    except OSError:
                        pass
                self.activity = f"acknowledged {len(keys)} alert{'s' if len(keys) != 1 else ''}"
                self.redraw()

        self.push_screen(AlertsDialog(alerts, self.ascii_mode), done)

    def action_refresh(self) -> None:
        self.activity = "refreshed from the collector cache" if not self.data.offline else "still offline"
        self.reload()

    def action_reserved(self, key: str) -> None:
        if key == "L":
            self.action_launch("btop")
            return
        self.activity = HONEST.get(key, f"{RESERVED.get(key, key)}: not available in the TUI. Nothing was changed.")
        self.query_one("#activity", Static).update(self.t(self.activity))

    def action_launch(self, tool: str) -> None:
        """S30 (Spec 6.1): open btop (L) or ops (O) for the selected Mac in a new Ghostty window (HUDdy)."""
        from ops_core.launch import LaunchRefused, launch_argv

        h = self.selected_host() or {}
        mac = str(h.get("id") or "")
        name = str(h.get("display_name") or mac)
        try:
            argv = launch_argv(mac, tool, "slate" if "slate" in self.theme else "huddy")
            self.launcher(argv)
            self.activity = f"Launch: {tool} on {name} in Ghostty (ssh, read-only). Nothing else changed."
        except (LaunchRefused, OSError) as exc:
            self.activity = f"Launch refused: {str(exc)[:90]}"
        self.query_one("#activity", Static).update(self.t(self.activity))
