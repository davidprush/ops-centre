# Ops Centre, Dec 11, 2026: ops-collector 0.13.11 and 0.13.12, ops-core 0.11.3, AirClient collector launcher fix

Built on Ops Centre 0.14.5 (ops-web 0.14.5). ops-web 0.14.5, Ops.app, ops-agent, themes and layouts are unchanged.

- ops-collector 0.13.11 (AlphaPro and AirClient): the ssh ControlPath is quoted, so the ControlMaster works when the state
  folder is ~/Library/Application Support/ops-centre (a space in the path). The apply script adds "botmachine" to peers in
  ~/.config/ops-centre/real-fleet-local.toml and changes only that line.
- ops-core 0.11.3: ssh command-line option errors ("command-line line 0", "extra arguments at end of line",
  "garbage at end of line") are classed as a connection failure, never as FORCED CMD NOT RUN.
- ops-collector 0.13.12 (AlphaPro and AirClient): SOCKET_PATH_MAX lowered from 100 to 80, so a ControlMaster socket folder
  that leaves no room for ssh's 17-byte temp suffix falls back to the short private /tmp/ops-centre-<uid> folder.
- AirClient collector launcher fix: apply-ops-collector-launcher.zsh runs ops-collector through Ops Web.app's
  ops-web-launch (AssociatedBundleIdentifiers net.secondbrain.ops-web-helper), so the launchd collector is covered by the
  Local Network permission Ops Web.app already has. rollback-ops-collector-launcher.zsh restores the backed-up plist.
  After it, airhub, alphapro, airclient and botmachine were state=ok on AirClient.

# Ops Centre 0.14.5 (interface layout only: six tabs, nothing scrolls)

Approved by David on Dec 11, 2026 (9:50 AM ET; spacing, stylesheet size and relaunch behaviour 10:36 AM ET). ops-web 0.14.5 only.
Unchanged: ops-collector 0.13.10, Ops.app 0.12.2, ops-agent 0.11.4, ops-core 0.11.2, huddy-theme 0.2.1, ops-tui 0.1.16 (paused), Ops Web.app.
Colours, themes (HUDdy default, Slate opt-in), data, polling, backend and operations are unchanged; only the page layout changes.

20. Six tabs and a computer page (no page scroll at 1440x872): Fleet, Actions, Models, Status, Keys, Deploy & Research. `?view=` picks a tab;
    `?select=<id>&view=computer` is a page for one computer (card on the left; Computer actions, that computer's live status row and its alerts
    on the right; back via the Back button, the Fleet tab or Esc; five switch chips). The view and the selection persist across refresh,
    reload and theme switches (address plus browser storage). A full Ops.app quit and relaunch opens on Fleet (the app keeps no storage).
    Drag-to-move works on Fleet and the `m` key works everywhere (on the computer page it returns to Fleet first). A drag refusal shows as a small
    notice at the bottom of Fleet. A failed refresh shows the unreachable notice as an overlay so nothing moves.
    Outer and header padding trimmed about 12 to 16 px, role rows in the cards 1 to 2 px tighter (approved). Below 1400 px wide the tab bar wraps onto its own row.
    Stylesheet limit raised from 48 KB to 56 KB (approved). Accepted-baseline rows C1 and F3 (panel pinned or pushed below the fold) are
    superseded by the tab layout; B16 (panel wording) is unchanged.

# Ops Centre 0.14.4 (item 5: every Mac reads every other desk Mac)

Approved by David on Dec 8, 2026 (12:44 PM ET). ops-web 0.14.4 (version string only) and ops-collector 0.13.10.
Unchanged: Ops.app 0.12.2, ops-agent 0.11.4, ops-core 0.11.2, huddy-theme 0.2.1, ops-tui 0.1.16 (paused), Ops Web.app.
Look, layout and themes are unchanged (HUDdy default, Slate opt-in); the only visible change is that the peer cards on
AlphaPro and AirClient fill with live data, and "not polled yet" stays for a Mac that cannot be read.

18. Server listen backlog raised (approved by David Dec 8 5:10 PM ET). ops-web 0.14.4: `OpsWebServer.request_queue_size = 64` (one line in
    `server.py`; the socketserver default is 5). Under load a page and its scripts arrive together and connections were reset,
    so ops.js (a render-blocking script) sometimes did not load and the page lacked its field forms. No visible change.

19. Own card waits up to 5 s for the other Macs; leftovers closed on stop (approved by David Dec 8 7:09 PM ET). ops-collector 0.13.10:
    right after a start, this Mac's own reading is written to `fleet.json` once the peers' ssh masters are up or after 5 s
    (`MASTER_GRACE_S`), whichever comes first; the peers' reads begin in the background at that point, in the same order.
    Later cycles write at once, as before. On SIGTERM or any exit `SshTransport.close()` starts no new ssh, gives the calls
    still running up to 4 s to end (one may be setting a master up), then sweeps the `s25-*` control folder (ssh's temporary
    socket names too, `ssh -O exit`) until nothing is left (1.5 s at most). Cause: the own-first write of item 5 put
    `fleet.json` on disk before the peer master existed, so a stop mid-connect could leave a master running for up to 120 s.
    No visible change.

5. AlphaPro and AirClient read the other desk Macs the way AirHub does (this Mac first, then each peer one at a time,
   20 s at most each), with their own SSHush ops-read key and the same read-only forced command.
    - ops-collector 0.13.10: when this Mac and peers are both read, this Mac's own reading is written to `fleet.json`
      before the first peer is asked, so a slow or hung peer can never delay this Mac's own card. `real-fleet.toml` may
      carry `peers = ["airhub", ...]`: only this Mac and those peers are read (BotMachine and MediaServer stay "not
      polled yet" on AlphaPro and AirClient, as in 0.14.3).
    - Paste block (one universal block): checks the three ops-read public keys it carries against their fingerprints and
      against this Mac's own key; adds, to this Mac's `~/.ssh/authorized_keys` only, the OTHER Macs' ops-read lines
      (`restrict,command="<HOME>/.local/bin/ops-agent read-only" ssh-ed25519 ... sshush:<mac>:ops-read`) between marker
      lines, after a backup and a typed phrase; on AlphaPro and AirClient points `real-fleet-local.toml` at this Mac's own
      ops-read key file and the peers (names taken from this Mac's SSHush config, never printed); health check per peer at
      the end. No key is created, no other key or line is touched, `sshush mesh authkeys install` and
      `administrators_authorized_keys` are never used. Rollback removes only the lines it added and puts 0.14.3 back.
    New tests: `ops-collector/tests/test_peers_s36.py`, harness `paste-blocks/test-blocks-s36-0.14.4.zsh`.

Paste: `paste-blocks/wrapper-ops-0.14.4.zsh` (phrase `APPROVE OPS 0.14.4 <zip sha8>`); rollback:
`paste-blocks/rollback-ops-0.14.4.zsh` (phrase `APPROVE OPS 0.14.4 UNDO`).

# Ops Centre 0.14.3 (item 17: independence)

Ops.app works on each Mac on its own, approved by David on Dec 7, 2026 (7:03 PM ET). ops-web 0.14.3 and ops-collector
0.13.9 only. Unchanged: Ops.app 0.12.2, ops-agent 0.11.4, ops-core 0.11.2, huddy-theme 0.2.1, ops-tui 0.1.16 (paused),
Ops Web.app. Look, layout and themes are unchanged (HUDdy is the default, Slate opt-in); the only visible change is the
banner wording below.

17. Every Mac (AirHub, AlphaPro, AirClient) runs its own read-only collector, and its page reads only that local cache.
    Root cause of the "Collector stale ... AirHub mirror" banner on AlphaPro and AirClient: those Macs had no
    collector and copied AirHub's cache over ssh (Thunderbolt first, then the name `airhub.local`); when the cable was
    out and the name did not resolve, the page went stale although the Mac itself was fine.
    - ops-collector 0.13.9: this Mac is read first, then the peers one at a time, each Mac's calls within 20 s (on
      top of the 3 s connect / 5 s command ssh timeouts), so a dead or hung peer only adds bounded time; a Mac that
      fails at the connection level is asked once per cycle, not three times. With `real-fleet.toml` and no `read_identity` (AlphaPro, AirClient) only this
      Mac is read: no ssh, no key, no listener; the other cards show "not polled yet". `fleet.json` names `this_mac`.
    - ops-web 0.14.3: the page is stale only when this Mac's own cache or its own sample is old; the AirHub mirror
      wording is gone from the banner. A peer that is off, unresolved or without Thunderbolt only changes its own card
      (the existing badges: Unreachable, Name unresolved, Timeout).
    - Paste block: installs the local collector LaunchAgent on AlphaPro and AirClient, points ops-web at it and drops
      `mirror_ssh`; on AirHub it updates the packages and restarts the collector. Rollback puts 0.14.2 back.
    New tests: `ops-collector/tests/test_independence_s35.py`, `ops-web/tests/test_independence_web_s35.py`.

Paste: `paste-blocks/wrapper-ops-0.14.3.zsh` (phrase `APPROVE OPS 0.14.3 <zip sha8>`); rollback:
`paste-blocks/rollback-ops-0.14.3.zsh` (phrase `APPROVE OPS 0.14.3 UNDO`).

# Ops Centre 0.14.2 (item 16)

One defect fixed against the accepted 0.14.1 baseline, nothing else. ops-web 0.14.2 only. Unchanged: ops-agent 0.11.4,
Ops.app 0.12.2, ops-core 0.11.2, ops-collector 0.13.8, huddy-theme 0.2.1, ops-tui 0.1.16 (paused), Ops Web.app.

16. On a Mac that mirrors AirHub (AirClient, cable out), the five Mac cards no longer drop their bars, roles, drives and
    launchers after a reload or a refresh, and nothing on the page moves after it first appears. Root causes (present
    since the mirror arrived in 0.13.2, so already in 0.14.0): the mirror copied each export exactly as it came, so a
    partial or late export deleted cache files (health, tiles, host map) and a thin fleet.json (an online Mac's sample
    down to its uptime, its apps gone, or a Mac missing) went straight onto the cards until the next whole one; the
    cards shrank and everything below jumped. 0.14.1 added a one-off jump after a reload (the Computer actions panel was
    placed after the first paint). Fix: the mirror keeps a missing file and a missing sample or Mac for up to 3 fetches;
    the cache reader keeps each Mac's last complete entry through a thin or missing one for up to 90 s (fresh fields
    laid over it; after that the file is shown as it is); the first paint waits for ops.js (`blocking="render"`); align and fit run before that paint, not 120 ms later.
    New test: `tests/test_refresh_stability_s33.py` (Chromium and WebKit, 3 sizes, HUDdy and Slate, 20 reloads with
    5 refreshes each, a fake AirHub whose data changes every fetch and whose answers are slow, partial, thin and late).

Paste: `paste-blocks/wrapper-ops-0.14.2.zsh` (phrase `APPROVE OPS 0.14.2 <zip sha8>`; undo back to 0.14.1).

# Ops Centre 0.14.1 (O1.1)

Fourteen defects fixed against 0.14.0, nothing else. ops-web 0.14.1, ops-agent 0.11.4, Ops.app 0.12.2. Unchanged:
ops-core 0.11.2, ops-collector 0.13.8, huddy-theme 0.2.1, ops-tui 0.1.16 (paused), Ops Web.app.

1. The Computer actions panel never covers the link strip (the fit check measures the whole fleet block).
2. Models lists every installed model (the default route qwen2.5-coder:1.5b included), then catalogue-only extras.
3. Deploy names every out-of-date theme with its file count, so the count and the names agree.
4. Words instead of lone dashes: MediaServer Live row, Dirlume pending plan / plan hash / undo journals ("not reported"),
   Research Role ("none"), gh-main Installed on ("not installed"), the Models Pull cell ("not installed").
5. The Grok Bot window button is always beside the theme switch (both themes, every size).
6. Keys and Computer actions name Macs by their display names (AirClient, AlphaPro, AirHub, BotMachine, MediaServer).
7. CPU / RAM / Swap rows line up across the Mac cards.
8. Wrapped "Open ops" launcher buttons line up with the first button, not under the Ghostty label.
9. "· this Mac" has its space.
10. Disabled Keys buttons say why (a line under the table and the button title).
11. A Mac whose host key is not pinned counts as reachable: "4 of 5 trusted" in the header and Oversight; its Live row
    says "reachable, key not pinned".
12. One theme source. The page switch and Ops.app's View > Theme always agree; the choice survives every click, a reload
    and a relaunch. Root cause: Ops.app kept the theme in the page address (?theme=) while the page switch kept it in
    local storage, and every link and refresh copied the stale address back.
13. A Thunderbolt cable pulled out shows as Wi-Fi within one cycle on the card, the peer's card, the link strip, the
    footnote, the alerts and the Live row, and returns to Thunderbolt when it goes back in. Root cause: ops-agent
    reported the link up whenever an interface named bridge* existed; bridge0 and its self-assigned address outlive the
    cable. ops-agent 0.11.4 reads the bridge's member ports and the peers' live answers.
14. Slate has the approved GitHub Dark colours again (byte-identical to 0.13.11; only the name changed). HUDdy is
    byte-identical to 0.14.0.

Paste: `paste-blocks/wrapper-ops-0.14.1.zsh` (phrase `APPROVE OPS 0.14.1 <zip sha8>`; undo back to 0.14.0).

# Ops Centre 0.14.0: Brainstorm's 17 defects in one build. CHANGES

- **Brief:** Dec 5, 10:45 AM ET, David's go-ahead in Brainstorm: one consolidated build closing all 17 defects. Tree
  `s31-fixes-0.14.0/` (branch release-0.14.0 from the v0.13.11 head), zip `releases/ops-centre-s31-0.14.0.zip`, annotated
  tag `v0.14.0`. MIT, David P. Rush. 0.13.11 and every earlier tree and release are untouched. No remote, no push.
- **What moves:** ops-web 0.13.11 to 0.14.0, ops-collector 0.13.7 to 0.13.8, ops-core 0.11.1 to 0.11.2 (BotMachine
  refusal, the one swap threshold source `ops_core.swaplimits`), Ops.app 0.12.0 to 0.12.1 (theme menu HUDdy | Slate).
  Unchanged and byte-identical in `dist/`: ops-agent 0.11.3, huddy-theme 0.2.1, ops-tui 0.1.16 (paused), Ops Web.app.
- **Block:** `paste-blocks/block-ops-0.14.0.zsh` (one universal block for AirHub, AlphaPro, AirClient) through
  `wrapper-ops-0.14.0.zsh`. New on AirHub: it pins BotMachine's host key for the collector (a real `ssh-keyscan`, written
  only when the fingerprint is `SHA256:NSSnL1xOOJ1eUHxhMaVSJ5vOxU468zCk7hWJuebQdmU`, undo restores the file), restarts
  the collector and runs `ops-collector check botmachine --real-fleet` (prints state, path kind, host key status and the
  ops-read key fingerprint; a failure is a WARN, never a STOP). Phrase `APPROVE OPS 0.14.0 <zip sha8>`; undo
  `APPROVE OPS 0.14.0 UNDO` (back to 0.13.11). Backups `*.before-s31.0`.

## The 17 defects

1. **BotMachine "Key not installed" / "ops-read key not accepted" (stale).** Cause: real-fleet.toml never named BotMachine's
   account, so the collector logged in as the local user, whose authorized_keys has no ops-read line, and was refused.
   The ops-read lines live in `grokbot`'s authorized_keys (forced command `/Users/grokbot/.local/bin/ops-agent
   read-only`). ops-collector 0.13.8 always reads BotMachine as `grokbot` at `botmachine.local` in real-fleet mode (a
   different user is overridden and noted), pins its host key (block step), and clears alerts after a fresh success: a
   refusal is kept through sshd's penalty close only for 10 minutes, a successful read clears the connection alert, and
   alerts of Macs no longer in the fleet are dropped at start. The page hides a key alert for a Mac that answered.
2. **Fix text pointed to SSHush "Install on host".** The card, the alert and the Keys card name the ops-read installer
   (`block-ops-read-keydrop-r4.zsh` through its wrapper, then `ops-read-install-grokbot-r4.py` as grokbot). ops-core
   0.11.2 refuses Install on host (and Remove) for BotMachine under any spelling, before any other check.
3. **AirClient TIMEOUT vs Live HEALTHY; header 2 vs Oversight 3 of 5.** One status record per Mac (`host_status`) feeds
   the card badge, the Live row, the header count and Oversight. A Thunderbolt timeout now falls back to Wi-Fi before
   the Mac is called a timeout; a Mac that did not answer shows "No path", never the failed attempt's path.
4. **Thunderbolt OK alert, link line, TB row and Wi-Fi chip disagreed.** The collector's link alert is the link's state
   now (raised while down, cleared once up; Ethernet hosts never "undocked"); the page does not repeat it, the TB row
   says the link strip's word ("link up" / "link down" / "link not confirmed"), the chip says Via TB when the segment is up.
5. **Swap thresholds 1024 vs 300, mixed units.** `ops_core.swaplimits`: amber from 1.00 GB, red from 4.00 GB, model load
   guard 300 MB (Models only, labelled as such). One format everywhere: `300 MB`, `1.08 GB`. Old cached swap alerts are
   re-read against the current swap.
6. **AlphaPro's swap bar full at ~1 GB.** The bar's full width is the 4 GB red line (1.08 GB is about a quarter).
7. **Keys and Deploy "checked" with a stale time.** Keys re-reads SSHush after 5 minutes, Deploy re-reads inventories
   after 10; both show `Dec 5, 10:46 AM ET` (date and time).
8. **Keys table omitted BotMachine.** ops-read: "airhub, BotMachine (ops-read installer; login ok)" (or the refusal);
   ops-act and ops-models: "not BotMachine (read-only host)".
9. **Dirlume "Work SSD not reported", Index empty.** The collector reads this Mac's Work drive ("mounted · 599 GB free" /
   "not mounted") and the index age from Dirlume's cache (`indexes/*.sqlite`, newest); "no index yet" when none.
10. **Default route picked an uninstalled gemma4:12b.** The default route is an installed model on a Mac that answered
    (this Mac's loaded, then installed, then the others'); when every candidate is refused it says why (for example the
    model load guard); a catalogue name nobody has is never the route.
11. **"Use on this Mac" in other columns.** The button names the Mac it is used on ("Use on AirHub") and is absent from
    that Mac's own column.
12. **Deploy "Themes current 1/6" without names.** The row lists the apps whose theme files are not current.
13. **Dim disabled launcher buttons on other Macs' cards.** Other Macs' cards show no launcher row.
14. **MediaServer's lone ETH dash; BotMachine's Models column of dashes.** No address row without a value; a Mac with no
    model server answering and no model on disk has no column (named in a note instead).
15. **Library row wrapped unevenly.** One fact per row: Primary, Last change, Notes, Checksum, then replicas.
16. **"Grok Bot window ↗" floated.** It sits in the header's tool row, left of the theme switch, at its height.
17. **"GitHub Dark" renamed Slate.** The switch is HUDdy | Slate (HUDdy default, Slate opt-in, the existing Slate
    palette); a saved or linked `github-dark` opens Slate (server, page script, Ops.app 0.12.1 menu).

## Found in the screenshot review (evidence/REVIEW.md)

- R1. The Keys card's "checked" time is when the page last read SSHush (it showed a time carried in SSHush's reply).
- R2. Research shows swap in the one format (`1.6 MB`, `1.08 GB`; it said `1.56M`).
- R3. A failed health read shows "health check timed out" or "health check reply not readable" under Apps, not an app
  called "unknown" at version 0.
- R4. Harness check 8 (text wraps at 1280): the failed-health row under Apps wraps in full instead of cutting at an ellipsis
  (`.afail`, only that row), and the Keys table's fingerprint stays on one line from 1280 px up, as it did in 0.13.11 (it broke
  after the "..." once the longer Installed-on text took the width). Nothing else on the page changed.
- R5. The release zip now ships `source/packages/ops-agent/tests`, so Harness check 9 (relocate test phrase) runs instead of
  reporting not-run.

## Verification

See `evidence/VERIFY-0.14.0.md` (tests, block harness, Harness run-all, screenshots and REVIEW.md) and `HANDOVER.md`.

# Ops Centre 0.13.11: fixes from David's screenshots of the real Ops.app. CHANGES

- **Brief:** Dec 4, 11:23 AM ET, Brainstorm card "Yes, start Round 1", approved by David; specifics added 12:04 PM ET so the
  build matches Harness's checks (`/Users/Shared/GrokProjects/opscentre-harness`, used read-only). Tree
  `s30i-fixes-0.13.11/` (branch release-0.13.11 from 2bb442e, the v0.13.10 head), zip `releases/ops-centre-s30-0.13.11.zip`,
  annotated tag `v0.13.11`. MIT, David P. Rush. The 0.13.10 tree, zip and archive entry and every earlier tree and release
  are untouched. No remote, no push. The look is kept: the same layout, colours and HUDdy theme files.
- **What moves:** ops-web 0.13.10 to 0.13.11; ops-agent 0.11.2 to 0.11.3 (drive states, item 1); ops-collector 0.13.6 to
  0.13.7 (AirHub's Time Machine check, item 9); ops-core 0.11.1 (the 300 MB swap guard default, item 7, and the
  ops-machine/1 drive states). Each was strictly needed: the drive state is decided by the agent and carried by ops-core's
  schema, the Backups check runs in the collector, and an agent Pull uses ops-core's guard (the shared-settings schema has
  no swap guard key, so a config file could not set it). Unchanged, with their `dist/` files byte-identical to 0.13.10's:
  huddy-theme 0.2.1, ops-tui 0.1.16 (paused, excluded), Ops.app 0.12.0 and Ops Web.app.
- **Block:** it now also restarts the ops-agent sampler (`net.secondbrain.ops-agent`, kickstart -k) after install and after
  undo, so the sampler runs the installed probe code (see item 1).

## Fixes

1. **Drive states.** ops-agent 0.11.3 reports exactly four states: `mounted-writable`, `mounted-readonly`, `not-mounted`
   (the system mount table was read and the drive is not in it) and `check-failed` (the table could not be read and no
   fallback could prove a mount). ops-machine/1 accepts the four (and the old `absent` from agents up to 0.11.2, shown as
   not mounted). The page model (`/api/state` drive rows) carries the same four canonical states in `state` and the UI
   word in `label`. **UI labels, exactly:** `mounted` (mounted-writable, green), `read-only` (mounted-readonly), `not
   mounted` (not-mounted) and `check failed` (check-failed, amber). A Mac with no fresh sample, or a state the page does
   not know, is check-failed too (tooltip: no fresh sample from this Mac). Free space shows only for a mounted drive.
   "Absent" and "unknown" are never shown. A probe error in the mount-table helpers gives check-failed and never stops a
   sample. Each chip's tooltip says where
   the state came from. A configured drive path inside a mounted `/Volumes/<name>` (a folder on the drive, or a trailing
   slash) now counts as that volume; it used to read absent. The root and system data volumes never stand in for a drive.
   The Dirlume Work SSD row reads **not reported** (muted) instead of "—" when Dirlume's status file has no work_ssd.
   *Real-host cause (AirHub Work was mounted and writable at 10:30 ET per Dirlume, while Ops said absent), most likely:* the sampler
   LaunchAgent (`ops-agent run`, long-running) was never restarted by any block, so it kept running the probe code it
   was started with. Before 0.11.2 that probe used `os.path.ismount` and `os.access`, which macOS privacy refuses to a
   launchd job for removable and SMB volumes, so it reported absent. Dirlume runs in another process with its own access,
   so it saw the drive. The block now restarts the sampler on install and undo. 0.11.3 also covers a configured path below
   the mount point.
2. **AirClient TB row and chip.** One source: the Macs' own samples (`network.thunderbolt`, the live bridge state). The
   link strip already used them. The card used the collector's poll endpoint and the addresses map. The collector on AirHub
   has no cable of its own to AirClient and reached it over Wi-Fi, and the map has no TB address for AirClient. Now the
   card's TB row shows the sample's bridge address (else "link up" / "link down" from the same field). The chip says
   **Via TB** whenever this Mac's Thunderbolt segment on the strip is up. The tooltip notes when the collector's last poll
   went over Wi-Fi.
3. **Link strip labels.** Each segment label is limited to its own segment (ellipsis plus a full-text tooltip), so labels
   never overlap. The bridge note ("AirHub — AirClient via AlphaPro (Thunderbolt Bridge)") is now its own line under the
   strip, no longer an overlay.
4. **TEMP.** No source exists: macOS gives temperature sensors to root only, ops-agent never runs as root, and the schema
   allows only `{"state": "unknown"}`. The Temp row is hidden, and one line under the link strip says why.
5. **Open btop / Open ops.** They stay disabled on other Macs' cards, because they open a window on this Mac only. A visible
   muted line says "opens on this Mac only · use that Mac's own Ops", since WebKit shows no tooltip on a disabled button.
   The row also has a tooltip.
6. **SSHush keys table.** It fits its card at 1024, 1280 and 1440 with no scroll box. Every cell wraps at spaces, and the
   padding is tighter below 1280. The fingerprint column shows `SHA256:` plus the first 8 and last 6 characters. The full
   fingerprint is the cell's tooltip, and it is what Copy public key and Retire act on. This removes 0.13.10's 162 px
   overflow at 1280, 418 px at 1024 and 2 px at 1440, and the page's 121 px sideways scroll.
7. **Models.** "Active route per app" shows the route any app on this Mac gets by default (pick_backend over the inventory)
   when no app has reported its own, with a muted note. `ModelSettings.swap_guard_mb` defaults to **300** (ops-core 0.11.1),
   and ops-web uses 300 when the data says 0 or nothing. The card shows it ("swap guard 300 MB"). AlphaPro's 1.56 MB of swap
   no longer refuses a Pull, and swap at the guard is allowed; only swap above it refuses.
8. **Computer actions.** The fake-* dry-run stand-ins are hidden unless dry-run mode is on. Dry-run mode is on when
   `--actions-fleet` is given to `ops-web serve` on the command line (Harness's switch), or with `--show-dry-run`. A fleet
   named only by the installed `--live-config` file (the Ops.app setup on your Macs) keeps them hidden. That covers their
   rows, the dry-run pill, the "stand-ins for your Macs" hint and their tooltips. Machine cards select as before. The empty gap is gone, and the spacing is tighter.
9. **Backups.** The collector's Time Machine check reads the mount table first, with `os.path.ismount` as a fallback (the
   same macOS privacy refusal as item 1). It tells **not mounted** from **check failed** (mount table unreadable). When the
   backup disk is not mounted, it reads the last snapshot date from Time Machine's own settings if that file is readable.
   The tile says why there is no snapshot age. *Real-host cause:* the backup disk is not mounted between backups (Time
   Machine mounts a network destination only while it backs up), and this page never mounts anything, so
   `tmutil latestbackup` cannot be asked. The ismount refusal under launchd could also report a mounted disk as not mounted;
   the mount table now covers that.
10. **ops-read key warning.** The card says what to do: "To fix: open SSHush › Install on host › <Mac>, paste the install
    block SSHush prepares into Terminal on <Mac>, then wait for the next check."

- (a) At 1440x900 with actions on, the unpinned panel's top no longer peeks 23 px over the fold. When less than 120 px of it
  would show, it starts just below the fold, so none of its items is cut by the window edge. It is never pinned over cards.
  The fit leaves a panel that something else positions (fixed or absolute) alone, so Harness's injected-peek control is
  still caught.
- (b) 1280: the path-row peers flex, and the address values are a touch smaller below 1440. No text is truncated, nothing
  runs past the window edge, and the page does not scroll sideways.
- (c) ops-agent `tests/test_relocate_act_live.py` had two problems. The wrong phrase was `phrase[:-1] + "0"`, equal to the
  real phrase whenever it already ended in 0. The bad phrases stay a plain tuple, and the wrong one now changes the last
  character whatever it is (`"1"` for a final 0, otherwise `"0"`), with a unit test over all 16 endings. The failure only seemed order-dependent: the phrase is a hash over the move's
  `frozen_until`, a wall-clock second, so whether a run hit the 1-in-16 case followed the test timing, which depends on
  what ran before. Proof is in VERIFY: three full ops-agent runs in the normal order, three with every test shuffled
  (seeds 11, 22, 33), the relocate file six more times in order and shuffled eight more times, and Harness's check 9
  (every ending 0-f, reverse and two shuffled orders).

Tests: `ops-web/tests/test_s30i_web.py`, `ops-collector/tests/test_tm_mount_s30i.py`, `ops-agent/tests/test_volumes_s30i.py`
and updated older tests.

## Visual evidence

- `evidence/visual-0.13.11/` (INDEX.md, REVIEW.md): HUDdy and GitHub Dark (ops-web has a GitHub Dark theme) at 1280x800 and
  1440x900, plus the earlier sizes for the card checks, and the real Ops.app 0.12.0 at 1440x900.

**GO** for David's test (AirHub first, then AlphaPro, then AirClient): ops-web 0.13.11, ops-agent 0.11.3, ops-collector
0.13.7 (where the package is), ops-core 0.11.1. Ops.app 0.12.0 is unchanged, ops-tui is paused at 0.1.16, and Ops Web.app is
byte-identical. Harness's suite (bin/run-all), our upgrade/undo harness, the final suite and the scans are in
`evidence/VERIFY-0.13.11.md`.

# Ops Centre 0.13.10: the Computer actions panel never covers card content. CHANGES

- **Brief:** Brainstorm card 1075, Dec 3, 9:36 PM ET, approved by David ("Fix it first (0.13.10)"). Tree `s30h-fixes-0.13.10/`
  (branch release-0.13.10 from 0f11715, the v0.13.9 head), zip `releases/ops-centre-s30-0.13.10.zip`, annotated tag `v0.13.10`.
  MIT, David P. Rush. The 0.13.9 tree, zip and archive entry and every earlier tree and release are untouched. No remote, no push.
- **What moves:** ops-web 0.13.9 to 0.13.10, nothing else. Unchanged, with their `dist/` files byte-identical to 0.13.9's: ops-core
  0.11.0, ops-agent 0.11.2, ops-collector 0.13.6, huddy-theme 0.2.1 (HUDdy theme files untouched), ops-tui 0.1.16 (paused, excluded),
  Ops.app 0.12.0 and Ops Web.app (same files, bundle id and signature, so macOS does not ask again).

## Fix

**At 1440x900 with Computer actions on (Ops.app's window), the pinned panel covered the bottom of the cards** (the drive
rows, "SSD … mounted"). Below 1600 px the panel now stays in the page after the cards (`position: relative`). `ops.js` pins it
to the bottom of the window (class `pin`, the 0.13.8 look) only while the whole panel fits below every card at the top of the
page: `cards bottom + panel height + 8 px <= window height`. A panel pinned that way can never cover a card, at rest or while
scrolling (the cards only move up, away from it). The check runs again on resize, after each quiet refresh and whenever the
panel or the cards change size (an action's fields opening, for example), on the next frame and on a short timer, so a
window in the background (which gets no animation frames) is right too. Without script the panel is never pinned.

- **Why not unpin everywhere:** it was measured first. At 1440x900 with Computer actions off, an unpinned panel starts at
  y = 854 with its five buttons at 870–907, so the bottom of the Ops.app window cuts them: the fault 0.13.8 fixed. Pinning
  only when it fits keeps that case whole (the 72 px bar at the bottom, below the cards) and lets every case that would
  cover a card flow after the cards instead, with its buttons wholly below the window at rest.
- What you see: 1440x900 with actions off is as in 0.13.9 (bar pinned at the bottom, nothing covered). 1440x900 with actions
  on, 1280x800 and 1024x768: the panel follows the cards (scroll to it), with its buttons whole. 1680 and 1920: the side panel,
  unchanged.
- The 1280 label wrapping (`<wbr>` after dots, slashes and colons) is exactly as in 0.13.9.
- Tests: `test_s30h_web.py` (the unpinned default and its order after the older rules, only `.pin` pins, the script's
  rule in a node simulation of eight window / panel cases, the 0.13.9 label wrapping kept).

## Visual evidence

- `evidence/visual-0.13.10/` (INDEX.md, REVIEW.md): HUDdy and Slate at 1024x768, 1280x800, 1440x900, 1680x1050 and 1920x1080
  with Computer actions off and on, the models plan and Grok Bot pages, the real Ops.app 0.12.0 window (1440x900), and a
  control with 0.13.9's stylesheet. Card content under the panel (rect overlap and hit-test) at rest and over the whole scroll
  at every size; aligned cards and even gaps; the 0.13.9 checks.

## Checklist

- `docs/CHECKLIST-0.13.10.md`: Ops.app at 1440x900 with Computer actions on shows every card whole.

**GO** for David's test (AirHub first, then AlphaPro, then AirClient): ops-web 0.13.10; ops-agent 0.11.2, ops-collector 0.13.6,
Ops.app 0.12.0 unchanged; ops-tui paused at 0.1.16; Ops Web.app byte-identical. Harness, suite and scans are in
`evidence/VERIFY-0.13.10.md`.

# Ops Centre 0.13.9: two fixes from the 0.13.8 review. CHANGES

- **Brief:** Brainstorm, Dec 3, 6:09 PM ET, approved by David ("Fix it first (0.13.9)", 6:08 PM ET). Tree `s30g-fixes-0.13.9/`
  (branch release-0.13.9 from b081a3f, the v0.13.8 head), zip `releases/ops-centre-s30-0.13.9.zip`, annotated tag `v0.13.9`.
  MIT, David P. Rush. The 0.13.8 tree, zip and archive entry and every earlier tree and release are untouched. No remote, no push.
- **What moves:** ops-web 0.13.8 to 0.13.9, nothing else. Unchanged, with their `dist/` files byte-identical to 0.13.8's: ops-core
  0.11.0, ops-agent 0.11.2, ops-collector 0.13.6, huddy-theme 0.2.1 (HUDdy theme files untouched), ops-tui 0.1.16 (paused, excluded),
  Ops.app 0.12.0 and Ops Web.app (same files, bundle id and signature, so macOS does not ask again).

## Fixes

1. **Short windows: the pinned Computer actions panel covered the first row of cards.** In a window 800 px tall or less (for
   example 1024x768) with Computer actions on, the panel pinned by 0.13.8 took about 218 px at the bottom of the window and hid
   card content. ops-web 0.13.9 no longer pins it there: at a height of 800 px or less (and a width below 1600 px) the panel
   flows after the cards in the page, like 0.13.7, so it never covers a card. At 801 px and taller the 0.13.8 rule is unchanged,
   so Ops.app at 1440x900 still shows the compact panel whole at the bottom of the window.
   - **Why this option and not a collapsed bar:** a collapsed bar is still pinned, so even at about 56 px it would sit over the
     bottom of the cards (the brief's test is "no card content under the panel"); it also needs a click handler, an
     `aria-expanded` state that survives the page's live refresh, and it hides the buttons behind an extra step. Not pinning
     at short heights hides nothing, needs no script or state, keeps keyboard order natural (the panel comes after the cards),
     and leaves 1440x900 exactly as in 0.13.8.
   - **Trade-off:** at 800 px or less the panel is reached by scrolling to it (it is in the page, right after the cards); its
     buttons are never cut at rest (they start below the window) and scroll into view whole.
   - Tests: `test_s30g_web.py` (the short-window rule, the 0.13.8 pinned rule kept for taller windows and the order of the two);
     the geometry sweep and the hit-test below.
2. **Host and path labels cut mid-token at 1280 (`tb.host-a.example.te…`, `VIA TB to Alph…`).** The address values and the
   "TB to …" path label no longer use an ellipsis. ops-web puts a `<wbr>` break point after each dot, slash and colon in these
   labels (escaped first, never inside a word) and lets them wrap there or at a space (`white-space: normal`, `overflow-wrap` and
   `word-break` normal, no `text-overflow`), right-aligned in the value column. At 1280, 1440 and 1680 px, in HUDdy and Slate,
   every one shows in full. Tests: `test_s30g_web.py` (the break points, escaping, the rendered card, the CSS) and
   `test_render.py` (the card markup).

## Visual evidence

- `evidence/visual-0.13.9/` (INDEX.md, REVIEW.md): HUDdy and Slate at 1024x768, 1280x800, 1440x900, 1680x1050 and 1920x1080 with
  Computer actions off and on; the real Ops.app 0.12.0 window (1440x900) online in HUDdy and Slate, actions off and on, against
  ops-web 0.13.9; a control with 0.13.8's stylesheet.
- See REVIEW.md for the numbers: card content under the panel at 1024x768 (rect overlap and elementFromPoint hit-test, at rest
  and over the whole scroll), label cut / ellipsis / mid-word counts, the 0.13.8 checks (words split across lines, `#ffffff`,
  contrast, clipped text, horizontal scroll, button crossings in the windows where the panel is pinned).

## Checklist

- `docs/CHECKLIST-0.13.9.md`: new checks for a short window (1024x768) and for the full host and path labels.

**GO** for David's test (AirHub first, then AlphaPro, then AirClient): ops-web 0.13.9; ops-agent 0.11.2, ops-collector 0.13.6,
Ops.app 0.12.0 unchanged; ops-tui paused at 0.1.16; Ops Web.app byte-identical. Harness, suite and scans are in
`evidence/VERIFY-0.13.9.md`.

# Ops Centre 0.13.8: three small fixes from the 0.13.7 review. CHANGES

- **Brief:** Brainstorm, Dec 3, 4:06 PM ET, approved by David ("Go ahead and fix the three small things", 4:05 PM ET). Tree
  `s30f-fixes-0.13.8/` (branch release-0.13.8 from 088f765, the v0.13.7 head), zip `releases/ops-centre-s30-0.13.8.zip`,
  annotated tag `v0.13.8`. MIT, David P. Rush. The 0.13.7 tree, zip and archive entry and every earlier tree and release are
  untouched. No remote, no push.
- **What moves:** ops-web 0.13.7 to 0.13.8, nothing else. Unchanged, with their `dist/` files byte-identical to 0.13.7's: ops-core
  0.11.0, ops-agent 0.11.2, ops-collector 0.13.6, huddy-theme 0.2.1 (HUDdy theme files untouched), ops-tui 0.1.16 (paused, excluded),
  Ops.app 0.12.0 and Ops Web.app (same files, bundle id and signature, so macOS does not ask again).

## Fixes

1. **The key-not-installed alert row was red while its badge was amber.** ops-collector 0.13.6 already raises the
   `key-refused` alert as `warn`, but its alert book never lowers the level of an alert it already holds, so a red stored by
   0.13.5 stayed red. ops-web 0.13.8 shows every key-not-installed alert (rule `key-refused`, or the text "ops-read key not
   installed") as amber with the **Warn** tag, matching the "Key not installed" badge, and the Red / Warn filter counts follow.
   Other red alerts (for example an untrusted host key) stay red. Tests: `test_s30f_web.py` (the rows, the tag, the rendered feed).
2. **Computer actions buttons cut by the bottom of the Ops.app window (1440x900, HUDdy and Slate).** Below 1600 px the actions
   panel is a compact bar under the cards; at 1440x900 its button row started at y = 894 of 900. The whole bar is now
   `position: sticky; bottom: 0` inside the fleet section: while its own place is below the window it sits whole at the bottom
   edge, on the page background with a soft shadow above it, and once its place scrolls into view it rests there. (A first try
   that made only the button row sticky could not rise above the panel's own top, and the geometry sweep caught it.) Tests: the
   CSS rule and the panel's place in the fleet section; the geometry sweep below.
3. **"Second Brain Wikipedia li…" in the 5-column cards.** A role's name now wraps at spaces (`white-space: normal`, no
   ellipsis, `word-break` and `overflow-wrap` normal, so never inside a word). Tests: the CSS rule and the role markup with the
   full name.

## Visual evidence

- `evidence/visual-0.13.8/` (INDEX.md, REVIEW.md): the alerts feed, the 5-column cards and Computer actions (scratch actions
  fleet off and on), in HUDdy and Slate at 1024, 1280 and 1440 px, and the real Ops.app 0.12.0 window (1440x900) online in HUDdy
  and Slate against ops-web 0.13.8.
- Geometry sweep (`geo138.mjs`): every 10 px of scroll from the top to the bottom of the page, no Computer actions button may
  cross the window's bottom edge. 0.13.8: 0 crossings. A control run with the first-try CSS (only the button row sticky) finds
  the cut: at 1440x900 the buttons sit just below the window at rest and are cut after 10 px of scroll.
- Checks on every capture: 0 words split across lines, 0 pure-white (`#ffffff`) elements, contrast at least 4.5:1, no clipped
  or ellipsised text, no horizontal scroll.

## Checklist

- `docs/CHECKLIST-0.13.8.md`: item 6 now says the key-not-installed alert row is amber and tagged **Warn**, like the badge.

**GO** for David's test (AirHub first, then AlphaPro, then AirClient): ops-web 0.13.8; ops-agent 0.11.2, ops-collector 0.13.6,
Ops.app 0.12.0 unchanged; ops-tui paused at 0.1.16; Ops Web.app byte-identical. Harness, suite and scans are in
`evidence/VERIFY-0.13.8.md`.

# Ops Centre 0.13.7: David's 0.13.6 review (items 2-15) on 0.13.6. CHANGES

- **Brief:** Brainstorm, Dec 3, 12:46 PM ET, approved by David ("Yes, send all four", 12:43 PM ET). Tree `s30e-fixes-0.13.7/`
  (branch release-0.13.7 from ca30951, the v0.13.6 head), zip `releases/ops-centre-s30-0.13.7.zip`, annotated tag `v0.13.7`.
  MIT, David P. Rush. The 0.13.6 tree, zip and archive entry and every earlier tree and release are untouched. No remote, no push.
- **Scope change (David, Dec 3, 1:00 PM ET):** ops-tui is paused and excluded from 0.13.7. Item 1 (ops-tui install, undo, TUI
  changes, TUI captures) is dropped. Nothing in ops-tui had been changed in this tree, so nothing had to be reverted. ops-tui stays
  0.1.16: its source, its version and its `dist/` wheel and sdist are byte-identical to v0.13.6. The block keeps checking ops-tui
  0.1.16 only where it is already installed and never installs it. One test line under `source/packages/ops-tui/tests/` changed:
  `test_tui_app.py` checks the installed **ops-agent** version in the `--version` text, and ops-agent is now 0.11.2
  (`"ops-agent 0.11.1"` to `"ops-agent 0.11.2"`). The test is not shipped (the zip has no tests); the TUI itself is unchanged.
- **What moves:** ops-agent 0.11.1 to 0.11.2, ops-collector 0.13.5 to 0.13.6, ops-web 0.13.6 to 0.13.7, Ops.app 0.11.3 to 0.12.0
  (item 15). Unchanged, with their `dist/` files byte-identical to 0.13.6's: ops-core 0.11.0, huddy-theme 0.2.1 (HUDdy theme files
  untouched), ops-tui 0.1.16. **Ops Web.app (the Local Network helper) is not changed**: same files, same bundle id
  `net.secondbrain.ops-web-helper`, same signature, so macOS does not ask again. The block still never installs it on AirHub.

## Items (David's numbering)

1. **Dropped by David** (ops-tui paused).
2. **Ops.app on AlphaPro said "OFFLINE · last seen never".** Ops.app always opened `127.0.0.1:8090`, but ops-web listens on 8091 on
   AlphaPro and AirClient. Ops.app 0.12.0 reads `~/.config/ops-centre/ops-app.json` (written by the block: this Mac's own ops-web,
   8090 on AirHub, 8091 elsewhere; loopback http only). Without it, a failed load tries the other port once before the offline
   view. `--url` / `OPS_WEB_URL` still win. The offline view (ops-agent 0.11.2 `local-view`) is now a HUDdy card (Slate when
   chosen): host title, an amber "OFFLINE · last seen …" chip, a stat grid (CPU, Memory as `17.2 / 24 GB`, Swap used, Thunderbolt
   link, Ollama, Sampled), Disks and Apps, IBM Plex fonts, no bars and no `#ffffff`.
3. **Mid-word breaks at about 1024 px** (BotMachi/ne, Media/Ser/ver, Open/btop). Card names, chips, menu items and buttons no
   longer wrap inside a word (`white-space: nowrap`, the identity block keeps its min-content width, the header wraps as a whole).
   The checks count words split across lines on every capture (see the evidence).
4. **AirClient showed VIA WI-FI while the Thunderbolt link was up.** AirClient reaches AirHub through AlphaPro's bridge. Three
   causes: the real-fleet `no_thunderbolt` pair erased AirClient's Thunderbolt address; AirHub's bridge0 neighbour table does not
   list AirClient behind AlphaPro; and AirClient's mirror never knew AirHub's bridge address and stayed on the first path that
   worked (Wi-Fi). Now each agent reports its own bridge0 address (`network.thunderbolt.address`, ops-agent 0.11.2); the collector
   keeps a bridged pair's Thunderbolt endpoint (tried first, Wi-Fi second) and the bridge step tries each Mac's reported address
   before the neighbours (ops-collector 0.13.6); AirClient's mirror tries AirHub's reported or host-map bridge address first, and
   after a Wi-Fi-only fetch tries Thunderbolt again 60 s later (ops-web 0.13.7). Wi-Fi is used only when Thunderbolt does not
   answer. No address is ever printed.
5. **AirHub's Work and Models SSDs showed a false "absent".** `os.path.ismount` / `os.access` can be refused by macOS privacy to an
   agent started by launchd or over ssh. The agent now asks the system mount table first (`/sbin/mount`, read only; read-only when
   the options say so) and uses the old checks only for paths the table does not list. Nothing is ever written to `/Volumes/Work`.
6. **BotMachine's red KEY REFUSED.** The badge is now amber "Key not installed" and the card says "ops-read key not installed on
   BotMachine · SSHush › Install on host". The collector alert says "ops-read key not installed there (SSHush › Install on host)".
7. **MediaServer is observe-only:** its card and its alerts are neutral grey ("Observe"), never red or amber.
8. **Alert times carry a date when they are not today** (ET), e.g. `Dec 1, 4:00 PM ET · last 12:59 PM ET`.
9. **"Fleet uptime" is now "Online now"** (it counts the Macs online now).
10. **Dirlume tile all dashes:** with only a version known it shows Version, "Status: not reported" and one line: "Dirlume has not
    written a status file yet; only its installed version is known."
11. **Computer actions:** `fake-*` names carry a "dry-run" tag (title "dry-run name for airhub") and the panel says "The fake-* names
    are dry-run stand-ins for your Macs."; the per-action forms stay hidden until picked, so the floating 4th "Preview plan" is gone
    (Remove shows "nothing to type"); the stray "·" (an icon span) is gone from every button.
12. **Models card:** the heading uses the shared section-heading style; the machine matrix uses a fixed layout so the BotMachine
    column never clips; "swap guard 0 MB" is correct (a Pull waits while swap is above the guard; the default guard is 0 MB, so any
    swap blocks a Pull) and now says so.
13. **Research / LM Studio:** Ollama is the default; LM Studio is optional. Research shows LM Studio as "up", a muted dash when it is
    absent, or "not used", never a raw error word, and says "Ollama is the default; LM Studio is optional".
14. **AirClient STOPped right after the Local Network Allow.** macOS applies the switch to a fresh process. When the first wait runs
    out, the block now restarts the background ops-web and re-checks for up to 90 s (restart every 30 s) before it stops.
15. **Ops.app 0.11.3 to 0.12.0** (item 2).
- **Extras:** the pre-check printed twice (the wrapper ran its own, then the block's): the wrapper now only fetches and verifies;
  the block's pre-check is the only one. The staging path showed `T//` because macOS's `$TMPDIR` ends in `/`: the block and the
  wrapper strip the trailing slash (`TD=${TD%/}`).

## Tests

- ops-agent: `tests/test_offline_view_s30e.py` (the HUDdy/Slate local view, memory text, no bars, no white); the volume and local
  view tests updated; mount-table detection and the bridge address.
- ops-collector: `tests/test_tb_route_s30e.py` (a bridged pair tries Thunderbolt then Wi-Fi; the reported bridge address; the
  bridge step uses it without a neighbour, prints no address); the key-not-installed text in two tests.
- ops-web: `tests/test_s30e_web.py` (dated alert times, observe-only never red, key hint, Dirlume reason, dry-run names and no stray
  dots, LM Studio optional, the 0.13.7 CSS rules and no `#ffffff`, the mirror's Thunderbolt-first order and 60 s retry); version
  strings and the key badge in existing tests.
- Harness `test-blocks-s30-0.13.7.zsh` adds the shipped 0.13.6 zip and block as arguments:
  - sections 1-8 end on 0.13.7; section 9 (0.13.4 straight to 0.13.6) is retired;
  - section 10 is David's path from the shipped 0.13.6 on AirHub, AlphaPro and AirClient: ops-agent 0.11.2, ops-collector 0.13.6
    (where the package is) and ops-web 0.13.7 install, core / huddy-theme / ops-tui do not; Ops.app 0.12.0 and its port file (8090
    on AirHub, 8091 on AlphaPro); the Host allowlist still proved; undo goes back to exact 0.13.6 (no port file left) and the 0.13.6
    undo still works; the AirClient helper is kept byte-identical;
  - section 11: the Allow clicked after the first wait ran out (re-check, PASS, no STOP), the Thunderbolt route in the installed
    collector and ops-web, a `$TMPDIR` ending in `/` (no `//`), and undo;
  - static checks: the block alone has the pre-check, the wrapper has none and prints it once; ops-app.json backed up and restored;
    the zip's helper equals the 0.13.6 zip's; every `dist/` file except ops-agent, ops-collector and ops-web equals 0.13.6's.
- Backups: `venv-s24.before-s30.7`, `Ops.app.before-s30.7`, `config.before-s30.7`. The 0.13.6 backups are not touched.

## Visual evidence

- `evidence/visual-0.13.7/` (INDEX.md, REVIEW.md): every ops-web page (fleet, Grok Bot, Models plan) in three fixture states
  (`review`: David's 0.13.6 findings as data; `full`; `empty` = collector offline) and every tile (Drives, Library, Backups,
  Minecraft, Dirlume, Models, Research, Computer actions), in HUDdy (default) and Slate (opt-in), at 1024, 1280 and 1440 px.
- **Ops.app was launched for real** on BotMachine's own console session (the 0.12.0 build, not installed): online in HUDdy and
  Slate against ops-web 0.13.7 on a free loopback port, and offline (a closed port, so its local view). The local view is also
  captured in HUDdy and Slate at 1024 / 1280 / 1440. No TUI captures (ops-tui is paused).
- Checks on every capture: 0 words split across lines, 0 pure-white (`#ffffff`) elements, one H2 heading style, no horizontal
  scroll, no clipped or off-screen text, no misaligned cards, contrast at least 4.5:1. A control run (the same page with 0.13.6's
  `ops.css`) finds the breaks David saw (BotMachine, MediaServer in the card names) and two H2 styles (the Models heading), so the
  checks do detect them.

## Deviations

- One test line under `source/packages/ops-tui/tests/` (see the scope note above). ops-tui itself is unchanged.
- `docs/README-*.md` copies are left as they were (they have not tracked the package READMEs since 0.13.1); the package READMEs
  carry the new versions.

**GO** for David's test (AirHub first, then AlphaPro, then AirClient): ops-agent 0.11.2, ops-collector 0.13.6, ops-web 0.13.7,
Ops.app 0.12.0; ops-tui paused at 0.1.16; Ops Web.app byte-identical. Harness, suite and scans are in `evidence/VERIFY-0.13.7.md`.


# Ops Centre 0.13.6: four fixes on 0.13.5 (Library tab, TUI parity, Host allowlist, 16-colour contrast). CHANGES

- **Brief:** Brainstorm, Dec 3, 6:30 AM ET (transcript 801/803), approved by David. Tree `s30d-fixes-0.13.6/` (branch
  release-0.13.6 from fbec252, the 0.13.5 head), zip `releases/ops-centre-s30-0.13.6.zip`, annotated tag `v0.13.6`.
  MIT, David P. Rush. The 0.13.5 tree, zip and archive entry and every earlier tree and release are untouched. No remote, no push.
- **What moves:** ops-tui 0.1.15 to 0.1.16 (fixes 1, 2 and 4) and ops-web 0.13.4 to 0.13.6 (fix 3; the version follows the
  release, as before). Unchanged, with their `dist/` files byte-identical to 0.13.5's: ops-collector 0.13.5, ops-agent 0.11.1,
  ops-core 0.11.0, huddy-theme 0.2.1 (HUDdy is not touched), Ops.app 0.11.3. `Ops Web.app` (the Local Network helper) is
  byte-identical to 0.13.5's: same files, same bundle id `net.secondbrain.ops-web-helper`, same signature (Identifier and
  CDHash). It is not rebuilt, so macOS does not ask again. The block still never installs it on AirHub.

## The four fixes

1. **TUI Library tab, no "ago" without an age.** With no snapshot age the Backups line read `last snapshot — ago · check not
   mounted`. It now reads `last snapshot — · check not mounted`. The same applies to `check no access` and `check no destination`,
   and to the Dirlume index age. With an age it still says `2 h ago`.
2. **TUI Library parity with the web.** The Library tab now shows the **Dirlume tile** (Version; State, Index, Pending plan items;
   Plan hash approved, Undo journals, Work SSD) from the same `tiles.json` `dirlume` section the web tile reads, or
   `Dirlume · no data yet`. It also shows the **Drives card** (`AirHub · SSD Work: mounted · 412 GB free`). The card is built from
   the same source as the web card: ops-web's fleet layout and `ops_web.view.drive_rows` over each online Mac's sample in
   `fleet.json`. An offline Mac shows `unknown`, and the OFFLINE view shows no Drives. With nothing at all it still says
   `Library: no data yet`.
3. **ops-web Host allowlist (DNS-rebinding guard).** Every request, whatever the verb or path, must carry exactly one `Host` header
   naming this loopback server: `127.0.0.1`, `localhost` or `[::1]` (any letter case), bare or with the bound port. Anything else
   gets `421 Misdirected Request` with a short JSON error, before any route runs and with nothing read. That includes another
   name, a LAN name, another port, `0.0.0.0`, two Host headers, or no Host header at all. Before this, `curl -H 'Host:
   evil.example' http://127.0.0.1:8090/` returned the whole fleet page. The action guard (CSRF, Origin, cookie) is unchanged
   behind it.
4. **Menubar contrast under a 16-colour palette.** On a 16-colour terminal (`standard` / `windows` colour system) the menubar and
   status bar labels were ANSI grey `#aaaaaa` on ANSI dark grey `#555555`, 3.21:1. They are now `#aaaaaa` on ANSI blue `#0000aa`,
   5.72:1. The cyan brand and keys are 10.84:1. The "Menu Themes Alerts" labels are no longer `#ffffff`. A test renders HUDdy,
   Slate and GitHub Dark at 80x24 in 16 colours, parses the exported SVG, and asserts every glyph on both bars is at least 4.5:1
   and none is `#ffffff`. Truecolor and 256-colour rendering are unchanged (the class is only set for 16 colours).

## Tests

- ops-tui: new `tests/test_tui_s30d.py`:
  - Backups with no age for `not mounted` / `no access` / `no destination` (no "ago"), and with an age.
  - The Dirlume rows checked against the web tile's rows, and no data / no age.
  - The Drives rows checked against `ops_web.view.drive_rows` and the layout, offline and OFFLINE cases, and section order.
  - The Library tab live in the app.
  - The computed 16-colour bar contrast.
  - Six new textual snapshots: the Library tab in HUDdy and Slate at 80x24 and 120x40, and the 16-colour bars in HUDdy and Slate.
  - The 21 existing snapshots were regenerated for the version label only. A cell-by-cell comparison with 0.13.5 shows the only
    change is `0.1.15` to `0.1.16` (`evidence/tui/snapshot-diffs-0.13.6.txt`).
- ops-web: new `tests/test_host_allowlist_s30d.py` over a real socket:
  - Allowed hosts are served on five routes.
  - 17 rejected hosts on five routes get 421 with JSON and no-store headers.
  - No Host (HTTP/1.1 and HTTP/1.0) and two Host headers get 421.
  - Every verb checks the Host first.
  - The 0.13.5 rebinding case.
  - The existing CSRF/loopback tests that sent `Host: evil.example` now expect 421 (refused at the door) instead of 403.
- Harness `test-blocks-s30-0.13.6.zsh` adds the shipped 0.13.5 zip and block as arguments.
  - Sections 1-8 now end on 0.13.6.
  - Section 9 is the shipped 0.13.4 going straight to 0.13.6.
  - New section 10 is David's path from the shipped 0.13.5 on AirHub, AlphaPro and AirClient:
    - only ops_web-0.13.6 is installed (ops-tui too where present), and the collector stays 0.13.5;
    - the Host allowlist is checked live: 200 for the loopback names with or without the port; 421 for a foreign name, a LAN
      name, another port, `0.0.0.0` or no Host at all;
    - undo goes back to exact 0.13.5 (the old ops-web answers again), and the 0.13.5 undo still works after that;
    - on AirClient the helper is kept byte-identical and macOS is not asked again.
  - Static checks: the zip's helper equals the shipped 0.13.5 zip's; every `dist/` file except ops-web and ops-tui equals 0.13.5's.
- The block's check step now proves the allowlist: a request with `Host: evil.example` must get 421, or the block stops.
- Backups: `venv-s24.before-s30.6`, `Ops.app.before-s30.6`, `config.before-s30.6`. The 0.13.5 backups are not touched.

## Visual evidence (new standing rule)

- `evidence/visual-0.13.6/` has captures of every ops-web page and the Backups / Dirlume / Drives tiles, plus every ops-tui view,
  in HUDdy (default) and Slate (opt-in). It also has the checks (no `#ffffff`, contrast, alignment, spacing) and the review notes.
  Start at `INDEX.md`.

## Deviations

- **Fix 4 also changes the status bar.** It shares the menubar's colour pair (same 3.21:1), so it gets the same fallback. The
  brief named only the menubar.
- **Host allowlist and a hand-made ssh tunnel:** with `ssh -L <other port>:127.0.0.1:8090`, the Host carries the other port and
  gets 421. Use the same local port (8090) or the built-in ssh mirror, which does not use HTTP.
- **Swap in the paste block is info only** (house rule for 0.13.x, t80u), as in 0.13.4 and 0.13.5.
- **Ops.app captures:** Ops.app 0.11.3 is byte-identical and shows the ops-web page in its window. It was not launched on
  BotMachine (no GUI session was touched). Its view is the ops-web page captured at the window size (1280x800).

GO: 0.13.6 is ready for David's checklist (AirHub first).

# Ops Centre 0.13.5: Time Machine by mount point (one targeted fix on 0.13.4). CHANGES

- **Brief:** Brainstorm, Dec 2, 9:38 PM ET. David authorized more fix rounds at 8:32 PM ET. Tree `s30c-fixes-0.13.5/`
  (branch release-0.13.5 from 09a207e, the 0.13.4 head), zip `releases/ops-centre-s30-0.13.5.zip`, annotated tag `v0.13.5`.
  MIT, David P. Rush. The 0.13.4 tree, zip and archive entry and all earlier trees and releases are untouched. No remote, no push.
- **Only ops-collector moves (0.13.4 to 0.13.5).** ops-web 0.13.4, ops-agent 0.11.1, ops-core 0.11.0, ops-tui 0.1.15, huddy-theme 0.2.1
  and Ops.app 0.11.3 are unchanged, and so are their wheels in `dist/`. `Ops Web.app` (the Local Network helper) is byte-identical
  to 0.13.4's: same files, same bundle id `net.secondbrain.ops-web-helper`, same signature (Identifier and CDHash). It is not
  rebuilt, so macOS sees the same program and does not ask again. The block still never installs it on AirHub.

## The fix

- `tiles_extra.timemachine_status`: when `tmutil destinationinfo -X` lists **several** destinations, each **mounted** one is asked
  with `tmutil latestbackup -d <MountPoint>`. 0.13.4 passed the destination ID, but `-d` takes a mount point. The newest answer
  across the mounted destinations wins. A destination that is not mounted is never asked.
- Kept from 0.13.4: destinationinfo is always read first; `-m` (which mounts) is never passed, nor `-t` or any mount or start
  command; nothing is ever mounted; `not mounted` when none is mounted; `no access` without Full Disk Access; `no destination`
  when none is set. One listed destination still uses the plain `tmutil latestbackup`.
- The block's check step now confirms `ops-collector 0.13.5` wherever the collector package is installed (AirHub, and the unused
  package on AlphaPro). The plan line for the tiles says how Time Machine is read.

## Tests

- New `tests/test_timemachine_mountpoint_s30c.py` (fixtures): 0 destinations (`no destination`, latestbackup never asked);
  1 mounted (plain latestbackup); 2 mounted (`-d` with each mount point, the newest wins, both orders, a mount point with a
  space); 2 mounted where one has no backup yet; 1 mounted + 1 unmounted (only `-d <the mounted one>`; the unmounted one is
  never queried); several listed and none mounted (`not mounted`, latestbackup never asked); no access. Every case also checks:
  destinationinfo first, no `-m`/`-t`/mount/startbackup, no destination ID in any argv.
- The 0.13.4 test for two mounted destinations now expects `-d /Volumes/TM` and `-d /Volumes/B`.
- Harness `test-blocks-s30-0.13.5.zsh` adds the shipped 0.13.4 zip and block as arguments. New section 9 covers the path every Mac
  takes. AirHub on the real 0.13.4 goes to 0.13.5: only ops_collector-0.13.5 is installed, the collector is restarted, there is no
  Ops Web.app, and the installed wheel asks by mount point; undo goes back to exact 0.13.4, and the 0.13.4 undo still works after
  that. AlphaPro on 0.13.4 goes to 0.13.5 and undoes. AirClient on 0.13.4 with the helper sees "already 0.13.5 here": no phrase,
  no backup, the helper kept byte-identical, no new prompt. A static check compares the zip's Ops Web.app with the shipped 0.13.4 zip's.
- Backups: `venv-s24.before-s30.5`, `Ops.app.before-s30.5`, `config.before-s30.5` (the 0.13.4 backups are not touched).

## Deviations

- **Swap in the paste block is info only. It does not STOP unless swap is 0.00M.** This follows the house rule for every 0.13.x
  install or update block: David's decision (t80u), which the 0.13.4 harness checks, including a swap 1.56M upgrade. Changing it
  is one line in the wrapper's pre-check (`[[ $SWAPLINE == *"used = 0.00M"* ]] || stop ...`) plus the matching harness checks.
- "No Mac name inside the block": like 0.13.4, the universal block has no per-Mac section or header. It still needs the Mac
  detection (`case $here in airhub*) ... alphapro*) ... airclient*)`), which the harness requires.

## Verification (Dec 2, 2026, ET; BotMachine only, no other Mac contacted)

- **Final suite** (clean `git archive` of the source, wheels built there, fresh Python 3.13 venv with the pinned [test] extras):
  ruff clean, mypy --strict clean (105 files). pytest: huddy-theme 88, ops-core 347, ops-agent 238 (16 skipped), ops-collector 111,
  ops-tui 38, ops-web 348 (7 skipped). Total 1170 passed, 23 skipped, 0 failed. All 23 skips are the known environment gate:
  the live relocation drills need host swap at 0.00 MB, and BotMachine has 461.44 MB. The suite is repeated on the tag `v0.13.5`.
- **Block harness** `test-blocks-s30-0.13.5.zsh`: 189 passed, 0 failed against the candidate zip. That zip is the release minus
  this verification text. Run 1 (187/2) had two faults in the harness itself: the ops-web healthz pin was wrongly moved to 0.13.5,
  and the 0.13.4 defect fixture had only one mounted disk. No block or source change was needed. The harness is rerun on the release zip.
- **Helper identity:** `Ops Web.app` tree hash, `ops-web-launch` and `Info.plist` sha256 are equal to 0.13.4's. Same bundle id
  `net.secondbrain.ops-web-helper`, same signature (Identifier, CDHash, ad hoc), and `codesign --verify --deep --strict` OK.
- **dist/**: every file except the ops-collector 0.13.5 wheel and sdist is byte-identical to 0.13.4's.

**GO** (BotMachine only; no other Mac was touched).

---

# Ops Centre 0.13.4: fixes from the independent check of 0.13.3. CHANGES

- **Brief:** the independent verification of 0.13.3 said NO-GO with three defects (the Local Network design was judged sound).
  Tree `s30b-fixes-0.13.4/` (branch release-0.13.4 from 8459b0b, the archived 0.13.3 head), zip `releases/ops-centre-s30-0.13.4.zip`.
  MIT, David P. Rush. The 0.13.3 tree, zip and archive entry are untouched. No push.
- **ops-collector 0.13.4 and ops-web 0.13.4** move (ops-web only so every Mac, including one already on 0.13.3, takes the normal upgrade
  path). ops-agent 0.11.1, ops-core, ops-tui, huddy-theme and Ops.app 0.11.3 are unchanged. `Ops Web.app` is byte-identical to 0.13.3's
  (it is not rebuilt), so macOS sees the same program and does not ask again.

## Fixes

1. **Dirlume version.** `tiles_extra._VERSION` now accepts `-a4`, `a4`, `-b1`, `b1`, `-rc2`, `rc2` after the number (suffix
   `(?:-?(?:a|b|rc)[0-9]+)?`), so `dirlume 2.0.0-a4` shows `2.0.0-a4` (it showed `2.0.0`). Tests cover a, b and rc, with and
   without the dash, in the command output and in the pipx metadata.
2. **The Time Machine writer never mounts anything.** It first reads `tmutil destinationinfo -X` (a read; it lists the destinations
   and their mount points and mounts nothing). Only when a destination's mount point is already mounted does it call
   `tmutil latestbackup` (never `-m`, `-t` or any mount or start command); several mounted destinations are asked one by one with
   `-d <id>` and the newest wins. With nothing mounted the Check row says `not mounted` and `latestbackup` is not called at all.
   No Full Disk Access or no permission (either command) says `no access`; no destination configured says `no destination`.
   A test fails if `latestbackup` is ever called while nothing is mounted, and one fails if any tmutil argument could mount.
3. **Ops Web.app is registered with Launch Services.** After the block installs (or keeps, or replaces) `~/Applications/Ops Web.app`
   it runs `lsregister -f` on it, so macOS knows the app that `AssociatedBundleIdentifiers` points at. Undo runs `lsregister -u`
   before it removes an app the block created. Every command goes through `$LSR` (`OPS_TEST_LSREGISTER` in the harness, never the
   real one). A Mac that already runs through the helper is registered at the check step too, whatever else happens.
4. **An existing Ops Web.app is compared with the zip's.** Identical (same hash of every file, valid signature): it is kept as is.
   Different, or its signature does not verify: it is replaced by the zip's copy. Because the helper is byte-identical to 0.13.3's,
   a Mac on 0.13.3 keeps its identity and its Allow.
5. **An upgrade keeps the helper.** 0.13.3 regenerated the ops-web LaunchAgent from scratch on an upgrade and dropped the wrapper;
   0.13.4 notices a LaunchAgent that already starts through Ops Web.app and writes it back wrapped (falls back to the plain one and
   lets the check step re-wrap if that fails).

## Tests

- Collector: the Dirlume forms and the Time Machine cases above. Harness: `test-blocks-s30-0.13.4.zsh` (adds the shipped 0.13.3 zip
  and block as arguments) covers the real path: 0.13.2 to 0.13.3 to 0.13.4, the identical helper kept, registered, no new prompt;
  undo to 0.13.3 (the helper stays, not unregistered); a changed helper replaced; undo twice back to 0.13.2.
- Backups: `venv-s24.before-s30.4`, `Ops.app.before-s30.4`, `config.before-s30.4` (the 0.13.3 backups, if any, are not touched).

---

# Ops Centre 0.13.3: macOS Local Network privacy (the AirClient mirror), a named Ops Web app. CHANGES

- **Brief:** David ran 0.13.2: PASS on AirHub and AlphaPro, STOP on AirClient (the mirror said `unreachable`, no data). The
  read-only diagnostic (`s29-diag-0.13.2`) then showed it: from a Terminal every TCP 22 connection to `airhub.local`'s five
  addresses works and the export returns; from the ops-web LaunchAgent every address answers `No route to host` (EHOSTUNREACH).
  Tree `s30-localnet-0.13.3/` (branch release-0.13.3 from release-0.13.2 e6454ae), zip `releases/ops-centre-s30-0.13.3.zip`.
  MIT, David P. Rush. The 0.13.0, 0.13.1 and 0.13.2 trees, zips and archive entries are unchanged. No push.

## Root cause

macOS Local Network privacy is decided per program. A LaunchAgent that runs a bare command line tool (the venv python, an
ad-hoc signed `python3.13` that is not inside any app) is not an app: macOS shows no prompt, lists no entry in System Settings,
and answers its connections to the LAN with EHOSTUNREACH. David's AirClient had `Python.app` enabled, but the LaunchAgent
runs the venv's `python3.13` (inside `Python.framework/Versions/3.13/bin`), a different program. There is no ops-web entry on
AirHub or AlphaPro either, so what let AlphaPro through is not known from here (a different grant history or macOS state);
the diagnostic and the new check step print the program identities to settle that.

## What changed (ops-web 0.13.3 only for this fix; see the Drives and writers section for ops-agent 0.11.1 and ops-collector 0.13.3; ops-core, ops-tui and huddy-theme are unchanged)

- **(a) The mirror says it.** Under launchd (`XPC_SERVICE_NAME` is a job label, not `0` or `application.*`), when the last path
  answers `No route to host` and no path failed in a worse way (host key, key, name, closed), `mirror.json` records
  `local-network-blocked`. A real key or host key problem still wins. Outside launchd the same failure stays `unreachable`.
  The page and `/api/state` show a banner `Local Network is off for ops-web` with the instruction: System Settings >
  Privacy & Security > Local Network, switch on the entry for Ops Web (or Python), then restart ops-web or paste the block
  again. It shows for the offline and the stale states, never when the data is live. No address is in it.
- **A named app for the background job.** `Ops Web.app` (bundle id `net.secondbrain.ops-web-helper`, display name Ops Web, the
  Ops icon, `NSLocalNetworkUsageDescription`, ad-hoc signed, built by `source/apps/ops-web-helper/build-helper.zsh`) holds one
  program, `ops-web-launch`, which starts the program it is given as a child, forwards launchd's signals, waits and exits
  with the child's status. It reads, writes and connects to nothing itself. Run through it, the job is a named app, the child
  python inherits that identity, and macOS asks once and lists `Ops Web` under Local Network.
- **(b) The installer's check step.** On AlphaPro and AirClient, when the page has no live data and `mirror.json` says
  `local-network-blocked`, the block runs the mirror's own ssh command once from the Terminal. If that works: it says the
  cause is Local Network privacy, prints the program identities (resolved python path, its code signature identifier, what the
  LaunchAgent starts; home folder shown as ~), then, with its own typed phrase `APPROVE OPS 0.13.3 LOCAL NETWORK` (not asked
  again when the install plan already named it), puts `Ops Web.app` in `~/Applications` (verified signature), starts the ops-web
  LaunchAgent through it (plist edited on a copy: the launcher first in ProgramArguments, `AssociatedBundleIdentifiers`), prints
  the exact System Settings path and a re-check line, then waits up to 90 s (kicking the agent again at half time) for the page
  to turn live. PASS, or a STOP that says which switch, and to paste the wrapper again (a safe re-apply). If the Terminal
  probe fails too it says it is not Local Network. If the agent already runs through Ops Web.app it just restarts it and waits.
- **(c) AirHub and AlphaPro.** AirHub has no mirror: the step never runs, no plan line, no helper. A Mac that is not blocked
  gets exactly the 0.13.2 behaviour (no Ops Web.app, the LaunchAgent starts ops-web directly). A re-paste on an installed Mac
  changes nothing unless the mirror is blocked.
- **Nothing is granted for you.** There is no way to pre-grant a Local Network entry, and none is attempted: the user clicks
  Allow, or switches Ops Web on in System Settings. Undo (`OPS_UNDO=1`, `APPROVE OPS 0.13.3 UNDO`) puts the earlier LaunchAgent
  back and removes `Ops Web.app` when this block put it there.
- **Backups** use new names (`venv-s24.before-s30.3`, `Ops.app.before-s30.3`, `config.before-s30.3`) so the 0.13.2 backups
  on AirClient do not block the upgrade.

## Added at David's request: the Drives card, and the Dirlume and Backups status writers (read only)

- **ops-agent 0.11.1, the Drives card.** The sample used to report Work and Models only when the agent config named a path,
  so the card said `absent` or an unlabelled state. The agent now finds them itself: `/Volumes/Work` and `/Volumes/Models`,
  macOS's `-1` suffix when a second mount took the name (an smb share), then the system mount table (`/sbin/mount`, read only).
  A configured path still wins. The sample's existing `volumes` states and `disks` rows carry it (the Work and Models free
  space is added to `disks` as `Work` / `Models`); the `ops-machine/1` schema and ops-core are unchanged.
- **ops-web, the Drives card.** Shows what is real per Mac: AirHub Work and Models (SSD), AlphaPro Work (SMB, an smb mount of
  AirHub's Work), AirClient none. Each pill says kind, a true state word (`mounted`, `read-only`, `absent`, `unknown`; the old
  card showed the cut-off `mounted-writ`) and the free space when mounted. `layout.json` drives take an optional `kind`.
- **ops-collector 0.13.3, the status writers** (on the Mac the collector runs on, AirHub today; each can be turned off with
  `timemachine = "off"` or `dirlume_probe = "off"` in collector.toml; slow probes are cached 300 s and 600 s):
  - **Dirlume tile:** the installed version from `dirlume --version` (`~/.local/bin`, Homebrew places), else the version in the
    pipx venv's package metadata (nothing is run for that). A status file, if configured, still supplies the rest and the
    version row is added to it. Not installed on that Mac: the tile stays `no data yet`.
  - **Backups tile:** Time Machine's latest backup from `tmutil latestbackup` (one read-only command) when no restic status
    file is configured: `Last snapshot` is its age and `Tool` is `Time Machine`. Without Full Disk Access the Check row says
    `no access`, with the backup disk away `not mounted`, with no backup yet `no backup`; no age is ever invented. A restic status file, if present, wins.
  - If Dirlume or the Time Machine disk is on another Mac than the collector's, that tile will not see it (a collector or a
    status file there would be the next step; nothing about it is guessed).

## Not verified here

The harness models macOS (a flag file and a hook in the ops-web python: a bare python is never asked, a program started through
Ops Web.app is asked once, a blocked ssh answers No route to host). It proves the block's mechanics, the classification and the
pages. It cannot prove that real macOS attributes the child python to Ops Web.app and shows the prompt; that is the AirClient
run. If it does not, the STOP prints the identities for the next step.

## Tests

See `evidence/VERIFY-0.13.3.md`.

---

# Ops Centre 0.13.2: the mirror over ssh (replaces the 0.13.1 loopback mirror), bridge addresses, card fixes, the new Ops.app icon. CHANGES

- **Brief:** David's AlphaPro run of the 0.13.1 block (Dec 2, 2026, 4:38 PM ET) ended in the block's STOP: the mirror asked
  `http://127.0.0.1:8090` (AlphaPro's own loopback), reported `URLError`, and the page had no data. Tree `s29-mirror-0.13.2/`
  (branch release-0.13.2 from release-0.13.1 a2d99fe), zip `releases/ops-centre-s29-0.13.2.zip`. MIT, David P. Rush. The
  0.13.0 and 0.13.1 trees, zips, archive entries and Roadmap 3.37.1 are unchanged. No push.

## Root cause of the 0.13.1 failure

AirHub's ops-web binds `127.0.0.1` only (on purpose). On AlphaPro and AirClient, `127.0.0.1:8090` is **that Mac's own**
loopback, not AirHub's, so the 0.13.1 mirror could never reach AirHub. The 0.13.1 test harness ran all three Macs on one host,
where 127.0.0.1:8090 really was AirHub's ops-web, so it passed. The harness never separated hosts. The block's STOP (no data,
not a PASS) was correct.

## The corrected design

- **Mirror over ssh, read-only.** The client Mac runs `ssh ... ops-cache-export` to AirHub and reads the collector cache
  (`ops-cache-export/1`, the same data the collector wrote) every 20 s into `~/Library/Application Support/ops-centre/mirror/`.
  Candidates, in order: the last good address, AirHub's Thunderbolt Bridge address (from the host map, else discovered on
  `bridge0`), then `airhub.local` over Wi-Fi/LAN. `mirror.json` says which one answered (`via`: thunderbolt or lan). No address
  is printed or stored in it. Strict ssh options (own known_hosts, pinned host key, IdentitiesOnly, no agent, no forwarding).
- **A new dedicated key, not ops-read.** The existing ops-read key is the collector's key on AirHub (wrong direction for
  AlphaPro to AirHub). The AirHub branch of the universal block makes `~/.config/ops-centre/mirror-export/id_ed25519` and adds
  ONE line to AirHub's `~/.ssh/authorized_keys`: `restrict,command="/bin/sh ~/.local/share/ops-centre/bin/ops-cache-export" ssh-ed25519 ... ops-mirror-export`.
  `restrict` turns off shell, pty, port, agent and X11 forwarding; the forced command only prints the cache. Plan line, typed
  approval, and undo (the file comes back byte for byte; if it changed since, only that line is removed).
- **No new listener on AirHub.** ops-web stays on 127.0.0.1. AlphaPro and AirClient copy the key and AirHub's host key line
  from AirHub with scp (David's normal ssh trust) into `~/.config/ops-centre/mirror-ssh/` (0700, files 0600). If that copy
  fails the block STOPs before any change.
- **Honest staleness** as in 0.13.1. The note names the reason without addresses: `key not accepted`, `host key not trusted`,
  `name does not resolve`, `unreachable`, and so on.
- **Upgrades.** From 0.13.1 (including AlphaPro's failed-mirror state: `mirror_source` is dropped, `mirror_ssh` written) and from the
  hotfixed 0.13.0 on AirHub. Undo is byte-identical (authorized_keys, host map, real-fleet.toml, live config, LaunchAgent, Ops.app).

## Defects folded in

| # | Defect | Status |
|---|---|---|
| 8 | stray uptime line on the AlphaPro card | fixed (`uptime_span`: nothing is drawn for an empty or dash value; the chips do not wrap) |
| 9 | BotMachine's name truncated by its badge | fixed (card CSS: name takes the remaining width and wraps; chips do not shrink) |
| 10 | BotMachine resolved via botmachine.local | fixed (host map step names it `botmachine.local` when missing or a bare address; nothing printed) |
| 7 | AirClient's thunderbolt_address in AirHub's host map | fixed (AirHub only: probes link-local `bridge0` neighbours with the strict collector ssh; writes the address only when that Mac's pinned host key answers and the sample host name matches; never printed; copies kept for undo) |
| 1 | Drives card on AirHub | diagnosed, not changed: the agent treats an empty `work_volume`/`models_volume` as absent, and a launchd TCC `os.access` misreport is possible. ops-agent stays 0.11.0 (the LaunchAgent label and the `fc` check pin it), so no fix without a new agent |
| 2 | Backups, Minecraft, Dirlume tiles | partly fixed. Minecraft: the collector (AirHub) pings the server read-only (Server List Ping: state, version, player COUNT; names are never read) from `minecraft_server`; the AirHub block adds `minecraft_server = "botmachine.local:25565"` to collector.toml (the server listens on BotMachine; undo restores the file). Dirlume: the tile reads `dirlume_status_file` (JSON: state, index_age_s, pending, plan_approved, undo_journals, work_ssd) when one exists; Dirlume does not write such a file yet, so the tile stays `no data yet` rather than inventing values. Backups: `backup_status_file` (restic status JSON) as in 0.13.0; no file exists yet, so it stays `no data yet` |
| 12 | routes (Models card "Active route per app") | fixed as far as there is data: models.json now carries `routes`: Dirlume's chosen model from `~/.config/dirlume/settings.json` (not when rules-only; `dirlume_settings = "off"` turns it off) and an optional `routes_file` (JSON list of app / model / from). The page decides the route label (local, AlphaPro tunnel, ...) itself |
| 11 | Deploy for all three Macs, the 1 / 6 themes | not done. Live Deploy is this Mac only by the S27 design (`ops-deploy-live/1` names this Mac); deploying to another Mac needs a new write channel through ops-agent, which stays 0.11.0 here. Each Mac's own page deploys that Mac. The "1/6 themes" wording is not clear to me; send the exact item and it goes in the next release |
| 3 | duplicate sections | dropped (overlapping screenshots) |

## Ops.app 0.11.3 (David approved the icon, Dec 2, 5:04 PM ET)

`AppIcon.icns` (sha256 8a047f12...) and `Assets.car` (4dfdde3b..., compiled from AppIcon.icon) are copied into
`Contents/Resources` by `build-app.zsh` before codesign; `CFBundleIconFile` and `CFBundleIconName` are `AppIcon`. The block
replaces Ops.app 0.11.2 with 0.11.3, checks the signature and that the icon files and plist keys are in place. Undo puts 0.11.2 back.

## Not in this release

S31 (live Computer actions stay refused until S31 and David's go). ops-agent, ops-core, ops-tui, huddy-theme unchanged.

# Ops Centre 0.13.1: polish and the empty-page fix. CHANGES

- **Brief:** David's go t84u (Dec 2, 2026): clean up the three 0.13.0 gaps as 0.13.1 while he tests, plus two field
  results from his 0.13.0 test (see Root cause). Tree `s28-polish-0.13.1/` (branch release-0.13.1 from release-0.13.0
  1778b70), zip `releases/ops-centre-s28-0.13.1.zip`. MIT, David P. Rush. 0.13.0 tree and zip are unchanged. No push.

## Root cause of the empty page on 0.13.0 (David's screenshot)

The screenshot showed `COLLECTOR OFFLINE: last known never, no collector cache`, every card `NO DATA`, and
`Computer actions: Actions are off (no --actions-fleet)`. The 0.13.0 block wrote `ops-web-live.json` **without** `state_dir`,
`hostmap` or `actions_fleet`. The LaunchAgent ops-web therefore read the default cache folder
(`~/Library/Application Support/ops-centre`), while AirHub's collector writes to the `state_dir` named in `collector.toml`
(David always served with `--state-dir` pointing at it). AlphaPro and AirClient have no collector at all, so their local
ops-web had no data source. The block's PASS only checked `/healthz`, and the 0.13.0 harness never filled a cache or fetched
the page, so nothing could notice. 0.13.1 fixes the cause, and the check and harness now look at the page.

| package | version | change |
|---|---|---|
| ops-web | **0.13.1** | card launcher buttons; Library vault default; startup line lists the live parts; background start (healthz at once, `starting`); `GET /api/cache` export; read-only mirror of AirHub's cache; honest mirror reasons |
| ops-collector | **0.13.1** | Library tile defaults to `~/SecondBrain` (counts only), `library_dir = "off"` turns it off |
| ops-tui | **0.1.15** | Library line shows the notes count |
| ops-core, ops-agent | 0.11.0 | unchanged |
| huddy-theme | 0.2.1 | unchanged |
| Ops.app | 0.11.2 | unchanged |

- **Data (the fix):** on AirHub the block now writes `state_dir` and `hostmap` into `ops-web-live.json`, read from
  `collector.toml` (else what the file already names, which keeps a hand hotfix; else the default). On AlphaPro and AirClient
  ops-web mirrors AirHub's cache: every ~20 s a thread inside the same ops-web fetches `GET /api/cache` from AirHub's ops-web
  through the existing loopback route (`http://127.0.0.1:8090`) and writes the named cache files into
  `~/Library/Application Support/ops-centre/mirror`. No second LaunchAgent, no new key, no new listener, no ssh, loopback
  only (any other URL is refused). `fleet.json` keeps the collector's own `updated_at`, so when AirHub or the mirror stops,
  the page turns stale and says `mirror: AirHub's ops-web did not answer the last fetch`; nothing is invented.
  Why not ssh with the read-only key: AirHub's ops-web is loopback only, so a remote read needs a tunnel or a new forced
  command; the loopback route is already there and adds no trust. AirHub must be on 0.13.1 first (the plan says so).
- **Computer actions panel:** `actions_fleet` (a scratch, dry-run fleet written by `ops-agent relocate demo-fleet` into
  `~/.local/share/ops-centre/actions-fleet`, removed again by undo) and `actions_real_fleet: true`: plans and paste blocks for
  the three Macs. Running a live change from the page stays refused until S31 and David's go (the S29 rule); this release
  does not add a live execute.
- **Check (never PASS without data):** waits up to 30 s for ops-web (healthz, 0.13.1, not `starting`); then up to 60 s for
  the page to have data. No answer: FAIL with listener, launchctl state, import check and a redacted log tail (HOME, user names,
  IPs, host names, key / token / secret values removed), no PASS line. Page offline or no data: FAIL naming the state folder or
  the mirror note. Stale data: PASS with a WARN. A port already used by another program stops the block before any change.
- **Launcher buttons:** btop and `ops` in Ghostty on this Mac's card (`ops-agent launch`): plan (dry-run), typed phrase
  `open <tool> on <host>`, CSRF, loopback. Other Macs' cards show the buttons disabled with a pointer to the TUI (L / O).
- **Library tile:** `~/SecondBrain` if it exists (read-only; folder, note and file counts; hidden folders skipped);
  override or `off` in `collector.toml`; muted `no data` when absent.
- **Startup line:** lists the live parts that are on instead of `read-only, GET/HEAD only` when actions are enabled.
- **Slow start (AlphaPro, 0.13.0):** the live backends now start after the socket listens; healthz answers at once.
- **Upgrade paths:** 0.13.0 (including David's hand-hotfixed live config) and 0.12.3 on all three Macs, each with undo.
- **Paste block:** `docs/PASTE-BLOCKS-0.13.1.md`; checklist (new items only): `docs/CHECKLIST-0.13.1.md`.
- **Not done:** live Computer actions from the page and S31 (wait for David's go); no push.
- **Defects from David's screenshots (ops-web view only, each with a test in `tests/test_defects_s28.py`):**
  alert times in the future (clock skew) are clamped to `now` instead of printing a negative age; the Metrics tone and the
  Models card flag swap from 1 GB (warn) and 4 GB (down) instead of 300 MB; the Models card says LM Studio is "not used" when
  it is down while Ollama is up (not a fault); the link strip names the Thunderbolt Bridge route, `AirHub — AirClient via
  AlphaPro (Thunderbolt Bridge)`, when both Thunderbolt segments are up, and says that the bridge is not confirmed and the
  path uses Wi-Fi when a segment is down. No addresses are printed.
- **Defects diagnosed, not changed (need data or other packages):** drives card empty (needs the ops-agent probe and a
  TCC / path check on the Mac); tiles sources unknown; duplicate sections (not reproducible from the server, client-side
  suspected); AirClient card `Via Wi-Fi` and Thunderbolt `—`: the collector already prefers the Thunderbolt endpoint, but
  AirHub's `hostmap.json` has no `thunderbolt_address` for AirClient, so that is a data change on AirHub (David), plus the
  ssh host-trust for that address; BotMachine card name (needs the hostmap / LAN name); Deploy shows AirHub only by design;
  no routes source; CSS items 8 and 9 not examined.
- **Future roadmap test (not in 0.13.1):** an "Add computer" flow: add MediaServer with a Jellyfin card, and add BotMachine
  properly (hostmap entry, collector target, card).
- **Verification:** `evidence/VERIFY-0.13.1.md`.

# Ops Centre 0.13.0: live Ops Centre (S26-S30). CHANGES

- **Brief:** David's go t83u (Dec 2, 2026): build S26-S30 in sequence as one release 0.13.0; S31 (the real relocation
  drill) waits for his go; no push. Tree `s27-live-0.13.0/` (branch release-0.13.0 from main 59dd839), zip
  `releases/ops-centre-s27-0.13.0.zip`. MIT, David P. Rush.

| package | version | change |
|---|---|---|
| ops-core | **0.11.0** | S28 `plan_assign_role(allow_live=)`; S30 `launch.py` (btop / ops launchers, three Macs only) |
| ops-agent | **0.11.0** | S26 forced command answers `models --json`; `keys --allow-real-read`; `launchd --which web/all`; S27 `ops-deploy-live/1` (this Mac only); S30 `launch` |
| ops-collector | **0.13.0** | S26 models, keys and tiles feeds (Library, Backups; never invents a backup) |
| ops-web | **0.13.0** | S26 `--live-config` + LaunchAgent plist (127.0.0.1 only); a bad live backend falls back to the read-only page; S27 live Deploy; S28 Models Pull / Unload; S29 real Keys (opt-in), fleet execute refused until S31 |
| ops-tui | **0.1.14** | S30 Library tab from tiles, honest m / D, L btop, O ops |
| huddy-theme | 0.2.1 | unchanged |
| Ops.app | 0.11.2 | unchanged |

- **Safety:** every live change is preview, typed phrase, undo or backup; loopback only; no wildcard bind; the swap guard
  stays for model and test runs; install blocks report swap only. Research live stays opt-in in research.json.
- **Paste block:** see `docs/PASTE-BLOCKS-0.13.0.md`; David's checklist `docs/CHECKLIST-0.13.0.md`.
- **Not done:** web machine-card launcher buttons (the TUI and `ops-agent launch` cover them); S31.
- **Verification:** `evidence/VERIFY-0.13.0.md`.

# Ops Centre S26 0.12.3: author metadata (David P. Rush). CHANGES

- **Brief:** David's approval t78u (Dec 2, 2026, relayed by Brainstorm): rebuild Ops Centre as 0.12.3 so the built
  package author metadata and any other author fields read `David P. Rush <davidprush@gmail.com>`. Standing rule (t73u):
  MIT, `Copyright (c) 2026 David P. Rush`, git identity `David P. Rush <davidprush@gmail.com>`. Delivered as a new
  release: tree `s26-author-0.12.3/`, zip `releases/ops-centre-s26-0.12.3.zip`, annotated tag `v0.12.3`. The `v0.12.2` tree,
  zip and tag and every earlier tree and release are unchanged.
- **Base:** `main` `5fd760c` (v0.12.2 plus the licence commit), cloned with its history. Progress log:
  `work/ops-s26-0.12.3/`. BotMachine only; no other Mac was contacted.

| package | version | change |
|---|---|---|
| ops-core | **0.10.3** | `pyproject` authors `David P. Rush <davidprush@gmail.com>`; the packaged HUDdy theme-pack copies (`data/huddy-pack/*`) say `David P. Rush` |
| ops-agent | **0.10.4** | author metadata only |
| ops-collector | **0.12.2** | author metadata only |
| ops-tui | **0.1.13** | author metadata only |
| ops-web | **0.12.3** | author metadata only |
| huddy-theme | **0.2.1** | author metadata; the generated theme-pack text (`pack.py`, `colour.py`) and its test fixtures say `David P. Rush` (the `RELEASE` stamp and the generated CSS / TCSS data files stay at the generator release 0.2.0) |
| Ops.app | **0.11.2** | `NSHumanReadableCopyright` now reads `Ops Centre 0.11.2 - read-only. MIT licence. Copyright (c) 2026 David P. Rush.`; no behaviour change (ad-hoc signed, arm64, macOS 14+) |

- **Why every package is bumped:** the wheel metadata of all six changed, and a different wheel under an unchanged version
  would not be reinstalled by pip. Code is untouched: the only edits are versions, author text, the stale-version tests and
  the READMEs that name a version.
- **Wheel metadata:** each of the six wheels has `Author-email: "David P. Rush" <davidprush@gmail.com>`, `License-Expression: MIT`
  and a LICENSE file naming David P. Rush (the sdists too).
- **Not changed:** the 0.12.2 zip and its wheels (they still name the old author); the HUDdy Themes theme files in the
  separate `huddy-themes` repository (their headers still say `MIT, David Rush`; optional follow-up there).
- **Paste block:** one universal block `paste-blocks/block-ops-0.12.3.zsh` for AirHub, AlphaPro and AirClient, run through
  `paste-blocks/wrapper-ops-0.12.3.zsh` (the swap-STOP-before-fetch template: pre-check before mktemp / scp, then the
  pinned sha256, then `/bin/zsh -f`). It installs from 0.12.1 or 0.12.2 and replaces every installed Ops Centre package
  (an AirHub needs ops-collector 0.12.1 or 0.12.2 first; an older collector, such as 0.10.0 on AlphaPro, is left alone).
  Typed approval `APPROVE OPS 0.12.3 <sha8>`, backups `venv-s24.before-s26.1` and
  `~/.local/share/ops-centre/Ops.app.before-s26.1`, undo `OPS_UNDO=1` + `APPROVE OPS 0.12.3 UNDO`. The check also confirms the
  installed ops-agent metadata names David P. Rush. No `!` in the block or the wrapper.
- **Visual check:** unchanged from 0.12.2 (see the "Visual check" section in the 0.12.2 record below).
- **Pins that followed the text changes:** the 21 ops-tui SVG snapshots carry the version text (`ops 0.1.13`, the Settings
  snapshot also `huddy-theme 0.2.1`); `themes-1.1.sha256` (huddy-theme fixtures) and `PACK.sha256` (ops-core vendored pack)
  were regenerated from the corrected files; one over-long line in `pack.py` was wrapped (same output string).

## 0.12.3 verification (Dec 2, 2026, ET; BotMachine only)

- **Suite** (clean `git archive` of the tagged commit, wheels built there, fresh Python 3.13 venv with the `[test]` extras):
  ruff clean, `mypy --strict` clean (99 source files); pytest **973 passed, 23 skipped, 0 failed** (huddy-theme 88, ops-core 339,
  ops-agent 220 + 16 skipped, ops-collector 45, ops-tui 36, ops-web 245 + 7 skipped), the same counts as 0.12.2. The 23 skips
  are the unchanged opt-in and host-dependent tests.
- **Paste-block harness** (`test-blocks-s26-0.12.3.zsh`, fake HOME and fake `$PATH`, no real Mac touched): all checks pass,
  including the new AirHub-on-0.12.2 case and the wrapper checks (pre-check before any fetch, pinned sha256, no `!`).
- **Wheel and sdist metadata:** six of six wheels and six of six sdists say `Author-email: "David P. Rush" <davidprush@gmail.com>`,
  `License-Expression: MIT`, and ship a LICENSE naming David P. Rush.
- **Scans before the push:** gitleaks (tree and history), trufflehog, the house-network inventory (counts only), the Wikipedia
  path check and the LICENSE / README MIT check: no new findings against the `v0.12.2` baseline.

**GO** (BotMachine only; no other Mac was touched).

----

## 0.12.2 (record of the 0.12.2 release; the same text as in its zip, plus the licence note added after it)

- **Brief:** David's go of 7:53 AM ET Dec 2, 2026 (t72u, relayed by Brainstorm): release the held Ops.app offline-theme
  fix together with the held tests-only swap-skip hook, the swap-STOP-before-fetch wrapper and the two docs patches.
  Delivered as a new release: tree `s25-offline-theme-0.12.2/`, zip `releases/ops-centre-s25-0.12.2.zip`, annotated tag
  `v0.12.2`, no remote, no push. The `v0.12.1` tree, zip and tag and every earlier tree and release are unchanged.
- **Base:** `v0.12.1` (`25a7155`), cloned with its history. Sources: `Ops-Prep-Offline-Theme` (branch
  `prep-offline-theme`), `Ops-Prep-Test-Diagnosis` (`prep-test-swap-skip.patch`, sha256 abc87f65...), 
  `Ops-Prep-Wrapper-SwapStop` (template + harness), `Ops-Prep-Docs-Audit` (`prep-ops-centre-readme-links.patch` 1c872ed6...,
  `prep-ops-centre-stale-version-wording.patch` 1aafea4f...). Progress log: `work/ops-s25-0.12.2/`. BotMachine only; no
  other Mac was contacted.

| package | version | change |
|---|---|---|
| ops-agent | **0.10.3** | `local-view --theme slate` (official Slate tokens: background `#06090f`, accent `#78c8dc`, on-accent `#090e18`); CLI theme choices `huddy`, `github-dark`, `slate` |
| ops-web | **0.12.2** | `ops.js` / `grokbot.js`: when the page is already Slate (including a saved theme applied by `boot.js`), the Slate toggle is inserted if missing and marked current; leaving Slate removes only that client-injected link. Default server HTML and `/partial` unchanged |
| Ops.app | **0.11.1** | the retry page and window chrome follow the session theme; `local-view` gets `--theme slate` / `--theme github-dark` when that is the session theme (ad-hoc signed, arm64, macOS 14+) |
| ops-collector | 0.12.1 | unchanged (wheel and sdist byte-identical) |
| ops-core | 0.10.2 | unchanged (byte-identical) |
| ops-tui | 0.1.12 | unchanged (byte-identical; one test literal follows ops-agent 0.10.3) |
| huddy-theme | 0.2.0 | unchanged (byte-identical) |

- **Tests only:** `source/conftest.py` (repo level, no product code) skips exactly the 21 live relocation drills (5
  approval-expiry, 2 relocate-act-live, 9 relocate-live, 5 relocation-live-card) plus the 2 live-card tests that share
  their fixture when the host's swap is above 0.00M, with a clear reason. `OPS_TEST_REQUIRE_ZERO_SWAP=1` turns the skip
  into a failure (use on a 0.00M Mac). On a 0.00M Mac nothing changes.
- **Docs:** the 4 + 4 dead ops-tui screenshot links are gone; package and docs READMEs name the current versions
  (ops-agent 0.10.3, ops-web 0.12.2, Ops.app 0.11.1, the rest as above). The package READMEs of the unchanged packages are
  updated in the source only; their wheels stay byte-identical until their next version.
- **Paste block:** one universal block `paste-blocks/block-ops-0.12.2.zsh` for AirHub, AlphaPro and AirClient, run through
  `paste-blocks/wrapper-ops-0.12.2.zsh`, which is the swap-STOP-before-fetch template: the pre-check (docked, Ollama,
  swap STOP unless 0.00M) runs before mktemp / scp, then the pinned sha256, then `/bin/zsh -f`. Typed approval
  `APPROVE OPS 0.12.2 <sha8>`, backups `venv-s24.before-s25.2` and `~/.local/share/ops-centre/Ops.app.before-s25.2`, undo
  `OPS_UNDO=1` + `APPROVE OPS 0.12.2 UNDO`. No `!` in the block or the wrapper. AirHub needs ops-collector 0.12.1 first.
  The 0.12.1 collector block, its wrapper and `test-blocks-s25.zsh` stay in the `v0.12.1` tree and zip.

## Visual check (David, on a real Mac; Ghostty)

After the block prints `PASS` on AirHub (Ops.app open, ops-web running):

1. Ops.app, View > Theme > HUDdy Slate. The page turns Slate (near-black `#06090f` frame, soft blue `#78c8dc` accent).
2. Stop ops-web in its Ghostty tab (Ctrl+C). Within about 5 s Ops.app shows the offline local view: it must stay Slate
   (Slate background and blue accent, title bar dark), not HUDdy cyan. Then View > Theme > HUDdy: the offline view goes
   back to HUDdy (`#080e19`, cyan `#5ee1ff`).
3. Start ops-web again in Ghostty; the dashboard comes back in the session theme.
4. In a browser: open `http://127.0.0.1:8090/?theme=slate` once, then `http://127.0.0.1:8090/` with no `?theme`: the page
   is Slate and the Slate link in the header is highlighted. Click HUDdy: the Slate link disappears (default page).
5. In Ghostty: `ops` (TUI) still starts in HUDdy, and `ops --theme slate` looks as in 0.12.1. The paste block output in
   Ghostty shows no addresses.

Anything off: undo with `OPS_UNDO=1` and send the output.

## Licence and identity (added after the 0.12.2 release zip was built)

From David's instruction of Dec 2, 2026 (8:28 AM ET): MIT licence, `Copyright (c) 2026 David P. Rush`, and the git identity `David P. Rush` for every published commit. The ten 0.12.2 commits and the `v0.12.2` tag were re-authored before the first push (same trees, new commit ids), so the short commit ids written in the verification section below are the pre-push ids. One further commit, "Adopt MIT license (David P. Rush)", changes only LICENSE files, README / docs copyright lines and the `authors` field in each package's `pyproject.toml`; no code changed. The released zip `ops-centre-s25-0.12.2.zip` was built from the earlier commit and is not modified; the wheels inside it still carry the older author text in their metadata (no functional effect).

## 0.12.2 verification (BotMachine)

- **Final suite** (job `j20261202-080507-1fb81f`, finished 8:09 AM ET) from a clean `git archive` of the code commit
  `29219ad` (the commit after it changes this file only), wheels built in the archive, a fresh Python 3.13.18 venv with the
  `[test]` extras (pytest 8.4.2, syrupy 4.8.0, pytest-textual-snapshot 1.1.0), `OPS_SSHUSH_PYTHON` set (SSHush 1.1.2):
  ruff clean, mypy --strict clean (99 source files). huddy-theme 88 passed; ops-core 339 passed; ops-agent 220 passed,
  16 skipped; ops-collector 45 passed; ops-tui 36 passed; ops-web 245 passed, 7 skipped. **973 passed, 23 skipped,
  0 failed, 0 errors** (0.12.1 plus the 3 new saved-Slate toggle tests). The 23 skips are the swap-gated live relocation
  drills (16 + 5) and the 2 live-card tests sharing their fixture; BotMachine swap 461.44M (the documented residual).
  A first run on an earlier commit found a ruff E501 in the new conftest and 3 ops-web bind-refusal tests still matching
  `0\.12\.1`; both fixed before this run.
- **Paste block:** `test-blocks.zsh --s25` (`test-blocks-s25-0.12.2.zsh`) against the candidate zip: **57 passed / 0
  failed**. Prep wrapper harness (`Ops-Prep-Wrapper-SwapStop/test-wrapper-swapstop.zsh`, template): 10 passed / 0 failed.
- **Ops.app 0.11.1:** rebuilt with `build-app.zsh` (swiftc, arm64, macOS 14+), ad-hoc signed, `codesign --verify --deep
  --strict` OK, CFBundleShortVersionString 0.11.1.
- **dist:** ops-agent 0.10.3 and ops-web 0.12.2 rebuilt (wheel + sdist + `.sha256`); ops-core 0.10.2, ops-collector
  0.12.1, ops-tui 0.1.12 and huddy-theme 0.2.0 byte-identical to 0.12.1 (sidecars OK).
- **Secrets and house values:** gitleaks tree 7 / history 9 (the documented pre-existing test decoys), **0 in the 0.12.2
  commits**; trufflehog 0 verified (tree and history); house scan (house Wi-Fi and Thunderbolt ranges, house user path,
  MAC addresses, key URLs) 0 in the tree and in the 0.12.2 commits; history counts identical to v0.12.1.

GO

----

## 0.12.1 (unchanged record of the 0.12.1 release)

- **Brief:** fix round 2 (the last) of 4:48 PM ET Dec 1, 2026, relayed by the coordinator: the O2 stale-ssh block passed
  on AirHub at about 4:40 PM ET and confirmed hypothesis A (a ControlMaster opened by an older collector, without the
  forced command, was being reused). Delivered as a new release: tree `s25-collector-ssh-0.12.1/`, zip
  `releases/ops-centre-s25-0.12.1.zip`, annotated tag `v0.12.1`, no remote. The `v0.12.0` tree, zip and tag and every
  earlier tree and release are unchanged.
- **Base:** `v0.12.0` (`9023d38`), cloned with its history. Progress log: `work/ops-s25-0.12.1/PROGRESS.md`. BotMachine
  only (fake fleets of scratch sshd on loopback, throwaway keys and HOMEs, a stand-in launchctl); no other Mac was
  contacted; NuzeHub and Second Brain untouched; no new `.s161test` launchd entries.

| package | version | change |
|---|---|---|
| ops-collector | **0.12.1** | own ControlPath `<control dir>/s25-%C` (fits the 100-character socket limit); legacy `cm-*` sockets are never reused and are closed at start with `ssh -O exit` (logged as a count, no names or addresses); its own `s25-*` masters are closed on a normal stop, including launchd's SIGTERM (`kickstart -k`), which used to skip the cleanup; a `no-forced-command` result still never falls back to another endpoint (now pinned by a test) |
| ops-core | **0.10.2** | version and `[test]` pins only |
| ops-agent | **0.10.2** | version and `[test]` pins only; `test_relocate_live.py` lines 119 and 129 expect `excluded_secret_files == 5` (known_hosts counts as a secret file) |
| ops-web | **0.12.1** | version and `[test]` pins only (test literals follow the version) |
| ops-tui | **0.1.12** | version and `[test]` pins only (21 snapshots differ in the version text only) |
| huddy-theme | 0.2.0 | unchanged (wheel and sdist byte-identical) |
| Ops.app | 0.11.0 | unchanged |

Every package with `[test]` extras pins `pytest==8.4.2`, `syrupy==4.8.0` and `pytest-textual-snapshot==1.1.0`. Pinning
changes the wheel metadata, so each of those packages got a patch version (web/core/agent/tui have no code change).

**Paste block:** `paste-blocks/block-airhub-collector-ssh-0.12.1.zsh`, run through the short fetch wrapper
`paste-blocks/wrapper-airhub-collector-ssh-0.12.1.zsh` (scp from `david@botmachine.local` into `${TMPDIR:-/tmp}`, sha256
pinned, then `zsh -f`). Upgrades from 0.12.0 (installed), 0.11.0 or 0.10.0; backup `venv-s24.before-s25.1` (the 0.12.0
block's `venv-s24.before-s25` is left alone, so both undo chains stay sane); typed approval `APPROVE OPS-COLLECTOR 0.12.1
<sha8>`; undo `OPS_UNDO=1` + `APPROVE OPS-COLLECTOR UNDO 0.12.1`. No `!` in the block or the wrapper (static test).
Every helper and launchctl step is checked and STOPs with what failed and how to restore. The old 0.12.0 block is not in
this tree (it stays in the `v0.12.0` tree and zip).

## Fix round 2 (scope items)

1. **ControlPath and legacy sockets:** see ops-collector above. Tests (`ops-collector/tests/test_collector_cm_s25.py`):
   a planted legacy `cm-*` master without the forced command is closed at start and the Mac reads ok over the other
   path; the same master is not reused even with the start-up close switched off; a start with no sockets is harmless
   (a non-socket `cm-*` file is left alone); SIGTERM closes the collector's own masters.
2. **No fallback on `no-forced-command`:** behaviour kept; pinned by a parametrized test (and a test that unreachable
   still moves on to the next endpoint).
3. **Block line 187 (cosmetic):** the 0.12.0 block has 166 lines and no Brainstorm notes about it are on disk, so the
   exact line could not be identified. **Assumption:** the cosmetic issues are in the block's check output: the log
   mode printed as `0o600` (now `600`), trailing blanks in the per-Mac table rows (now stripped) and the Ollama line
   printing its local address (now "Ollama: answering" / "not answering"). All three are fixed.
4. **STOP on helper / launchctl failure:** `launchctl kickstart -k` failure, no new cache within 90 s, and failures of
   mktemp, scp, cp, shasum, ditto, pip, mv, the version re-check and the check helper each print `STOP: ...` with the
   restore or undo instruction; no silent continue.
5. **`test_relocate_live.py` 119 / 129:** expect 5 excluded secret files.
6. **Fallback scp host:** `david@botmachine.local`, built as `BMH=david@botmachine` then `BMH=$BMH.local` (no literal
   `.local"`); the same in the wrapper.
7. **Test pins:** as above, in core, agent, collector, tui and web (huddy-theme has only dev extras).

----

## 0.12.0 (unchanged record of the 0.12.0 release)

- **Brief:** the S25 assignment of 2:21 PM ET Dec 1, 2026 (approved by David at 2:20 PM ET Dec 1, verified in the
  coordinator's transcript). Read first: `Ops-Health-Reply-Invalid-Diagnosis-1.0.4.md` and the F1 / S1 blocks
  (`block-airhub-fix.zsh`, `block-airhub-self.zsh`). Budget: 1 attempt + at most 2 fix rounds.
- **Base:** S24 `v0.11.0` (`80395ad`), cloned to `s25-collector-ssh-0.12.0/` with its git history (no remote); S24
  evidence replaced by S25 evidence.
- **Run:** started 2:24 PM ET Dec 1. Progress log: `work/ops-s25-collector-ssh/PROGRESS.md`. BotMachine only: fake fleets
  of scratch sshd on 127.0.0.1 with throwaway keys (ports from 18991 after a free check), throwaway HOMEs, a stand-in
  launchctl for the block. No other Mac was contacted; NuzeHub and Second Brain untouched; nothing ran inside
  s7-nuzehub-1.1.0 except the whole-tree integrity checker; no new `.s161test` launchd entries.
- **Untouched:** huddy-theme 0.2.0 (wheel and sdist byte-identical), Ops.app 0.11.0, every earlier tree and release
  (HUDdy Themes 1.3 / 1.3.1 included).

| package | version | change |
|---|---|---|
| ops-core | **0.10.1** | new `ops_core.sshtrust`: the strict ssh option set (`IdentitiesOnly=yes`, `IdentityAgent=none`, `StrictHostKeyChecking=yes`, own `UserKnownHostsFile`, `GlobalKnownHostsFile=/dev/null`, `HostKeyAlias=ops-<mac>`, `BatchMode`, no password / keyboard-interactive, no forwarding, `ProxyCommand=none`, `UpdateHostKeys=no`), honest failure classification (host key / key refused / no DNS / unreachable / closed), SSHush pin reading, host-key pin files (0600 in a 0700 folder) and the config safety check |
| ops-agent | **0.10.1** | act engine (`relocact.ActSshDriver`): the same pins, `HostKeyAlias` and strict options with `-F /dev/null`; an untrusted host key stops with "host key not trusted ...; nothing was sent" and every failure is labelled honestly |
| ops-collector | **0.12.0** | reads `real-fleet.toml` (`ops-real-fleet/1`); never uses `~/.ssh/config`, the agent or general keys: every call is `ssh -F <own config>` with the ops-read identity only and the strict set; honours F1/S1's `collector-ssh_config` and `collector-known_hosts`, else generates both from the SSHush pins; AirHub reads itself locally (`ops-agent read-only`, no ssh); honest states `hostkey-untrusted`, `key-refused`, `no-dns`, `unreachable`, `no-forced-command` with a `conn:<mac>` alert each (no more generic "health reply invalid"; an invalid health report says "not ops-health/1 JSON"); rotating `~/Library/Logs/ops-centre/collector.log` (0600, size rotation, scrubbed of key text, endpoint names and addresses) |
| ops-web | **0.12.0** | chips for the five states (Host key untrusted, Key refused, Name unresolved, Unreachable, Forced cmd not run); a Mac in a connection state shows its state and reason without empty metric bars; the AirHub link chip shows "Local". Default look unchanged apart from the new state text |
| ops-tui | **0.1.11** | labels HOST KEY, KEY REFUSED, NO DNS, NO AGENT (unreachable stays NO LINK). Snapshots changed for the version text only (the alerts dialog also shows the new health text) |
| huddy-theme | 0.2.0 | unchanged |
| Ops.app | 0.11.0 | unchanged |

**Paste block:** `paste-blocks/block-airhub-collector-ssh-0.12.0.zsh` (AirHub; upgrade from 0.10.0 / 0.11.0 in place in
`venv-s24` with a `venv-s24.before-s25` copy, typed approval, rerun-safe, `OPS_UNDO=1` with its own phrase; F1/S1 files
read, never written). Harness: `paste-blocks/test-blocks-s25.zsh` (`test-blocks.zsh --s25 ...`).

### 0.12.0 fix rounds

- **Fix round 1:** `/partial` in connection states on the full demo measured up to 30,627 B (limit 28,672). A Mac in a
  connection state no longer renders empty metric bars, and the `conn:<mac>` alert is one short line (the per-endpoint
  detail stays on the card and in collector.log). After: largest 28,106 B in a connection state, 28,499 B overall (the
  ok state; S24 was 28,482 B).

### 0.12.0 verification (BotMachine)

- **Fake fleet** (`source/tools/s25fleet.py`, scratch sshd on 127.0.0.1, throwaway keys, `PerSourcePenalties no`):
  every state proven end to end by `ops-collector/tests/test_collector_ssh_s25.py`: ok, `hostkey-untrusted` (wrong host
  key; no pin), `key-refused`, `no-dns`, `unreachable`, `no-forced-command` (a login without the forced command, where
  `/usr/bin/sample` style output and exit 255 are not mistaken for a connection failure); the AirHub-local cycle; F1/S1
  files honoured; generation from the SSHush pins; a poisoned `~/.ssh/config` and `SSH_AUTH_SOCK` in a throwaway HOME
  ignored (the general key accepted only by a marker command is never used); log rotation with a no-secrets / no-address
  grep. Act engine strictness: `ops-agent/tests/test_act_strict_s25.py`. Note: ssh expands `~` from the password
  database, not `$HOME`, so the poisoned-HOME test proves the collector never reads it and always passes `-F`.
- **Default look:** 0.11.0 vs 0.12.0 on the S24 web fixture, version text normalised: `/`, `/partial`, themes and
  select identical except the one new health text; `ops.css`, `/grokbot`, `/grokbot/partial` byte-identical
  (`evidence/default-look/`). TUI: 21 snapshots differ in the version text only, plus the new health text in the
  alerts dialog (`evidence/tui/`).
- **/partial** (limit 28,672 B), full demo, every state, with and without the model list: largest 28,499 B (ok),
  28,106 B in a connection state; Grok Bot window 4,492 B (`evidence/partial-budget/`).
- **Paste block:** `test-blocks.zsh --s25` against the candidate zip: 33 passed / 0 failed (upgrade from the 0.10.0 /
  0.11.0 install, rerun, undo, re-upgrade, stops, no addresses, launchd map unchanged).
- **Relocation live tests:** 16 tests and 5 fixture errors need the target swap at 0 MB (the relocation guard);
  BotMachine swap is 469.44M, and the unchanged S24 v0.11.0 code fails the same tests today. Environmental, reported as
  a deviation; every other test passes.

0.12.0 verdict: GO

----

## 0.12.1 verification (BotMachine)

- **Final suite** from a clean `git archive` of `v0.12.1` (code commit `82d115d`; the commit after it changes this file
  only), wheels built in the archive, a fresh Python 3.13.18 venv with the `[test]` extras (pytest 8.4.2, syrupy 4.8.0,
  pytest-textual-snapshot 1.1.0), `OPS_SSHUSH_PYTHON` set (SSHush 1.1.2): ruff clean, mypy --strict clean (99 source
  files). huddy-theme 88 passed; ops-core 339 passed; ops-collector 45 passed (8 new in `test_collector_cm_s25.py`);
  ops-tui 36 passed; ops-agent 220 passed + 16 failed; ops-web 245 passed + 5 errors; 0 skipped.
- **Known environment gate (21):** the 16 ops-agent failures and 5 ops-web fixture errors are the relocation live tests,
  which need the target's swap at 0 MB (the relocation guard: "plan has failing requirement checks" / swap "not met").
  BotMachine swap is 461.44M. It is the same set of tests as in the 0.12.0 final run; not bypassed. The two
  `test_relocate_live.py` assertions changed by scope item 5 (lines 119 and 129) sit in two of these gated tests, so they
  stop at the swap check before reaching the new `== 5`.
- **Paste block:** `test-blocks.zsh --s25` against the 0.12.1 zip: 62 passed / 0 failed (static checks including no `!`
  in the block or the wrapper and the wrapper pinned to the block's sha256; wrong Mac; swap STOP; missing / altered
  zip; wrong phrase; launchctl failure STOPs on upgrade and rerun; the legacy `cm-*` master reproduced on 0.12.0 as a
  forced-command miss and closed by 0.12.1 at start ("closed at start: 1"); upgrade from 0.12.0, 0.11.0 and 0.10.0;
  rerun; undo to each; upgrade again; the wrapper with the right and an altered block; no address, endpoint name or key
  text in any output; staging removed; launchd map unchanged).
- **Secrets:** gitleaks finds the same 7 (files) / 16 (history) pre-existing test decoys as the 0.12.0 tree, none in
  0.12.1 changes; trufflehog 0.

GO
