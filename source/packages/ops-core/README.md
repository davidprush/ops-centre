# ops-core 0.10.3

The plain library behind the Ops Centre contracts. Importing it starts nothing: no threads, no listeners, no network and no files written. The only dependency is `jsonschema` (draft 2020-12).

## Install

```zsh
pip install ops_core-0.10.3-py3-none-any.whl
```

## Contracts (JSON Schemas ship in `ops_core/schemas/`)

| schema | file | loader |
|---|---|---|
| `ops-app/2`, `ops-app/1` | `ops-app.toml` | `load_manifest(path, app_version=...)` / `manifest_errors(data)` |
| `ops-health/1` | `<app> health --json` | `build_health(...)`, `health_errors(obj)`, `ensure_health(raw)` |
| `ops-role/1` | `ops-role.toml` | `load_role(path)` / `role_errors(data)` |
| `ops-machine/1` | agent sample | `load_machine(path)` / `machine_errors(sample)` |
| `ops-hostmap/1` | host map / `fleet.json` `machines` | `load_hostmap(path)` |
| `ops-shared/1` | `~/.config/ops-centre/shared.json` | `load_shared(path)` |

Rules enforced:

- Allowed host ids: `airhub`, `alphapro`, `airclient`, `botmachine` and `mediaserver`. Statuses: `active`, `observe-only` and `removed`.
- `ops-app`:
  - `id` is `[a-z0-9-]+` and `audience` is `david`
  - `version` must equal the app's `--version`
  - `health.command` is an argv list, never a shell string, and `health.timeout_s` is at most 2
  - `launch.*` values have no shell metacharacters
  - `uses_work_ssd` is a plain boolean. No app id is special-cased.
- `ops-health/1`:
  - under 8 KB; times are ISO 8601 UTC with `Z`; summary and details are at most 80 characters
  - counts and states only: no paths, file names, commands or secrets
  - `models` is required when the manifest has `uses_models`
  - `ensure_health()` never passes on raw invalid text. It returns a small valid payload with `status: unknown` and summary `invalid-health`.
- `ops-role/1`: commands are argv lists, and the only expansion tokens are `$UID` and `~`. Secret keys hold presence or pattern only, and the loader never reads secret files.
- `ops-machine/1`: numbers and states only. Temperature is `unknown` when it cannot be read; it is never invented.
- `ops-hostmap/1`: a missing file gives names-only defaults (no addresses). Real addresses come only from a local file.
- `ops-shared/1`:
  - when the file is missing, these defaults apply: theme `huddy`, policy `ollama-first`, `lmstudio_fallback` true, loopback model URLs, swap guard 512 / 1024 MB, collector interval 300 s, host `airhub` with no addresses
  - a file holding anything secret-like is refused

## Also

```python
from ops_core import pick_backend, HostInventory, Backend
d = pick_backend("qwen3:8b", local=HostInventory("airhub", ollama=Backend("answering", {"qwen3:8b": 5.2}), ram_free_gb=24))
d.backend, d.host, d.reason       # ("ollama", "airhub", "ollama on airhub (local)")
```

- **`pick_backend()`** is a pure decision. It does no I/O and opens no sockets. It tries, in order:
  1. local Ollama
  2. Ollama on `alphapro`
  3. another host's Ollama
  4. LM Studio, local then remote, silently and only if `lmstudio_fallback` is on
  5. `rules-only`

  A host is refused when its free RAM is below the model size plus 4 GB, when its free RAM is unknown, or when its swap guard is `stop`. A `warn` swap guard is allowed but named in the reason.
- **Scrubber:** `scrub(text)`, `scan(text)`, `scan_obj(obj)` and `ensure_clean(obj)` catch API keys, private-key blocks, URLs carrying key or token query parameters, bearer tokens, JWTs and credential assignments. Findings hold counts per category, never the value.
- **Cite formatter:** `format_cite(CiteRecord(title, article_id, revision, replica_date, url))` gives a Markdown link by default (`style="plain"` for plain text). A query string is stripped, with the reason recorded, or refused with `on_query="refuse"`. The output is scrubbed.
- **Logging:** `get_logger(name, level="INFO", path=None)` writes to stderr (plus an optional file). Every record is scrubbed and stamped with ISO 8601 UTC `Z` times.

## Configuration

`~/.config/ops-centre/shared.json` (optional, `ops-shared/1`). Apps read only the keys they do not set themselves (`ops_core.shared.effective`).

## Changelog

- **0.1.1** (25 November 2026, Ops Centre S3 step 0): the host-map test fixture's `local_name` is now the placeholder `host-a.example.test`, so no real machine name ships in the sdist. `ops-hostmap/1` `local_name` accepts a `.local` name or an RFC 6761 reserved placeholder name (`.test`, `.example`, `.invalid`); other names (for example `.com`) are still refused. No API change.
- **0.1.0** (25 November 2026, S2): first release.

## License

MIT, Copyright (c) 2026 David P. Rush.
