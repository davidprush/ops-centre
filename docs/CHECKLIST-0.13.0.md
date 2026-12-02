# Ops Centre 0.13.0: David's test checklist (one page)

All times ET. Every step below is yours to run; nothing here was run on AirHub, AlphaPro or AirClient by Grok Bot.
Swap is only reported by the install block; it never stops on it.

## 1. Install (order: AirHub, then AlphaPro, then AirClient)
- [ ] Quit Ops.app (Cmd+Q). Stop any ops-web you started by hand (Ctrl-C in its window).
- [ ] Paste the wrapper (`paste-blocks/wrapper-ops-0.13.0.zsh`). Read the plan, then type the phrase it shows:
      `APPROVE OPS 0.13.0 <first 8 of the zip sha>`.
- [ ] Last line: `ops-0.13.0: PASS on <mac> (ops-agent 0.11.0, ops-web 0.13.0 on 127.0.0.1:<port>, Ops.app 0.11.2; ...)`.
      Port: AirHub 8090; AlphaPro and AirClient 8091 (their 8090 stays the S9 route to AirHub).
- [ ] The check line shows `ops-web: answering, 0.13.0 (deploy on, models on, keys on|off)`. Keys is on only where sshush
      and `~/.local/share/sshush` exist.

## 2. ops-web as a LaunchAgent (S26)
- [ ] Log out and in (or reboot): `curl -s 127.0.0.1:<port>/healthz` still answers without starting anything by hand.
- [ ] `launchctl print gui/$(id -u)/net.secondbrain.ops-web | grep -i state` shows running.
- [ ] AirHub, after a few minutes: the Models tiles and the Keys card fill from the collector (`models.json`, `keys.json`).

## 3. Live Deploy, this Mac only (S27)
- [ ] Deploy card header reads `live: this Mac only`. Choose a small profile, press Preview: a plan and a phrase appear.
- [ ] Type a wrong phrase: refused. Type the right one: it applies; Undo puts it back.
- [ ] Choosing another Mac in Deploy gives `live Macs are preview only; S27 live is this Mac only`.

## 4. Models and Research (S28)
- [ ] Models card: Pull on a small model shows the plan and `pull <model> on <host>`; the agent's swap guard can refuse it
      when swap is in use (that guard is for model runs and stays).
- [ ] Unload a loaded model: phrase `unload <model> on <host>`.
- [ ] Research: live jobs and the live role stay off until you set `allow_live` / `allow_live_role` in research.json yourself.

## 5. Keys and actions (S29)
- [ ] Keys card lists your real keys (read through sshush, never the key text). Any change is SSHush's own preview and phrase.
- [ ] A machine action that touches another Mac stops at the plan with a pointer to S31 / the paste block. NuzeHub stays locked.

## 6. TUI and launchers (S30)
- [ ] `ops`: the Library tab shows the tile (only if you set `library_dir` in collector.toml); `m` / `D` say what they do not do.
- [ ] `L` on a Mac opens Ghostty with btop on that Mac; `O` opens `ops` there.
- [ ] `ops-agent launch --mac alphapro --tool btop --dry-run` prints the command and runs nothing.

## 7. Undo (optional, any Mac)
- [ ] Run `export OPS_UNDO=1`, paste the wrapper, type `APPROVE OPS 0.13.0 UNDO`, then `unset OPS_UNDO`. Packages,
      Ops.app, live config and the LaunchAgent go back to 0.12.3. Paste the wrapper again (without OPS_UNDO) to return to 0.13.0.

Not in this release: S31 (the real relocation drill) waits for your go. Nothing was pushed to GitHub.
