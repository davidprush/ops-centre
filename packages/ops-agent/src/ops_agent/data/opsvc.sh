#!/bin/sh
# opsvc <action> [role] - the S14 relocation service helper (ops-agent 0.4.0). Installed per host as
# ~/.ops-relocate/bin/opsvc and run by the live relocation driver over ssh (/bin/sh -s, HOME set to the host HOME).
# Actions: facts | state | start | stop | ready | smoke. Each role has ~/.ops-relocate/services/<role>.env with
#   KIND=process  START=<command run with exec>  READY_FILE=<file the service rewrites when it is up>  SMOKE=<command>
#   KIND=launchd  LABEL=<launchd label>  PLIST=<plist path>  READY_FILE=...  SMOKE=...
#   APP=<app id>  VERSION_CMD=<command printing the app version>
# It reads and writes only under ~/.ops-relocate (pid files, logs) and starts or stops only the named role.
set -u
act=${1:-}
role=${2:-}
base="$HOME/.ops-relocate"
run="$base/run"
mkdir -p "$run" && chmod 700 "$run"

if [ "$act" = facts ]; then
  disk=$(/bin/df -k "$HOME" | /usr/bin/awk 'NR==2 {printf "%.2f", $4 / 1048576}')
  pg=$(/usr/sbin/sysctl -n hw.pagesize)
  ram=$(/usr/bin/vm_stat | /usr/bin/awk -v pg="$pg" '/Pages free|Pages inactive|Pages speculative/ {gsub("\\.", "", $NF); s += $NF} END {printf "%.2f", s * pg / 1073741824}')
  swap=$(/usr/sbin/sysctl -n vm.swapusage | /usr/bin/awk '{v = $6; sub("M", "", v); printf "%.2f", v}')
  if /usr/bin/curl -fsS -m 1 http://127.0.0.1:11434/api/version >/dev/null 2>&1; then oll=up; else oll=down; fi
  apps=""
  for f in "$base"/services/*.env; do
    [ -f "$f" ] || continue
    v=$( (. "$f"; /bin/sh -c "$VERSION_CMD" 2>/dev/null | /usr/bin/tail -1) )
    a=$( (. "$f"; printf '%s' "$APP") )
    [ -n "$apps" ] && apps="$apps,"
    apps="$apps\"$a\":\"$v\""
  done
  static=$(/bin/cat "$base/facts.json" 2>/dev/null || printf '{}')
  printf '{"disk_free_gb":%s,"ram_free_gb":%s,"swap_used_mb":%s,"ollama":"%s","lmstudio":"absent","apps":{%s},"ports_in_use":[],"static":%s}\n' \
    "$disk" "$ram" "$swap" "$oll" "$apps" "$static"
  exit 0
fi

conf="$base/services/$role.env"
case "$role" in ''|*/*|*..*) echo "opsvc: bad role" >&2; exit 4 ;; esac
[ -f "$conf" ] || { echo "opsvc: no service config for $role" >&2; exit 4; }
KIND="" START="" LABEL="" PLIST="" READY_FILE="" SMOKE=""
. "$conf"
pidf="$run/$role.pid"
alive() { [ -f "$pidf" ] && kill -0 "$(/bin/cat "$pidf")" 2>/dev/null; }
newer() { /usr/bin/awk -v a="$(/usr/bin/stat -f %Fm "$1")" -v b="$(/usr/bin/stat -f %Fm "$2")" 'BEGIN { exit !(a > b) }'; }
loaded() { /bin/launchctl print "gui/$(/usr/bin/id -u)/$LABEL" >/dev/null 2>&1; }

case "$KIND:$act" in
  process:state) if alive; then echo up; else echo down; fi ;;
  process:start)
    if ! alive; then
      ( trap "" HUP; exec /bin/sh -c "exec $START" ) </dev/null >"$run/$role.log" 2>&1 &
      echo $! > "$pidf"
      /bin/sleep 0.2
    fi
    if alive; then echo up; else echo down; exit 1; fi ;;
  process:stop)
    if alive; then
      kill "$(/bin/cat "$pidf")" 2>/dev/null || true
      i=0
      while alive && [ $i -lt 50 ]; do /bin/sleep 0.1; i=$((i + 1)); done
      if alive; then kill -9 "$(/bin/cat "$pidf")" 2>/dev/null || true; fi
    fi
    rm -f "$pidf"
    echo down ;;
  process:ready)
    if ! alive; then echo down
    elif [ -n "$READY_FILE" ] && [ -e "$READY_FILE" ] && newer "$READY_FILE" "$pidf"; then echo ok
    else echo starting; fi ;;
  launchd:state) if loaded; then echo up; else echo down; fi ;;
  launchd:start) loaded || /bin/launchctl bootstrap "gui/$(/usr/bin/id -u)" "$PLIST"; if loaded; then echo up; else echo down; exit 1; fi ;;
  launchd:stop) if loaded; then /bin/launchctl bootout "gui/$(/usr/bin/id -u)/$LABEL" || true; fi; echo down ;;
  launchd:ready)
    if ! loaded; then echo down
    elif [ -n "$READY_FILE" ] && [ -e "$READY_FILE" ]; then echo ok
    else echo starting; fi ;;
  *:smoke) if [ -n "$SMOKE" ] && /bin/sh -c "$SMOKE" >/dev/null 2>&1; then echo ok; else echo fail; exit 1; fi ;;
  *) echo "opsvc: unknown action $act for $KIND" >&2; exit 4 ;;
esac
