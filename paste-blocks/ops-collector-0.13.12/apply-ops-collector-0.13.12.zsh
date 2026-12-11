( set -e -o pipefail
  cd ~
  stop() { print -r -- "STOP: $*"; exit 1; }
  print -r -- "step: ops-collector 0.13.12 (short ControlMaster socket folder on AlphaPro and AirClient), $(TZ=America/New_York /bin/date '+%Y-%m-%d %H:%M ET')"
  here=${OPS_TEST_HOST:-${(L)$(/usr/sbin/scutil --get LocalHostName 2>/dev/null || /bin/hostname -s)}}
  case $here in
    alphapro*) MAC=alphapro ;;
    airclient*) MAC=airclient ;;
    airhub*) print -r -- "STOP: this block is for AlphaPro or AirClient; AirHub does not need it. Nothing changed."; exit 2 ;;
    *) print -r -- "STOP: this block is for AlphaPro or AirClient, and this Mac is '$here'. Nothing changed."; exit 2 ;;
  esac
  print -r -- "this Mac: $MAC"
  SW=${OPS_TEST_SWAPUSAGE:-$(/usr/sbin/sysctl -n vm.swapusage 2>/dev/null || print -r -- unknown)}
  print -r -- "swap (information only, never a stop): $SW"
  VENV=$HOME/.local/share/ops-centre/venv-s24
  CFG=$HOME/.config/ops-centre
  RF=$CFG/real-fleet-local.toml
  PY=$VENV/bin/python
  [[ -x $PY && -x $VENV/bin/ops-collector ]] || stop "Ops Centre is not installed here (~/.local/share/ops-centre/venv-s24 with ops-collector is missing). Nothing changed."
  [[ -f $RF ]] || stop "~/.config/ops-centre/real-fleet-local.toml is missing on this Mac. Nothing changed."
  iv() { "$PY" -c 'import sys; from importlib.metadata import version; print(version(sys.argv[1]))' "$1" 2>/dev/null || print -r -- absent; }
  LCTL=${OPS_TEST_LAUNCHCTL:-/bin/launchctl}
  UIDN=$(/usr/bin/id -u)
  LABEL=net.secondbrain.ops-collector
  STATE="$HOME/Library/Application Support/ops-centre"
  FJ=$STATE/fleet.json
  col=$(iv ops-collector); core=$(iv ops-core); web=$(iv ops-web); agent=$(iv ops-agent)
  print -r -- "installed now: ops-collector $col, ops-core $core, ops-web $web, ops-agent $agent"
  if [[ $col == 0.13.12 ]]; then stop "ops-collector 0.13.12 is already installed here. Nothing changed."; fi
  [[ $col == 0.13.11 ]] || stop "this Mac runs ops-collector $col; 0.13.12 updates 0.13.11 only. Nothing changed."
  [[ $core == 0.11.3 ]] || stop "this Mac runs ops-core $core; 0.13.12 expects ops-core 0.11.3. Nothing changed."
  [[ $web == 0.14.5 ]] || stop "this Mac runs ops-web $web, not 0.14.5. Nothing changed."
  N=ops-collector-0.13.12
  BMH=david@botmachine
  BMH=$BMH.local
  TD=${TMPDIR:-/tmp}
  TD=${TD%/}
  if WORK=$(/usr/bin/mktemp -d "$TD/ops-c1312.XXXXXX"); then :; else stop "could not make a staging folder (mktemp). Nothing changed."; fi
  trap '/bin/rm -rf "$WORK"' EXIT
  print -r -- "step: stage"
  if [[ -n ${OPS_ZIP:-} ]]; then
    [[ -f $OPS_ZIP && -f $OPS_ZIP.sha256 ]] || stop "OPS_ZIP $N.zip (or its .sha256) is missing. Nothing changed."
    /bin/cp "$OPS_ZIP" "$WORK/$N.zip" && /bin/cp "$OPS_ZIP.sha256" "$WORK/$N.zip.sha256" || stop "copying the zip failed (cp). Nothing changed."
  else
    /usr/bin/scp -q "$BMH:/Users/Shared/GrokProjects/ops-centre/releases/$N.zip" "$BMH:/Users/Shared/GrokProjects/ops-centre/releases/$N.zip.sha256" "$WORK"/ 2>/dev/null || stop "could not copy $N.zip from BotMachine ($BMH). Nothing changed."
  fi
  (cd "$WORK" && /usr/bin/shasum -a 256 -c "$N.zip.sha256" >/dev/null 2>&1) || stop "$N.zip does not match its .sha256. Nothing changed."
  zsha=$(/usr/bin/awk '{print $1; exit}' "$WORK/$N.zip.sha256")
  print -r -- "$N.zip: sha256 OK (${zsha[1,12]}...)"
  /usr/bin/ditto -x -k "$WORK/$N.zip" "$WORK/x" || stop "unpacking the zip failed (ditto). Nothing changed."
  R=$WORK/x/$N
  (cd "$R" && /usr/bin/shasum -a 256 -c MANIFEST.sha256 >/dev/null 2>&1) || stop "a file in the zip does not match MANIFEST.sha256. Nothing changed."
  print -r -- "MANIFEST.sha256: all files OK"
  WC=$R/dist/ops_collector-0.13.12-py3-none-any.whl
  [[ -f $WC ]] || stop "the 0.13.12 wheel is not in the zip. Nothing changed."
  SP=$("$PY" -c 'import sysconfig; print(sysconfig.get_paths()["purelib"])')
  [[ -d $SP/ops_collector && -d $SP/ops_core ]] || stop "ops_collector or ops_core is not in the venv-s24 site-packages. Nothing changed."
  fp() {
    for f in $CFG/*(N.) ; do /usr/bin/shasum -a 256 "$f" | /usr/bin/sed "s#  .*#  config/${f:t}#"; done
    for f in $HOME/.ssh/*(N.); do /usr/bin/shasum -a 256 "$f" | /usr/bin/sed "s#  .*#  ssh/${f:t}#"; done
    for f in $HOME/Library/LaunchAgents/net.secondbrain.*.plist(N); do /usr/bin/shasum -a 256 "$f" | /usr/bin/sed "s#  .*#  LaunchAgents/${f:t}#"; done
    for d in ops_core ops_web ops_agent huddy_theme ops_tui; do
      for p in $SP/${d}*(-/N) $SP/${d}*.dist-info(N/); do (cd "$p" && /usr/bin/find . -type f -print0 | LC_ALL=C /usr/bin/sort -z | /usr/bin/xargs -0 /usr/bin/shasum -a 256) | /usr/bin/sed "s#  \./#  site-packages/${p:t}/#"; done
    done
    if [[ -d $HOME/Applications/Ops.app ]]; then (cd "$HOME/Applications/Ops.app" && /usr/bin/find . -type f -print0 | LC_ALL=C /usr/bin/sort -z | /usr/bin/xargs -0 /usr/bin/shasum -a 256) | /usr/bin/sed 's#  \./#  Ops.app/#'; fi
  }
  fp > "$WORK/f0.txt"
  print -r -- "step: back up"
  TS=$(TZ=America/New_York /bin/date '+%Y%m%d-%H%M%S')
  BK=$HOME/.local/share/ops-centre/backups/$N-$TS
  /bin/mkdir -p "$BK/site-packages" || stop "could not create the backup folder. Nothing changed."
  /bin/chmod 700 "$HOME/.local/share/ops-centre/backups" "$BK"
  for p in $SP/ops_collector(-/N) $SP/ops_collector-*.dist-info(N/); do
    /usr/bin/ditto "$p" "$BK/site-packages/${p:t}" || stop "backing up ${p:t} failed (ditto). Nothing changed."
  done
  for s in ops-collector; do [[ -f $VENV/bin/$s ]] && /bin/cp -p "$VENV/bin/$s" "$BK/bin-$s"; done
  /bin/cp -p "$RF" "$BK/real-fleet-local.toml" || stop "backing up real-fleet-local.toml failed (cp). Nothing changed."
  print -r -- "$col $core" > "$BK/versions.txt"
  /bin/chmod 600 "$BK/real-fleet-local.toml"
  print -r -- "  backup: ~/.local/share/ops-centre/backups/${BK:t} (ops-collector $col; real-fleet-local.toml copied for reference only)"
  CHANGED=0
  restore() {
    if (( CHANGED )); then
      for p in $SP/ops_collector(-/N) $SP/ops_collector-*.dist-info(N/); do /bin/rm -rf "$p"; done
      for p in $BK/site-packages/*(N/); do /usr/bin/ditto "$p" "$SP/${p:t}"; done
      [[ -f $BK/bin-ops-collector ]] && /bin/cp -p "$BK/bin-ops-collector" "$VENV/bin/ops-collector"
      "$LCTL" kickstart -k "gui/$UIDN/$LABEL" >/dev/null 2>&1 || true
      stop "$1; the previous ops-collector $col is back in place."
    fi
    stop "$1; nothing was changed."
  }
  print -r -- "step: install ops-collector 0.13.12 (offline, into venv-s24; ops-core stays 0.11.3)"
  CHANGED=1
  "$PY" -m pip install -q --disable-pip-version-check --no-index --no-deps --force-reinstall --no-build-isolation "$WC" >"$WORK/pip.log" 2>&1 || { print -r -- "  pip said: $(/usr/bin/tail -1 "$WORK/pip.log")"; restore "the package install (pip) did not complete"; }
  "$PY" -m pip check >>"$WORK/pip.log" 2>&1 || { print -r -- "  pip check said: $(/usr/bin/tail -1 "$WORK/pip.log")"; restore "pip check reported a problem"; }
  [[ $(iv ops-collector) == 0.13.12 ]] || restore "after the install ops-collector reports $(iv ops-collector), not 0.13.12"
  [[ $(iv ops-core) == 0.11.3 ]] || restore "after the install ops-core reports $(iv ops-core), not 0.11.3"
  print -r -- "  installed: ops-collector $(iv ops-collector); ops-core $(iv ops-core) (not changed)"
  print -r -- "step: restart the collector only"
  T0=$(/bin/date +%s)
  "$LCTL" kickstart -k "gui/$UIDN/$LABEL" >/dev/null 2>&1 || restore "restarting $LABEL failed (launchctl kickstart)"
  WAITS=${OPS_TEST_WAITS:-20}
  summ() {
    "$PY" - "$FJ" "$MAC" <<'PYEOF'
import json, sys
from pathlib import Path
p = Path(sys.argv[1]); mac = sys.argv[2]
try:
    d = json.loads(p.read_text())
except Exception:
    print("WAIT fleet.json not readable yet"); sys.exit(0)
macs = d.get("hosts") or []
want = {"alphapro": ["alphapro", "airhub", "airclient", "botmachine"], "airclient": ["airclient", "airhub", "alphapro", "botmachine"]}[mac]
byid = {m.get("id"): m for m in macs}
ready = d.get("collector") == "0.13.12" and all(bool((byid.get(w) or {}).get("checked_at")) for w in want)
print("READY" if ready else "WAIT", "collector=" + str(d.get("collector")), "updated_at=" + str(d.get("updated_at")))
for m in macs:
    mid = m.get("id") or "?"
    ep = m.get("endpoint") or m.get("ep")
    why = m.get("reason")
    print(f"  {mid:<12} state={m.get('state')}  endpoint={ep}  reason={why if why is not None else '-'}")
PYEOF
  }
  i=0; S=""
  while (( i < WAITS )); do
    /bin/sleep 1
    if [[ -f $FJ ]] && (( $(/usr/bin/stat -f %m "$FJ") >= T0 )); then
      S=$(summ)
      [[ ${S%% *} == READY ]] && break
    fi
    i=$((i+1))
  done
  print -r -- "step: check"
  fp > "$WORK/f1.txt"
  if /usr/bin/cmp -s "$WORK/f0.txt" "$WORK/f1.txt"; then
    print -r -- "  real-fleet-local.toml, other settings, ~/.ssh, LaunchAgents, ops-core, ops-web, ops-agent, themes and Ops.app: byte-identical before and after ($(/usr/bin/wc -l < "$WORK/f0.txt" | /usr/bin/tr -d ' ') files compared)"
  else
    print -r -- "  these files differ after the run (names only):"
    /usr/bin/diff "$WORK/f0.txt" "$WORK/f1.txt" | /usr/bin/awk '/^[<>]/ { print "    " $3 }' | LC_ALL=C /usr/bin/sort -u | /usr/bin/head -12
    restore "files outside this step changed"
  fi
  [[ $(iv ops-web) == 0.14.5 ]] || restore "ops-web is $(iv ops-web), not 0.14.5"
  [[ $(iv ops-agent) == $agent ]] || restore "ops-agent changed"
  [[ $(iv ops-core) == 0.11.3 ]] || restore "ops-core is $(iv ops-core), not 0.11.3"
  print -r -- "  packages: ops-collector $(iv ops-collector), ops-core $(iv ops-core) (untouched), ops-web $(iv ops-web) (untouched), ops-agent $(iv ops-agent) (untouched)"
  if [[ -n $S ]]; then print -r -- "  fleet.json:"; print -r -- "$S" | /usr/bin/sed '1s/^READY /  /; 1s/^WAIT /  (not settled yet) /'; else print -r -- "  fleet.json: not rewritten within $WAITS s"; fi
  [[ ${S%% *} == READY ]] || print -r -- "  note: the collector had not yet reported 0.13.12 with every desk Mac and BotMachine polled after $WAITS s; it may settle on the next cycle. Undo: paste the 0.13.12 rollback block."
  print -r -- "ops-collector-0.13.12: DONE on $MAC (undo: rollback-ops-collector-0.13.12 block; backup ${BK:t})"
)
