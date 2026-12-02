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
