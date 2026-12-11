( set -e -o pipefail
  cd ~
  stop() { print -r -- "STOP: $*"; exit 1; }
  print -r -- "step: rollback ops-collector 0.13.11 to 0.13.10, $(TZ=America/New_York /bin/date '+%Y-%m-%d %H:%M ET')"
  here=${OPS_TEST_HOST:-${(L)$(/usr/sbin/scutil --get LocalHostName 2>/dev/null || /bin/hostname -s)}}
  case $here in
    alphapro*) MAC=alphapro ;;
    airclient*) MAC=airclient ;;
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
  iv() { "$PY" -c 'import sys; from importlib.metadata import version; print(version(sys.argv[1]))' "$1" 2>/dev/null || print -r -- absent; }
  LCTL=${OPS_TEST_LAUNCHCTL:-/bin/launchctl}
  UIDN=$(/usr/bin/id -u)
  LABEL=net.secondbrain.ops-collector
  FJ="$HOME/Library/Application Support/ops-centre/fleet.json"
  N=ops-collector-0.13.11
  BKS=$HOME/.local/share/ops-centre/backups
  BK=""
  for b in $BKS/$N-*(N/On); do
    if [[ -f $b/real-fleet-local.toml && -d $b/site-packages && -f $b/versions.txt ]]; then BK=$b; break; fi
  done
  [[ -n $BK ]] || stop "there is no $N backup under ~/.local/share/ops-centre/backups, so there is nothing to roll back. Nothing changed."
  read -r OLDCOL OLDCORE < "$BK/versions.txt"
  print -r -- "installed now: ops-collector $(iv ops-collector), ops-core $(iv ops-core), ops-web $(iv ops-web)"
  print -r -- "backup: ~/.local/share/ops-centre/backups/${BK:t} (ops-collector $OLDCOL, ops-core $OLDCORE)"
  ls_pkg() { print -rl -- $1/$2(-/N) $1/$2-*.dist-info(N/); }
  for p in $(ls_pkg "$BK/site-packages" ops_collector) $(ls_pkg "$BK/site-packages" ops_core); do :; done
  [[ -d $BK/site-packages/ops_collector && -d $BK/site-packages/ops_core ]] || stop "the backup is incomplete (ops_collector or ops_core missing). Nothing changed."
  SP=$("$PY" -c 'import sysconfig; print(sysconfig.get_paths()["purelib"])')
  fp() {
    for f in $CFG/*(N.) ; do [[ ${f:t} == real-fleet-local.toml ]] && continue; /usr/bin/shasum -a 256 "$f" | /usr/bin/sed "s#  .*#  config/${f:t}#"; done
    for f in $HOME/.ssh/*(N.); do /usr/bin/shasum -a 256 "$f" | /usr/bin/sed "s#  .*#  ssh/${f:t}#"; done
    for f in $HOME/Library/LaunchAgents/net.secondbrain.*.plist(N); do /usr/bin/shasum -a 256 "$f" | /usr/bin/sed "s#  .*#  LaunchAgents/${f:t}#"; done
    for d in ops_web ops_agent huddy_theme ops_tui; do
      for p in $SP/${d}*(-/N) $SP/${d}*.dist-info(N/); do (cd "$p" && /usr/bin/find . -type f -print0 | LC_ALL=C /usr/bin/sort -z | /usr/bin/xargs -0 /usr/bin/shasum -a 256) | /usr/bin/sed "s#  \./#  site-packages/${p:t}/#"; done
    done
    if [[ -d $HOME/Applications/Ops.app ]]; then (cd "$HOME/Applications/Ops.app" && /usr/bin/find . -type f -print0 | LC_ALL=C /usr/bin/sort -z | /usr/bin/xargs -0 /usr/bin/shasum -a 256) | /usr/bin/sed 's#  \./#  Ops.app/#'; fi
  }
  TD=${TMPDIR:-/tmp}
  TD=${TD%/}
  if WORK=$(/usr/bin/mktemp -d "$TD/ops-c1311-rb.XXXXXX"); then :; else stop "could not make a staging folder (mktemp). Nothing changed."; fi
  trap '/bin/rm -rf "$WORK"' EXIT
  fp > "$WORK/f0.txt"
  print -r -- "step: restore ops-collector $OLDCOL, ops-core $OLDCORE and real-fleet-local.toml from the backup (offline)"
  for p in $SP/ops_collector(-/N) $SP/ops_collector-*.dist-info(N/) $SP/ops_core(-/N) $SP/ops_core-*.dist-info(N/); do /bin/rm -rf "$p"; done
  for p in $BK/site-packages/*(N/); do /usr/bin/ditto "$p" "$SP/${p:t}" || stop "restoring ${p:t} failed (ditto). Send me this output."; done
  [[ -f $BK/bin-ops-collector ]] && /bin/cp -p "$BK/bin-ops-collector" "$VENV/bin/ops-collector"
  if [[ -f $RF ]]; then
    TMPF=$RF.ops-c1311.tmp
    /bin/cp -p "$BK/real-fleet-local.toml" "$TMPF" && /bin/chmod 600 "$TMPF" && /bin/mv -f "$TMPF" "$RF" || stop "restoring real-fleet-local.toml failed. Send me this output."
  else
    /bin/cp -p "$BK/real-fleet-local.toml" "$RF" && /bin/chmod 600 "$RF" || stop "restoring real-fleet-local.toml failed. Send me this output."
  fi
  print -r -- "step: restart the collector only"
  T0=$(/bin/date +%s)
  "$LCTL" kickstart -k "gui/$UIDN/$LABEL" >/dev/null 2>&1 || stop "restarting $LABEL failed (launchctl kickstart). The files are restored; send me this output."
  WAITS=${OPS_TEST_WAITS:-20}
  i=0; CV=""
  while (( i < WAITS )); do
    /bin/sleep 1
    if [[ -f $FJ ]] && (( $(/usr/bin/stat -f %m "$FJ") >= T0 )); then
      CV=$("$PY" -c 'import json,sys; print(json.load(open(sys.argv[1])).get("collector"))' "$FJ" 2>/dev/null || true)
      [[ $CV == $OLDCOL ]] && break
    fi
    i=$((i+1))
  done
  print -r -- "step: check"
  ok=1
  [[ $(iv ops-collector) == $OLDCOL ]] && print -r -- "  ops-collector $(iv ops-collector): restored" || { print -r -- "  ops-collector is $(iv ops-collector), expected $OLDCOL"; ok=0; }
  [[ $(iv ops-core) == $OLDCORE ]] && print -r -- "  ops-core $(iv ops-core): restored" || { print -r -- "  ops-core is $(iv ops-core), expected $OLDCORE"; ok=0; }
  /usr/bin/cmp -s "$RF" "$BK/real-fleet-local.toml" && print -r -- "  real-fleet-local.toml: byte-identical to the backup, mode $(/usr/bin/stat -f '%Lp' "$RF")" || { print -r -- "  real-fleet-local.toml differs from the backup"; ok=0; }
  "$PY" - "$RF" <<'PYEOF' || true
import re, sys
for l in open(sys.argv[1], "rb").read().split(b"\n"):
    if re.match(rb"^\s*peers\s*=", l):
        print("  restored " + l.strip().decode())
PYEOF
  fp > "$WORK/f1.txt"
  if /usr/bin/cmp -s "$WORK/f0.txt" "$WORK/f1.txt"; then
    print -r -- "  other settings, ~/.ssh, LaunchAgents, ops-web, ops-agent, themes and Ops.app: byte-identical before and after ($(/usr/bin/wc -l < "$WORK/f0.txt" | /usr/bin/tr -d ' ') files compared)"
  else
    print -r -- "  these files differ after the run (names only):"
    /usr/bin/diff "$WORK/f0.txt" "$WORK/f1.txt" | /usr/bin/awk '/^[<>]/ { print "    " $3 }' | LC_ALL=C /usr/bin/sort -u | /usr/bin/head -12
    ok=0
  fi
  print -r -- "  ops-web $(iv ops-web) (untouched); fleet.json collector=${CV:-not rewritten within $WAITS s}"
  (( ok )) || stop "the rollback check did not fully pass. Send me this output."
  print -r -- "ops-collector-0.13.11: ROLLBACK DONE on $MAC (ops-collector $OLDCOL, ops-core $OLDCORE; backup kept at ${BK:t})"
)
