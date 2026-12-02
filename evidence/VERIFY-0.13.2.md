# Ops Centre 0.13.2 verification (Dec 2, 2026, ET; BotMachine only, no other Mac contacted)

- Final suite (clean git archive of 0c10be2, wheels built there, fresh Python 3.13 venv, finished 17:20 ET): ruff clean;
  mypy --strict clean (105 files); huddy-theme 88 passed; ops-core 347 passed; ops-agent 231 passed, 16 skipped;
  ops-collector 69 passed; ops-tui 38 passed; ops-web 327 passed, 7 skipped. Total 1100 passed, 0 failed, 23 skipped (the live
  relocation drills skip while host swap is above 0; BotMachine 461M). Commits after 0c10be2 touch only docs and evidence.
- Paste-block harness `test-blocks-s29-0.13.2.zsh` on the release zip: **121 passed, 0 failed**. It simulates SEPARATE hosts:
  AirHub is a real user-level sshd (its own port, AuthorizedKeysFile = the file the AirHub block wrote, HOME = the AirHub sandbox),
  and AlphaPro / AirClient have a decoy listener on their own 127.0.0.1:8090 that records every request: it saw 0 requests while
  the page showed live data, so the data came from AirHub over ssh (the 0.13.1 design error cannot recur unnoticed). Covered:
  AirHub from 0.12.3, 0.12.1 and hotfixed 0.13.0 (authorized_keys with its own content and no final newline, host map, live config
  and LaunchAgent byte-identical on undo); AlphaPro from the real 0.13.1 failed-mirror state and undo back to it; AlphaPro and
  AirClient from 0.12.3; one `restrict,command=` line in authorized_keys, key pair 0700, no new listener (ops-web on 127.0.0.1
  only); mirror key 0600 in a 0700 folder; the honest `via`; AirHub not answering (FAIL, not PASS); a wrong key (`key not
  accepted`); the key cannot be copied (STOP before any change); Ops.app 0.11.3 icon files by sha256, both plist keys, signature,
  catalog; Minecraft source line in collector.toml; empty cache, dead ops-web, port in use; wrapper pinned sha; real launchd untouched;
  no address other than loopback in any output.
- Harness history (honest): the first run on this design had 118 passed and 1 failed, a static check that found the old text
  `:8090` in a plan sentence and an unused `WEBURL` variable (both removed); the next runs were 120/0 and 121/0.
- Ops.app 0.11.3: AppIcon.icns sha256 8a047f127532530d4559051efcf1a4e0b97ab30166598daf043d30e0eb06cdf6 and Assets.car
  4dfdde3b5d5a941ed05b65be47ca5176ac9eeaa1d84203754012b1b220c939ba verified in the built app; CFBundleIconName AppIcon; `codesign
  --verify --deep --strict` silent; `assetutil` lists AppIcon renditions; `iconutil` expands the icns to its ten sizes.
- Not verified here (needs David's Macs): ssh from AlphaPro / AirClient to the real airhub.local, the Thunderbolt Bridge address
  discovery on real bridge0, the real data on the three pages, the Minecraft tile against the real server through
  botmachine.local, the Drives card, live execute of Computer actions (S31, refused by design).
- Scans and the release shas: see the Roadmap 3.37.2 entry and `releases/handover/Handover-Ops-0.13.2.md`.
