# Visual review: Ops Centre 0.13.7

## Result

Every 0.13.7 capture passes: 0 mid-word breaks, 0 pure-white pixels in text or backgrounds, one heading style per
page, no text below 4.5:1, no horizontal scroll, no clipped or off-screen text, consistent spacing, 0 misaligned
cards and 0 page errors. This holds for states review, full and empty, HUDdy and Slate, at 1024, 1280 and 1440 px.

## By item

- **2 Ops.app offline view.** The real Ops.app 0.12.0, launched on BotMachine's console with ops-web stopped, shows
  the HUDdy local view: a "botmachine · local view" card, an amber OFFLINE chip, CPU, Memory as "used / total GB"
  (10.9 / 16 GB on BotMachine; David's AirHub reads like 17.2 / 24 GB), swap used, Thunderbolt, Ollama (muted when
  not answering), the sample time and the root disk. Slate is opt-in, and its rendering is captured too. Online,
  Ops.app shows the fleet page from this Mac's ops-web. Local-view checks at all three widths and both themes:
  0 mid-word breaks, 0 white, IBM Plex Sans heading, no horizontal scroll.
- **3 No mid-word breaks at 1024 px.** 0 in every capture (as many as 457 words checked per page). In the control
  run, 0.13.6's CSS breaks 2-3 words per page (BotMachine and MediaServer in the machine-name cells), which matches
  what David saw.
- **6 KEY REFUSED.** The badge reads "Key not installed", and the alert says where to fix it: "ops-read key not
  installed there (SSHush › Install on host)".
- **7 MediaServer observe-only.** Its card has the muted tone with an "Observe" chip, and its alert has the muted
  "Observe" tag. Neither is red, in any capture.
- **8 Alert dates.** An alert from an earlier day carries its date (for example "Dec 1, 1:22 PM ET · last 1:31 PM ET").
- **9 'Fleet uptime'** is now "Online now".
- **10 Dirlume tile.** With only a version known, it reads "Dirlume has not written a status file yet; only its installed
  version is known."
- **11 Computer actions** (scratch actions fleet, HUDdy and Slate at 1024, 1280 and 1440). Each panel has 4 "dry run"
  tags and 0 stray '·'. With a machine selected, each of the 5 actions shows exactly one visible Preview plan button
  and one form, with no floating extra button. There are 0 page errors (`web/actions/actions-checks.txt`).
- **12 Models card.** The heading uses the same 11 px Plex Mono uppercase style as the other card headings
  (the control run shows 0.13.6's 21 px Plex Sans heading: two H2 styles). The BotMachine column is not clipped. The
  swap guard reads 0 MB as 0 MB.
- **13 LM Studio.** A dash or "not used" in muted grey; never an error tone. Note: "Ollama is the default; LM Studio
  is optional."

## Helper app and theme

The Ops Web.app helper is byte-identical to v0.13.6. The HUDdy theme files are byte-identical. ops-tui is unchanged
and was not captured (paused by David).

## Limits

- The Ops.app captures are at its 1440x900 window. Its 1024 and 1280 rendering is the same page as `web/shots` at
  those widths (Ops.app shows ops-web's page), and the local view is captured at all three widths in `app/localview-*`.
- All data is made up; nothing was read from AirHub, AlphaPro, AirClient or MediaServer.
