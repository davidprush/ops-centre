# Grok Bot window: status file and drop box contract (Ops Centre 0.10.0, S19)

This is the contract the Ops Centre Grok Bot window reads. It is documentation for Brainstorm to pick up. Ops Centre
does not change any Brainstorm routine and does not write the status file itself.

## Where things live

- **Exchange root:** `/Users/Shared/GrokExchange/` on BotMachine. This is the same root as S18, and tests override it
  (`exchange_root` in the `--grokbot-config` JSON, or `$OPS_EXCHANGE_ROOT`).
- **Status file:** `<exchange-root>/grokbot-status.json`.
- **Drop box:**
  - `<exchange-root>/to-bots/` for files from David to the bots, including the S18 `to-bots/research/` requests.
  - `<exchange-root>/from-bots/` for files from the bots to David, including `from-bots/research/` replies.
- **Permissions:** the root is 0700 (the optional BotMachine `grokexchange` paste block sets it), the folders 0750 and
  files 0640, all owned by the BotMachine account that runs ops-web. Jackson has no access. Ops Centre creates missing
  folders 0750 and uploaded files 0640, and saves downloads 0600.

## Status file schema: `grokbot-status/1`

The file is one JSON object, at most 256 KB. `weekly_usage_pct` and `cap_state` are required. Without `written_at`
the file counts as stale. Every other field is optional, and unknown fields are ignored.

| field | type | meaning |
|---|---|---|
| `schema` | `"grokbot-status/1"` | names the schema version |
| `weekly_usage_pct` | number 0-100 | weekly Grok Bot usage, shown as is (never computed by Ops) |
| `cap_state` | `"OK"` / `"no new stages"` / `"hard stop"` | the routine's cap verdict |
| `thresholds` | `{"no_new_stages_pct": 44, "hard_stop_pct": 45}` | cap thresholds (today 44 / 45). Ops config may override them; there is no hard-coded 72% |
| `reset_et` (or `reset_at`) | ISO-8601 with `Z` or an offset | the weekly reset; shown in ET |
| `written_at` | ISO-8601 UTC | when the routine wrote the file; drives the shown age and staleness |
| `stage` | string (60 chars max) | the current build stage |
| `bots` | list (12 max) of `{"name", "task", "last_activity"}` | the roster: Brainstorm, Ops Center, Nuzehub, SSHush, Second Brain, Dirlume. `last_activity` is ISO-8601 and shown in ET |
| `top_bots` | list (6 max) of `{"name", "pct"}` | the bots that used the most this week |
| `pages` | list (8 max) of `{"title", "url"}` | recent Page links. Only `https://` URLs are kept; they open in the default browser |

**What the window shows when the file is missing or bad:**

- A file that is missing, unreadable, not JSON, over 256 KB, missing usage or cap state, or holding secret-like text
  is shown as **unavailable** with its reason. Usage is never guessed.
- A file older than 3 hours, or one without `written_at`, is shown as **stale**, with its age. The routine writes every 2 hours between 8 AM and
  10 PM ET.

**Rules for whoever writes the file:**

- No secrets, no message contents and no transcripts go in the file.
- Brainstorm's usage-guard routine, and its milestone writes, should publish `grokbot-status.json` through the
  existing BotMachine bridge.
- **Reading:** the ops-collector reads the file every 5 minutes, and the Grok Bot window re-reads it on every refresh
  (10 s).

## Drop box rules

- **Size:** 25 MB per file. A larger upload is refused from its `Content-Length` before any byte is copied.
- **Names:** plain names only (letters, digits, space, `. _ ( ) + -`). No dot-files and no path separators. **Never a
  date-first name:** put the date after the subject, as in `notes 2026-11-29.md`. Names or bodies that look like
  secrets are refused. Listed names that look like secrets are shown as `[redacted name]` and cannot be downloaded.
- **Download:** David saves a file to a folder he picks. The default is `~/Downloads`. Ops refuses the Desktop and the
  Work drive.
- **Transport:** ops-web runs on BotMachine, where the drop box lives, so an upload is a local copy into `to-bots/`. An
  ssh transport for an ops-web on another Mac is not part of 0.10.0.

## Wake

- **What it does:** one POST to the official routine webhook, with the key from the macOS Keychain (service
  `ops-centre-grokbot-webhook`). An HTTP 200 means a run started, not that it finished.
- **Default:** wake is on by default, and David can turn it off.
- **When it is refused:**
  - when `cap_state` is `no new stages` or `hard stop`;
  - when usage is at or above the no-new-stages threshold;
  - when the status file is missing or stale.
- **Missing key:** with no Keychain key, the window says so and calls nothing.
- **The key:** it is never printed, logged, journaled, rendered or put in a screenshot.
