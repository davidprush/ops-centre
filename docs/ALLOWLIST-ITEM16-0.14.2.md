# Allowlist ITEM-16 (0.14.2)

What 0.14.2 may change against the ACCEPTED 0.14.1 baseline (goldens/0.14.1), and nothing else. A separate file: allowlist/allowlist-0.14.1.json is unchanged. Item 16 (David, Dec 7, 5:38 AM ET) changes no settled pixel: it keeps each Mac's last complete data through a thin, partial or late copy and makes the first paint wait for ops.js. The only settled difference allowed is the version string 'ops-web 0.14.2' (the footnote inside the monitor section, and the Grok Bot window's subtitle), at most 1% of the section's pixels. frozen_tests: the 14 item-0 entries of allowlist-0.14.1.json copied verbatim (0.14.0 frozen tests that pin a version string); nothing added. tokens: none (any token change fails).

| item | screens | sections | kinds | max % | note |
|---|---|---|---|---|---|
| 16 | * | monitor | text, pixel | 1.0 | footnote 'ops-web 0.14.1' -> 'ops-web 0.14.2' (version only) |
| 16 | grokbot-window | header, gb-window | text, pixel | 1.0 | Grok Bot window subtitle 'ops-web 0.14.2' (version only) |

frozen_tests: 14 (item 0, verbatim from allowlist-0.14.1.json). tokens: none.
