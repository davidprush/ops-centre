# Visual review: Ops Centre 0.13.6 (my own notes)

Reviewed on 2026-12-03, about 07:10 to 07:55 ET. Everything was rendered on BotMachine only. HUDdy is the default theme and Slate is opt-in, and both were captured for every view. INDEX.md lists every file.

## How I reviewed
The PNGs could not be opened from my side, so I did not look at them by eye. Instead I checked the same things by measuring them:
- **Web:** I ran a DOM analyzer inside each page. For every visible text element it computes the contrast ratio against the background actually behind it. It also lists computed colours that equal #ffffff, and checks horizontal scroll, elements that run off the right edge, clipped text, spacing gaps between sibling cards, and the left edges of cards in a row. It also writes the rectangle of each tile. Results are in web/summary-*.txt and web/analysis-*.json.
- **TUI:** I parsed each exported SVG into a character grid with the fg/bg colour of every glyph, worked out the contrast of each colour pair, and flagged #ffffff. I then read every grid as text to check content and alignment. Results are in tui/tui-checks.txt.
- **Pixels:** I counted pure #ffffff pixels in all 150 PNGs (web pages, tiles and TUI). Results are in pixel-scan.txt.

## Web: 28 page captures (×2 with full page = 56 PNGs) and 48 tile PNGs, 6 states
- Contrast: 0 text elements below 4.5:1 and 0 below 3:1, in every page, state, theme and viewport.
- #ffffff: none in computed colours, and 0 white pixels in all 56 page PNGs and all 48 tile PNGs.
- Layout: no horizontal scroll and nothing off the right edge at 1440, 1280 or 1024. Clipped text 0, spacing-inconsistent 0, misaligned 0, console errors 0.
- Tiles: Library, Backups and Dirlume sit on one row with the same top edge (y=1542) and the same width (331 px). Their heights match each other in every state: 222 with data, 124 for no access / no destination, 75 when empty. That means the cards stay aligned when content shrinks.
- Backups states:
  - tm-newest shows an age with "ago".
  - not mounted, no access and no destination show "—" with no "ago". This is the same rule as the TUI fix.
- Host allowlist: checked live on port 18590 after confirming the port was free (web/host-allowlist.txt, web/port-check.txt).
  - 200 for 127.0.0.1, localhost and [::1], each with and without the port.
  - 421 for evil.example, evil.example:port, 0.0.0.0:port, localhost:1 and a missing Host.

## TUI: 46 views (23 HUDdy + 23 Slate)
- Truecolor views (fleet, detail, settings, library, themes, alerts, the F10 menu, row selection, all 5 backup states, 80x24 and 120x40):
  - 0 #ffffff glyphs and 0 white pixels;
  - lowest text contrast 5.12:1 in HUDdy and 4.96:1 in Slate;
  - bars 5.12 (HUDdy) and 4.96 (Slate).
- Library tab, fix 1: tm-notmounted, tm-noaccess and tm-nodest read `last snapshot — · check not mounted / no access / no destination`, and the word "ago" does not appear. tm-newest reads `last snapshot 50 min ago`. With no Dirlume age the line reads `Index —`.
- Library tab, fix 2: the Dirlume block (version; State, Index, Pending; Plan hash approved, Undo journals, Work SSD) and the Drives block (AirHub SSD Work and Models with GB free, AlphaPro SMB Work unknown) match the web tiles for the same state. Empty state shows `Library: no data yet`, `Dirlume · no data yet`, and Drives absent/unknown.
- 16-colour bars, fix 4: the menubar and status bar render at 5.72:1 (#aaaaaa on #0000aa) in HUDdy and Slate, and the bar labels are no longer #ffffff.
- Alignment: in every grid the panel borders close on the same column on every row, the tab row and bars span the full width, and the table columns in Fleet line up. Wide characters cause no ragged right edge.

## Findings (outside the four fixes; recorded, not changed)
1. **16-colour body text is #ffffff.** Under the 16-colour palette, the body text inside panels maps to ANSI bright white. That is 85 glyphs on Fleet and 262 on Library: 2,813 and 8,410 white pixels, in both themes. The bars are fixed, as the brief asked. Fixing the body would change the 16-colour body palette, which is outside this round's scope. I suggest it for the next round.
2. **256-colour bars are 3.84:1** (#8787af on #303030) in both themes. Truecolor and 16-colour pass. Also suggested for the next round.
3. **One low pair at 2.42–2.74:1 in settings and ascii at 80x24.** This is a single scrollbar thumb glyph, not text. It is a pre-existing Textual scrollbar colour.
4. **Ops.app was not launched.** The "opsapp" captures are the ops-web page at Ops.app's 1280x800 window size, because Ops.app embeds that page. Ops Web.app is byte-identical to 0.13.5.

## Fixed during review
The first pixel scan flagged 46 TUI PNGs. The cause was the browser's default white page showing around Rich's rounded window frame (a constant 3,293 or 5,052 pixels per image, whatever the theme). It was not app content. I re-rendered the PNGs on a dark page (tools/svg2png136.zsh), and now only the 4 PNGs in finding 1 have any #ffffff.
