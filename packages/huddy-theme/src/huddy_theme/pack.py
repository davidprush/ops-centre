"""HUDdy Themes 1.2: the theme-file pack, generated from this package (S24 §3).

The default HUDdy files are the HUDdy Themes 1.1 files, byte for byte: the same role values (``PACK_HUDDY``), the
same templates (the VS Code colour theme and the Obsidian CSS are kept as role templates in ``data/``, taken from the
1.1 generator) and the same headers. HUDdy Slate (opt-in) gets the same files from its own roles (``PACK_SLATE``,
Ops Brief S24 §2), under new names so no 1.1 file changes. The row-21 exporters (bat, delta, eza, lazygit, fzf,
Atuin and yazi) write a default HUDdy and a Slate file each.

``python -m huddy_theme.pack <out dir>`` writes the whole set; ``files()`` returns it as ``{relative path: text}``.
Nothing here writes outside the folder it is given, and no file contains pure white.
"""

from __future__ import annotations

import colorsys
import json
import plistlib
import re
import sys
from collections.abc import Mapping
from dataclasses import dataclass
from importlib.resources import files as _files
from pathlib import Path
from typing import Any

PACK_VERSION = "1.2"
_WHITE = (255, 255, 255)  # mix target only (bright ANSI and one 1.0 gradient end), never a theme colour
_DERIVE_BG = "#03060b"  # 1.0 background: decorative derived tokens keep their 1.0 values (Soft Contrast Spec §4.2)
AUTHOR = "MIT, David P. Rush."


def _rgb(c: str) -> tuple[int, int, int]:
    return int(c[1:3], 16), int(c[3:5], 16), int(c[5:7], 16)


def _mix_rgb(a: tuple[int, int, int], b: tuple[int, int, int], t: float) -> str:
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(a, b, strict=True))


def mix(a: str, b: str, t: float) -> str:
    """The 1.1 generator's mix (Python ``round``), so derived values match 1.1 exactly."""
    return _mix_rgb(_rgb(a), _rgb(b), t)


def bright(c: str) -> str:
    """Bright ANSI variant: 30% toward white (unchanged from 1.0)."""
    return _mix_rgb(_rgb(c), _WHITE, 0.3)


def dim(c: str, t: float = 0.6) -> str:
    """Dim graph start: 60% toward the 1.0 background."""
    return mix(c, _DERIVE_BG, t)


def rgb_text(c: str) -> str:
    return ", ".join(str(v) for v in _rgb(c))


@dataclass(frozen=True)
class PackPalette:
    """The roles the theme files use (the 1.1 generator's names, lower case)."""

    theme_id: str
    name: str
    stem: str  # file / theme name: "HUDdy" or "HUDdy-Slate"
    slug: str  # lower-case file name: "huddy" or "huddy-slate"
    bg: str
    surface: str
    panel: str
    fg: str
    muted: str
    accent: str
    secondary: str
    ok: str
    warn: str
    err: str
    neon: str
    midnight: str
    disabled: str
    ink_high: str
    pane: str
    hairline: str
    sel: str
    bracket: str
    on_accent: str
    magenta: str
    ansi: tuple[str, ...]

    @property
    def inactive(self) -> str:
        return mix(self.muted, _DERIVE_BG, 0.5)

    @property
    def faint(self) -> str:
        return mix(self.muted, _DERIVE_BG, 0.25)

    def roles(self) -> dict[str, str]:
        """Role name (1.1 generator spelling) -> colour, for the templates."""
        out = {"BG": self.bg, "SURFACE": self.surface, "PANEL": self.panel, "FG": self.fg, "MUTED": self.muted,
               "ACCENT": self.accent, "SECONDARY": self.secondary, "OK": self.ok, "WARN": self.warn,
               "ERR": self.err, "NEON": self.neon, "MIDNIGHT": self.midnight, "DISABLED": self.disabled,
               "INK_HIGH": self.ink_high, "PANE": self.pane, "HAIRLINE": self.hairline, "SEL": self.sel,
               "BRACKET": self.bracket, "ON_ACCENT": self.on_accent, "MAGENTA": self.magenta,
               "INACTIVE": self.inactive, "FAINT": self.faint}
        out.update({f"ANSI{i}": c for i, c in enumerate(self.ansi)})
        return out


def _ansi(disabled: str, err: str, ok: str, warn: str, midnight: str, magenta: str, accent: str, secondary: str,
          muted: str, neon: str, ink_high: str) -> tuple[str, ...]:
    return (disabled, err, ok, warn, midnight, magenta, accent, secondary,
            muted, bright(err), bright(ok), bright(warn), bright(midnight), bright(magenta), neon, ink_high)


# HUDdy: the HUDdy Themes 1.1 roles (Soft Contrast Spec 1.0 §2), unchanged.
PACK_HUDDY = PackPalette(
    "huddy", "HUDdy", "HUDdy", "huddy",
    bg="#080e19", surface="#0d192c", panel="#112138", fg="#c2cfdc", muted="#7d93ad", accent="#5ee1ff",
    secondary="#93a8bf", ok="#3dffa8", warn="#ffb547", err="#ff5470", neon="#3ef0ff", midnight="#64d2ff",
    disabled="#2e3744", ink_high="#d6e4f2", pane="#275e6d", hairline="#1b2e41", sel="#142c3d", bracket="#47aac2",
    on_accent="#080e19", magenta="#c792ff",
    ansi=_ansi("#2e3744", "#ff5470", "#3dffa8", "#ffb547", "#64d2ff", "#c792ff", "#5ee1ff", "#93a8bf", "#7d93ad",
               "#3ef0ff", "#d6e4f2"),
)

# HUDdy Slate (Ops Brief S24 §2, approved): steel cyan accent; the "neon" role is Slate's bright cyan (ANSI 14).
PACK_SLATE = PackPalette(
    "slate", "HUDdy Slate", "HUDdy-Slate", "huddy-slate",
    bg="#090e18", surface="#10192b", panel="#16233c", fg="#d9e4f1", muted="#7d93ad", accent="#78c8dc",
    secondary="#93a8bf", ok="#3dffa8", warn="#ffb547", err="#ff5470", neon="#a0d8e6", midnight="#64d2ff",
    disabled="#2e3744", ink_high="#e2ebf6", pane="#355866", hairline="#162139", sel="#1a2a3d", bracket="#5c9aab",
    on_accent="#090e18", magenta="#c792ff",
    ansi=_ansi("#2e3744", "#ff5470", "#3dffa8", "#ffb547", "#64d2ff", "#c792ff", "#78c8dc", "#93a8bf", "#7d93ad",
               "#a0d8e6", "#e2ebf6"),
)
PACK_PALETTES: tuple[PackPalette, ...] = (PACK_HUDDY, PACK_SLATE)


def _is_default(p: PackPalette) -> bool:
    return p.theme_id == "huddy"


def _data(name: str) -> str:
    return (_files(__package__) / "data" / name).read_text(encoding="utf-8")


# ---------------------------------------------------------------- the 1.1 exporters, now with a Slate variant ----
def ghostty(p: PackPalette) -> str:
    if _is_default(p):
        head = ["# HUDdy for Ghostty 1.1 — HUDdy Soft Contrast Spec 1.0. MIT, David P. Rush.",
                "# Install: ~/.config/ghostty/themes/HUDdy, then `theme = HUDdy` in your Ghostty config."]
    else:
        head = [f"# {p.name} for Ghostty {PACK_VERSION} — HUDdy Themes {PACK_VERSION}, an opt-in alternate "
                f"(HUDdy stays the default). {AUTHOR}",
                f"# Install: ~/.config/ghostty/themes/{p.stem}, then `theme = {p.stem}` in your Ghostty config."]
    lines = head + [f"palette = {i}={c}" for i, c in enumerate(p.ansi)]
    lines += [f"background = {p.bg}", f"foreground = {p.fg}", f"cursor-color = {p.accent}",
              f"cursor-text = {p.on_accent}", f"selection-background = {p.sel}",
              f"selection-foreground = {p.ink_high}", f"split-divider-color = {p.pane}"]
    return "\n".join(lines) + "\n"


def top_theme(p: PackPalette, prog: str) -> str:
    """bpytop / btop theme file (``prog`` is ``"bpytop"`` or ``"btop"``)."""
    common = [
        ("main_bg", p.bg, "Main background"), ("main_fg", p.fg, "Main text"), ("title", p.accent, "Box titles"),
        ("hi_fg", p.warn, "Highlighted key letters"), ("selected_bg", p.sel, "Selected process row"),
        ("selected_fg", p.accent, "Selected process text"),
        ("inactive_fg", p.inactive, "Inactive / unused graph text"),
    ]
    mid = [("graph_text", p.muted, "Graph labels and dimmed text (btop)"),
           ("meter_bg", p.hairline, "Meter background (btop)")] if prog == "btop" else []
    rest = [
        ("proc_misc", p.ok, "Process box mini cpu graph, misc"),
        ("cpu_box", p.bracket, "CPU box outline"), ("mem_box", p.bracket, "Memory box outline"),
        ("net_box", p.bracket, "Net box outline"), ("proc_box", p.bracket, "Process box outline"),
        ("div_line", p.pane, "Box dividers"),
    ]
    grads = [
        ("temp", (p.midnight, p.warn, p.err), "Temperature"), ("cpu", (p.ok, p.warn, p.err), "CPU usage"),
        ("free", (dim(p.ok), "", p.ok), "Free memory"), ("cached", (dim(p.midnight), "", p.midnight), "Cached memory"),
        ("available", (dim(p.warn), "", p.warn), "Available memory"), ("used", (dim(p.err), "", p.err), "Used memory"),
        ("download", (p.pane, p.accent, _mix_rgb(_rgb(p.accent), _WHITE, 0.5)), "Download"),
        ("upload", (dim(p.ok), p.ok, bright(p.ok)), "Upload"),
    ]
    if prog == "btop":
        grads.append(("process", (p.ok, p.warn, p.err), "Process cpu usage"))
    if _is_default(p):
        head = f"#HUDdy theme for {prog} 1.1 — HUDdy Soft Contrast Spec 1.0. MIT, David P. Rush."
    else:
        head = f"#{p.name} theme for {prog} {PACK_VERSION} — HUDdy Themes {PACK_VERSION}, an opt-in alternate. {AUTHOR}"
    out = [head, ""]
    for k, v, d in common + mid + rest:
        out += [f"#{d}", f'theme[{k}]="{v}"', ""]
    for k, (s, m, e), d in grads:
        out += [f"#{d} graph gradient (start, mid, end)", f'theme[{k}_start]="{s}"', f'theme[{k}_mid]="{m}"',
                f'theme[{k}_end]="{e}"', ""]
    return "\n".join(out)


def obsidian_css(p: PackPalette) -> str:
    hh, ll, ss = colorsys.rgb_to_hls(*(v / 255 for v in _rgb(p.accent)))
    cols = {"red": p.err, "orange": p.warn, "yellow": bright(p.warn), "green": p.ok, "cyan": p.accent,
            "blue": p.midnight, "purple": p.magenta, "pink": bright(p.err)}
    if _is_default(p):
        head = "/* HUDdy for Obsidian 1.1.0 — HUDdy Soft Contrast Spec 1.0. MIT, David P. Rush."
    else:
        head = f"/* {p.name} for Obsidian {PACK_VERSION}.0 — HUDdy Themes {PACK_VERSION}, an opt-in alternate. {AUTHOR}"
    values: dict[str, object] = dict(p.roles())
    values.update(HEAD=head, BASE05=mix(p.bg, p.surface, 0.5), RGB_ACCENT=rgb_text(p.accent),
                  RGB_WARN=rgb_text(p.warn), ACCENT_H=round(hh * 360), ACCENT_S=round(ss * 100),
                  ACCENT_L=round(ll * 100), ACCENT1=mix(p.accent, p.ink_high, 0.2),
                  COLOURS="".join(f"  --color-{n}-rgb: {rgb_text(c)};\n  --color-{n}: {c};\n" for n, c in cols.items()))
    return _data("obsidian.template.css").format_map(values)


def obsidian_manifest(p: PackPalette) -> str:
    version = "1.1.0" if _is_default(p) else f"{PACK_VERSION}.0"
    return json.dumps({"name": p.name, "version": version, "minAppVersion": "1.0.0", "author": "David P. Rush",
                       "authorUrl": "https://davidprush.com"}, indent=2) + "\n"


_ROLE = re.compile(r"\{([A-Z_0-9]+)\}")


def _fill(value: Any, roles: Mapping[str, str]) -> Any:
    if isinstance(value, str):
        return _ROLE.sub(lambda m: roles[m.group(1)], value)
    if isinstance(value, list):
        return [_fill(v, roles) for v in value]
    if isinstance(value, dict):
        return {k: _fill(v, roles) for k, v in value.items()}
    return value


def vscode_template() -> dict[str, Any]:
    data: dict[str, Any] = json.loads(_data("vscode-theme.template.json"))
    return data


def vscode_theme(p: PackPalette) -> str:
    tpl = vscode_template()
    roles = p.roles()
    theme = {"$schema": "vscode://schemas/color-theme", "name": p.name, "type": "dark", "semanticHighlighting": True,
             "colors": _fill(tpl["colors"], roles), "tokenColors": _fill(tpl["tokenColors"], roles),
             "semanticTokenColors": _fill(tpl["semanticTokenColors"], roles)}
    return json.dumps(theme, indent=2) + "\n"


def vscode_package(p: PackPalette) -> str:
    if _is_default(p):
        pkg: dict[str, Any] = {
            "name": "huddy-theme", "publisher": "davidprush", "displayName": "HUDdy",
            "description": "HUDdy: the dark heads-up-display theme from NuzeHub, Dirlume and SSHush",
            "version": "1.0.1", "license": "MIT", "author": {"name": "David P. Rush"},
            "homepage": "https://davidprush.com", "icon": "icon-huddy.png",
            "galleryBanner": {"color": p.bg, "theme": "dark"}, "engines": {"vscode": "^1.103.0"},
            "categories": ["Themes"],
            "keywords": ["theme", "dark theme", "hud", "huddy", "cyan", "terminal", "nuzehub", "color theme"],
            "contributes": {"themes": [{"label": "HUDdy", "uiTheme": "vs-dark",
                                        "path": "./themes/HUDdy-color-theme.json"}]},
        }
    else:
        pkg = {
            "name": f"{p.slug}-theme", "publisher": "davidprush", "displayName": p.name,
            "description": f"{p.name}: the quieter, steel-cyan opt-in alternate to HUDdy",
            "version": f"{PACK_VERSION}.0", "license": "MIT", "author": {"name": "David P. Rush"},
            "homepage": "https://davidprush.com",
            "galleryBanner": {"color": p.bg, "theme": "dark"}, "engines": {"vscode": "^1.103.0"},
            "categories": ["Themes"], "keywords": ["theme", "dark theme", "hud", "huddy", "slate", "color theme"],
            "contributes": {"themes": [{"label": p.name, "uiTheme": "vs-dark",
                                        "path": f"./themes/{p.stem}-color-theme.json"}]},
        }
    return json.dumps(pkg, indent=2) + "\n"


# ---------------------------------------------------------------------------- row 21: the new exporters ----
def _head(p: PackPalette, app: str, install: str, mark: str = "#") -> str:
    alt = "the default" if _is_default(p) else "an opt-in alternate (HUDdy stays the default)"
    return (f"{mark} {p.name} for {app} {PACK_VERSION} — HUDdy Themes {PACK_VERSION}, {alt}. {AUTHOR}\n"
            f"{mark} Install: {install}\n")


def bat_theme(p: PackPalette) -> str:
    """A TextMate theme for bat (also delta's ``syntax-theme`` and yazi's ``tmtheme.xml``)."""
    roles = p.roles()
    rules: list[dict[str, Any]] = []
    for rule in _fill(vscode_template()["tokenColors"], roles):
        s = {"foreground": rule["settings"]["foreground"]} if "foreground" in rule["settings"] else {}
        style = rule["settings"].get("fontStyle")
        if style in ("italic", "bold", "underline"):
            s["fontStyle"] = style
        rules.append({"name": rule["name"], "scope": ", ".join(rule["scope"]), "settings": s})
    glob = {"background": p.bg, "foreground": p.fg, "caret": p.accent, "selection": p.sel,
            "selectionForeground": p.ink_high, "lineHighlight": p.surface, "invisibles": p.hairline,
            "gutter": p.bg, "gutterForeground": p.inactive, "lineDiffAdded": p.ok, "lineDiffModified": p.warn,
            "lineDiffDeleted": p.err, "findHighlight": p.warn, "findHighlightForeground": p.on_accent,
            "guide": p.hairline, "activeGuide": p.pane, "bracketsForeground": p.accent}
    doc = {"name": p.stem, "author": "David P. Rush", "comment": f"{p.name}, HUDdy Themes {PACK_VERSION}. MIT.",
           "semanticClass": f"theme.dark.{p.slug}", "colorSpaceName": "sRGB",
           "settings": [{"settings": glob}, *rules]}
    return plistlib.dumps(doc, sort_keys=False).decode("utf-8")


def delta_gitconfig(p: PackPalette) -> str:
    head = _head(p, "delta (git-delta)",
                 f'copy bat/{p.stem}.tmTheme into "$(bat --config-dir)/themes" and run `bat cache --build`; then '
                 f"add `[include] path = <this file>` and `[delta] features = {p.slug}` to ~/.gitconfig.")
    q = '"'
    rows = [
        ("dark", "true"), ("syntax-theme", p.stem),
        ("file-style", f"{q}{p.accent}{q} bold"), ("file-decoration-style", f"{q}{p.pane}{q} ul"),
        ("hunk-header-style", "file line-number syntax"),
        ("hunk-header-decoration-style", f"{q}{p.pane}{q} box"),
        ("hunk-header-file-style", f"{q}{p.secondary}{q}"), ("hunk-header-line-number-style", f"{q}{p.muted}{q}"),
        ("line-numbers", "true"), ("line-numbers-left-style", f"{q}{p.pane}{q}"),
        ("line-numbers-right-style", f"{q}{p.pane}{q}"), ("line-numbers-minus-style", f"{q}{p.err}{q}"),
        ("line-numbers-plus-style", f"{q}{p.ok}{q}"), ("line-numbers-zero-style", f"{q}{p.muted}{q}"),
        ("minus-style", f"syntax {q}{mix(p.bg, p.err, 0.18)}{q}"),
        ("minus-emph-style", f"syntax {q}{mix(p.bg, p.err, 0.35)}{q}"),
        ("plus-style", f"syntax {q}{mix(p.bg, p.ok, 0.14)}{q}"),
        ("plus-emph-style", f"syntax {q}{mix(p.bg, p.ok, 0.30)}{q}"),
        ("zero-style", "syntax"), ("commit-decoration-style", f"{q}{p.accent}{q} box"),
        ("blame-palette", f"{q}{p.bg} {p.surface} {p.panel}{q}"),
    ]
    return head + f'[delta "{p.slug}"]\n' + "".join(f"    {k} = {v}\n" for k, v in rows)


def _flow(fg: str, bold: bool = False) -> str:
    return f'{{foreground: "{fg}"' + (", is_bold: true" if bold else "") + "}"


def eza_theme(p: PackPalette) -> str:
    head = _head(p, "eza", "copy to ~/.config/eza/theme.yml (eza 0.20+; or $EZA_CONFIG_DIR/theme.yml).")
    groups: dict[str, list[tuple[str, str, bool]]] = {
        "filekinds": [("normal", p.fg, False), ("directory", p.accent, True), ("symlink", p.midnight, False),
                      ("pipe", p.magenta, False), ("block_device", p.warn, True), ("char_device", p.warn, True),
                      ("socket", p.magenta, True), ("special", p.secondary, False), ("executable", p.ok, True),
                      ("mount_point", p.accent, True)],
        "perms": [("user_read", p.warn, False), ("user_write", p.err, False), ("user_execute_file", p.ok, True),
                  ("user_execute_other", p.ok, False), ("group_read", p.warn, False),
                  ("group_write", p.err, False), ("group_execute", p.ok, False), ("other_read", p.warn, False),
                  ("other_write", p.err, False), ("other_execute", p.ok, False),
                  ("special_user_file", p.magenta, False), ("special_other", p.magenta, False),
                  ("attribute", p.muted, False)],
        "size": [("major", p.secondary, False), ("minor", p.secondary, False), ("number_byte", p.fg, False),
                 ("number_kilo", p.fg, False), ("number_mega", p.accent, False), ("number_giga", p.warn, False),
                 ("number_huge", p.err, False), ("unit_byte", p.muted, False), ("unit_kilo", p.muted, False),
                 ("unit_mega", p.muted, False), ("unit_giga", p.muted, False), ("unit_huge", p.muted, False)],
        "users": [("user_you", p.accent, False), ("user_root", p.err, False), ("user_other", p.secondary, False),
                  ("group_yours", p.accent, False), ("group_other", p.secondary, False),
                  ("group_root", p.err, False)],
        "links": [("normal", p.secondary, False), ("multi_link_file", p.warn, False)],
        "git": [("new", p.ok, False), ("modified", p.warn, False), ("deleted", p.err, False),
                ("renamed", p.midnight, False), ("typechange", p.magenta, False), ("ignored", p.inactive, False),
                ("conflicted", p.err, True)],
        "git_repo": [("branch_main", p.ok, False), ("branch_other", p.warn, False), ("git_clean", p.ok, False),
                     ("git_dirty", p.warn, False)],
        "file_type": [("image", p.midnight, False), ("video", p.magenta, False), ("music", p.magenta, False),
                      ("lossless", p.magenta, False), ("crypto", p.err, False), ("document", p.fg, False),
                      ("compressed", p.warn, False), ("temp", p.inactive, False), ("compiled", p.secondary, False),
                      ("build", p.warn, False), ("source", p.ok, False)],
    }
    out = [head, "colourful: true\n"]
    for group, items in groups.items():
        out.append(f"{group}:\n")
        out += [f"  {k}: {_flow(c, b)}\n" for k, c, b in items]
    singles = [("punctuation", p.muted), ("date", p.secondary), ("inode", p.muted), ("blocks", p.muted),
               ("header", p.accent), ("octal", p.muted), ("flags", p.muted), ("symlink_path", p.midnight),
               ("control_char", p.err), ("broken_symlink", p.err), ("broken_path_overlay", p.err)]
    out += [f"{k}: {_flow(c)}\n" for k, c in singles]
    return "".join(out)


def lazygit_config(p: PackPalette) -> str:
    head = _head(p, "lazygit", "merge this gui: block into lazygit's config.yml "
                 "(macOS: ~/Library/Application Support/lazygit/config.yml).")
    rows = [("activeBorderColor", [p.accent, "bold"]), ("inactiveBorderColor", [p.pane]),
            ("searchingActiveBorderColor", [p.warn, "bold"]), ("optionsTextColor", [p.accent]),
            ("selectedLineBgColor", [p.sel]), ("inactiveViewSelectedLineBgColor", [p.panel]),
            ("cherryPickedCommitFgColor", [p.on_accent]), ("cherryPickedCommitBgColor", [p.accent]),
            ("markedBaseCommitFgColor", [p.on_accent]), ("markedBaseCommitBgColor", [p.warn]),
            ("unstagedChangesColor", [p.err]), ("defaultFgColor", [p.fg])]

    def seq(v: list[str]) -> str:
        return "[" + ", ".join(f'"{x}"' if x.startswith("#") else x for x in v) + "]"

    body = "".join(f"    {k}: {seq(v)}\n" for k, v in rows)
    return head + "gui:\n  theme:\n" + body + f'  authorColors:\n    "*": "{p.secondary}"\n'


def fzf_opts(p: PackPalette) -> str:
    """fzf colours as an options file (``FZF_DEFAULT_OPTS_FILE``, fzf 0.48+). The selected line is dark text on the
    accent. fzf reads this file as options only, so the file carries no comment lines (the pack README has them)."""
    rows = [
        [("fg", p.fg), ("bg", p.bg), ("hl", p.accent)],
        [("fg+", p.on_accent), ("bg+", p.accent), ("hl+", p.on_accent), ("gutter", p.bg)],
        [("info", p.secondary), ("prompt", p.accent), ("pointer", p.accent), ("marker", p.ok), ("spinner", p.accent),
         ("header", p.muted)],
        [("border", p.pane), ("label", p.accent), ("query", p.ink_high), ("separator", p.hairline),
         ("scrollbar", p.pane), ("preview-bg", p.surface)],
    ]
    return "".join("--color=" + ",".join(f"{k}:{v}" for k, v in row) + "\n" for row in rows)


def atuin_theme(p: PackPalette) -> str:
    head = _head(p, "Atuin", f'copy to ~/.config/atuin/themes/{p.slug}.toml, then set [theme] name = "{p.slug}" '
                 "in ~/.config/atuin/config.toml (Atuin 18.4+).")
    colours = [("AlertInfo", p.ok), ("AlertWarn", p.warn), ("AlertError", p.err), ("Annotation", p.muted),
               ("Base", p.fg), ("Guidance", p.secondary), ("Important", p.accent), ("Title", p.accent),
               ("Muted", p.muted)]
    return head + f'[theme]\nname = "{p.slug}"\n\n[colors]\n' + "".join(f'{k} = "{v}"\n' for k, v in colours)


def yazi_flavor(p: PackPalette) -> str:
    head = _head(p, "yazi", f"copy the {p.slug}.yazi folder to ~/.config/yazi/flavors/, then set "
                 f'[flavor] dark = "{p.slug}" in ~/.config/yazi/theme.toml.')

    def st(**kw: str | bool) -> str:
        parts = [f'{k} = "{v}"' if isinstance(v, str) else f"{k} = {str(v).lower()}" for k, v in kw.items()]
        return "{ " + ", ".join(parts) + " }"

    sections: list[tuple[str, list[tuple[str, str]]]] = [
        ("mgr", [("cwd", st(fg=p.accent)), ("hovered", st(fg=p.on_accent, bg=p.accent)),
                 ("preview_hovered", st(underline=True)),
                 ("find_keyword", st(fg=p.warn, bold=True, italic=True, underline=True)),
                 ("find_position", st(fg=p.magenta, bold=True, italic=True)),
                 ("marker_copied", st(fg=p.ok, bg=p.ok)), ("marker_cut", st(fg=p.err, bg=p.err)),
                 ("marker_marked", st(fg=p.accent, bg=p.accent)), ("marker_selected", st(fg=p.warn, bg=p.warn)),
                 ("count_copied", st(fg=p.on_accent, bg=p.ok)), ("count_cut", st(fg=p.on_accent, bg=p.err)),
                 ("count_selected", st(fg=p.on_accent, bg=p.warn)), ("border_symbol", '"\u2502"'),
                 ("border_style", st(fg=p.pane))]),
        ("tabs", [("active", st(fg=p.on_accent, bg=p.accent, bold=True)),
                  ("inactive", st(fg=p.accent, bg=p.surface))]),
        ("mode", [("normal_main", st(fg=p.on_accent, bg=p.accent, bold=True)),
                  ("normal_alt", st(fg=p.accent, bg=p.surface)),
                  ("select_main", st(fg=p.on_accent, bg=p.ok, bold=True)), ("select_alt", st(fg=p.ok, bg=p.surface)),
                  ("unset_main", st(fg=p.on_accent, bg=p.magenta, bold=True)),
                  ("unset_alt", st(fg=p.magenta, bg=p.surface))]),
        ("status", [("perm_type", st(fg=p.accent)), ("perm_read", st(fg=p.warn)), ("perm_write", st(fg=p.err)),
                    ("perm_exec", st(fg=p.ok)), ("perm_sep", st(fg=p.muted)),
                    ("progress_label", st(fg=p.ink_high, bold=True)),
                    ("progress_normal", st(fg=p.accent, bg=p.surface)),
                    ("progress_error", st(fg=p.err, bg=p.surface))]),
        ("input", [("border", st(fg=p.accent)), ("value", st(fg=p.fg)), ("selected", st(fg=p.on_accent, bg=p.accent))]),
        ("cmp", [("border", st(fg=p.pane)), ("active", st(fg=p.on_accent, bg=p.accent))]),
        ("tasks", [("border", st(fg=p.pane)), ("hovered", st(fg=p.on_accent, bg=p.accent))]),
        ("which", [("mask", st(bg=p.surface)), ("cand", st(fg=p.accent)), ("rest", st(fg=p.muted)),
                   ("desc", st(fg=p.secondary)), ("separator_style", st(fg=p.hairline))]),
        ("help", [("on", st(fg=p.accent)), ("run", st(fg=p.magenta)), ("hovered", st(fg=p.on_accent, bg=p.accent)),
                  ("footer", st(fg=p.fg, bg=p.surface))]),
        ("notify", [("title_info", st(fg=p.ok)), ("title_warn", st(fg=p.warn)), ("title_error", st(fg=p.err))]),
    ]
    out = [head]
    for name, rows in sections:
        out.append(f"\n[{name}]\n")
        out += [f"{k} = {v}\n" for k, v in rows]
    rules = [("image/*", p.midnight), ("{audio,video}/*", p.magenta),
             ("application/{zip,rar,7z*,tar,gzip,xz,zstd,bzip*,lzma,compress,archive,cpio,arj,xar,ms-cab*}", p.warn),
             ("application/{pdf,doc,rtf}", p.ok)]
    out.append("\n[filetype]\nrules = [\n")
    out += [f'  {{ mime = "{m}", fg = "{c}" }},\n' for m, c in rules]
    out.append("]\n")
    return "".join(out)


def yazi_readme(p: PackPalette) -> str:
    return (f"# {p.name} for yazi\n\nPart of HUDdy Themes {PACK_VERSION} (MIT, David P. Rush), "
            f"generated by huddy-theme. `flavor.toml` holds the UI colours; "
            f"`tmtheme.xml` is the bat theme `{p.stem}` for code previews.\n")


# ------------------------------------------------------------------------------------------- the whole pack ----
def files(palettes: tuple[PackPalette, ...] = PACK_PALETTES) -> dict[str, str]:
    """Every generated theme file as ``{relative path: text}`` (1.1 paths unchanged for HUDdy)."""
    out: dict[str, str] = {}
    for p in palettes:
        d = _is_default(p)
        out[f"ghostty/{p.stem}"] = ghostty(p)
        out[f"bpytop/{p.slug}.theme"] = top_theme(p, "bpytop")
        out[f"btop/{p.slug}.theme"] = top_theme(p, "btop")
        out[f"obsidian/{p.stem}/theme.css"] = obsidian_css(p)
        out[f"obsidian/{p.stem}/manifest.json"] = obsidian_manifest(p)
        ext = "vscode/huddy-theme" if d else f"vscode/{p.slug}-theme"
        out[f"{ext}/themes/{p.stem}-color-theme.json"] = vscode_theme(p)
        out[f"{ext}/package.json"] = vscode_package(p)
        out[f"bat/{p.stem}.tmTheme"] = bat_theme(p)
        out[f"delta/{p.slug}.gitconfig"] = delta_gitconfig(p)
        out[f"eza/{p.slug}.yml"] = eza_theme(p)
        out[f"lazygit/{p.slug}.yml"] = lazygit_config(p)
        out[f"fzf/{p.slug}.fzfrc"] = fzf_opts(p)
        out[f"atuin/{p.slug}.toml"] = atuin_theme(p)
        out[f"yazi/{p.slug}.yazi/flavor.toml"] = yazi_flavor(p)
        out[f"yazi/{p.slug}.yazi/tmtheme.xml"] = bat_theme(p)
        out[f"yazi/{p.slug}.yazi/README.md"] = yazi_readme(p)
    return out


# The HUDdy Themes 1.1 theme files that 1.2 keeps byte for byte.
THEMES_11_FILES = ("ghostty/HUDdy", "bpytop/huddy.theme", "btop/huddy.theme", "obsidian/HUDdy/theme.css",
                   "obsidian/HUDdy/manifest.json", "vscode/huddy-theme/themes/HUDdy-color-theme.json",
                   "vscode/huddy-theme/package.json")


def write(out_dir: Path) -> list[str]:
    """Write the pack under ``out_dir``; returns the relative paths written (sorted)."""
    written = []
    for rel, text in files().items():
        target = out_dir / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
        written.append(rel)
    return sorted(written)


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1:
        print("usage: python -m huddy_theme.pack <out dir>", file=sys.stderr)
        return 2
    for rel in write(Path(args[0])):
        print(rel)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
