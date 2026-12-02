# ops-tui 0.1.15 (`ops`)

The Ops Centre fleet view in the terminal. Read-only: it reads the collector cache and never changes a machine.
HUDdy is the default theme; GitHub Dark is the alternative (`t` switches).

Requires Python 3.11 to 3.13, `textual>=8.2,<9`, `rich>=14,<15`, `huddy-theme[tui]>=0.2,<0.3`, `ops-core>=0.1.1,<0.11`,
`ops-agent>=0.1.0,<0.11`.

```zsh
ops                      # the TUI
ops --theme github-dark
ops --ascii              # ASCII glyphs (* + x .); automatic when the terminal is not UTF-8
ops about                # package versions and the default theme
```

## Screens

- **Fleet**: one row per machine: glyph, name, health chip, CPU, RAM, swap, temperature, link (TB / Wi-Fi / LAN),
  and a note (app health summary or the `OBSERVE-ONLY` badge for MediaServer).
- **Detail** (`enter`): the full sample, app health, roles, volume states and last seen in ET.
- **Settings** (`3`): read-only, every value with where it came from.
- **Library** (`4`): "not onboarded" in 0.1.0.
- Menu bar (`F10`, see-through menus), tabs `1`-`4`, alerts (`a`, `enter` acknowledges, `A` all), `r` refresh, `q`.
- The status bar shows a THEME chip and the last refresh in ET; one activity line sits above it.
- `m`, `L`, `D` are reserved: they print "actions arrive in a later stage" and change nothing.

When the collector cache is missing the TUI shows this Mac's own agent and `OFFLINE · last seen … ET`.

Over ssh from Ghostty, `COLORTERM` is not forwarded; `ops` forces truecolor itself before Textual starts. Nothing
needs to preset `COLORTERM`.

## Screenshots

- Fleet, HUDdy, 120x40 (screenshot kept in the release evidence bundle, not in this repository)
- Detail, GitHub Dark, 120x40 (screenshot kept in the release evidence bundle, not in this repository)
- See-through menu, HUDdy, 80x24 (screenshot kept in the release evidence bundle, not in this repository)
- Real Ghostty over ssh (screenshot kept in the release evidence bundle, not in this repository)

MIT licence. Copyright (c) 2026 David P. Rush.
