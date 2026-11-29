# Ops Centre S17 0.8.0: Deploy card

Stage S17 of the Ops Centre: a **Deploy** card in the ops-web tools band that brings a Mac's Homebrew packages, a short
list of macOS settings and the HUDdy theme files to a chosen profile, always as dry run -> plan -> typed approval ->
apply with live output -> Undo. Settings need one acknowledgement per item every time; Homebrew cleanup is always a
separate plan; live-fleet plans are preview only and can never be applied from ops-web.

Built and verified on BotMachine only: the scratch deploy fleet (four scratch HOMEs standing in for AirHub, AlphaPro,
AirClient and MediaServer, with offline stub `brew` / `defaults` / `killall`), throwaway HOMEs for the paste blocks; no
other Mac was contacted and BotMachine's real Homebrew and preferences were never changed.

| folder | what |
|---|---|
| `dist/` | wheels and sdists: ops-core 0.8.0, ops-agent 0.8.0, ops-collector 0.8.0, ops-web 0.8.0, ops-tui 0.1.7, plus huddy-theme 0.1.0 byte-identical to S8; each with a `.sha256` |
| `app/Ops.app` | ad-hoc signed macOS app 0.8.0 (arm64, macOS 14+) |
| `paste-blocks/` | `PASTE-BLOCKS.md`, `CHECKLIST.md`, 25 blocks (install, launchd, hostmap, opsact, smoke, deploy, kill, uninstall for each Mac, plus `block-fleet-drill.zsh`) and `test-blocks.zsh` |
| `docs/` | package READMEs (0.1.x text; S12-S17 additions are in `CHANGES.md`) |
| `source/` | sources (tests excluded from the release zip) |

What 0.8.0 adds:

- **Homebrew:** Make Brewfile (from a Mac's inventory), Diff with another Mac, Install missing (`brew bundle check`
  dry run, then `brew bundle install` with live output), Cleanup plan (`brew bundle cleanup` without `--force` as the
  dry run; its own plan and phrase; a mixed plan is refused). Parsing uses SSHush's brew module when it is available.
- **Settings:** a short allow-listed set (Dock, Finder, keyboard repeat, trackpad, screenshot format and folder under `~/Pictures`, clock, Ghostty
  and btop themes). Unchanged keys are left out of the plan; every item needs its own tick; Undo restores every
  previous value. Privacy and admin items (Full Disk Access, Screen Recording, FileVault, Firewall, Login Items) are
  listed as "Manual only (never automated)".
- **Themes:** hash diff of the HUDdy files per Mac against the vendored HUDdy Themes 1.1 pack, "Bring themes to
  current", Undo restores the previous bytes. The pack is not regenerated.
- **Safety:** plans carry a sha256 and a phrase bound to it (`APPROVE BREW INSTALL <host> <n> <sha8>`, ...); every apply
  first writes an undo record (0600 in 0700) and a scrubbed 0600 journal; inventories with secret-like or private
  values are refused and never shown.
- **ops-agent deploy:** `inventory`, `plan`, `apply`, `undo-plan` on the scratch fleet (`--fleet`) or on this Mac
  (`--local`, used by `block-<mac>-deploy.zsh`, which David runs himself: dry run first, then `OPS_TYPED=...`).
- **/partial headroom:** the static legend, hidden action fields and Keys host fields moved out of `/partial` (page
  shell / page script); the look is unchanged.

Safety locks carried from 0.7.0: loopback-only ops-web bind; pages GET / HEAD; `POST /api/actions/*` (now also `ack`
and `undo`) need the session cookie + `X-Ops-CSRF` token and a loopback `Host` / `Origin`; GUI machine actions only on
fake / scratch fleets; key text never shown; collector writes never expire a pending approval.

See `CHANGES.md` for the S17 changes, deviations and verification, and `paste-blocks/PASTE-BLOCKS.md` for the blocks.
