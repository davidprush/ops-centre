# Paste blocks, Ops Centre 0.14.3 (item 17: independence)

One universal block for AirHub, AlphaPro and AirClient. It detects the Mac (LocalHostName), runs the pre-check
(docked, Ollama, swap as info only), copies `releases/ops-centre-s35-0.14.3.zip` and its `.sha256` from
`david@botmachine.local`, checks the zip sha256 and every file in `MANIFEST.sha256`, then shows the plan and asks for
the phrase `APPROVE OPS 0.14.3 <first 8 of the zip sha256>`.

Needs: Ops Centre 0.14.2 on that Mac (paste the 0.14.2 wrapper first if not). Quit Ops.app before pasting.

| Paste | File | What it does |
| --- | --- | --- |
| Install / update | `paste-blocks/wrapper-ops-0.14.3.zsh` | fetches `block-ops-0.14.3.zsh`, checks its pinned sha256, runs it with `/bin/zsh -f` |
| Rollback to 0.14.2 | `paste-blocks/rollback-ops-0.14.3.zsh` | same block with `OPS_UNDO=1`; phrase `APPROVE OPS 0.14.3 UNDO` |

Per Mac:

- **AirHub**: ops-web 0.14.3 and ops-collector 0.13.9 into venv-s24; the collector LaunchAgent is restarted (it
  still reads the other Macs, one at a time, each bounded to 20 s). A `mirror_ssh` entry in ops-web-live.json, if any, is dropped.
  The 0.14.2 mirror-export key line in authorized_keys stays (unused; the 0.14.2 undo removes it).
- **AlphaPro, AirClient**: the same packages, plus a local collector: `~/.config/ops-centre/collector-local.toml`,
  `real-fleet-local.toml` (`this = <mac>`, no read key), and the LaunchAgent `net.secondbrain.ops-collector` running
  `ops-collector --config collector-local.toml run --real-fleet`. It reads only this Mac (ops-agent read-only, no ssh,
  no listener) into `~/Library/Application Support/ops-centre`. ops-web-live.json points `state_dir` there and has no
  `mirror_ssh`. `hostmap.json` is written only if missing (the last mirrored copy, else names only).

The check step needs: ops-web 0.14.3 answering on 127.0.0.1:8090 (AirHub) or 8091, the page `live`, `fleet.json`
naming this Mac as `this_mac`, and this Mac's own card `ok` (or `undocked` when its Thunderbolt Bridge is off). PASS line: `ops-0.14.3: PASS on <mac> (...)`.

Rollback restores venv-s24 from `venv-s24.before-s35.3` and ops-web-live.json from `config.before-s35.3`, removes the
local collector LaunchAgent and the files the block created, and restarts ops-web (AlphaPro and AirClient mirror AirHub
again, as in 0.14.2).
