# Review: Ops Centre 0.13.8 visual evidence

All times ET, 3 Dec 2026. Fixture `review`; HUDdy (default) and Slate (opt-in).

## Fix 1: the key-not-installed alert row is amber

- On every capture (40 of 40: 2 themes x 5 sizes x actions off/on) the alerts feed row "botmachine: ops-read key not
  installed there (SSHush › Install on host)" is `alert warn` with the tag **Warn**, though the state file stores it as
  `red` (rule `conn-key-refused`, as an older collector left it). The BotMachine card's "Key not installed" badge is amber
  (warn) as before, so the two now match. Clips: `web/clips/alerts-*`.

## Fix 2: no Computer actions button is cut by the bottom of the window

- Below 1600 px the compact actions panel is sticky at the bottom of the window until its own place scrolls into view.
- Geometry sweep (`geo/`): 0 buttons crossing the bottom edge at any scroll position, in HUDdy and Slate at 1024x768,
  1280x800 and 1440x900, actions off and on (2,438 scroll positions, 5 buttons each).
- First try, only the button row sticky (`geo-control-first-try/`): 200 crossings (110 off, 90 on). At 1440x900 the
  buttons sat just below the window at rest and were cut after 10 px of scroll, which is the cut David saw. A sticky row
  cannot rise above its own panel's top, so the whole panel is sticky instead.
- At rest (`web/summary-*`): 0 crossing and 0 wholly-below buttons on all 40 captures. At 1440x900 the panel sits at
  y 828-900 (actions off) and 682-900 (actions on, with the scratch fleet's machine list).
- The real Ops.app window (`app/`, 1440x900, HUDdy and Slate, actions off and on) matches the headless capture of the same
  page: mean difference 2.9-3.4 of 255 over the window and 1.2-2.0 over its bottom 120 px (font rendering only), so the
  same whole panel is at its bottom edge.
- Trade-off: at 1024x768 with actions on, the pinned panel takes 218 px of the 768 px window until you scroll to it.

## Fix 3: the full role name, no ellipsis

- Five-column cards (1280, 1440, 1680): "Second Brain Wikipedia library" is shown in full on two lines, wrapped at a space.
  At 1024 (three columns) and 1920 it fits on one line. 0 role names cut on all 40 captures. Clips: `web/clips/cards-*`.
- Control (`control/`, 0.13.7's CSS): the same name is cut ("…") at 1280, 1440 and 1680 in both themes, so the check
  catches it.

## The 0.13.7 checks, unchanged

- 0 mid-word breaks, 0 pure-white elements, 0 text below 4.5:1, no horizontal scroll, 0 clipped text, 0 page errors, on
  the window and the whole page of every capture.
