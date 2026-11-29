# Ops Centre S18 0.9.0: Research card

Stage S18 of the Ops Centre: a **Research** card in the ops-web tools band that runs research jobs two ways, both as
plan -> typed approval -> run -> scrubbed 0600 journal:

- **Local research** (preview -> `CONFIRM LOCAL RESEARCH <sha8>` -> run): the Wikipedia Library through the Second
  Brain CLI plus NuzeHub feed items, answered by a local model on the Mac's loopback Ollama (LM Studio only as a silent
  fallback; absent = muted `—`), only when free RAM covers the model + 4 GB and the swap guard allows it, `keep_alive`
  0. The result is one Markdown note with numbered citations in the Second Brain vault (`$SB_VAULT` or the Second
  Brain config). Nothing leaves the Macs. Local research is never cap-refused.
- **Online research** (plan -> `APPROVE ONLINE RESEARCH <sha8>` -> write): a Grok Bot request (the question and the
  attached file names only; attachments copied alongside, 25 MB each) in `<drop box>/to-bots/research/` (default
  `/Users/Shared/GrokExchange`), never date-led names; then the research webhook (key read from the macOS Keychain, never
  printed, logged or journaled; HTTP 200 means a run started; no key: the request is still written and the wake is
  reported skipped). Results arrive in `from-bots/research/`. Refused from `grokbot-status.json` when weekly usage is
  at or above 44% (configurable) or the cap says `no new stages` / `hard stop`. No xAI API, cookies or undocumented
  endpoints.
- **Research role** (plan -> `APPROVE RESEARCH ROLE <machine> <sha8>`): which Mac runs research by default (AlphaPro,
  local model first). Live Macs get previews only from ops-web; the paste blocks run on the Mac itself.

Built and verified on BotMachine only: stub Ollama and webhook on throwaway loopback ports, a decoy vault, a stub
`brain` CLI, scratch drop boxes and throwaway HOMEs for the paste blocks. No other Mac was contacted; the live Ollama,
LM Studio and GrokExchange were never touched.

| folder | what |
|---|---|
| `dist/` | wheels and sdists: ops-core 0.9.0, ops-agent 0.9.0, ops-collector 0.9.0, ops-web 0.9.0, ops-tui 0.1.8, plus huddy-theme 0.1.0 byte-identical to S8; each with a `.sha256` |
| `app/Ops.app` | ad-hoc signed macOS app 0.9.0 (arm64, macOS 14+) |
| `paste-blocks/` | `PASTE-BLOCKS.md`, `CHECKLIST.md`, 28 blocks (install, launchd, hostmap, opsact, smoke, deploy, research, kill, uninstall for each Mac, plus `block-fleet-drill.zsh`) and `test-blocks.zsh` |
| `docs/` | package READMEs (0.1.x text; S12-S18 additions are in `CHANGES.md`) |
| `source/` | sources (tests excluded from the release zip) |

The card: a table per Mac (suitability: free RAM, swap, Ollama, models, the research role; Grok Bot weekly usage and
cap from the status file, times in ET), row selection (`?rrow=`, click / Enter; one selected tools-band row at a time),
the question and attach fields, Local preview, Grok Bot online preview and Assign research role; the plan card shows
the sources, model, checks and the typed phrase. `ops-agent research {local,online,arrival}` is the same flow on the
Mac itself (used by `block-<mac>-research.zsh`).

Safety locks carried from 0.8.0: loopback-only ops-web bind (127.0.0.1:8090 by default; `0.0.0.0` refused with a
message naming 0.9.0); pages GET / HEAD; `POST /api/actions/*` need the session cookie + `X-Ops-CSRF` token and a
loopback `Host` / `Origin`; GUI machine actions only on fake / scratch fleets; key text never shown; collector writes
never expire a pending approval.

See `CHANGES.md` for the S18 changes, deviations and verification, and `paste-blocks/PASTE-BLOCKS.md` for the blocks.
