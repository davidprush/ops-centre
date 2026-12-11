set -e -o pipefail
stop() { print -r -- "STOP: $*"; exit 1; }
print -r -- "step: rollback ops-collector launcher fix (restore the previous net.secondbrain.ops-collector.plist), $(TZ=America/New_York /bin/date '+%Y-%m-%d %H:%M ET')"
SW=$(/usr/sbin/sysctl -n vm.swapusage 2>/dev/null || print -r -- unknown)
print -r -- "swap (information only, never a stop): $SW"
H=${OPS_HOME:-$HOME}
LC=${OPS_LAUNCHCTL:-/bin/launchctl}
SKIP=${OPS_SKIP_LIVE_POLL:-0}
LABEL=net.secondbrain.ops-collector
PLIST="$H/Library/LaunchAgents/$LABEL.plist"
BKROOT="$H/.local/share/ops-centre/backups"
LATEST="$BKROOT/collector-launcher-latest.txt"

if [[ -n ${1:-} ]]; then
  if [[ -d "$1" ]]; then BK="$1/$LABEL.plist"; else BK="$1"; fi
  print -r -- "backup (given on the command line): $BK"
else
  [[ -s "$LATEST" ]] || stop "$LATEST is missing; pass the backup path as the first argument. Nothing changed."
  BK=$(/usr/bin/head -n 1 "$LATEST")
  print -r -- "backup (from $LATEST): $BK"
fi
[[ -f "$BK" ]] || stop "backup $BK is missing. Nothing changed."
/usr/bin/plutil -lint "$BK" >/dev/null 2>&1 || stop "backup $BK does not pass plutil -lint. Nothing changed."
BK0=$(/usr/bin/plutil -extract ProgramArguments.0 raw -o - "$BK" 2>/dev/null || print -r -- unknown)
print -r -- "backup ProgramArguments[0]: $BK0"

print -r -- "step: save the current plist, then restore the backup"
TS=$(TZ=America/New_York /bin/date '+%Y%m%d-%H%M%S')
if [[ -f "$PLIST" ]]; then
  PRE="$BKROOT/collector-launcher-rollback-pre-$TS"
  N=1
  while [[ -e "$PRE" ]]; do PRE="$BKROOT/collector-launcher-rollback-pre-$TS-$N"; N=$((N + 1)); done
  /bin/mkdir -p "$PRE" || stop "could not create $PRE. Nothing changed."
  /bin/cp -p "$PLIST" "$PRE/$LABEL.plist" || stop "could not save the current plist. Nothing changed."
  print -r -- "current plist saved: $PRE/$LABEL.plist"
fi
/bin/mkdir -p "${PLIST:h}" || stop "could not create ${PLIST:h}."
TMP="$PLIST.restore.$$"
/bin/cp -p "$BK" "$TMP" || stop "could not stage the backup for restore. Plist unchanged."
/usr/bin/plutil -lint "$TMP" >/dev/null 2>&1 || { /bin/rm -f "$TMP"; stop "staged backup fails plutil -lint. Plist unchanged."; }
/bin/mv -f "$TMP" "$PLIST" || { /bin/rm -f "$TMP"; stop "could not put the backup in place."; }
/usr/bin/cmp -s "$BK" "$PLIST" || stop "restored plist does not match the backup byte for byte."
print -r -- "restored: $PLIST (byte-identical to $BK)"

print -r -- "step: reload the LaunchAgent"
UIDN=$(/usr/bin/id -u)
"$LC" bootout "gui/$UIDN/$LABEL" 2>/dev/null || true
/bin/sleep 1
"$LC" bootstrap "gui/$UIDN" "$PLIST" || stop "launchctl bootstrap of the restored plist failed. The plist itself is restored."
"$LC" kickstart -k "gui/$UIDN/$LABEL" || print -r -- "note: launchctl kickstart returned non-zero (RunAtLoad may still start it)"
print -r -- "LaunchAgent reloaded"

if [[ "$SKIP" == 0 ]]; then
  print -r -- "step: wait 6 seconds, then show status"
  /bin/sleep 6
  print -r -- "== running ops-collector / ops-web-launch processes =="
  /bin/ps -axo pid,ppid,etime,command | /usr/bin/python3 -c 'import os, sys
for i, line in enumerate(sys.stdin):
    names = [os.path.basename(t) for t in line.split()[3:]]
    if i == 0 or "ops-collector" in names or "ops-web-launch" in names:
        sys.stdout.write(line)'
  print -r -- "== fleet.json =="
  /usr/bin/python3 - "$H/Library/Application Support/ops-centre/fleet.json" <<'PY'
import json, sys
try:
    d = json.load(open(sys.argv[1]))
except Exception as e:
    print("  could not read fleet.json (%s)" % e)
    sys.exit(0)
print("updated_at=%s collector=%s this_mac=%s" % (d.get("updated_at"), d.get("collector"), d.get("this_mac")))
for h in d.get("hosts", []):
    print("  %-12s state=%-18s ep=%-12s fail=%s reason=%r" % (h.get("id"), h.get("state"), str(h.get("endpoint")), h.get("failures"), h.get("reason")))
PY
fi
print -r -- "rollback-ops-collector-launcher: DONE (plist restored from $BK)"
