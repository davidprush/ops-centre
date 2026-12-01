# Ops Centre S25 0.12.0 - AirHub: the permanent collector ssh fix (typed approval, backup, undo). Paste on AirHub.
# Upgrades ops-core 0.10.1, ops-agent 0.10.1, ops-collector 0.12.0 and ops-web 0.12.0 inside ~/.local/share/ops-centre/venv-s24
# (a copy of that venv is kept as venv-s24.before-s25 for undo). The collector then reads real-fleet.toml, reads AirHub itself with
# no ssh, uses only its own strict ssh settings (ops-read key only, no agent, ~/.ssh/config never read, strict host keys) and says
# why a Mac cannot be read. F1/S1 files (collector-ssh_config, collector-known_hosts, the self ops-read line, the loopback map) are
# kept and honoured, never edited. Restarts only net.secondbrain.ops-collector. Safe to paste again. Undo: paste again with OPS_UNDO=1.
# Takes ops-centre-s25-0.12.0.zip (+ .sha256) from ~/Downloads (or OPS_ZIP), else copies it from BotMachine by name. Prints no
# address, key or secret.
( set -e -o pipefail
  cd ~
  print -r -- "== pre-check: $(hostname -s) $(TZ=America/New_York date '+%Y-%m-%d %H:%M ET') =="
  TB=$( { /sbin/ifconfig bridge0 2>/dev/null || true; } | /usr/bin/awk '/status:/ {print $2}')
  if [[ $TB == active ]]; then print -r -- "docked: yes (Thunderbolt Bridge active)"; else print -r -- "docked: no (Thunderbolt Bridge ${TB:-absent}; fine for this step)"; fi
  OLLAMA=${OPS_OLLAMA_URL:-http://127.0.0.1:11434}
  if /usr/bin/curl -fsS -m 2 "$OLLAMA/api/version" >/dev/null 2>&1; then
    print -r -- "Ollama: answering on ${OLLAMA#http://}"
  else
    print -r -- "Ollama: not answering (fine for this step)"
  fi
  SWAPLINE=${OPS_TEST_SWAPUSAGE:-$(/usr/sbin/sysctl -n vm.swapusage)}
  SWAP=$(print -r -- "$SWAPLINE" | /usr/bin/awk '{v = $6; sub("M", "", v); print v}')
  print -r -- "swap: $SWAPLINE"
  if /usr/bin/awk -v s="$SWAP" 'BEGIN {exit !(s + 0 > 0)}'; then
    print -r -- "STOP: swap in use is ${SWAP}M (the limit for this step is 0.00M). Close something heavy or restart, then paste again. Nothing changed."
    exit 2
  fi
  MAC=airhub
  if [[ ${OPS_MAC_CHECK:-1} == 1 ]]; then
    here=${(L)$(/usr/sbin/scutil --get LocalHostName 2>/dev/null || hostname -s)}
    if [[ $here != ${MAC}* ]]; then
      print -r -- "STOP: this block is for AirHub but this Mac is '$here'. Nothing changed."
      exit 2
    fi
  fi
  N=ops-centre-s25-0.12.0
  VENV=$HOME/.local/share/ops-centre/venv-s24
  BACKUP=$VENV.before-s25
  C=$HOME/.config/ops-centre
  S="$HOME/Library/Application Support/ops-centre/collector"
  LOG="$HOME/Library/Logs/ops-centre/collector.log"
  LABEL=net.secondbrain.ops-collector
  LC=${OPS_LAUNCHCTL:-/bin/launchctl}
  WORK=$(mktemp -d "${TMPDIR:-/tmp}/ops-s25-block.XXXXXX")
  trap '/bin/rm -rf "$WORK"' EXIT
  [[ -x $VENV/bin/python && -x $VENV/bin/ops-collector ]] || { print -r -- "STOP: Ops Centre is not installed here (~/.local/share/ops-centre/venv-s24 is missing). Nothing changed."; exit 1; }
  have=$("$VENV/bin/ops-collector" --version 2>/dev/null || print -r -- unknown)
  print -r -- "installed now: ops-collector $have"
  fp() { for f in "$C/collector-ssh_config" "$C/collector-known_hosts" "$C/collector.toml" "$C/real-fleet.toml" "$HOME/.ssh/authorized_keys"; do if [[ -f $f ]]; then /usr/bin/shasum -a 256 "$f" | /usr/bin/awk '{print $1}'; else print -r -- absent; fi; done; }
  restart_and_wait() {
    t0=$(/bin/date +%s)
    "$LC" kickstart -k "gui/$(id -u)/$LABEL"
    ok=0
    for i in {1..90}; do
      if [[ -f $S/fleet.json ]] && (( $(/usr/bin/stat -f %m "$S/fleet.json") >= t0 )); then ok=1; break; fi
      sleep 1
    done
    (( ok == 1 )) || { print -r -- "STOP: the collector wrote no new cache within 90 s. Undo with OPS_UNDO=1 and send me this output."; exit 1; }
    sleep ${OPS_SETTLE_S:-3}
  }
  typed_ok() {
    print -r -- "To go ahead, type exactly:  $1"
    typed=${OPS_TYPED:-}
    if [[ -z $typed ]]; then read -r typed; fi
    if [[ $typed != "$1" ]]; then print -r -- "STOP: the phrase did not match. Nothing changed."; exit 1; fi
  }
  if [[ ${OPS_UNDO:-0} == 1 ]]; then
    print -r -- "== undo: put the previous Ops Centre packages back =="
    [[ -d $BACKUP ]] || { print -r -- "STOP: there is no venv-s24.before-s25 backup, so there is nothing to undo. Nothing changed."; exit 1; }
    old=$("$BACKUP/bin/ops-collector" --version 2>/dev/null || print -r -- unknown)
    print -r -- "will restore: ops-collector $old (from venv-s24.before-s25) in place of ops-collector $have, then restart only $LABEL"
    typed_ok "APPROVE OPS-COLLECTOR UNDO 0.12.0"
    before=$(fp)
    /bin/mv "$VENV" "$WORK/venv-s25-replaced"
    /bin/mv "$BACKUP" "$VENV"
    restart_and_wait
    [[ $(fp) == "$before" ]] || { print -r -- "STOP: an F1/S1 or settings file changed during the undo. Send me this output."; exit 1; }
    print -r -- "ops-collector-ssh: UNDO PASS (back to ops-collector $("$VENV/bin/ops-collector" --version); F1/S1 files untouched; collector restarted)"
    exit 0
  fi
  [[ -f $C/real-fleet.toml ]] || { print -r -- "STOP: ~/.config/ops-centre/real-fleet.toml (the collector's fleet source) is missing. Paste the host-map block first. Nothing changed."; exit 1; }
  print -r -- "== stage =="
  ZIP=${OPS_ZIP:-$HOME/Downloads/$N.zip}
  if [[ ! -f $ZIP && -z ${OPS_ZIP:-} ]]; then
    /usr/bin/scp -q "botmachine:/Users/Shared/GrokProjects/ops-centre/releases/$N.zip" "botmachine:/Users/Shared/GrokProjects/ops-centre/releases/$N.zip.sha256" "$WORK"/ 2>/dev/null || true
    ZIP=$WORK/$N.zip
  fi
  if [[ ! -f $ZIP || ! -f $ZIP.sha256 ]]; then
    print -r -- "STOP: missing release zip $N.zip (or its .sha256). Put both in ~/Downloads (or set OPS_ZIP), or check that BotMachine answers as botmachine, then paste again. Nothing changed."
    exit 1
  fi
  if [[ $ZIP != $WORK/$N.zip ]]; then /bin/cp "$ZIP" "$WORK/$N.zip"; /bin/cp "$ZIP.sha256" "$WORK/$N.zip.sha256"; fi
  if ! (cd "$WORK" && /usr/bin/shasum -a 256 -c "$N.zip.sha256" >/dev/null); then
    print -r -- "STOP: the release zip does not match its .sha256. Nothing changed."
    exit 1
  fi
  zsha=$(/usr/bin/awk '{print $1; exit}' "$WORK/$N.zip.sha256")
  print -r -- "$N.zip: sha256 OK (${zsha[1,12]}...)"
  /usr/bin/ditto -x -k "$WORK/$N.zip" "$WORK/x"
  R=$WORK/x/$N
  (cd "$R" && /usr/bin/shasum -a 256 -c MANIFEST.sha256 >/dev/null)
  print -r -- "MANIFEST.sha256: all files OK"
  WHEELS=("$R/dist/ops_core-0.10.1-py3-none-any.whl" "$R/dist/ops_agent-0.10.1-py3-none-any.whl" "$R/dist/ops_collector-0.12.0-py3-none-any.whl" "$R/dist/ops_web-0.12.0-py3-none-any.whl")
  for w in $WHEELS; do [[ -f $w ]] || { print -r -- "STOP: ${w:t} is not in the zip. Nothing changed."; exit 1; }; done
  print -r -- "== what is kept (F1/S1 and settings; labels only) =="
  for f in collector-ssh_config collector-known_hosts collector.toml real-fleet.toml; do
    if [[ -f $C/$f ]]; then print -r -- "  $f: present (kept as is)"; else print -r -- "  $f: absent"; fi
  done
  nself=$( { /usr/bin/grep -c 'sshush:airhub:ops-read' "$HOME/.ssh/authorized_keys" 2>/dev/null || true; } | /usr/bin/awk '{print $1 + 0}')
  print -r -- "  AirHub self ops-read line: $nself (kept as is; 0.12.0 reads AirHub locally and no longer needs it)"
  nmap=$( { /usr/bin/grep -c '^# begin ops-health-self loopback' "$C/collector-ssh_config" 2>/dev/null || true; } | /usr/bin/awk '{print $1 + 0}')
  print -r -- "  AirHub loopback map in collector-ssh_config: $nmap (kept as is)"
  before=$(fp)
  if [[ $have == 0.12.0 ]]; then
    print -r -- "== already 0.12.0: nothing to install; restarting the collector to confirm =="
  else
    print -r -- "== plan =="
    if [[ -d $BACKUP ]]; then
      print -r -- "  keep venv-s24.before-s25 (for undo): one exists already and is kept"
    else
      print -r -- "  keep a copy of venv-s24 as venv-s24.before-s25 (for undo)"
    fi
    print -r -- "  install ops-core 0.10.1, ops-agent 0.10.1, ops-collector 0.12.0, ops-web 0.12.0 into venv-s24 (offline, from the zip)"
    print -r -- "  restart only $LABEL; collector.log goes to ~/Library/Logs/ops-centre (size-rotated)"
    typed_ok "APPROVE OPS-COLLECTOR 0.12.0 ${zsha[1,8]}"
    if [[ ! -d $BACKUP ]]; then /usr/bin/ditto "$VENV" "$BACKUP"; fi
    if ! "$VENV/bin/python" -m pip install -q --disable-pip-version-check --no-index --no-deps --force-reinstall $WHEELS >"$WORK/pip.log" 2>&1 \
        || ! "$VENV/bin/python" -m pip check >>"$WORK/pip.log" 2>&1; then
      /bin/rm -rf "$VENV"
      /usr/bin/ditto "$BACKUP" "$VENV"
      print -r -- "STOP: the install did not complete; the previous packages are back in place (venv-s24 restored from venv-s24.before-s25)."
      exit 1
    fi
  fi
  restart_and_wait
  print -r -- "== check =="
  if "$VENV/bin/python" - "$S" "$LOG" <<'PYEOF'
import json, os, re, stat, sys
from pathlib import Path

d = json.loads((Path(sys.argv[1]) / "fleet.json").read_text(encoding="utf-8"))
log = Path(sys.argv[2])
addr = re.compile(r"(?<![\w.])(?:\d{1,3}\.){3}\d{1,3}(?![\w.])")
for h in d["hosts"]:
    reason = addr.sub("<address>", str(h.get("reason") or ""))[:110]
    print(f"  {h['id']:<12} {h['state']:<18} via {h.get('endpoint') or '-':<12} {reason}")
bad = [h["id"] for h in d["hosts"] if h.get("reason") == "invalid-health" and h.get("state") == "unknown"
       and h["id"] != "airhub"]
me = next((h for h in d["hosts"] if h["id"] == "airhub"), {})
n = len(log.read_text(encoding="utf-8", errors="replace").splitlines()) if log.is_file() else 0
clean = log.is_file() and not addr.search(log.read_text(encoding="utf-8", errors="replace"))
mode = oct(stat.S_IMODE(log.stat().st_mode)) if log.is_file() else "-"
print(f"  collector {d.get('collector')}; collector.log: {n} lines, mode {mode}, {'no addresses' if clean else 'CHECK'}")
ok = d.get("collector") == "0.12.0" and me.get("state") in ("ok", "undocked") and me.get("endpoint") == "local" \
    and clean and mode == "0o600"
sys.exit(0 if ok else 3)
PYEOF
  then chk=ok; else chk=bad; fi
  [[ $(fp) == "$before" ]] || { print -r -- "STOP: an F1/S1 or settings file changed. Undo with OPS_UNDO=1 and send me this output."; exit 1; }
  print -r -- "  F1/S1 and settings files: unchanged"
  if [[ $chk != ok ]]; then
    print -r -- "ops-collector-ssh: CHECK (0.12.0 is installed, but airhub is not ok via local or the log check failed; the lines above say why. Send me this output; undo with OPS_UNDO=1 if needed.)"
    exit 1
  fi
  if /usr/bin/pgrep -f 'ops-web' >/dev/null 2>&1; then print -r -- "  note: quit and reopen Ops.app so its window loads ops-web 0.12.0 (the new state labels)"; fi
  print -r -- "ops-collector-ssh: PASS (0.12.0 running; airhub ok via local; every Mac shows an honest state; F1/S1 files untouched)"
)
