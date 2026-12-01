( set -e -o pipefail
  cd ~
  stop() { print -r -- "STOP: $*"; exit 1; }
  print -r -- "step: pre-check, $(TZ=America/New_York /bin/date '+%Y-%m-%d %H:%M ET')"
  TB=$( { /sbin/ifconfig bridge0 2>/dev/null || true; } | /usr/bin/awk '/status:/ {print $2}')
  if [[ $TB == active ]]; then print -r -- "docked: yes (Thunderbolt Bridge active)"; else print -r -- "docked: no (Thunderbolt Bridge ${TB:-absent}; fine for this step)"; fi
  OLLAMA=${OPS_OLLAMA_URL:-http://127.0.0.1:11434}
  if /usr/bin/curl -fsS -m 2 "$OLLAMA/api/version" >/dev/null 2>&1; then print -r -- "Ollama: answering"; else print -r -- "Ollama: not answering (fine for this step)"; fi
  if SWAPLINE=${OPS_TEST_SWAPUSAGE:-$(/usr/sbin/sysctl -n vm.swapusage)}; then :; else stop "reading swap (sysctl vm.swapusage) failed. Nothing changed."; fi
  SWAP=$(print -r -- "$SWAPLINE" | /usr/bin/awk '{v = $6; sub("M", "", v); print v}')
  print -r -- "swap: $SWAPLINE"
  [[ -n $SWAP ]] || stop "could not read swap use from: $SWAPLINE. Nothing changed."
  if /usr/bin/awk -v s="$SWAP" 'BEGIN {exit (s + 0 > 0) ? 0 : 1}'; then
    print -r -- "STOP: swap in use is ${SWAP}M (the limit for this step is 0.00M). Close something heavy or restart, then paste again. Nothing changed."
    exit 2
  fi
  N=ops-centre-s25-0.12.1
  VENV=$HOME/.local/share/ops-centre/venv-s24
  BACKUP=$VENV.before-s25.1
  C=$HOME/.config/ops-centre
  S="$HOME/Library/Application Support/ops-centre/collector"
  LOG="$HOME/Library/Logs/ops-centre/collector.log"
  LABEL=net.secondbrain.ops-collector
  LC=${OPS_LAUNCHCTL:-/bin/launchctl}
  BMH=david@botmachine
  BMH=$BMH.local
  [[ -x $VENV/bin/python && -x $VENV/bin/ops-collector ]] || stop "Ops Centre is not installed here (~/.local/share/ops-centre/venv-s24 is missing). Nothing changed."
  [[ -f $C/real-fleet.toml ]] || stop "~/.config/ops-centre/real-fleet.toml (the collector's fleet source) is missing. Paste the host-map block first. Nothing changed."
  if THIS=$("$VENV/bin/python" -c 'import sys, tomllib; print(tomllib.load(open(sys.argv[1], "rb")).get("this") or "")' "$C/real-fleet.toml" 2>/dev/null); then :; else stop "reading real-fleet.toml failed (python). Nothing changed."; fi
  [[ -n $THIS ]] || stop "real-fleet.toml names no engine Mac ('this'). Nothing changed."
  if [[ ${OPS_MAC_CHECK:-1} == 1 ]]; then
    here=${(L)$(/usr/sbin/scutil --get LocalHostName 2>/dev/null || /bin/hostname -s)}
    if [[ $here == ${THIS}* ]]; then :; else
      print -r -- "STOP: this block is for the engine Mac named in real-fleet.toml, and this Mac is not it. Nothing changed."
      exit 2
    fi
  fi
  if WORK=$(/usr/bin/mktemp -d "${TMPDIR:-/tmp}/ops-s25-block.XXXXXX"); then :; else stop "could not make a staging folder in ${TMPDIR:-/tmp} (mktemp). Nothing changed."; fi
  trap '/bin/rm -rf "$WORK"' EXIT
  have=$("$VENV/bin/ops-collector" --version 2>/dev/null || print -r -- unknown)
  print -r -- "installed now: ops-collector $have"
  bver() {
    local m=("$BACKUP"/lib/python3.*/site-packages/ops_collector-*.dist-info(N))
    if (( ${#m} == 1 )); then local v=${m[1]:t}; v=${v#ops_collector-}; print -r -- "${v%.dist-info}"; else print -r -- unknown; fi
  }
  fp() { for f in "$C/collector-ssh_config" "$C/collector-known_hosts" "$C/collector.toml" "$C/real-fleet.toml" "$HOME/.ssh/authorized_keys"; do if [[ -f $f ]]; then /usr/bin/shasum -a 256 "$f" | /usr/bin/awk '{print $1}'; else print -r -- absent; fi; done; }
  restart_and_wait() {
    t0=$(/bin/date +%s)
    if "$LC" kickstart -k "gui/$(id -u)/$LABEL" >"$WORK/launchctl.log" 2>&1; then :; else
      lrc=$?
      print -r -- "STOP: launchctl kickstart -k of $LABEL failed (exit $lrc). $1"
      exit 1
    fi
    ok=0
    for i in {1..90}; do
      if [[ -f $S/fleet.json ]] && (( $(/usr/bin/stat -f %m "$S/fleet.json") >= t0 )); then ok=1; break; fi
      sleep 1
    done
    (( ok == 1 )) || stop "the collector wrote no new cache within 90 s after the restart. $1"
    sleep ${OPS_SETTLE_S:-3}
  }
  typed_ok() {
    print -r -- "To go ahead, type exactly:  $1"
    typed=${OPS_TYPED:-}
    if [[ -z $typed ]]; then if read -r typed; then :; else typed=""; fi; fi
    if [[ $typed == "$1" ]]; then :; else stop "the phrase did not match. Nothing changed."; fi
  }
  if [[ ${OPS_UNDO:-0} == 1 ]]; then
    print -r -- "step: undo, put the packages from before 0.12.1 back"
    [[ -d $BACKUP ]] || stop "there is no venv-s24.before-s25.1 backup, so there is nothing to undo. Nothing changed."
    old=$(bver)
    print -r -- "will restore: ops-collector $old (from venv-s24.before-s25.1) in place of ops-collector $have, then restart only $LABEL"
    print -r -- "venv-s24.before-s25 (the backup from before 0.12.0), if present, is left as it is"
    typed_ok "APPROVE OPS-COLLECTOR UNDO 0.12.1"
    if before=$(fp); then :; else stop "reading the settings files (shasum) failed. Nothing changed."; fi
    if /bin/mv "$VENV" "$WORK/venv-s24-replaced"; then :; else stop "moving venv-s24 aside failed (mv). Nothing changed."; fi
    if /bin/mv "$BACKUP" "$VENV"; then :; else
      /bin/mv "$WORK/venv-s24-replaced" "$VENV" || print -r -- "  and putting it back failed too: run  mv \"$WORK/venv-s24-replaced\" ~/.local/share/ops-centre/venv-s24  before closing this window"
      stop "restoring venv-s24.before-s25.1 failed (mv); 0.12.1 is back in place. Send me this output."
    fi
    restart_and_wait "venv-s24 now holds ops-collector $old again. Start the collector with: launchctl kickstart -k gui/\$(id -u)/$LABEL"
    if after=$(fp); then :; else stop "reading the settings files (shasum) failed after the undo. Send me this output."; fi
    [[ $after == "$before" ]] || stop "an F1/S1 or settings file changed during the undo. Send me this output."
    print -r -- "ops-collector-ssh: UNDO PASS (back to ops-collector $("$VENV/bin/ops-collector" --version); F1/S1 files untouched; collector restarted)"
    exit 0
  fi
  print -r -- "step: stage"
  ZIP=${OPS_ZIP:-$HOME/Downloads/$N.zip}
  if [[ -f $ZIP || -n ${OPS_ZIP:-} ]]; then :; else
    if /usr/bin/scp -q "$BMH:/Users/Shared/GrokProjects/ops-centre/releases/$N.zip" "$BMH:/Users/Shared/GrokProjects/ops-centre/releases/$N.zip.sha256" "$WORK"/ 2>/dev/null; then :; else
      print -r -- "  copying $N.zip from BotMachine ($BMH) failed (scp exit $?)"
    fi
    ZIP=$WORK/$N.zip
  fi
  [[ -f $ZIP && -f $ZIP.sha256 ]] || stop "missing release zip $N.zip (or its .sha256). Put both in ~/Downloads (or set OPS_ZIP), or check that BotMachine answers as $BMH, then paste again. Nothing changed."
  if [[ $ZIP == $WORK/$N.zip ]]; then :; else
    if /bin/cp "$ZIP" "$WORK/$N.zip" && /bin/cp "$ZIP.sha256" "$WORK/$N.zip.sha256"; then :; else stop "copying the zip into the staging folder failed (cp). Nothing changed."; fi
  fi
  if (cd "$WORK" && /usr/bin/shasum -a 256 -c "$N.zip.sha256" >/dev/null 2>&1); then :; else stop "the release zip does not match its .sha256. Nothing changed."; fi
  zsha=$(/usr/bin/awk '{print $1; exit}' "$WORK/$N.zip.sha256")
  print -r -- "$N.zip: sha256 OK (${zsha[1,12]}...)"
  if /usr/bin/ditto -x -k "$WORK/$N.zip" "$WORK/x"; then :; else stop "unpacking the zip failed (ditto). Nothing changed."; fi
  R=$WORK/x/$N
  if (cd "$R" && /usr/bin/shasum -a 256 -c MANIFEST.sha256 >/dev/null 2>&1); then :; else stop "a file in the zip does not match MANIFEST.sha256. Nothing changed."; fi
  print -r -- "MANIFEST.sha256: all files OK"
  WHEELS=("$R/dist/huddy_theme-0.2.0-py3-none-any.whl" "$R/dist/ops_core-0.10.2-py3-none-any.whl" "$R/dist/ops_agent-0.10.2-py3-none-any.whl" "$R/dist/ops_collector-0.12.1-py3-none-any.whl" "$R/dist/ops_web-0.12.1-py3-none-any.whl")
  for w in $WHEELS; do [[ -f $w ]] || stop "${w:t} is not in the zip. Nothing changed."; done
  print -r -- "step: what is kept (F1/S1 and settings; labels only)"
  for f in collector-ssh_config collector-known_hosts collector.toml real-fleet.toml; do
    if [[ -f $C/$f ]]; then print -r -- "  $f: present (kept as is)"; else print -r -- "  $f: absent"; fi
  done
  nself=$( { /usr/bin/grep -c "sshush:${THIS}:ops-read" "$HOME/.ssh/authorized_keys" 2>/dev/null || true; } | /usr/bin/awk '{print $1 + 0}')
  print -r -- "  this Mac's self ops-read line: $nself (kept as is; the collector reads this Mac locally and does not need it)"
  nmap=$( { /usr/bin/grep -c '^# begin ops-health-self loopback' "$C/collector-ssh_config" 2>/dev/null || true; } | /usr/bin/awk '{print $1 + 0}')
  print -r -- "  loopback map in collector-ssh_config: $nmap (kept as is)"
  if before=$(fp); then :; else stop "reading the settings files (shasum) failed. Nothing changed."; fi
  if [[ $have == 0.12.1 ]]; then
    print -r -- "step: already 0.12.1, nothing to install; restarting the collector to confirm"
    hint="Nothing was installed by this run. Send me this output."
  else
    if [[ -d $BACKUP ]]; then stop "venv-s24.before-s25.1 already exists but 0.12.1 is not installed (found $have). Move that folder aside and paste again, or send me this output. Nothing changed."; fi
    print -r -- "step: plan"
    print -r -- "  keep a copy of venv-s24 as venv-s24.before-s25.1 (undo goes back to ops-collector $have)"
    if [[ -d $VENV.before-s25 ]]; then print -r -- "  venv-s24.before-s25 (from before 0.12.0) is left as it is"; fi
    print -r -- "  install ops-core 0.10.2, ops-agent 0.10.2, ops-collector 0.12.1, ops-web 0.12.1 (and huddy-theme 0.2.0) into venv-s24 (offline, from the zip)"
    print -r -- "  restart only $LABEL; collector.log goes to ~/Library/Logs/ops-centre (size-rotated)"
    typed_ok "APPROVE OPS-COLLECTOR 0.12.1 ${zsha[1,8]}"
    if /usr/bin/ditto "$VENV" "$BACKUP"; then :; else
      /bin/rm -rf "$BACKUP"
      stop "copying venv-s24 to venv-s24.before-s25.1 failed (ditto). Nothing changed (the partial copy was removed)."
    fi
    restore_venv() {
      if /bin/mv "$VENV" "$WORK/venv-s24-failed" && /bin/mv "$BACKUP" "$VENV"; then
        stop "$1; the previous packages are back in place (venv-s24 restored from venv-s24.before-s25.1)."
      fi
      stop "$1, and restoring failed too. Restore by hand: rm -rf ~/.local/share/ops-centre/venv-s24; mv ~/.local/share/ops-centre/venv-s24.before-s25.1 ~/.local/share/ops-centre/venv-s24"
    }
    if "$VENV/bin/python" -m pip install -q --disable-pip-version-check --no-index --no-deps --force-reinstall $WHEELS >"$WORK/pip.log" 2>&1 && "$VENV/bin/python" -m pip check >>"$WORK/pip.log" 2>&1; then :; else
      print -r -- "  pip said: $(/usr/bin/tail -1 "$WORK/pip.log")"
      restore_venv "the package install (pip) did not complete"
    fi
    now=$("$VENV/bin/ops-collector" --version 2>/dev/null || print -r -- unknown)
    [[ $now == 0.12.1 ]] || restore_venv "after the install ops-collector reports $now, not 0.12.1"
    hint="Undo: paste again with OPS_UNDO=1 (puts ops-collector $have back from venv-s24.before-s25.1)."
  fi
  restart_and_wait "$hint"
  print -r -- "step: check"
  if "$VENV/bin/python" - "$S" "$LOG" "$THIS" <<'PYEOF'
import json, re, stat, sys
from pathlib import Path

d = json.loads((Path(sys.argv[1]) / "fleet.json").read_text(encoding="utf-8"))
log = Path(sys.argv[2])
this = sys.argv[3]
addr = re.compile(r"(^|[^\w.])(?:\d{1,3}\.){3}\d{1,3}(?=[^\w.]|$)")
for h in d["hosts"]:
    reason = addr.sub(r"\1<address>", str(h.get("reason") or ""))[:110]
    print(f"  {h['id']:<12} {h['state']:<18} via {h.get('endpoint') or '-':<12} {reason}".rstrip())
me = next((h for h in d["hosts"] if h["id"] == this), {})
text = log.read_text(encoding="utf-8", errors="replace") if log.is_file() else ""
n = len(text.splitlines())
clean = log.is_file() and addr.search(text) is None
mode = format(stat.S_IMODE(log.stat().st_mode), "o") if log.is_file() else "-"
stale = [int(m.group(1)) for m in re.finditer(r"ssh: closed (\d+) stale connection", text)]
print(f"  collector {d.get('collector')}; collector.log: {n} lines, mode {mode}, {'no addresses' if clean else 'CHECK'}")
print(f"  stale ssh connections from an older collector closed at start: {stale[-1] if stale else 0}")
ok = d.get("collector") == "0.12.1" and me.get("state") in ("ok", "undocked") and me.get("endpoint") == "local" \
    and clean and mode == "600"
sys.exit(0 if ok else 3)
PYEOF
  then chk=ok; else
    crc=$?
    (( crc == 3 )) || stop "the check helper failed (python exit $crc). $hint"
    chk=bad
  fi
  if after=$(fp); then :; else stop "reading the settings files (shasum) failed after the restart. $hint"; fi
  [[ $after == "$before" ]] || stop "an F1/S1 or settings file changed. Undo with OPS_UNDO=1 and send me this output."
  print -r -- "  F1/S1 and settings files: unchanged"
  if [[ $chk == ok ]]; then :; else
    print -r -- "ops-collector-ssh: CHECK (0.12.1 is installed, but this Mac is not ok via local or the log check failed; the lines above say why. Send me this output; undo with OPS_UNDO=1 if needed.)"
    exit 1
  fi
  if /usr/bin/pgrep -f 'ops-web' >/dev/null 2>&1; then print -r -- "  note: quit and reopen Ops.app so its window loads ops-web 0.12.1"; fi
  print -r -- "ops-collector-ssh: PASS (0.12.1 running; this Mac ok via local; every Mac shows an honest state; F1/S1 files untouched)"
)
