# Ops Centre 0.13.0 verification (Dec 2, 2026, ET; BotMachine only, no other Mac contacted)

- Final suite (clean git archive of 98ce466, wheels built there, fresh Python 3.13.18 venv, finished 14:43 ET):
  ruff clean; mypy --strict clean (101 files); huddy-theme 88 passed; ops-core 347 passed; ops-agent 231 passed,
  16 skipped; ops-collector 53 passed; ops-tui 38 passed (21 snapshots); ops-web 287 passed, 7 skipped.
  Total 1044 passed, 0 failed, 23 skipped (the live relocation drills skip while host swap is above 0; BotMachine 461M).
- Paste-block harness test-blocks-s27-0.13.0.zsh on the release zip: 77 passed, 0 failed (AirHub from 0.12.3 and 0.12.1,
  AirHub 0.11.0 STOP, AlphaPro and AirClient from 0.12.3, undo on each, swap 1.56M reaching the prompt, hand-started
  ops-web STOP, real ops-web 0.13.0 healthz through a stub launchctl, wrapper pinned sha, real launchd untouched).
- Zip ops-centre-s27-0.13.0.zip sha256 98afb62bf68bdb2dd527e97bb06dfe358ffbbfe2611f2197f56d59bbe0831a0a (290 files in MANIFEST.sha256).
- Block block-ops-0.13.0.zsh c2b09bbe380d8d275ece5751b6712de2df213bc400ba3cdd001b08489162bfd3;
  wrapper wrapper-ops-0.13.0.zsh 956d164833d9c7cdcba50ddb40397a0ec4f07fe3449ec78a0450c9bbcebbfe43.
- Scans (prepush_scan, base 59dd839, head 98ce466, 15 new commits, identity David P. Rush only): gitleaks tree 7 /
  history 9 / new 0 (base history 9); trufflehog 0 verified, 0 unverified (tree, history, new); house IPs, MACs, EUI-64,
  tailnet names, private paths, key URLs, fingerprints 0 new; username strings 23 vs base 14: the 9 new are all the
  required scp host of the new block, wrapper, harness and doc (same string as the published base); LICENSE MIT ok 8/8.
