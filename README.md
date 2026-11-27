# Ops Centre S13 0.3.0: relocation engine (dry-run only) + Relocation Pipeline card

Stage S13 of the Ops Centre: the Spec 2.1 §5.8 relocation engine (`ops-core` / `ops-agent` 0.3.0) and a read-only
Relocation Pipeline card in `ops-web` 0.3.0, with `Ops.app` 0.3.0. **Dry-run only:** the engine is hard-locked to a
loopback fake fleet of isolated fake HOMEs on one Mac; every real Mac, non-loopback address, pinned role and
observe-only target is refused. Built and verified on BotMachine only.

| folder | what |
|---|---|
| `dist/` | wheels and sdists: ops-core 0.3.0, ops-agent 0.3.0, ops-web 0.3.0, ops-collector 0.1.2, ops-tui 0.1.2, plus huddy-theme 0.1.0 byte-identical to S8; each with a `.sha256` |
| `app/Ops.app` | ad-hoc signed macOS app 0.3.0 (arm64, macOS 14+) |
| `paste-blocks/` | `PASTE-BLOCKS.md`, `block-botmachine.zsh`, `block-airhub.zsh`, `block-disable.zsh`, `test-blocks.zsh` |
| `docs/` | package READMEs (0.1.x text; S12 and S13 additions are in `CHANGES.md`) |
| `source/` | sources (tests excluded from the release zip) |

Relocation commands (dry-run fake fleet only; nothing runs from the web page):

```
ops-agent relocate demo-fleet --fleet DIR                       # build a loopback fake fleet (4 fake hosts)
ops-agent relocate plan --fleet DIR --role R --target fake-H    # plan + sha256 + the exact approval phrase
ops-agent relocate run --fleet DIR --plan SHA8 --approve 'APPROVE MOVE R fake-H SHA8'   # steps 1-8, rollback on failure
ops-agent relocate move-back --fleet DIR --role R               # move back to the kept source copy
ops-agent relocate finalise --fleet DIR --role R --approve 'APPROVE FINALISE R fake-H SHA8'   # never deletes the source
ops-agent relocate merge --fleet DIR --plans A,B --approve '...' --approve '...'   # batch: stop at the first failure
ops-agent relocate status --fleet DIR                           # lock holder, recent moves
ops-agent relocate export --fleet DIR --out relocation.json     # the ops-relocation-view/1 file the card reads
```

`MANIFEST.sha256` lists the sha256 of every file. See `CHANGES.md` for the verification record.
