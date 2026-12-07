# Ops baseline gate: PASS

- candidate: `ops-centre-s32-0.14.1.zip` (sha256 `d86a5d21fb5c1a96`), ops-web 0.14.1, mode **candidate**, 519.2 s
- packages: huddy-theme 0.2.1, ops-agent 0.11.4, ops-collector 0.13.8, ops-core 0.11.2, ops-tui 0.1.16, ops-web 0.14.1
- covered: 96 views (screen x theme x size), 2028 section comparisons, 4338 controls inventoried, 20 behaviour checks, interaction {'scenarios': 18, 'controls_clicked': 398, 'reloads': 407, 'theme_checks': 829, 'controls_skipped': 237}, frozen tests {'ops-web': '14 failed, 539 passed in 187.50s (0:03:07)', 'ops-core': '361 passed in 1.30s', 'ops-collector': '132 passed in 65.94s (0:01:05)'}

## Render differences: 2864 total, 0 UNMAPPED

### Mapped to approved items (allowed)

| item(s) | theme | differences | views | most affected targets |
|---|---|---|---|---|
| 1,2,3,4,5,6,7,9,10,11 | huddy | 2 | 2 | PAGE x2 |
| 1,2,3,4,5,6,7,9,10,11,14 | slate | 2 | 2 | PAGE x2 |
| 1,6,7 | huddy | 2 | 2 | actions x2 |
| 1,6,7,14 | slate | 2 | 2 | actions x2 |
| 1,7 | huddy | 4 | 2 | link-note x2, link-strip x2 |
| 1,7,14 | slate | 4 | 2 | link-note x2, link-strip x2 |
| 11 | huddy | 22 | 22 | fleet-status x22 |
| 11,13 | huddy | 18 | 9 | fleet-status x18 |
| 11,13,14 | slate | 18 | 9 | fleet-status x18 |
| 11,14 | slate | 22 | 22 | fleet-status x22 |
| 14 | slate | 1 | 1 | colours x1 |
| 2,3,4,5,6,7,8,9,10,11,13 | huddy | 9 | 9 | PAGE x9 |
| 2,3,4,5,6,7,8,9,10,11,13,14 | slate | 9 | 9 | PAGE x9 |
| 2,3,4,5,6,7,9,10,11 | huddy | 21 | 21 | PAGE x21 |
| 2,3,4,5,6,7,9,10,11,14 | slate | 21 | 21 | PAGE x21 |
| 2,3,4,5,6,9,10,11 | huddy | 10 | 10 | PAGE x10 |
| 2,3,4,5,6,9,10,11,14 | slate | 10 | 10 | PAGE x10 |
| 2,4,9 | huddy | 84 | 42 | models x84 |
| 2,4,9,14 | slate | 84 | 42 | models x84 |
| 2,5,10 | huddy | 90 | 9 | control x90 |
| 2,5,10,14 | slate | 90 | 9 | control x90 |
| 2,7,14 | slate | 3 | 3 | PAGE x3 |
| 3 | huddy | 84 | 42 | deploy x84 |
| 3,14 | slate | 84 | 42 | deploy x84 |
| 4 | huddy | 200 | 42 | research x84, tile-backups x29, tile-dirlume x29, tile-library x29, tile-minecraft x29 |
| 4,11 | huddy | 66 | 33 | monitor x66 |
| 4,11,13 | huddy | 18 | 9 | monitor x18 |
| 4,11,13,14 | slate | 18 | 9 | monitor x18 |
| 4,11,14 | slate | 66 | 33 | monitor x66 |
| 4,14 | slate | 200 | 42 | research x84, tile-backups x29, tile-dirlume x29, tile-library x29, tile-minecraft x29 |
| 4,6,10 | huddy | 84 | 42 | keys x84 |
| 4,6,10,14 | slate | 84 | 42 | keys x84 |
| 4,7 | huddy | 22 | 22 | card-mediaserver x22 |
| 4,7,14 | slate | 22 | 22 | card-mediaserver x22 |
| 5 | huddy | 33 | 33 | grokbot-entry x33 |
| 5,10 | huddy | 279 | 33 | control x279 |
| 5,10,14 | slate | 279 | 33 | control x279 |
| 5,11 | huddy | 75 | 36 | header x72, PAGE x3 |
| 5,11,14 | slate | 75 | 36 | header x72, PAGE x3 |
| 5,14 | slate | 33 | 33 | grokbot-entry x33 |
| 6 | huddy | 6 | 6 | actions x6 |
| 6,14 | slate | 6 | 6 | actions x6 |
| 6,7 | huddy | 24 | 24 | actions x24 |
| 6,7,14 | slate | 24 | 24 | actions x24 |
| 7 | huddy | 203 | 31 | relocate x31, alerts x22, card-airclient x22, card-airhub x22, card-alphapro x22, card-botmachine x22 |
| 7,13 | huddy | 14 | 8 | alerts x8, card-alphapro x6 |
| 7,13,14 | slate | 14 | 8 | alerts x8, card-alphapro x6 |
| 7,14 | slate | 203 | 31 | relocate x31, alerts x22, card-airclient x22, card-airhub x22, card-alphapro x22, card-botmachine x22 |
| 7,8,13 | huddy | 33 | 9 | card-airclient x9, cards x9, card-airhub x6, card-botmachine x6, card-alphapro x3 |
| 7,8,13,14 | slate | 33 | 9 | card-airclient x9, cards x9, card-airhub x6, card-botmachine x6, card-alphapro x3 |
| 8,13 | huddy | 27 | 9 | card-airclient x9, card-alphapro x9, cards x9 |
| 8,13,14 | slate | 27 | 9 | card-airclient x9, card-alphapro x9, cards x9 |

Every mapped difference, with its heatmap, is in report.json.

## Theme tokens: 35 changed, 0 outside item 14; Slate vs 0.13.11 GitHub Dark: 0 mismatching token(s)


## Interaction: 0 failure(s): 0 new, 0 known/tolerated, 0 known and still present


## Accepted behaviours

| id | result | check | detail |
|---|---|---|---|
| AB-01 | PASS | Host allowlist: loopback names 200; foreign / LAN / other-port / 0.0.0.0 / none / two Hosts -> 421 | allowed-but-refused=0 refused-but-allowed=0 no-host=421 two-hosts=421 |
| AB-02 | PASS | Listens on 127.0.0.1 only (no wildcard bind) | listeners=1 wildcard=0 |
| AB-03 | PASS | `ops-web serve --host 0.0.0.0` is refused | exit=2 |
| AB-04 | PASS | Page routes answer GET/HEAD only; every other verb 405 | wrong=[] head200=True |
| AB-05 | PASS | Action endpoints refuse a request without the CSRF token / session (no 2xx) | status=403 |
| AB-06 | PASS | /healthz: read_only true, status ok, version matches the package | read_only=True status=ok version=0.14.1 expected=0.14.1 |
| AB-07 | PASS | Swap: amber from 1 GB, red from 4 GB, bar scale 4 GB, one format (300 MB / 1.08 GB) | {"w": 1024.0, "s": 4096.0, "g": 300.0, "t": ["ok", "warn", "warn", "down"], "f": ["300 MB", "1.08 GB |
| AB-08 | PASS | Model load guard is 300 MB (a separate thing, Models only) | guard=300.0 |
| AB-09 | PASS | Drive chips say exactly: mounted / read-only / not mounted / check failed (never absent / unknown) | rows=3 wrong=0 |
| AB-10 | PASS | Times are shown in ET (every clock time is followed by ET); no UTC / Z times | unlabelled=0 |
| AB-11 | PASS | No private keys, tokens, raw IPs or MACs on the page; fingerprints only | secret=False ip=False mac=False |
| AB-12 | PASS | No pure white (#ffffff) text or background in any capture | elements=0 views=96 |
| AB-13 | PASS | HUDdy is the default; ?theme=github-dark opens Slate; the switch is HUDdy | Slate | default=huddy github-dark->slate |
| AB-14 | PASS | MediaServer is observe-only: neutral grey card, flagged observe | card=True |
| AB-15 | PASS | Header/Oversight says "Online now" (not "Fleet uptime") | online-now=True |
| AB-16 | PASS | A key-not-installed alert row is amber with the Warn tag (other red alerts stay red) | rows=0 levels=[] |
| AB-17 | PASS | Open btop / Open ops are live on this Mac's own card only; other cards have none enabled | own-live=2 other-live=0 |
| AB-18 | PASS | Ollama is the default; LM Studio is optional ("not used"), never a raw error word | default-note=True not-used=True |
| AB-19 | PASS | Models card shows the 300 MB guard labelled as the model load guard | 300mb=True label=True |
| AB-20 | PASS | Keys shows truncated fingerprints only (SHA256: + 8 ... 6), never a full one | fingerprints=7 |

## Frozen 0.14.0 tests against the candidate

- ops-web: 14 failed, 539 passed in 187.50s (0:03:07)
- ops-core: 361 passed in 1.30s
- ops-collector: 132 passed in 65.94s (0:01:05)
- allowed (item 0) packages/ops-web/tests/test_actions_web.py::test_bind_refusal_reports_the_current_version
- allowed (item 0) packages/ops-web/tests/test_cli.py::test_version
- allowed (item 0) packages/ops-web/tests/test_deploy_web.py::test_bind_refusal_reports_080
- allowed (item 0) packages/ops-web/tests/test_deploy_web.py::test_page_render_without_backends_keeps_the_card_honest
- allowed (item 6) packages/ops-web/tests/test_keys_card.py::test_rows_match_the_fixture_field_for_field
- allowed (item 0) packages/ops-web/tests/test_keys_card.py::test_keys_endpoints_need_csrf_and_loopback
- allowed (item 0) packages/ops-web/tests/test_render.py::test_api_state_shape
- allowed (item 0) packages/ops-web/tests/test_research_web.py::test_bind_refusal_reports_090
- allowed (item 6) packages/ops-web/tests/test_s31_web.py::test_keys_rows_name_botmachine
- allowed (item 5) packages/ops-web/tests/test_s31_web.py::test_grokbot_button_sits_with_the_theme_switch
- allowed (item 0) packages/ops-web/tests/test_slate_web.py::test_version_0_12_0
- allowed (item 14) packages/ops-web/tests/test_slate_web.py::test_stylesheet_default_head_is_unchanged_then_slate_block
- allowed (item 14) packages/ops-web/tests/test_slate_web.py::test_slate_glass_rule_is_slate_only
- allowed (item 0) packages/ops-web/tests/test_slate_web.py::test_bind_refusal_names_0_12_2

## Fix probes (informational, never decide PASS/FAIL)

| item | probe | state | detail |
|---|---|---|---|
| 1 | Actions panel does not overlap the link strip | OK |  |
| 2 | Models lists all 17 AirHub models incl. the default-route model | OK | missing 0 of 7 sampled |
| 4 | No lone dash before a button / after a Live row | OK |  |
| 5 | Grok Bot window button beside the HUDDY / SLATE switch | OK |  |
| 6 | Display names capitalised (no lowercase airclient / alphapro in Keys / Selected) | OK |  |
| 9 | '· this Mac' spaced | OK |  |
| 11 | Header says 'N of 5 trusted' | NOT YET |  |
| 13 | AirClient (cable out) shows Wi-Fi, not Via TB / TB to AlphaPro | OK |  |
