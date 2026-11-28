# Ops Centre S16.1 0.7.0: Real-Mac Install

Stage S16.1 of the Ops Centre: everything needed to install Ops Centre on David's own Macs (AirHub, AlphaPro, AirClient)
by pasting blocks, run the agents as LaunchAgents with a kill switch, and move the collector between Macs over the
**ops-act** key that SSHush 1.1.2 installs (forced command `<HOME>/.local/bin/ops-agent act`). Every remote change is
one `ops-agent act` session carrying the approved plan and its typed approval; the receiving Mac re-checks the plan
hash, the phrase and the approval age before it runs anything.

Built and verified on BotMachine only (stub SSHush, real SSHush 1.1.2 in a scratch HOME, a real-names loopback fixture
with scratch sshd on 127.0.0.1, throwaway HOMEs for the blocks); no other Mac was contacted.

| folder | what |
|---|---|
| `dist/` | wheels and sdists: ops-core 0.7.0, ops-agent 0.7.0, ops-collector 0.7.0, ops-web 0.7.0, ops-tui 0.1.6, plus huddy-theme 0.1.0 byte-identical to S8; each with a `.sha256` |
| `app/Ops.app` | ad-hoc signed macOS app 0.7.0 (arm64, macOS 14+), with the offline local-view fallback |
| `paste-blocks/` | `PASTE-BLOCKS.md`, `CHECKLIST.md`, 22 blocks (install, launchd, hostmap, opsact, smoke, kill, uninstall for each Mac, plus `block-fleet-drill.zsh`) and `test-blocks.zsh` |
| `docs/` | package READMEs (0.1.x text; S12-S16.1 additions are in `CHANGES.md`) |
| `source/` | sources (tests excluded from the release zip); `source/tools/stubsshush.py` is the test stub of the SSHush CLI |

What 0.7.0 adds:

- **Install by paste:** `block-<mac>-install.zsh` checks the zip sha256, MANIFEST, Python 3.11-3.13 and the Ops.app
  signature, installs into `~/.local/share/ops-centre/venv-s161`, links `~/.local/bin/ops-agent` (the path the ops-act
  forced command needs) and proves that path in a clean `zsh -f`. `block-<mac>-uninstall.zsh` rolls back.
- **LaunchAgents and kill switch:** `ops-agent launchd {write,load,unload,kill,uninstall,status} --which
  {agent,collector,both}`. Only `net.secondbrain.ops-agent` (every Mac) and `net.secondbrain.ops-collector` (AirHub,
  `ops-collector run --real-fleet`) are ever touched; `kill` boots them out and disables them across logins.
- **ops-act:** `ops-agent act` (forced command), `ops-agent opsact-check` (reads `sshush mesh ops-act --json`), and the
  act-gated relocation driver. Collector moves: `APPROVE MOVE ops-collector <target> <sha8>`, pre-move backup, 7-day
  freeze of the source copy, separate `APPROVE MOVE BACK ops-collector <source> <sha8>`; Thunderbolt first, Wi-Fi
  fallback.
- **Real-fleet opt-in:** `ops-collector run --real-fleet` is the only way to leave loopback; host maps with Thunderbolt
  addresses and Wi-Fi names live only in David's 0600 `hostmap.json` / `real-fleet.toml`.
- **Keys card:** Retire and Copy public key are now enabled, each through SSHush 1.1.2's own preview and typed phrase.
- **Offline:** when ops-web does not answer, Ops.app shows `ops-agent local-view --html` (OFFLINE banner, last seen in
  ET, read-only) in its theme.

Safety locks carried from 0.6.0: loopback-only ops-web bind; pages GET / HEAD; `POST /api/actions/*` need the session
cookie + `X-Ops-CSRF` token and a loopback `Host` / `Origin`; GUI machine actions only on the fake fleet; key text never
shown; collector writes never expire a pending approval.

See `CHANGES.md` for the S16.1 changes, deviations and verification, and `paste-blocks/PASTE-BLOCKS.md` for the blocks.
