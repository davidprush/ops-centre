# Ops Centre S14 0.4.0: relocation live driver + collector & replica drills

Stage S14 of the Ops Centre: the relocation engine gains a **live ssh / rsync driver** (`ops-core` / `ops-agent`
0.4.0), replica add / remove, and loopback drills that exercise the real driver end to end; `ops-web` 0.4.0 shows the
live / drill trace on the Relocation Pipeline card and replica status on the Library tile; `Ops.app` 0.4.0.
Built and verified on BotMachine only, against scratch `sshd` instances on 127.0.0.1 with isolated fake HOMEs.

| folder | what |
|---|---|
| `dist/` | wheels and sdists: ops-core 0.4.0, ops-agent 0.4.0, ops-web 0.4.0, ops-collector 0.1.3, ops-tui 0.1.3, plus huddy-theme 0.1.0 byte-identical to S8; each with a `.sha256` |
| `app/Ops.app` | ad-hoc signed macOS app 0.4.0 (arm64, macOS 14+) |
| `paste-blocks/` | `PASTE-BLOCKS.md`, `block-botmachine.zsh`, `block-airhub.zsh`, `block-drill-collector.zsh`, `block-drill-replica.zsh`, `block-drill-rollback.zsh`, `block-disable.zsh`, `test-blocks.zsh` |
| `docs/` | package READMEs (0.1.x text; S12-S14 additions are in `CHANGES.md`) |
| `source/` | sources (tests excluded from the release zip) |

Safety locks in 0.4.0:

- Live moves are enabled for `ops-collector` only; `nuzehub-server` live moves are **locked until S23** (dry-run plans
  stay available); every other role is dry-run only.
- Real fleet ids are refused unless a live fleet is opened with the explicit `--real-fleet` opt-in; the drills never use
  it. The ops-act key stays refuse-only (S3), so no cross-Mac move is possible with this release as installed.
- Every live move takes a checksummed pre-move backup on the source, keeps the source frozen 7 days (Move back /
  Finalise), journals to a mode-0600 scrubbed log, and excludes secret-pattern files at selection and at rsync.

Drills (each builds and removes its own scratch fleet under `${TMPDIR}`):

```
ops-agent relocate drill-collector     # Drill 1: ops-collector fake-airhub -> fake-alphapro -> back
ops-agent relocate drill-replica       # Drill 2: wikipedia-replica add (checksum, secrets excluded) + remove
ops-agent relocate drill-rollback      # injected failure + real sshd link drop at step 5
ops-agent relocate drill-all --export relocation.json   # Drill 1 + 2 on one fleet, card view written
ops-agent relocate replica-plan --fleet DIR --role R --target H --action add|remove
ops-agent relocate replica-run --fleet DIR --plan SHA8 --approve 'APPROVE ADD REPLICA R H SHA8'
```

The S13 commands (`demo-fleet`, `plan`, `run`, `move-back`, `finalise`, `merge`, `status`, `export`) are unchanged.

`MANIFEST.sha256` lists the sha256 of every file. See `CHANGES.md` for the verification record.
