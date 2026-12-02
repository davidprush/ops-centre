# RESUME NOTES: Ops Centre 0.13.1 (polish + empty-page fix)

| step | status |
|---|---|
| launcher buttons, Library vault default, startup line, lazy start | done, tested (46fb645, bb332f2) |
| version bumps (ops-web 0.13.1, ops-collector 0.13.1, ops-tui 0.1.15) | done (d085d55) |
| mirror of AirHub's cache, block (state_dir, hostmap, actions fleet, page check), harness | done (a06d268 and later) |
| screenshot defects: alert clamp, swap thresholds, LM Studio not used, bridge route note | done, tests/test_defects_s28.py |
| open defects (drives, tiles, duplicates, hostmap TB address, BotMachine name, routes, CSS) | NOT done: see CHANGES |
| final suite (1075 passed, 23 skipped), harness 97/0, scans | done (evidence/VERIFY-0.13.1.md) |
| zip 4a2f04f8, archive, handover, Roadmap 3.37.1 | done |
| push | NOT done: waits for David's go |
| S31, live Computer actions, Add computer flow (MediaServer + Jellyfin, BotMachine) | NOT started: waits for David's go |

Resume: work dir work/ops-s28-0.13.1 (mkblock131.py then mkblock131b.py, mkwrapper131.zsh, mkharness131.py, builddist.zsh,
make-release.zsh, final-suite0131.zsh, logs/, scan/). A rebuilt block changes the wrapper sha: run mkwrapper131.zsh, then the
harness. A tree change needs a commit before builddist / make-release (both refuse a dirty tree).
