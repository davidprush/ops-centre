# ops-agent 0.11.0

The Ops Centre machine agent. It samples one Mac every 5 seconds into a 10-minute in-memory ring and answers two
read-only questions: `sample` (an `ops-machine/1` document) and `health` (the `ops-health/1` reports of the apps it is
told about). It has **no listening port** and **no actions**: `ops-agent act` always refuses in 0.1.x.

Requires Python 3.11 to 3.13, `ops-core>=0.10.1,<0.11`. Textual is not needed.

```zsh
ops-agent sample --json      # one sample now
ops-agent health --json      # app health, 2-second limit per app
ops-agent run                # the LaunchAgent loop (5 s samples, Nice 10, LowPriorityIO)
ops-agent plist              # the net.secondbrain.ops-agent LaunchAgent, filled in for this install
ops-agent disable [--dry-run]  # boot out and remove our own LaunchAgent only
ops-agent read-only          # forced command for the restricted ops-read ssh key
ops-agent act ...            # refuses (exit 3): actions arrive in a later stage
```

## What a sample holds

CPU, load, RAM, swap, disks (free space), uptime, power, the LAN and Thunderbolt links, Ollama / LM Studio state, app
versions and installed theme file hashes. Temperature is `unknown` unless it can really be read (it never is without
root in 0.1.x); it is never invented. The Work and Models volumes are reported only as one of
`mounted-writable`, `mounted-readonly`, `absent`, and only for mount points named in the config; their contents are
never listed. LM Studio being absent is silent. Ollama is the default; LM Studio is a quiet fallback.

## Fast sample (0.1.1+)

`ops-agent run` writes each sample atomically to `~/Library/Caches/ops-centre/agent/sample.json` (or
`$OPS_AGENT_CACHE_DIR`): mode 0600 in a 0700 folder owned by this user. `ops-agent sample` serves that file while it is
fresh (10 s, two sampler intervals) and spawns no probes. A cache that is stale, in the future, not ours, readable by
others, a symlink, oversized, for another host or not a valid `ops-machine/1` document is ignored.

Without a fresh cache, `sample` takes the cold path: the probes run in parallel threads (CPU is one non-sleeping
`ps` read; RAM, swap and uptime come from libSystem), power, models,
disks and theme hashes are reused for 30 s (`slow.json`, same rules), and the result is checked by a direct
`ops-machine/1` check instead of jsonschema. Nothing on this path imports `ops_core` (whose package import loads
jsonschema) unless a `shared.json` exists. `ops_core.machine.machine_errors` remains the contract; the tests check
that both agree, and the collector still validates every sample it receives.

0.1.2: the background sampler (`ops-agent run`) reads CPU as libSystem tick deltas between cycles and RAM, swap
and uptime through `sysctlbyname` / `host_statistics64`, so a 5 s cycle spawns no subprocess (power, models and disks
refresh every 30 s). The `ops-agent` command keeps compiled bytecode in `<cache>/pycache` (0700) when the Python
standard library ships without it.

## Config

`~/.config/ops-centre/agent.toml` (or `OPS_AGENT_CONFIG`):

```toml
host = "botmachine"          # one of airhub, alphapro, airclient, botmachine, mediaserver
link = "auto"                # auto | docked | undocked
disks = ["/"]
work_volume = ""             # a mount point, or empty for absent
models_volume = ""
health_fixtures = ""         # a folder of ops-health/1 JSON files (one per app)

[apps.sample-notes]
command = ["sample-notes", "health", "--json"]   # argv list only, never a shell string
version = "1.0.0"
```

## The ops-read key

The collector reaches each agent with a restricted key:

```
restrict,command="ops-agent read-only" ssh-ed25519 AAAA... ops-read
```

`read-only` runs only `sample`, `sample --json`, `health` and `health --json` from `SSH_ORIGINAL_COMMAND`; anything
else (a shell, `act`, chained commands, scp) is refused with exit 3. `restrict` also turns off the pty and all
forwarding. The `ops-act` key is refuse-only in 0.1.x (`command="ops-agent act-gate"`).

MIT licence. Copyright (c) 2026 David P. Rush.
