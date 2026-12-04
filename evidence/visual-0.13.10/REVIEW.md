# Review, ops-web 0.13.10: the Computer actions panel never covers card content

Every number below is from the files in this folder (BotMachine, Dec 3, 2026, ET).

## The fault (control, 0.13.9's stylesheet)

- `control/geo/`: at 1440x900 with Computer actions on (Ops.app's window), 0.13.9 pins the whole panel (about 212 px) at the bottom
  (top at y = 688), over the lowest card rows: 39 card-content hits per theme (78 in all; examples at rest: the "Apps"
  row and the sample-notes path). At rest alone (`control/summary-css139-actions-on.txt`)
  7 hit points over 5 cards per theme. With actions off, and at the other sizes, 0.13.9 has no hits.
- `app/compare-0.13.9-app.txt`: the real Ops.app windows. With actions off, 0.13.10 is pixel-identical to 0.13.9 (mean
  difference 0); with actions on the windows differ only at the bottom (bottom 120 px 7.15 HUDdy / 6.25 Slate), where 0.13.9's
  pinned panel covered the cards and 0.13.10 shows the cards.

## 0.13.10

- `geo/`: 20 views (HUDdy and Slate; 1024x768, 1280x800, 1440x900, 1680x1050, 1920x1080; actions off and on), swept over the
  whole scroll range in 10 px steps: **card content under the panel 0 at every size, at rest and at every step**; pinned
  button crossings 0. Flowing panels pass the window edge only while scrolled, like any content.
- Where the panel is, at rest (`web/summary-actions-*.txt`):
  - 1440x900, actions off: pinned at the bottom (top 828, 72 px), below every card (cards end at 776 in Chromium, 799 in
    Ops.app's WebKit). As in 0.13.8 and 0.13.9.
  - 1440x900, actions on: in the page after the cards (top 877); its buttons are wholly below the window until you scroll.
  - 1280x800 (top 917) and 1024x768 (top 1265): after the cards, wholly below the window at rest.
  - 1680x1050 and 1920x1080: the side panel (top 136), unchanged.
  - All five buttons whole everywhere: crossing 0 at rest in all 20 views.
- `appgeo/`: the real Ops.app 0.12.0 at 1440x900, WKWebView geometry: actions off pinned (sticky, top 828, cards end 799),
  actions on in the page (top 877, buttons 1044–1079), both themes. The window was in the background (document hidden), so
  these also show the timer fallback at work: a background window gets no animation frames, and the first build pinned
  nothing there; that is why the check also runs on a 120 ms timer.
- Cards: every view `aligned=yes` (rows share a top, equal widths), gaps 18 px across and down. No `#ffffff` in any view or
  page (`whites={}`), no text below 4.5:1, no clipped text, no word cut mid-word, no horizontal scroll, no page errors.
- Labels at 1280: 4 wrapped at their `<wbr>` points, 0 cut or with an ellipsis, as in 0.13.9.
- Other pages (`web/shots/page-*`): the models plan and the Grok Bot window, HUDdy and Slate, 1440x900 and 1280x800: status
  200, the same checks all 0.

## Verdict

The panel never covers card content at any of the five sizes, in either theme, with actions off or on, at rest or while
scrolling, in Chromium and in the real Ops.app. Ops.app with actions off looks exactly as in 0.13.9.
