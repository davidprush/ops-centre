"""S24 Part A (huddy-theme 0.2.0): the opt-in HUDdy Slate tokens (Ops Brief S24 §2), the default maps byte-identical to
0.1.0, and the HUDdy Themes 1.2 pack (1.1 files byte for byte, Slate variants, the row-21 exporters round-trip)."""

from __future__ import annotations

import hashlib
import json
import plistlib
import re
import tomllib
from pathlib import Path

import pytest

import huddy_theme as ht
from huddy_theme import checks, export, pack
from huddy_theme.palette import FALLBACK_256, SLATE_EXTRAS

FIX = Path(__file__).parent / "fixtures"
WHITE = re.compile(r"#(?:ffffff|fff)(?![0-9a-fA-F])", re.IGNORECASE)
DATE_FIRST = re.compile(r"(^|/)\d{4}-?\d{2}-?\d{2}")
# huddy-theme 0.1.0 shipped data files (sha256 of the 0.1.0 bytes).
DATA_010 = {
    "huddy-theme.css": "298e1baacadf446fed177f93018cd18c4722c275f0987f91ae18c0fa39ccdb7b",
    "huddy.tcss": "97782762b82506c18df19c1a2eccbece6976d29072d413b0378a2a13cd631cea",
    "github-dark.tcss": "2434202fb2477a2dda507de16a61fd87d15de824bbb3ab02e7260b790962d919",
    "tokens.json": "e05de6198aea4bdbd72dbc8d4ece3d53aa385ee034419d7910c3c2d773ad3e2b",
}
SECTION2 = {  # S24 §2 table, role -> hex
    "background": "#090e18", "surface": "#10192b", "panel": "#16233c", "foreground": "#d9e4f1",
    "ink_high": "#e2ebf6", "muted": "#7d93ad", "secondary": "#93a8bf", "primary": "#78c8dc", "accent": "#78c8dc",
    "on_accent": "#090e18", "pane_border": "#355866", "hairline": "#162139", "selected_tint": "#1a2a3d",
    "success": "#3dffa8", "warning": "#ffb547", "error": "#ff5470",
}


@pytest.fixture(scope="module")
def files() -> dict[str, str]:
    return pack.files()


def test_version_0_2_0():
    from importlib.metadata import version

    assert ht.__version__ == "0.2.0" == version("huddy-theme")


def test_slate_tokens_exactly_section_2():
    for role, value in SECTION2.items():
        assert getattr(ht.SLATE, role) == value, role
    assert (ht.SLATE.id, ht.SLATE.name, ht.SLATE.dark) == ("slate", "HUDdy Slate", True)
    assert SLATE_EXTRAS["web-frame"] == "#06090f" and SLATE_EXTRAS["corner-bracket"] == "#5c9aab"
    assert SLATE_EXTRAS["bright-cyan"] == "#a0d8e6" and SLATE_EXTRAS["glass"] == "#0e1727"
    assert SLATE_EXTRAS["glass-rgba"] == "rgba(9, 14, 24, 0.55)"
    # derived values in §2 come out of the stated mixes
    assert ht.mix("#090e18", "#78c8dc", 0.4) == "#355866" and ht.mix("#090e18", "#78c8dc", 0.75) == "#5c9aab"
    assert ht.mix("#090e18", "#10192b", 0.78) == "#0e1727" and pack.bright("#78c8dc") == "#a0d8e6"


def test_slate_contrast_table_and_selection_rule():
    assert checks.slate_contrast_mismatches() == []
    assert all(ok for *_x, ok in checks.slate_contrast_report())
    assert ht.SLATE.selection_tokens() == {"block-cursor-foreground": "#090e18", "block-cursor-background": "#78c8dc"}
    assert checks.contrast_failures(ht.SLATE) == []


def test_slate_ansi_and_terminal_section_2():
    assert export.ansi("slate") == ("#2e3744", "#ff5470", "#3dffa8", "#ffb547", "#64d2ff", "#c792ff", "#78c8dc",
                                    "#93a8bf", "#7d93ad", "#ff879b", "#77ffc2", "#ffcb7e", "#92e0ff", "#d8b3ff",
                                    "#a0d8e6", "#e2ebf6")
    assert export.terminal_colours("slate") == {
        "background": "#090e18", "foreground": "#d9e4f1", "cursor-color": "#78c8dc", "cursor-text": "#090e18",
        "selection-background": "#1a2a3d", "selection-foreground": "#e2ebf6", "split-divider-color": "#355866"}
    assert export.ansi("slate") == pack.PACK_SLATE.ansi


def test_slate_is_opt_in_only_and_defaults_unchanged():
    assert ht.DEFAULT == "huddy" and ht.get(None) is ht.HUDDY and ht.get("nope") is ht.HUDDY
    assert ht.NAMES == ["huddy", "github-dark"] and ht.PALETTES == (ht.HUDDY, ht.GITHUB_DARK)
    assert set(ht.BY_ID) == {"huddy", "github-dark"} and "slate" not in FALLBACK_256
    assert ht.get("slate") is ht.SLATE and ht.OPT_IN_IDS == ("slate",) and ht.ALL_PALETTES[-1] is ht.SLATE
    assert [ht.next_theme(t) for t in ("huddy", "github-dark", "slate")] == ["github-dark", "huddy", "huddy"]
    assert export.ansi("github-dark") is None and export.terminal_map("slate", "256")["focus"] == 116


@pytest.mark.parametrize("name", sorted(DATA_010))
def test_default_data_files_byte_identical_to_0_1_0(name):
    assert hashlib.sha256(ht.data_text(name).encode("utf-8")).hexdigest() == DATA_010[name]


def test_default_exports_byte_identical_to_0_1_0():
    assert export.css_all() == ht.data_text("huddy-theme.css")
    assert export.tcss("huddy") == ht.data_text("huddy.tcss") and export.tcss("github-dark") == ht.data_text(
        "github-dark.tcss")
    assert "slate" not in export.css_all()


def test_slate_data_files_match_the_code():
    assert ht.data_text("huddy-slate.css") == export.css_slate()
    assert ht.data_text("slate.tcss") == export.tcss("slate")
    tok = json.loads(ht.data_text("tokens-slate.json"))["slate"]
    assert tok["ansi"] == list(export.SLATE_ANSI) and tok["terminal"] == export.SLATE_TERMINAL
    css = export.css_slate()
    assert css.count("{") == 1 and '[data-theme="slate"]' in css and ":root" not in css
    assert "--color-bg: #06090f;" in css and "--surface-solid: #090e18;" in css and "--color-accent-fg: #090e18;" in css
    assert checks.foreground_on_accent(export.tcss("slate")) == []


def test_no_white_anywhere_in_slate_or_default_files(files):
    texts = [export.css_all(), export.css_slate(), export.tcss("slate"), *files.values(),
             ht.data_text("tokens-slate.json"), ht.data_text("vscode-theme.template.json"),
             ht.data_text("obsidian.template.css")]
    assert [t[:60] for t in texts if WHITE.search(t)] == []
    assert checks.palette_white(ht.SLATE) == []


def test_pack_keeps_the_themes_1_1_files_byte_for_byte(files):
    sums = dict(line.split()[::-1] for line in (FIX / "themes-1.1.sha256").read_text().splitlines())
    assert sorted(sums) == sorted(pack.THEMES_11_FILES)
    for rel in pack.THEMES_11_FILES:
        assert files[rel].encode("utf-8") == (FIX / "themes-1.1" / rel).read_bytes(), rel
        assert hashlib.sha256(files[rel].encode("utf-8")).hexdigest() == sums[rel], rel


def test_pack_file_set_and_names(files):
    for tool in ("ghostty", "bpytop", "btop", "obsidian", "vscode", "bat", "delta", "eza", "lazygit", "fzf", "atuin",
                 "yazi"):
        mine = [k for k in files if k.startswith(tool + "/")]
        assert any("lat" in k for k in mine) and any("lat" not in k for k in mine), tool  # Slate + default each
    assert len(files) == 32 and not [k for k in files if DATE_FIRST.search(k)]
    assert files["yazi/huddy-slate.yazi/tmtheme.xml"] == files["bat/HUDdy-Slate.tmTheme"]


def test_slate_variants_of_the_1_1_exporters(files):
    g = files["ghostty/HUDdy-Slate"]
    assert [ln.split("=", 2)[2] for ln in g.splitlines() if ln.startswith("palette")] == list(export.SLATE_ANSI)
    for k, v in export.SLATE_TERMINAL.items():
        assert f"{k} = {v}\n" in g
    for prog in ("btop", "bpytop"):
        t = files[f"{prog}/huddy-slate.theme"]
        assert 'theme[main_bg]="#090e18"' in t and 'theme[selected_bg]="#1a2a3d"' in t and 'theme[title]="#78c8dc"' in t
    vs = json.loads(files["vscode/huddy-slate-theme/themes/HUDdy-Slate-color-theme.json"])
    assert vs["name"] == "HUDdy Slate" and vs["colors"]["editor.background"] == "#090e18"
    assert vs["colors"]["button.foreground"] == "#090e18" and vs["colors"]["button.background"] == "#78c8dc"
    assert vs["colors"]["terminal.ansiBrightCyan"] == "#a0d8e6"
    hud = json.loads(files["vscode/huddy-theme/themes/HUDdy-color-theme.json"])
    assert list(vs["colors"]) == list(hud["colors"])  # same keys, same order
    pkg = json.loads(files["vscode/huddy-slate-theme/package.json"])
    assert pkg["name"] == "huddy-slate-theme" and pkg["contributes"]["themes"][0]["label"] == "HUDdy Slate"
    css = files["obsidian/HUDdy-Slate/theme.css"]
    assert "--color-base-00: #090e18;" in css and "--text-on-accent: #090e18;" in css and "{" in css
    assert json.loads(files["obsidian/HUDdy-Slate/manifest.json"])["name"] == "HUDdy Slate"


@pytest.mark.parametrize("p", pack.PACK_PALETTES, ids=lambda p: p.slug)
def test_bat_and_yazi_tmtheme_round_trip(files, p):
    doc = plistlib.loads(files[f"bat/{p.stem}.tmTheme"].encode("utf-8"))
    glob = doc["settings"][0]["settings"]
    assert doc["name"] == p.stem and (glob["background"], glob["foreground"], glob["caret"]) == (p.bg, p.fg, p.accent)
    assert glob["selection"] == p.sel and len(doc["settings"]) > 20
    assert {r["settings"].get("foreground") for r in doc["settings"][1:]} <= set(p.roles().values())


def _gitconfig(text: str) -> dict[str, str]:
    out = {}
    for ln in text.splitlines():
        m = re.match(r"^    ([a-z-]+) = (.*)$", ln)
        if m:
            out[m.group(1)] = m.group(2).replace('"', "")
    return out


@pytest.mark.parametrize("p", pack.PACK_PALETTES, ids=lambda p: p.slug)
def test_delta_round_trip(files, p):
    text = files[f"delta/{p.slug}.gitconfig"]
    assert f'[delta "{p.slug}"]' in text
    cfg = _gitconfig(text)
    assert cfg["syntax-theme"] == p.stem and cfg["file-style"] == f"{p.accent} bold"
    assert cfg["line-numbers-plus-style"] == p.ok and cfg["minus-style"] == f"syntax {pack.mix(p.bg, p.err, 0.18)}"


@pytest.mark.parametrize("p", pack.PACK_PALETTES, ids=lambda p: p.slug)
def test_eza_round_trip(files, p):
    text = files[f"eza/{p.slug}.yml"]
    kinds = text.split("filekinds:", 1)[1].split("\n\n", 1)[0].split("\n" + "perms:", 1)[0]
    found = dict(re.findall(r'^  ([a-z_]+): \{foreground: "(#[0-9a-f]{6})"', kinds, re.M))
    assert found["directory"] == p.accent and found["executable"] == p.ok and found["normal"] == p.fg
    assert re.search(r'^header: \{foreground: "' + p.accent, text, re.M) and "colourful: true" in text


@pytest.mark.parametrize("p", pack.PACK_PALETTES, ids=lambda p: p.slug)
def test_lazygit_round_trip(files, p):
    rows = dict(re.findall(r'^    ([A-Za-z]+): \["(#[0-9a-f]{6})"', files[f"lazygit/{p.slug}.yml"], re.M))
    assert rows["activeBorderColor"] == p.accent and rows["selectedLineBgColor"] == p.sel
    assert rows["cherryPickedCommitFgColor"] == p.on_accent and rows["defaultFgColor"] == p.fg


@pytest.mark.parametrize("p", pack.PACK_PALETTES, ids=lambda p: p.slug)
def test_fzf_round_trip_and_dark_text_on_accent(files, p):
    text = files[f"fzf/{p.slug}.fzfrc"]
    assert all(ln.startswith("--color=") for ln in text.splitlines())
    colours = dict(kv.split(":", 1) for ln in text.splitlines() for kv in ln[len("--color="):].split(","))
    assert (colours["fg"], colours["bg"], colours["bg+"], colours["fg+"]) == (p.fg, p.bg, p.accent, p.on_accent)


@pytest.mark.parametrize("p", pack.PACK_PALETTES, ids=lambda p: p.slug)
def test_atuin_and_yazi_round_trip(files, p):
    a = tomllib.loads(files[f"atuin/{p.slug}.toml"])
    assert a["theme"]["name"] == p.slug and a["colors"]["Base"] == p.fg and a["colors"]["Title"] == p.accent
    y = tomllib.loads(files[f"yazi/{p.slug}.yazi/flavor.toml"])
    assert y["mgr"]["hovered"] == {"fg": p.on_accent, "bg": p.accent}
    assert y["mode"]["normal_main"] == {"fg": p.on_accent, "bg": p.accent, "bold": True}
    assert y["mgr"]["border_style"] == {"fg": p.pane} and len(y["filetype"]["rules"]) == 4


def test_pack_cli_writes_the_set(tmp_path, capsys):
    assert pack.main([str(tmp_path)]) == 0
    written = sorted(str(p.relative_to(tmp_path)) for p in tmp_path.rglob("*") if p.is_file())
    assert written == sorted(pack.files()) == capsys.readouterr().out.split()
    assert pack.main([]) == 2


def test_force_truecolor_over_ssh_without_colorterm():
    env = {"TERM": "xterm-ghostty", "SSH_CONNECTION": "set"}
    ht.force_truecolor(env)
    assert env.get("COLORTERM") == "truecolor"
