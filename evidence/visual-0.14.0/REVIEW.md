# Ops Centre 0.14.0 screenshot review

Reviewed by eye (Dec 5, 2026, ET): ops-web 0.14.0 at 1024x768, 1280x800 and 1440x900 in HUDdy and Slate, actions off
and on (top and full page), the Models plan and Grok Bot pages, and the real Ops.app 0.12.1 window (1440x900, HUDdy and
Slate, online and actions). Fixture: review140 (real BotMachine sample, health and models replies; David's Dec 5 state).
First pass: visual-0.14.0/first-pass; after the fixes: visual-0.14.0 (web) and visual-0.14.0/app (Ops.app).

## Findings (all fixed)

1. **Keys card said "checked Nov 28, 10:00 AM ET" while Deploy said Dec 5.** The card showed the time carried inside
   SSHush's reply, so a reply with an old time still looked stale after the 0.14.0 re-read. Fixed: "checked" is when
   the page last read SSHush (`read_at`), falling back to SSHush's time only for a cached record. Test:
   `test_r1_keys_checked_is_the_read_time`. After: the Keys card and Deploy both show Dec 5 times.
2. **Research showed swap as `1.56M` / `0.00M`,** a second swap format next to the cards' `1.08 GB` / `0 MB` (defect 5
   asks for one). Fixed: Research uses `ops_core.swaplimits.fmt_mb`. Test: `test_r2_research_swap_uses_the_one_format`.
3. **A failed health read showed an app called "unknown" at version "0"** (AlphaPro timed out, AirClient's reply not
   ops-health/1). Fixed: the Apps list says "health check timed out" or "health check reply not readable" with no
   version. Test: `test_r3_failed_health_is_not_an_app_called_unknown`.
4. **Models card said AlphaPro swap 1.6 MB while its card said 1.08 GB.** Cause: the review fixture's AlphaPro model
   inventory was older than its sample (in the field both come from the same ops-agent read). Fixed in the fixture
   (evidence only); both now say 1.08 GB, and the default route still picks AirHub's installed llama3.2:3b.

## Checked and kept (not defects)

- At 1280x800 BotMachine's WARNING badge sits under its name: the 0.13.7 rule (wrap, never overlap or clip), as in
  0.13.11. Fixture placeholder addresses (`tb.host-a.example.test`) wrap at a dot at that width by the same rule.
- The Grok Bot window button is absent from these captures because they run without `--grokbot-config`; its place in
  the header tool row is covered by `test_grokbot_button_sits_with_the_theme_switch`.
- Measured on every view: 0 white pixels/`#ffffff`, 0 clipped, 0 mid-word breaks, Keys table inside its card, no
  console errors.


## Round of 6 Dec 2026 (Harness checks 8 and 9)

Reviewed by eye (Dec 6, 2026, ET) after the r2 candidate: ops-web 0.14.0 at 1024x768, 1280x800 and 1440x900 in HUDdy and
Slate, actions off and on (top and full page), Models plan and Grok Bot pages. New captures: `ev/cap-d` (56 shots).
Baseline for this round: `ev/cap-r1` (the first 0.14.0 candidate, commit 3dec6ed, same fixture, same day).
0.13.11 captures: `evidence/visual-0.13.11/web/shots` (Slate was still named GitHub Dark).

### Findings 5-8

5. **At 1280x800 the failed-health Apps row was cut off with an ellipsis** ("health check reply not reada...").
   The 0.14.0 wording from finding 3 is longer than an app name, and the inherited `.aname` rule was nowrap + ellipsis.
   Fixed: only a failed-health row gets class `afail` and is allowed to wrap. Test:
   `test_r4_failed_health_row_and_fingerprint_cell_are_the_only_wrapping_rules`. After: the full phrase is visible on
   two lines; every other Apps row is unchanged.
6. **The Keys fingerprint short form broke mid-token at 1280** (Harness check 8: a mid-word break after "...", which is
   not in the harness's allowed separator set). Cause: 0.14.0's longer "Installed on" text (BotMachine / ops-read installer)
   narrowed the fingerprint column, and a `<wbr>` after `SHA256:` let the tail wrap. 0.13.11 had kept that short form on
   one line at 1280 and 1440. Fixed: from 1280 px up, the fingerprint cell is nowrap and its `<wbr>` is disabled. Check 4
   (table fits, no sideways scroll) still passes. After: `SHA256:D9WEfETU...RZH8jM` sits on one line, as in 0.13.11.
7. **"checked" times on Keys and Deploy differ between captures taken hours apart.** This is the live read time from
   defect 7 / finding 1, not a layout change (e.g. Dec 6, 3:48 PM ET vs 4:26 PM ET on the same fixture).
8. **Harness check 9 was not-run** on the first candidate because the zip excluded all tests. Fixed: the release zip now
   ships `source/packages/ops-agent/tests` (including `test_relocate_act_live.py`). Not a visual change.

### Drift check (this round vs the first 0.14.0 captures, and vs 0.13.11)

Pixel compare of all 56 cap-d shots against cap-r1: 30 identical, 26 differ. Of the 26, every difference is one of the
rows named above, or the live "checked" clock:

- **Unchanged (identical pixels):** all Grok Bot pages; all 1440x900 viewports (fleet, Models plan); all 1024x768
  viewports; the 1024 HUDdy full pages; the 1440 viewports already listed. The above-the-fold fleet page at 1440 and 1024
  is the first 0.14.0 page.
- **1280x800 viewport (fleet and Models plan, HUDdy and Slate, actions off and on):** only the failed-health Apps row
  (band y 539-564) — ellipsis replaced by the wrapped full phrase. No other card, chip, badge or label moved.
- **1280x800 full pages:** that Apps row, plus the Keys fingerprint column now on one line (the cell is slightly wider,
  so Comment / Installed-on wrap at the same words on a slightly different width). Keys and Deploy "checked" times tick.
- **1440x900 full pages:** only the Keys and Deploy "checked" clocks. The fingerprint cells already appeared on one line
  at this width in the first 0.14.0 captures; the fix removes the mid-word flag without changing the drawing.
- **1024x768 Slate full pages:** only the Keys "checked" clock. Fingerprints still wrap at this width (the nowrap rule is
  from 1280 px up, as in 0.13.11).

Versus 0.13.11: the 17 approved 0.14.0 fixes (and the theme rename GitHub Dark -> Slate) already changed many regions
and some page heights, so a full-page pixel compare is not a like-for-like. On the two rows this round touches: the
1280 fingerprint short form again matches 0.13.11 (one line); the failed-health Apps wording is new in 0.14.0 (finding 3)
and now wraps in full instead of clipping. No other row was restyled in this round.
