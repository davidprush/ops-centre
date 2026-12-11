> **0.14.5**: interface layout only (item 20): six tabs (Fleet, Actions, Models, Status, Keys, Deploy & Research) and a page per computer, so no view scrolls at 1440x872; colours, themes, data, polling and operations unchanged. ops-web 0.14.5 only. See CHANGES.md.

> **0.14.4**: item 5, peer reading: AlphaPro and AirClient read the other desk Macs like AirHub (own SSHush ops-read key, read-only forced command); this Mac's own reading is written before any peer is asked. ops-web 0.14.4 (version only) and ops-collector 0.13.10; look and themes unchanged. See CHANGES.md and docs/PASTE-BLOCKS-0.14.4.md.

> **0.14.3**: item 17, independence: every Mac runs its own read-only collector and its page needs no other Mac (no AirHub mirror); the stale banner shows only when this Mac's own data is old. ops-web 0.14.3 and ops-collector 0.13.9 only; look and themes unchanged. See CHANGES.md and docs/PASTE-BLOCKS-0.14.3.md.

> **0.14.2**: one fix against 0.14.1 (item 16): the Mac cards keep their bars, roles, drives and launchers through every reload and refresh, also on a Mac that mirrors AirHub, and nothing moves after the page first appears. ops-web 0.14.2 only. See CHANGES.md and HANDOVER.md.

> **0.14.1**: fourteen defects fixed against 0.14.0, nothing else: one theme source (Ops.app menu and page switch agree and the choice is kept), Slate back to the GitHub Dark colours, a pulled Thunderbolt cable shows as Wi-Fi everywhere within one cycle, every installed model listed, words instead of dashes, display names in Keys, aligned rows and buttons. ops-web 0.14.1, ops-agent 0.11.4, Ops.app 0.12.2. See CHANGES.md, ALLOWLIST-0.14.1.md and HANDOVER.md.

> **0.14.0**: Brainstorm's 17 defects in one build: BotMachine read as grokbot with the ops-read key (stale alerts clear after a fresh read, the fix text names the ops-read installer, Install on host refuses BotMachine), one status record per Mac, one swap threshold source (amber 1 GB, red 4 GB, model load guard 300 MB), Keys and Deploy re-read with dated times, Dirlume Work SSD and index, an installed default route, and the HUDdy | Slate switch (GitHub Dark renamed Slate). ops-web 0.14.0, ops-collector 0.13.8, ops-core 0.11.2, Ops.app 0.12.1; ops-tui paused. See CHANGES.md and HANDOVER.md.

> **0.13.11**: fixes from David's screenshots of the real Ops.app (the look is kept): drive chips use four exact states (mounted, read-only, not mounted, check failed) and AirHub Work is found again, card and link strip agree on Thunderbolt, link labels never overlap, Temp row hidden with a reason, launcher buttons say why they are off, the keys table fits, Models shows routes and a 300 MB swap guard, dry-run stand-ins hidden, Backups says why there is no snapshot age, the key warning says what to do. ops-web 0.13.11, ops-collector 0.13.7, ops-core 0.11.1, ops-agent 0.11.3; ops-tui paused. See CHANGES.md and evidence/visual-0.13.11/INDEX.md.

> **0.13.10**: one fix from the 0.13.9 review: the Computer actions panel never covers card content at any window size (Ops.app at 1440x900 included). It follows the cards and is pinned to the bottom of the window only while it fits below them; the 0.13.9 label wrapping is kept. ops-web only; ops-tui paused. See CHANGES.md and evidence/visual-0.13.10/INDEX.md.

> **0.13.9**: two fixes from the 0.13.8 review: in a window 800 px tall or less (1024x768) the Computer actions panel follows the cards instead of covering them (Ops.app at 1440x900 keeps the 0.13.8 pinned panel); host and path labels (`tb.host-a.example.test`, "TB to AlphaPro") wrap at dots, slashes and spaces instead of an ellipsis. ops-web 0.13.9 only; ops-agent 0.11.2, ops-collector 0.13.6 and Ops.app 0.12.0 are unchanged; ops-tui is paused (0.1.16) and the Ops Web helper is byte-identical. See CHANGES.md and evidence/visual-0.13.9/INDEX.md.

> **0.13.8**: three small fixes from the 0.13.7 review: the key-not-installed alert row is amber (Warn) like its badge; the Computer actions buttons are never cut by the bottom of the window (Ops.app at 1440x900); a role's full name wraps in the 5-column cards. ops-web 0.13.8 only; ops-agent 0.11.2, ops-collector 0.13.6 and Ops.app 0.12.0 are unchanged; ops-tui is paused (0.1.16) and the Ops Web helper is byte-identical. See CHANGES.md and evidence/visual-0.13.8/INDEX.md.

> **0.13.7**: David's 0.13.6 review: Ops.app finds this Mac's ops-web (8090/8091) and has a HUDdy offline view; no mid-word breaks at 1024 px; AirClient takes the Thunderbolt route through AlphaPro's bridge; true SSD detection; actionable key, grey observe-only MediaServer, dated alerts; the Local Network step re-checks after Allow. ops-agent 0.11.2, ops-collector 0.13.6, ops-web 0.13.7, Ops.app 0.12.0; ops-tui is paused (0.1.16) and the Ops Web helper is byte-identical. See CHANGES.md and evidence/visual-0.13.7/INDEX.md.

> **0.13.6**: ops-web answers only `Host: 127.0.0.1 / localhost / [::1]` (else 421, a DNS-rebinding guard); the TUI Library tab drops "ago" when there is no age and gains the Dirlume tile and Drives card the web shows; the 16-colour menubar reaches 5.72:1. ops-web 0.13.6 and ops-tui 0.1.16 move; the Ops Web helper is byte-identical. See CHANGES.md and evidence/visual-0.13.6/INDEX.md.

> **0.13.5** fixes the Time Machine tile when several backup disks are set: each mounted disk is asked by its mount point (`tmutil latestbackup -d <mount point>`), and the newest wins. Nothing is ever mounted. Only ops-collector changes; the Ops Web helper is byte-identical. See CHANGES.md.

> **0.13.4** fixes the three defects the independent check found in 0.13.3 (Dirlume version suffix, a Time Machine writer that never mounts, Launch Services registration of Ops Web.app) and keeps the helper through an upgrade. See CHANGES.md.

> **0.13.3** names the AirClient failure (macOS Local Network privacy blocks the background ops-web) on the page and in `mirror.json`, and the installer runs ops-web through a small named app (Ops Web) so macOS asks once and lists it. Also: the Drives card reports real drives (ops-agent 0.11.1) and the Dirlume and Backups tiles get read-only status writers (ops-collector 0.13.3). See CHANGES.md.

> **0.13.2** replaces the 0.13.1 mirror (which asked the Mac's own loopback) with a read-only mirror over ssh, folds in the card fixes and the Ops.app 0.11.3 icon. See CHANGES.md.

# Ops Centre 0.13.1: polish and the empty-page fix

Release 0.13.1 fixes the empty page of 0.13.0 (AirHub now reads its collector cache; AlphaPro and AirClient mirror AirHub read-only),
turns on the Computer actions panel (plan + paste block), adds the card launcher buttons and the Library vault tile, lists the live
parts at startup, and makes the install check wait and fail honestly. Install: `docs/PASTE-BLOCKS-0.13.1.md`. Test: `docs/CHECKLIST-0.13.1.md`.
Changes: `CHANGES.md`. MIT, Copyright (c) 2026 David P. Rush.

## Previous release notes

# Ops Centre 0.13.0: live Ops Centre (S26-S30)

Release 0.13.0 turns the read-only Ops Centre live on this Mac, safely: ops-web runs as a LaunchAgent on 127.0.0.1;
Deploy and Models act on this Mac only after a preview and a typed phrase; Keys reads the real SSHush state; machine actions
on other Macs stay a plan plus paste block until S31. Install: `docs/PASTE-BLOCKS-0.13.0.md`. Test: `docs/CHECKLIST-0.13.0.md`.
Changes: `CHANGES.md`. MIT, Copyright (c) 2026 David P. Rush.

## Previous release notes

## Ops Centre S26 0.12.3: author metadata (David P. Rush)

A rebuild of 0.12.2 so the built packages name the author: every wheel and sdist now has `Author-email: "David P. Rush"
<davidprush@gmail.com>` (the 0.12.2 zip still names the old author), the theme-pack text generated by `huddy-theme` and
its packaged copy in `ops-core` say `David P. Rush`, and Ops.app's copyright string names the holder. MIT, Copyright (c)
2026 David P. Rush. No behaviour change (the 0.12.2 offline-theme fix is carried over).

Versions: ops-core 0.10.3, ops-agent 0.10.4, ops-collector 0.12.2, ops-tui 0.1.13, ops-web 0.12.3, huddy-theme 0.2.1,
Ops.app 0.11.2. Install on AirHub, AlphaPro and AirClient with the one universal block `paste-blocks/block-ops-0.12.3.zsh`,
fetched and checked by `paste-blocks/wrapper-ops-0.12.3.zsh` (`paste-blocks/PASTE-BLOCKS.md`). Details: `CHANGES.md`.

The 0.12.2 description follows, unchanged.

----

# Ops Centre S25 0.12.2: the offline view follows the session theme

A small follow-up to S25 0.12.1 (the collector ssh fix, unchanged):

- **Ops.app 0.11.1:** when ops-web is not answering, the retry page, the window chrome and the offline local view follow
  the session theme, including the opt-in HUDdy Slate. HUDdy stays the default.
- **ops-agent 0.10.3:** `ops-agent local-view --theme slate` (official Slate tokens).
- **ops-web 0.12.2:** a saved Slate theme now shows the highlighted Slate toggle (it was only drawn with `?theme=slate`).
- Tests only: a repo-level `source/conftest.py` skips the 21 live relocation drills on a host whose swap is above 0.00M
  (`OPS_TEST_REQUIRE_ZERO_SWAP=1` makes them fail instead). Docs: dead screenshot links removed, versions current.

Versions: ops-agent 0.10.3, ops-web 0.12.2, Ops.app 0.11.1 (ops-collector 0.12.1, ops-core 0.10.2, ops-tui 0.1.12 and
huddy-theme 0.2.0 unchanged, their wheels byte-identical). Install on AirHub, AlphaPro and AirClient with the one
universal block `paste-blocks/block-ops-0.12.2.zsh`, fetched and checked by `paste-blocks/wrapper-ops-0.12.2.zsh`
(`paste-blocks/PASTE-BLOCKS.md`). Details: `CHANGES.md`.

The 0.12.1 description follows, unchanged.

----

# Ops Centre S25 0.12.1: the permanent collector ssh fix

Stage S25 of the Ops Centre: the AirHub collector reads every Mac with its own ssh settings only, and says honestly
why a Mac cannot be read.

- **Own ssh only:** the collector reads `real-fleet.toml` (`ops-real-fleet/1`) and never uses `~/.ssh/config`, the ssh
  agent or general keys. Every call is `ssh -F <own config>` with the ops-read identity only, `IdentitiesOnly=yes`,
  `IdentityAgent=none`, `StrictHostKeyChecking=yes`, its own known_hosts and `HostKeyAlias=ops-<mac>`. F1/S1's
  `collector-ssh_config` and `collector-known_hosts` are honoured; without them both are generated from the SSHush pins.
- **AirHub reads itself locally** (`ops-agent read-only`, no ssh).
- **Honest states** on the dashboard, the TUI and the alerts: Host key untrusted, Key refused, Name unresolved,
  Unreachable, Forced cmd not run. No more generic "health reply invalid".
- **The act engine** uses the same pins, `HostKeyAlias` and strict settings.
- **A real log:** `~/Library/Logs/ops-centre/collector.log`, rotated by size, with no key text or addresses.

- **0.12.1:** the collector's ssh connection sockets have their own name (`s25-%C`), so a connection left open by an
  older collector (`cm-*`) is never reused; those are closed when the collector starts, and its own are closed when it
  stops.

Versions: ops-collector 0.12.1, ops-web 0.12.1, ops-agent 0.10.2, ops-core 0.10.2, ops-tui 0.1.12 (huddy-theme 0.2.0
and Ops.app 0.11.0 unchanged). Install on AirHub with `paste-blocks/block-airhub-collector-ssh-0.12.1.zsh`, fetched and
checked by `paste-blocks/wrapper-airhub-collector-ssh-0.12.1.zsh` (`paste-blocks/PASTE-BLOCKS.md`). Details:
`docs/README-ops-collector.md`, `CHANGES.md`.

The S24 description follows, unchanged.

----

# Ops Centre S24 0.11.0: HUDdy Slate (opt-in)

Stage S24 Part A of the Ops Centre: **HUDdy Slate**, a second, opt-in dark theme (frame `#06090f`, panel `#090e18`,
body `#d9e4f1`, accent `#78c8dc`, dark text on the accent for selected rows), in `huddy-theme` 0.2.0, `ops-web` 0.11.0,
`ops-tui` 0.1.10 and `Ops.app` 0.11.0. **HUDdy stays the default everywhere**: with no setting changed every screen is
pixel-identical to 0.10.0 (web, Ops.app and TUI, HUDdy and GitHub Dark). Slate is used only when asked for:

- **ops-web:** `?theme=slate` (or the toggle link, which appears only while Slate is on); a saved theme is never
  overwritten.
- **ops-tui:** `ops --theme slate`; the Themes menu lists Slate only when it is the current or start theme, and `t`
  from Slate goes back to HUDdy.
- **Ops.app:** View > Theme > HUDdy Slate (opt-in), for this session only.

The HUDdy Themes 1.2 pack (`huddy-themes-1.2.zip`, released next to this zip) is generated from `huddy-theme` 0.2.0.

| folder | what |
|---|---|
| `dist/` | wheels and sdists: huddy-theme 0.2.0, ops-web 0.11.0, ops-tui 0.1.10, and ops-core / ops-agent / ops-collector 0.10.0 (the S19 files, unchanged); each with a `.sha256` |
| `app/Ops.app` | ad-hoc signed macOS app 0.11.0 (arm64, macOS 14+) with View > Theme |
| `paste-blocks/` | `PASTE-BLOCKS.md`, `CHECKLIST.md`, 29 blocks (install, launchd, hostmap, opsact, smoke, deploy, research, kill, uninstall for each Mac, `block-fleet-drill.zsh`, `block-botmachine-grokexchange.zsh`) and `test-blocks.zsh` |
| `docs/` | package READMEs and `GROKBOT-WINDOW-CONTRACT.md` |
| `source/` | sources, including `themes-1.2/` (the Themes 1.2 block and its harness) and `tools/mkpack12.py` (tests excluded from the release zip) |

Safety locks carried from 0.10.0: loopback-only ops-web bind (127.0.0.1:8090 by default; `0.0.0.0` refused with a
message naming 0.11.0); pages GET / HEAD; every action is a `POST` that needs the session cookie + `X-Ops-CSRF` token
and a loopback `Host` / `Origin`; key text never shown. `/partial` stays at or under 28,672 B in every state and theme.

See `CHANGES.md` for the S24 changes, deviations and verification.
