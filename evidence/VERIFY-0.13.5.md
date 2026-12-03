# Ops Centre 0.13.5: what was checked here (2 Dec 2026, ET)

Branch release-0.13.5 from 09a207e (0.13.4; untouched). Tag v0.13.5 (annotated; no remote). Only ops-collector moves (0.13.5).

## Fix
`tiles_extra.timemachine_status`: with several destinations listed by `tmutil destinationinfo -X`, each mounted destination is asked
with `tmutil latestbackup -d <MountPoint>` (0.13.4 used the destination ID), and the newest wins. An unmounted destination is never
queried. Kept: destinationinfo first, never `-m`, nothing mounted, `not mounted` when none is mounted.

## Results
- Final suite (clean archive, fresh 3.13 venv, [test] extras): ruff and mypy --strict clean. Pytest 88 + 347 + 238 + 111 + 38 + 348
  = 1170 passed, 23 skipped (swap gate: host swap 461.44 MB, the drills need 0.00 MB), 0 failed.
- Harness: run1 187/2 (harness faults only), run2 189/0 against the candidate zip. A rerun against the release zip is in the report.
- Helper: Ops Web.app is byte-identical to 0.13.4's (tree d4efd774..., launcher 85294104..., CDHash 639e4429...).

## Not verified here
- Real tmutil on AirHub with several backup disks; the fixtures model tmutil's argv and output.
