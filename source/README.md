# Ops Centre S3: agent, collector and the `ops` TUI

This monorepo holds Ops Centre stage S3. It adds three packages to the S2 foundation. The release is **read-only**: no
actions, no listening port, nothing that changes a machine.

| package | version | what it is |
|---|---|---|
| [`huddy-theme`](packages/huddy-theme/README.md) | 0.1.0 | Unchanged from S2. The HUDdy Soft Contrast and GitHub Dark tokens, Textual / ANSI / 256 / 16-colour maps, glyphs, `force_truecolor()`. |
| [`ops-core`](packages/ops-core/README.md) | 0.1.1 | The S2 contracts library. 0.1.1 changes only a test fixture placeholder and lets `ops-hostmap/1` local names use the reserved `.test` / `.example` / `.invalid` names. |
| [`ops-agent`](packages/ops-agent/README.md) | 0.1.2 | The per-Mac agent: `sample` and `health` in `ops-machine/1` and `ops-health/1`, a 5-second sampler with a 10-minute ring and a private 0600 latest-sample cache (S3.1/S3.2: fast `sample`), the `ops-read` forced command. `act` refuses. |
| [`ops-collector`](packages/ops-collector/README.md) | 0.1.0 | Reaches every agent over ssh (ControlMaster, `ops-read` key), writes the 0600 fleet cache and raises de-duplicated alerts. |
| [`ops-tui`](packages/ops-tui/README.md) | 0.1.0 | `ops`: Fleet, Detail, Settings and a Library stub in the terminal, HUDdy by default. |

`ops-agent` and `ops-collector` do not need Textual. `ops-demo` from S2 is not part of S3: it pins `ops-core==0.1.0`.

## Layout

```
packages/<name>/   src/<module>, tests, pyproject.toml, README.md, LICENSE   (one per package above)
tools/             gen-theme-data.py, gen-schemas.py, gen-blocks.py, fakefleet.py (five scratch sshd members on
                   127.0.0.1 with placeholder names), fleetfixtures.py (the same fleet in-process, for tests)
visual-check/      real-Ghostty harness (local + scratch ssh), pixel sampling, V10 comparison, SVG to PNG (WebKit)
paste-blocks/      install blocks (BotMachine live-tested; the other Macs and the disable block structural only)
pyproject.toml     tool configuration only (pytest, ruff, mypy)
```

## Build and test

Python 3.11 to 3.13. Docker is not used, and `uv` is not required. `/usr/sbin/sshd` is needed for the fake fleet.

```zsh
python3.13 -m pip install build
for p in ops-core ops-agent ops-collector ops-tui; do python3.13 -m build packages/$p --outdir dist; done
python3.13 -m venv "${TMPDIR:-/tmp}/ops-s3-venv"
"${TMPDIR:-/tmp}/ops-s3-venv/bin/pip" install huddy_theme-0.1.0-py3-none-any.whl'[tui,dev]' \
    dist/ops_core-0.1.1-py3-none-any.whl'[dev]' dist/ops_agent-0.1.2-py3-none-any.whl'[dev]' \
    dist/ops_collector-0.1.0-py3-none-any.whl'[dev]' dist/ops_tui-0.1.0-py3-none-any.whl'[dev]'
"${TMPDIR:-/tmp}/ops-s3-venv/bin/pytest"     # against the installed wheels (--import-mode=importlib)
"${TMPDIR:-/tmp}/ops-s3-venv/bin/ruff" check .
"${TMPDIR:-/tmp}/ops-s3-venv/bin/mypy" packages/*/src/*
```

The suite starts five scratch sshd members on 127.0.0.1 (random free ports, throwaway HOMEs and keys) for the
collector and read-key tests and removes them at the end.

## Rules these packages keep

- Read-only in 0.1.x: `ops-agent act` refuses, the `ops-read` key runs only `sample` and `health`, the `ops-act` key
  refuses everything, MediaServer is observe-only, and the TUI's reserved keys only print "actions arrive in a later
  stage". Nothing listens on a port (8090 is not used).
- Collector cache files are written atomically with mode 0600. Every reply is scrubbed for secrets first.
- Temperature is `unknown` unless it is really readable; it is never invented. Volumes are reported as one of three
  states and their contents are never listed.
- Ollama comes first. LM Studio is a quiet fallback: absent is never an error or a warning.
- Machine-readable times are ISO 8601 UTC (`Z`). Times shown to a person are in ET and labelled ET.
- Package sources hold no private addresses, no `.local` names, no personal data and no machine-local paths; the
  fake fleet uses `host-a.example.test` … `host-e.example.test`.

## License

MIT. See [LICENSE](LICENSE). Copyright (c) 2026 David P. Rush.
