# ops-collector 0.12.1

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

## SSH (0.12.0 / 0.12.1, S25)

The collector reads only its own files; it never uses `~/.ssh/config`, the ssh agent or general keys.

- **Fleet:** `real-fleet.toml` (`schema = "ops-real-fleet/1"`, default `~/.config/ops-centre/real-fleet.toml`, key
  `real_fleet`) gives each Mac's user, Thunderbolt / Wi-Fi names and ports; `no_thunderbolt` pairs drop that path.
- **Every ssh call** is `ssh -F <own config>` with the ops-read identity only, `IdentitiesOnly=yes`,
  `IdentityAgent=none`, `StrictHostKeyChecking=yes`, its own `UserKnownHostsFile` (`GlobalKnownHostsFile=/dev/null`),
  `HostKeyAlias=ops-<mac>`, `BatchMode`, no password / keyboard-interactive, no forwarding, no ProxyCommand,
  `UpdateHostKeys=no`, and `SSH_AUTH_SOCK` removed from its environment.
- **Config:** if F1's `~/.config/ops-centre/collector-ssh_config` exists (or `ssh_config` in collector.toml) it is used,
  after a check that refuses `Include`, `Match`, `ProxyCommand`/`ProxyJump`, `LocalCommand`, `KnownHostsCommand`,
  `PKCS11Provider`, an agent, agent forwarding or a foreign identity. Otherwise an equivalent is generated in
  `<state_dir>/ssh/ssh_config`.
- **Trust:** pinned host keys come from F1's `collector-known_hosts`, then a known_hosts the config names (never under
  `~/.ssh`), then the SSHush pins (`sshush_dir`, `$SSHUSH_STATE_DIR` or `~/.local/share/sshush`). The effective file is
  `<state_dir>/ssh/known_hosts` (0600) keyed by `ops-<mac>`. A Mac with no pin, or two different pins, is not contacted.
- **AirHub reads itself locally:** `ops-agent read-only` runs directly (no ssh) for the Mac named by `this`.
- **Honest states** (fleet.json `state`, a `conn:<mac>` alert, the web chip and the TUI label):

| state | meaning | web | TUI |
|---|---|---|---|
| `hostkey-untrusted` | no pin, conflicting pins, or the Mac's key does not match its pin (red) | Host key untrusted | HOST KEY |
| `key-refused` | the Mac did not accept the ops-read key | Key refused | KEY REFUSED |
| `no-dns` | the name does not resolve | Name unresolved | NO DNS |
| `unreachable` | timeout, refused or closed connection | Unreachable | NO LINK |
| `no-forced-command` | login worked but the forced command did not run (the reply is not ops-agent JSON) | Forced cmd not run | NO AGENT |

  A closed connection right after a refused key or untrusted host key keeps the earlier state (sshd pauses repeat
  attempts). An invalid health report is reported as "health reply is not ops-health/1 JSON".
- **Log:** `~/Library/Logs/ops-centre/collector.log` (0600), rotated by size (`log_max_bytes`, default 1 MiB;
  `log_backups`, default 3; `log_file = ""` turns it off). No key text, endpoint names, user@host or addresses are
  written to it.
- **Connection sockets (0.12.1):** ssh connections are shared through `ControlPath=<control dir>/s25-%C` (the control
  dir is `<state_dir>/cm`, or `/tmp/ops-centre-<uid>` when a socket path there would not fit the 100-character socket
  limit). Sockets named `cm-*` belong to collectors before 0.12.1 and are never reused: at start the collector closes
  them (`ssh -O exit`) and logs "ssh: closed N stale connection(s) left by an older collector (legacy cm-* sockets)"
  (no names or addresses). On a normal stop (including launchd's SIGTERM) it closes its own `s25-*` connections.
- **No fallback after a forced-command miss:** a `no-forced-command` result is final for that cycle; the collector does
  not try the Mac's other path (connection failures such as unreachable still move on to the next path).

The act engine (ops-agent 0.10.2 and later) uses the same pins, `HostKeyAlias=ops-<mac>` and strict options (`-F /dev/null`); an
untrusted host key stops it with "host key not trusted ...; nothing was sent".

## Config

`~/.config/ops-centre/collector.toml` (or `OPS_COLLECTOR_CONFIG`): `hostmap`, `ssh_config`, `state_dir`,
`loopback_only`, `connect_timeout_s`, `command_timeout_s`, `status_file`, `usage_file`, `usage_warn_pct`,
`usage_hard_pct`, `notify`, `swap_warn_mb`, `swap_stop_mb`; 0.12.0 adds `real_fleet`, `sshush_dir`, `agent`,
`log_file`, `log_max_bytes`, `log_backups`. Unknown keys are refused. `loopback_only = true` (the
default in this release) refuses any endpoint that `ssh -G` does not resolve to 127.0.0.1 or ::1, before connecting.

MIT licence. Copyright (c) 2026 David P. Rush.
