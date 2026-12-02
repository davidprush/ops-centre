# huddy-theme 0.2.0

This package is the single source of the **HUDdy Soft Contrast** and **GitHub Dark** design tokens. It follows App Design Template 1.1 and matches NuzeHub TUI 0.2.3.

One palette definition feeds every output:

- web CSS variables
- Textual TCSS and `Palette.textual()`
- truecolor ANSI, 256-colour and 16-colour terminal maps
- the option and section glyphs
- `force_truecolor()`
- the checks that keep it all honest

## Install

```zsh
pip install huddy_theme-0.2.0-py3-none-any.whl            # tokens, CSS, TCSS, terminal maps (no Textual)
pip install 'huddy_theme-0.2.0-py3-none-any.whl[tui]'     # + Textual / Rich for Palette.textual()
```

Python 3.11 to 3.13. The `tui` extra pins `textual>=8.2,<9` and `rich>=14,<15`.

## Themes

| id | name | notes |
|---|---|---|
| `huddy` | HUDdy | default. The legacy id `gods-eye-hud` still loads it. |
| `github-dark` | GitHub Dark | the second theme |

HUDdy tokens:

| token | value |
|---|---|
| background | `#080e19` |
| surface | `#0d192c` |
| panel | `#112138` |
| foreground | `#c2cfdc` |
| muted | `#7d93ad` |
| primary / accent | `#5ee1ff` |
| secondary | `#93a8bf` |
| success | `#3dffa8` |
| warning | `#ffb547` |
| error | `#ff5470` |

Template 1.1 roles: ink-high `#d6e4f2`, hairline `#1b2e41`, pane border `#275e6d`, selected tint `#142c3d`, on-accent `#080e19`.

## Usage

```python
import huddy_theme as ht

p = ht.get("huddy")                  # Palette; unknown ids give HUDdy
p.tokens()                           # {"background": "#080e19", ..., "branch-1": "#5ee1ff", ...}
ht.selection_tokens(p)               # {"block-cursor-foreground": "#080e19", "block-cursor-background": "#5ee1ff"}

from huddy_theme import export
export.css()                         # :root, [data-theme="huddy"] { --bg: #080e19; ... }
export.tcss("github-dark")           # Textual variables
export.ansi("huddy")                 # 16 ANSI colours for a terminal profile (ANSI 15 = #d6e4f2, never #ffffff)
export.terminal_map("huddy", "256")  # role -> xterm-256 index (byte-identical to NuzeHub TUI 0.2.3)

theme = p.textual()                  # textual.theme.Theme (needs the [tui] extra)
```

The files shipped in `huddy_theme/data/` are `huddy-theme.css`, `huddy.tcss`, `github-dark.tcss` and `tokens.json`. Read them with `ht.data_text(name)`.

### Truecolor over ssh

ssh does not forward `COLORTERM`, so a TUI reached over ssh from Ghostty would drop to 256 or 16 colours. Call `force_truecolor()` before your Textual `App` is created. It reads only the environment:

- it sets `COLORTERM=truecolor` when `TERM` is `xterm-ghostty` or `xterm-kitty`, when `TERM_PROGRAM=ghostty` or `KITTY_WINDOW_ID` is set, or when `TERM` names `direct` or `truecolor`
- it does nothing when no such signal is present
- it never overrides `NO_COLOR`

### Fallbacks

`fallback_palette(p, "256")` and `fallback_palette(p, "standard")` return the palette mapped to the Template §6.4 colours. In 256 colours, the background, surface and panel stay distinct.

### Glyphs

`◆` selected, `◇` unselected, `■` section, `□` empty. `asciify()` gives the ASCII stand-ins for non-UTF-8 terminals.

## Checks

`huddy_theme.checks.run_all()` runs every check and returns their failures:

- token mismatches against the frozen sources
- the ±2° hue guard for the 1.0→1.1 HUDdy changes
- no `#ffffff` in HUDdy
- the selection rule, and `foreground_on_accent()` to flag `$foreground` on an accent fill
- contrast of at least 4.5:1 for the text pairs, in truecolor and in the fallback maps

## Configuration

None. The theme id comes from the app (Ops apps read `theme` from `~/.config/ops-centre/shared.json`, see `ops-core`).

## 0.2.0 (S24): HUDdy Slate, opt-in

`huddy-theme` 0.2.0 adds **HUDdy Slate** (`slate`): frame `#06090f`, panel `#090e18`, body `#d9e4f1`, accent `#78c8dc`,
dark text (`#090e18`) on the accent for selected rows. It is opt-in only: `PALETTES` / `NAMES` are unchanged (HUDdy,
GitHub Dark), Slate lives in `OPT_IN` / `ALL_PALETTES`, and the HUDdy and GitHub Dark tokens, CSS, TCSS and ANSI maps
are byte-identical to 0.1.0. `huddy_theme.pack.files()` generates the HUDdy Themes 1.2 files (Ghostty, btop, bpytop,
VS Code, Obsidian, and the new bat, delta, eza, lazygit, fzf, Atuin and yazi exporters, each for HUDdy and Slate); the
HUDdy files of the 1.1 set are byte-identical to HUDdy Themes 1.1.

## License

MIT, Copyright (c) 2026 David P. Rush. The palettes, fallback maps and `force_truecolor()` are carried over from NuzeHub TUI 0.2.3 (same author, same license).
