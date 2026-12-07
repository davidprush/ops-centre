# REVIEW 0.14.1 (screen-by-screen drift against the accepted 0.14.0)

Method: the same fixture (review141: 17 AirHub models with qwen2.5-coder:1.5b loaded, MediaServer host key not pinned,
Dirlume plan fields absent, a gh-main key on no host) served by 0.14.0 (s31 tree, read only) and by 0.14.1, actions off and
on; screenshots at 1440x900, 1280x800 and 1024x768 in HUDdy and Slate (56 per version, `ev/base140` and `ev/cap-a`;
`ev/cap-a-r140` is 0.14.1 on the accepted review140 fixture). Pixel drift: `driftdiff.py` -> `ev/drift-a.json`. Text and
control drift (visible text, button label / title / disabled): `ev/textdiff.py` -> `ev/textdiff-a.txt`. Slate against the
0.13.11 GitHub Dark captures (`work/ops-s30i-0.13.11/ev/cap-a`): colour histograms and the Grok Bot page pixel diff.
Reviewed by eye: side-by-side crops in `ev/look2`.

## Findings

1. Models dropped the catalogue-only row gemma4:12b that 0.14.0 showed and reordered rows (installed first). Unmapped:
   FIXED (fix141d): the 0.14.0 rows stay in 0.14.0's alphabetical order; only the installed models it cut off are
   added. Test `test_item2_rows_shown_by_0140_stay_in_alphabetical_order`.
2. ops-agent: `link = "docked"` no longer forced up (12 collector tests and 1 agent test, accepted in 0.14.0, failed).
   Not needed for item 13 (every install uses `auto`): FIXED (fix141e), the explicit override forces up again.
3. Item 13 view change hid the host-map TB address while the peer was unconfirmed (accepted test_card_contents
   failed): FIXED (fix141c) - only a live sample saying `down` hides it.
4. ops-agent's offline local view Slate palette: mapped to item 14 (GitHub Dark); its frozen test updated.
5. Item 7 aligns rows by moving the shorter cards' rows down to the lowest card (AlphaPro, two-line TB label): every
   card below the TB row shifts 0-16 px, and everything under the cards by 16 px (actions panel 905 -> 921 px). Mapped.
6. Item 1 at 1440x900 with actions on: 0.14.0 pinned the panel (sticky@828) over the link strip; 0.14.1 lets it follow
   the cards (relative@909, 9 px below the fold, no peek). Mapped.
7. No white anywhere (whites={} in every summary), no horizontal scroll, no clipped labels, no overlaps in either version.
9. Item 15 (from Brainstorm's gate on 0.14.0): a press-release on a movable role chip threw null.from because endDrag cleared
   `drag` before dropCard read `drag.from`. Reproduced on 0.14.0 and on this build before the fix (actions on); zero page errors
   after (`ev/i15`). JS only: no markup or style change. Consequence, mapped to item 15: a real drop on another machine now reaches
   planMove (the server may answer 409 for a refused plan) where it used to throw first; a press with no move now says
   'Drag cancelled' in the drag status line instead of staying on 'drag in progress'.
10. Harness run-all check 2 (accepted: a card's tb_peers are exactly the strip's segments) failed on the first candidate: item 13 had
   removed a down segment's peer from the view model. FIXED (fix141f): tb_peers is the cabling again (as 0.14.0); the page's
   'TB to' line follows the new tb_live_peers, which drops a peer whose segment is down. Test in test_s32_web.
8. Launcher row (item 8) is only drawn with --launch-agent on the Mac's own card; not in these captures. Evidence is the
   CSS / markup test (`test_s32_web`), not a screenshot. Caveat for David's checklist.

## Difference table (every difference, 3 sizes x 2 themes)

| # | Screen / region | 0.14.0 | 0.14.1 | Item |
|---|---|---|---|---|
| 1 | header, all sizes and themes | no Grok Bot window button | GROK BOT WINDOW button left of the switch | 5 |
| 2 | header + Oversight | 4 of 5 online | 4 of 5 trusted | 11 |
| 3 | MediaServer Live row (monitor) | — | reachable, key not pinned | 4, 11 |
| 4 | cards: CPU / RAM / Swap rows | AlphaPro 8 px lower | all cards on one line (others +8..16 px) | 7 |
| 5 | everything below the cards | - | +16 px cascade | 7 |
| 6 | actions panel 1440x900 | pinned over the link strip | follows the cards | 1 |
| 7 | Models rows | 8 rows (installed cut off) | 0.14.0 rows + every installed model (17 + catalogue) | 2 |
| 8 | Models Pull cells | — | not installed (muted) | 4 |
| 9 | Models '· this Mac' | '·this Mac' | '· this Mac' | 9 |
| 10 | page height (Models grew) | 3401-3750 px | 3963-4000+ px | 2 (cascade) |
| 11 | Dirlume tile: pending plan, plan hash, undo journals | — | not reported | 4 |
| 12 | Research Role column | — | none | 4 |
| 13 | Keys Installed on | airhub, alphapro ... | AirHub, AlphaPro ... | 6 |
| 14 | Keys gh-main Installed on | — | not installed | 4 |
| 15 | Keys under the table | - | 'Rekey, Undo rekey, Copy public key, Retire: select a key first.' + button titles | 10 |
| 16 | Deploy not current | btop, VS Code | btop, VS Code (2 files) (names add up to the count) | 3 |
| 17 | every Slate screen | HUDdy-derived Slate (#06090f, glass) | GitHub Dark (#0d1117 / #161b22 / #30363d / #4493f8) | 14 |
| 21 | role chip press (NuzeHub server / ops collector), actions on | throws null.from; status stays on drag in progress | no error; status says Drag cancelled | 15 |
| 18 | footer, Grok Bot page | ops-web 0.14.0 | ops-web 0.14.1 | version |
| 19 | Computer actions 'Selected:' | airclient | AirClient (unit test; needs a selection) | 6 |
| 20 | cable-out fixture only: AirClient card, AlphaPro TB-to, strip, footnote, alert, Live row | TB | Wi-Fi / down / no bridge claim | 13 |

Unmapped differences left: none. HUDdy tokens: byte-identical to 0.14.0 (test against `huddy-0.14.0.css`). Slate tokens:
byte-identical to the 0.13.11 GitHub Dark block (test against `github-dark-0.13.11.css`); the screenshots' dominant
colours match the 0.13.11 GitHub Dark captures at all three sizes (#0d1117 49-54 %, #161b22 12-17 %).
