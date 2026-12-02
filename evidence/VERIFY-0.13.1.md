# Ops Centre 0.13.1 verification (Dec 2, 2026, ET; BotMachine only, no other Mac contacted)

- Final suite (clean git archive of 0da5f86, wheels built there, fresh Python 3.13 venv, finished 15:52 ET): ruff clean;
  mypy --strict clean; huddy-theme 88 passed; ops-core 347 passed; ops-agent 231 passed, 16 skipped; ops-collector 56 passed;
  ops-tui 38 passed; ops-web 315 passed, 7 skipped. Total 1075 passed, 0 failed, 23 skipped (the live relocation drills skip
  while host swap is above 0; BotMachine 461M). Commits after 0da5f86 touch only `paste-blocks/test-blocks-s28-0.13.1.zsh`.
- Paste-block harness `test-blocks-s28-0.13.1.zsh` on the release zip: **97 passed, 0 failed**. It now uses a real collector
  cache for AirHub (fixture-cache.py) and the real LaunchAgent argv through a stub launchctl, a stand-in AirHub ops-web for
  the mirror Macs, and covers: AirHub from 0.12.3, 0.12.1 and 0.13.0 (David's hand-hotfixed state, byte-identical undo);
  AirHub 0.11.0 STOP; AlphaPro and AirClient from 0.12.3 with the mirror (page data live, Computer actions on, healthz mirror
  on) and undo; empty cache FAIL; dead ops-web FAIL with a redacted log tail; no AirHub for the mirror FAIL; port in use STOP;
  swap info only; wrapper pinned sha; real launchd untouched.
- Harness history (honest): run 1 had 6 failures from one wrong marker in the block's own page check (it matched `actions are
  off`, which also appears on the Keys card); fixed. Run 2 had 1 failure that was a test artifact (the AirClient HOME still
  held the mirror cache of the run before, which is still fresh; the page was honestly `live`); the harness now clears the
  mirror folder before the no-AirHub case. Run 3: 97/0.
- Zip `ops-centre-s28-0.13.1.zip` sha256 4a2f04f84dd523b62b3ef9b32312e303aa3c999c8393870e4880663db168e779 (298 files in MANIFEST.sha256).
- Block `block-ops-0.13.1.zsh` d406bc0d4b3731c6907d486e321879ffae470f405a96e0aa26d275b13ed9d66c;
  wrapper `wrapper-ops-0.13.1.zsh` 4692248deb6603b4bf0fa19602aba5955238a37ee0d93d78cd5ba2f5c4a08bb3.
- Approve phrase `APPROVE OPS 0.13.1 4a2f04f8`; undo `OPS_UNDO=1` with `APPROVE OPS 0.13.1 UNDO`.
- Not verified here (needs David's Macs): the real data on the three pages, the Thunderbolt Bridge route note with real links,
  the Drives card, tiles and routes, live execute of Computer actions (S31, refused by design).
- Scans: see `scan/scan-0.13.1.txt` in the work folder and the Roadmap 3.37.1 entry.
