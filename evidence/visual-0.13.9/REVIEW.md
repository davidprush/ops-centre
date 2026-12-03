# Review, Ops Centre 0.13.9 visual evidence

## Fix 1: short windows (800 px tall or less), Computer actions on

- **Choice:** not pinned at 800 px tall or less (it flows after the cards); pinned as in 0.13.8 at 801 px and taller. A
  collapsed bar would still be pinned over the bottom of the cards, and needs script and `aria-expanded` state across the live
  refresh; flowing hides nothing and needs neither.
- 1024x768, HUDdy and Slate, actions off and on: the panel is `position: relative`, its top at y = 1265 (below the window), all
  5 buttons below the edge at rest, 0 crossing. Card content under the panel: **0 overlaps, 0 hit-test hits** at rest
  (123 card leaves checked), and **0 hits over the whole scroll sweep** (284 steps with actions on, 272 off).
- 1280x800: same (panel at y = 917, below the window; 0 overlaps, 0 hits).
- 1440x900 (Ops.app's size): pinned exactly as in 0.13.8 (actions off: 828–900; on: 682–900), 0 buttons crossing the edge at
  rest and **0 crossings over the whole sweep** (the 0.13.8 check). The real Ops.app windows match the 0.13.8 release's Ops.app
  windows: mean difference 0.08/255 over the window and 0 over the bottom 120 px (`app/compare-0.13.8-app.txt`), and they
  match the headless captures (about 3/255, `app/compare-headless.txt`).
- In flowing windows the panel scrolls past the bottom edge like any content (3–4 sweep steps where a button is part-way
  through the edge); that is ordinary scrolling, not a pinned panel cutting its own buttons.
- 1680 and 1920: the side-panel layout, unchanged (0 overlaps).
- **Control (0.13.8 CSS):** at 1024x768 the pinned panel covers card content: 34 hit-test hits at rest with actions on (10 off),
  and 2265 / 1059 hits over the sweeps; at 1280x800, 24 with actions on. The check catches the fault.
- **Seen, not changed (kept as in 0.13.8, as the brief asked):** at 1440x900 with actions on, the pinned 218 px panel sits over
  the bottom of the cards at rest (14 card leaves: the drive rows "SSD … mounted"); they show when the page is scrolled. With
  actions off (72 px) nothing is covered. David may want to decide whether the 1440x900 actions-on panel should also be compact.

## Fix 2: host and path labels at 1280, 1440 and 1680

- 13 labels per capture (5 LAN addresses, 3 TB addresses, 3 "TB to …" labels, 2 Ethernet), HUDdy and Slate, all five sizes,
  actions off and on: **0 cut** (text width against box width, sub-pixel included), **0 with an ellipsis style, 0 "…"**,
  **0 line breaks between two letters or digits**, 0 outside their card.
- 1280: the three `tb.host-*.example.test` addresses wrap onto two lines after a dot (`<wbr>` after each `.`, `/`, `:`), and
  "TB to AlphaPro" wraps at the space. 1440 and 1680: every label fits on one line.
- **Control (0.13.8 CSS):** "TB to AlphaPro" is cut at 1280 (text 78.7 px in a 72.5 px box, ellipsis), and all 13 labels carry
  the ellipsis style. The fixture's TB addresses fit at 1280 in 0.13.8; David's real names are longer, which is where
  `tb.host-a.example.te…` came from. 0.13.9 has no ellipsis on these labels at all.

## The 0.13.8 checks, on all 20 captures (0.13.9; each checked as the window and as the whole page)

- 0 words split across lines; 0 pure-white (`#ffffff`) elements; 0 text below 4.5:1 contrast; 0 clipped text; no horizontal
  scroll; 0 page errors; 0 Computer actions buttons crossing the bottom edge at rest; role names never cut; the key-not-installed
  alert stays amber / Warn.
