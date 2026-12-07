# ALLOWLIST 0.14.1

Every intended change against the accepted 0.14.0, mapped to its item. Anything not listed here is a
defect. Machine-readable copy: `ALLOWLIST-0.14.1.json` (same entry shape as the accepted-baseline gate).

## Screens and regions

| Item | Sections | Change |
|---|---|---|
| 1 | actions, link-strip, link-note | panel fit measures the whole fleet block, so it follows the cards when it would cover the strip |
| 2 | models | installed models cut off by the 8-row cap are added (alphabetical; the 0.14.0 rows stay); the page below grows (cascade) |
| 2 | control (items fixture) | the extra installed-model rows surface their Use / Unload links (items fixture) |
| 2 | PAGE | listing every installed model lengthens the page (the 0.14.0 cap cut rows off) |
| 3 | deploy | 'not current:' names carry '(N files)' so the names add up to the count |
| 4 | card-mediaserver, monitor, tile-*, research, keys, models | Live row 'reachable, key not pinned'; Dirlume 'not reported' x3; Research Role 'none'; gh-main 'not installed'; Pull cell 'not installed' (CSS) |
| 5 | header, theme-toggle, grokbot-entry, control | GROK BOT WINDOW button always rendered left of the switch (inventory target is control) |
| 6 | keys, actions | Installed on and 'Selected:' use AirClient / AlphaPro / AirHub / BotMachine / MediaServer |
| 7 | cards, card-*, link-strip, link-note, relocate, alerts, actions | item 7 lengthens the shorter cards 10-16 px; the strip, footnote, alerts and relocate block below shift with them (resized; pct is 100) |
| 7 | cards, card-*, link-strip, link-note, relocate, alerts, actions | the same 10-16 px cascade as a pixel diff in those sections (under 20%) |
| 7 | PAGE | the 10-16 px card-row alignment lengthens the page |
| 8 | cards, card-* | launcher buttons in their own wrapping box beside the label (only with --launch-agent) |
| 9 | models | '· this Mac' gets its space |
| 10 | keys, control | a why line under the key table and the disabled buttons' titles (inventory target is control) |
| 11 | header, fleet-status, monitor | '4 of 5 trusted' while a host key is not pinned |
| 13 | cards, card-*, link-strip, link-note, monitor, alerts, fleet-status (items fixture) | only when a live sample says the bridge is down (cable-out fixture): Via Wi-Fi, no TB address, peer list, strip down, no bridge footnote, alert gone |
| 14 | * | every Slate screen: the GitHub Dark colours; no glass panel |

## Tokens

| Item | Theme | Change |
|---|---|---|
| 14 | slate | the Slate block is the 0.13.11 GitHub Dark block byte for byte (selector and label renamed); HUDdy unchanged |

## Behaviour

| Item | Change |
|---|---|
| 12 | ?theme= in an address is saved, applied and then removed from the address (replaceState); links and go() no longer copy it |
| 12 | Ops.app remembers the theme across launches (UserDefaults 'theme'); View > Theme and the page switch push to each other |
| 13 | ops-agent link=auto: up only with an active bridge0 member port and a bridge neighbour answering (when one is known); docked/undocked overrides unchanged |
| 13 | ops-agent reports no Thunderbolt address unless the live link is up |
| 14 | ops-agent's offline local view: Slate uses the GitHub Dark palette |
| 15 | ops.js: pressing a role chip no longer throws TypeError (null.from); dropCard takes the source card. JS only, no markup or style change. Consequence: a real drop on another machine now reaches planMove (before it threw first); a press with no move says Drag cancelled in the drag status line instead of staying on drag in progress |
| 13 | view model: card tb_peers stays the cabling (accepted Harness check 2); new tb_live_peers drives the page's TB to line, dropping a peer whose segment is down |
| 5 | the Grok Bot window entry is rendered on every page (was hidden without a Grok Bot config) |
| version | versions: ops-web 0.14.1, ops-agent 0.11.4, Ops.app 0.12.2 (version strings in the page footer and /healthz) |

## Frozen 0.14.0 tests that change

| Item | Test | Why |
|---|---|---|
| version | packages/ops-web/tests/test_actions_web.py::test_bind_refusal_reports_the_current_version | version 0.14.1 in the bind refusal |
| version | packages/ops-web/tests/test_cli.py::test_version | version 0.14.1 |
| version | packages/ops-web/tests/test_deploy_web.py::test_bind_refusal_reports_080 | version 0.14.1 in the bind refusal |
| version | packages/ops-web/tests/test_deploy_web.py::test_page_render_without_backends_keeps_the_card_honest | footer says ops-web 0.14.1 |
| version | packages/ops-web/tests/test_keys_card.py::test_keys_endpoints_need_csrf_and_loopback | healthz version 0.14.1 |
| version | packages/ops-web/tests/test_render.py::test_api_state_shape | view version 0.14.1 |
| version | packages/ops-web/tests/test_research_web.py::test_bind_refusal_reports_090 | version 0.14.1 in the bind refusal |
| version | packages/ops-web/tests/test_slate_web.py::test_version_0_12_0 | version 0.14.1 |
| version | packages/ops-web/tests/test_slate_web.py::test_bind_refusal_names_0_12_2 | version 0.14.1 in the bind refusal |
| 6 | packages/ops-web/tests/test_keys_card.py::test_rows_match_the_fixture_field_for_field | Keys Installed on shows display names (AirHub, AlphaPro) |
| 6 | packages/ops-web/tests/test_s31_web.py::test_keys_rows_name_botmachine | Keys Installed on shows display names |
| 5 | packages/ops-web/tests/test_s31_web.py::test_grokbot_button_sits_with_the_theme_switch | the Grok Bot window entry is always beside the theme switch |
| 14 | packages/ops-web/tests/test_slate_web.py::test_stylesheet_default_head_is_unchanged_then_slate_block | Slate block is the 0.13.11 GitHub Dark |
| 14 | packages/ops-web/tests/test_slate_web.py::test_slate_glass_rule_is_slate_only | GitHub Dark has no glass sheet |
| version | packages/ops-agent/tests/test_agent.py::test_versions_and_installed_wheel | ops-agent 0.11.4 |
| 14 | packages/ops-agent/tests/test_launchd_localview.py::test_offline_local_view_uses_the_theme_tokens | offline view Slate = GitHub Dark |
| 13 | packages/ops-agent/tests/test_offline_view_s30e.py::test_bridge_address_only_when_up_and_unconfigured | the live link probe is stubbed to up |
