# ops-collector 0.13.4

The Ops Centre collector. It reaches every fleet member's `ops-agent` over ssh with the restricted `ops-read` key
(ControlMaster, one connection per member), writes the fleet cache the `ops` TUI reads, and raises de-duplicated
alerts. It has **no listening port** and performs **no actions**.

Requires Python 3.11 to 3.13, `ops-core>=0.10.1,<0.11`. Textual is not needed.

```zsh
ops-collector run              # the LaunchAgent loop (net.secondbrain.ops-collector)
ops-collector run --once       # one cycle
ops-collector status           # a one-line summary of the cache
ops-collector plist            # the LaunchAgent, filled in for this install
```

## Cadence

- machine samples every **10 s** while an Ops window or the `ops` TUI is open (it touches `ui-open`), **60 s** otherwise
- app health every **5 minutes**
- `grokbot-status.json` every 5 minutes, only when `status_file` is set; a missing file is `unknown`

Endpoints are tried Thunderbolt first, then Wi-Fi (the LAN name), then the ssh alias. The clock is injectable.

## Cache

Under `~/Library/Application Support/ops-centre/`, every file written atomically with mode 0600 (folder 0700):
`fleet.json`, `health.json`, `history.jsonl` (capped at 2 MB), `journal/` (capped), `alerts.json`; `acks.json` is
written by the TUI. Every reply is scrubbed for secrets before anything is stored; a reply that is not valid JSON is
stored as `unknown` / `invalid-health`, never as raw text.

## Alerts

Swap above +512 MB (warn) or +1024 MB (stop), RAM above 90% for 2 minutes, a member silent for 2 cycles, a
Thunderbolt link change, an app at warn or down, invalid or timed-out health, and weekly usage at 87% (warn) and 90%
(hard stop) from `usage_file`. Alerts are de-duplicated, timed in ET and acknowledgeable in the TUI. The notifier
(macOS notification for red alerts) is on by default and can be turned off with `notify = false`.

## Config

`~/.config/ops-centre/collector.toml` (or `OPS_COLLECTOR_CONFIG`): `hostmap`, `ssh_config`, `state_dir`,
`loopback_only`, `connect_timeout_s`, `command_timeout_s`, `status_file`, `usage_file`, `usage_warn_pct`,
`usage_hard_pct`, `notify`, `swap_warn_mb`, `swap_stop_mb`. Unknown keys are refused. `loopback_only = true` (the
default in this release) refuses any endpoint that `ssh -G` does not resolve to 127.0.0.1 or ::1, before connecting.

MIT licence. Copyright (c) 2026 David P. Rush.
