( set -e -o pipefail
  cd ~
  stop() { print -r -- "STOP: $*"; exit 1; }
  print -r -- "step: pre-check, $(TZ=America/New_York /bin/date '+%Y-%m-%d %H:%M ET')"
  TB=$( { /sbin/ifconfig bridge0 2>/dev/null || true; } | /usr/bin/awk '/status:/ {print $2}')
  if [[ $TB == active ]]; then print -r -- "docked: yes (Thunderbolt Bridge active)"; else print -r -- "docked: no (Thunderbolt Bridge ${TB:-absent}; fine, this Mac no longer needs any other Mac)"; fi
  OLLAMA=${OPS_OLLAMA_URL:-http://127.0.0.1:11434}
  if /usr/bin/curl -fsS -m 2 "$OLLAMA/api/version" >/dev/null 2>&1; then print -r -- "Ollama: answering"; else print -r -- "Ollama: not answering (fine for this step)"; fi
  if SWAPLINE=${OPS_TEST_SWAPUSAGE:-$(/usr/sbin/sysctl -n vm.swapusage)}; then :; else SWAPLINE=; fi
  if [[ -n $SWAPLINE ]]; then print -r -- "swap: $SWAPLINE (info only; this install or update does not stop on swap)"; else print -r -- "swap: could not read (sysctl vm.swapusage failed; info only, this install or update does not stop on swap)"; fi
  N=ops-centre-s35-0.14.3
  VENV=$HOME/.local/share/ops-centre/venv-s24
  BACKUP=$VENV.before-s35.3
  BMH=david@botmachine
  BMH=$BMH.local
  here=${OPS_TEST_HOST:-${(L)$(/usr/sbin/scutil --get LocalHostName 2>/dev/null || /bin/hostname -s)}}
  case $here in
    airhub*) MAC=airhub ;;
    alphapro*) MAC=alphapro ;;
    airclient*) MAC=airclient ;;
    *) print -r -- "STOP: this block is for AirHub, AlphaPro or AirClient, and this Mac is '$here'. Nothing changed."; exit 2 ;;
  esac
  print -r -- "this Mac: $MAC"
  APP=$HOME/Applications/Ops.app
  [[ -x $VENV/bin/python && -x $VENV/bin/ops-agent && -x $VENV/bin/ops-web ]] || stop "Ops Centre 0.14.2 is not installed here (~/.local/share/ops-centre/venv-s24 with ops-web is missing). Paste the 0.14.2 wrapper first. Nothing changed."
  [[ -d $APP ]] || stop "Ops.app is not in ~/Applications. Paste the 0.14.2 wrapper first. Nothing changed."
  iv() { "$VENV/bin/python" -c 'import sys; from importlib.metadata import version; print(version(sys.argv[1]))' "$1" 2>/dev/null || print -r -- absent; }
  av() { /usr/bin/plutil -extract CFBundleShortVersionString raw "$1/Contents/Info.plist" 2>/dev/null || print -r -- unknown; }
  running() { /usr/bin/pgrep -u "$(/usr/bin/id -u)" -f "$APP/Contents/MacOS/Ops" >/dev/null 2>&1; }
  LCTL=${OPS_TEST_LAUNCHCTL:-/bin/launchctl}
  UIDN=$(/usr/bin/id -u)
  CFG=$HOME/.config/ops-centre
  CFGBK=$HOME/.local/share/ops-centre/config.before-s35.3
  LADIR=$HOME/Library/LaunchAgents
  LA=$LADIR/net.secondbrain.ops-web.plist
  LCA=$LADIR/net.secondbrain.ops-collector.plist
  SD="$HOME/Library/Application Support/ops-centre"
  MDIR=$SD/mirror
  CLT=$CFG/collector-local.toml
  RFL=$CFG/real-fleet-local.toml
  HM=$CFG/hostmap.json
  if [[ $MAC == airhub ]]; then WEBPORT=8090; else WEBPORT=8091; fi
  webloaded() { "$LCTL" print "gui/$UIDN/net.secondbrain.ops-web" >/dev/null 2>&1; }
  colloaded() { "$LCTL" print "gui/$UIDN/net.secondbrain.ops-collector" >/dev/null 2>&1; }
  ourcol() { [[ -f $LCA ]] && /usr/bin/grep -q 'collector-local.toml' "$LCA"; }
  shaof() { /usr/bin/shasum -a 256 "$1" | /usr/bin/cut -c1-64 }
  web=$(iv ops-web)
  col=$(iv ops-collector)
  print -r -- "installed now: ops-web $web, ops-collector $col, ops-agent $(iv ops-agent), Ops.app $(av "$APP"), ops-web LaunchAgent $(webloaded && print -r -- loaded || print -r -- absent), collector LaunchAgent $(colloaded && print -r -- loaded || print -r -- absent)"
  if [[ $web == 0.14.2 || $web == 0.14.3 ]]; then :; else stop "this Mac runs ops-web $web; 0.14.3 updates 0.14.2 only. Paste the 0.14.2 wrapper first, then this one. Nothing changed."; fi
  if [[ $MAC == airhub ]]; then
    if [[ $col == 0.13.8 || $col == 0.13.9 ]]; then :; else stop "AirHub runs ops-collector $col; 0.14.3 needs the 0.14.2 install (collector 0.13.8) first. Nothing changed."; fi
    colloaded || stop "AirHub's collector LaunchAgent (net.secondbrain.ops-collector) is not loaded. Paste the AirHub launchd block first. Nothing changed."
  else
    if ourcol; then :; elif colloaded || [[ -f $LCA ]]; then stop "a collector LaunchAgent that this block did not write is already on $MAC (~/Library/LaunchAgents/net.secondbrain.ops-collector.plist). Tell me about it before pasting again. Nothing changed."; fi
  fi
  TD=${TMPDIR:-/tmp}
  TD=${TD%/}
  if WORK=$(/usr/bin/mktemp -d "$TD/ops-s353-block.XXXXXX"); then :; else stop "could not make a staging folder in $TD (mktemp). Nothing changed."; fi
  trap '/bin/rm -rf "$WORK"' EXIT
  typed_ok() {
    print -r -- "To go ahead, type exactly:  $1"
    typed=${OPS_TYPED:-}
    if [[ -z $typed ]]; then if read -r typed; then :; else typed=""; fi; fi
    if [[ $typed == "$1" ]]; then :; else stop "the phrase did not match. Nothing changed."; fi
  }
  quit_first() { if running; then stop "Ops.app is open. Quit it (Cmd+Q), then paste again. Nothing changed."; fi; }
  restore_cfg() {
    [[ -d $CFGBK ]] || return 0
    if [[ $MAC == airhub ]]; then :; else
      if colloaded; then "$LCTL" bootout "gui/$UIDN/net.secondbrain.ops-collector" >/dev/null 2>&1 || true; fi
      /bin/rm -f "$LCA"
    fi
    if [[ -f $CFGBK/ops-web-live.json ]]; then /bin/cp -p "$CFGBK/ops-web-live.json" "$CFG/ops-web-live.json"; fi
    if [[ -f $CFGBK/collector-local-created ]]; then /bin/rm -f "$CLT"; fi
    if [[ -f $CFGBK/real-fleet-local-created ]]; then /bin/rm -f "$RFL"; fi
    if [[ -f $CFGBK/hostmap-created ]]; then /bin/rm -f "$HM"; fi
    /bin/rm -rf "$CFGBK"
  }
  restart_all() {
    if webloaded; then "$LCTL" kickstart -k "gui/$UIDN/net.secondbrain.ops-web" >/dev/null 2>&1 || true; fi
    if [[ $MAC == airhub ]] && colloaded; then "$LCTL" kickstart -k "gui/$UIDN/net.secondbrain.ops-collector" >/dev/null 2>&1 || true; fi
  }
  if [[ ${OPS_UNDO:-0} == 1 ]]; then
    print -r -- "step: undo, put Ops Centre 0.14.2 back (packages, ops-web config; AlphaPro and AirClient mirror AirHub again)"
    [[ -d $BACKUP ]] || stop "there is no venv-s24.before-s35.3 backup, so there is nothing to undo (this Mac is on ops-web $web). Nothing changed."
    quit_first
    print -r -- "will restore: ops-web $("$BACKUP/bin/python" -c 'from importlib.metadata import version; print(version("ops-web"))' 2>/dev/null || print -r -- unknown) from the backup"
    typed_ok "APPROVE OPS 0.14.3 UNDO"
    if /bin/mv "$VENV" "$WORK/venv-s24-replaced"; then :; else stop "moving venv-s24 aside failed (mv). Nothing changed."; fi
    if /bin/mv "$BACKUP" "$VENV"; then :; else
      /bin/mv "$WORK/venv-s24-replaced" "$VENV" || print -r -- "  and putting it back failed too: run  mv \"$WORK/venv-s24-replaced\" ~/.local/share/ops-centre/venv-s24  before closing this window"
      stop "restoring venv-s24.before-s35.3 failed (mv); 0.14.3 is back in place. Send me this output."
    fi
    restore_cfg
    print -r -- "  config: ops-web-live.json back to 0.14.2; the local collector files and LaunchAgent this block added are gone"
    restart_all
    if "$LCTL" print "gui/$UIDN/net.secondbrain.ops-agent" >/dev/null 2>&1; then "$LCTL" kickstart -k "gui/$UIDN/net.secondbrain.ops-agent" >/dev/null 2>&1 || true; fi
    print -r -- "ops-0.14.3: UNDO PASS (back to ops-web $(iv ops-web), ops-collector $(iv ops-collector) on $MAC)"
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
  WANT=(ops-web 0.14.3 ops-collector 0.13.9)
  TODO=()
  for name ver in $WANT; do
    w=$R/dist/${name//-/_}-$ver-py3-none-any.whl
    [[ -f $w ]] || stop "${w:t} is not in the zip. Nothing changed."
    if [[ $(iv $name) == $ver ]]; then :; else TODO+=("$w"); fi
  done
  hint="Undo: paste the 0.14.3 rollback wrapper (puts 0.14.2 back)."
  if (( ${#TODO} == 0 )) && { [[ $MAC == airhub ]] || { colloaded && ourcol; }; }; then
    print -r -- "step: already 0.14.3 here, nothing to install"
    hint="Nothing was installed by this run. Send me this output."
  else
    if [[ -e $BACKUP || -e $CFGBK ]]; then stop "venv-s24.before-s35.3 or config.before-s35.3 already exists but 0.14.3 is not fully installed. Paste the 0.14.3 rollback wrapper first, or send me this output. Nothing changed."; fi
    quit_first
    print -r -- "step: plan"
    print -r -- "  keep a copy of venv-s24 as venv-s24.before-s35.3 and of ops-web-live.json in ~/.local/share/ops-centre/config.before-s35.3 (the rollback wrapper puts both back)"
    for w in $TODO; do print -r -- "  install ${${w:t}%-py3-none-any.whl} into venv-s24 (offline, from the zip, no other package changes)"; done
    print -r -- "  Ops.app 0.12.2, ops-agent, ops-core, huddy-theme and ops-tui stay as they are; the look, layout and themes do not change (HUDdy stays the default, Slate is opt-in)"
    if [[ $MAC == airhub ]]; then
      print -r -- "  AirHub: its collector keeps reading this Mac locally and the other Macs as before; 0.13.9 reads this Mac first and then each other Mac within 20 s, so a Mac that is off or unresolved never holds up this Mac's own card; restart the collector"
    else
      print -r -- "  $MAC: run its own read-only collector (LaunchAgent net.secondbrain.ops-collector, ops-collector 0.13.9 run --real-fleet with ~/.config/ops-centre/collector-local.toml); it reads only this Mac, through ops-agent read-only, with no ssh, no key and no listener; writes its cache to ~/Library/Application Support/ops-centre"
      print -r -- "  $MAC: ops-web reads that local cache; mirror_ssh is dropped from ops-web-live.json, so this Mac no longer copies AirHub's cache (no airhub.local name lookups, no Thunderbolt needed). The other Macs' cards show not polled yet; this Mac's own card, the page and the banner depend on this Mac only"
      if [[ -f $HM ]]; then :; else print -r -- "  $MAC: write ~/.config/ops-centre/hostmap.json (the last copy mirrored from AirHub, or a names-only map if there is none)"; fi
    fi
    print -r -- "  the stale banner shows only when this Mac's own collector or its own sample is old (no AirHub mirror wording)"
    print -r -- "  restart the ops-web LaunchAgent (still 127.0.0.1:$WEBPORT only)"
    typed_ok "APPROVE OPS 0.14.3 ${zsha[1,8]}"
    if /usr/bin/ditto "$VENV" "$BACKUP"; then :; else
      /bin/rm -rf "$BACKUP"
      stop "copying venv-s24 to venv-s24.before-s35.3 failed (ditto). Nothing changed (the partial copy was removed)."
    fi
    /bin/mkdir -p "$CFG" "$CFGBK" "$LADIR" "$SD" "$HOME/Library/Logs/ops-centre"
    if [[ -f $CFG/ops-web-live.json ]]; then /bin/cp -p "$CFG/ops-web-live.json" "$CFGBK/ops-web-live.json"; fi
    restore_all() {
      restore_cfg
      if /bin/mv "$VENV" "$WORK/venv-s24-failed" && /bin/mv "$BACKUP" "$VENV"; then
        restart_all
        stop "$1; the 0.14.2 packages and config are back in place."
      fi
      stop "$1, and restoring failed too. Restore by hand: rm -rf ~/.local/share/ops-centre/venv-s24; mv ~/.local/share/ops-centre/venv-s24.before-s35.3 ~/.local/share/ops-centre/venv-s24"
    }
    if (( ${#TODO} > 0 )); then
      if "$VENV/bin/python" -m pip install -q --disable-pip-version-check --no-index --no-deps --force-reinstall $TODO >"$WORK/pip.log" 2>&1 && "$VENV/bin/python" -m pip check >>"$WORK/pip.log" 2>&1; then :; else
        print -r -- "  pip said: $(/usr/bin/tail -1 "$WORK/pip.log")"
        restore_all "the package install (pip) did not complete"
      fi
    fi
    for name ver in $WANT; do [[ $(iv $name) == $ver ]] || restore_all "after the install $name reports $(iv $name), not $ver"; done
    print -r -- "step: config"
    if [[ $MAC == airhub ]]; then :; else
      if [[ -f $HM ]]; then :; else
        if [[ -f $MDIR/hostmap.json ]]; then /bin/cp -p "$MDIR/hostmap.json" "$HM"; else
          if "$VENV/bin/python" -c 'import json, sys
names = (("airhub", "AirHub", "active"), ("alphapro", "AlphaPro", "active"), ("airclient", "AirClient", "active"), ("botmachine", "BotMachine", "active"), ("mediaserver", "MediaServer", "observe-only"))
ms = [{"name": n, "display_name": d, "model": None, "lan_address": None, "local_name": None, "thunderbolt_address": None, "link": "unknown", "ssh_alias": None, "status": s} for n, d, s in names]
sys.stdout.write(json.dumps({"schema": "ops-hostmap/1", "machines": ms}) + "\n")' > "$WORK/hostmap.json"; then /bin/cp "$WORK/hostmap.json" "$HM"; else restore_all "writing hostmap.json failed (python)"; fi
        fi
        /bin/chmod 600 "$HM"
        : > "$CFGBK/hostmap-created"
        print -r -- "  hostmap.json: written (names and the Mac list only; never printed)"
      fi
      if [[ -f $RFL ]]; then :; else : > "$CFGBK/real-fleet-local-created"; fi
      print -rl -- 'schema = "ops-real-fleet/1"' "this = \"$MAC\"" > "$RFL"
      if [[ -f $CLT ]]; then :; else : > "$CFGBK/collector-local-created"; fi
      print -rl -- "hostmap = \"$HM\"" "state_dir = \"$SD\"" "real_fleet = \"$RFL\"" "loopback_only = false" "agent = \"$VENV/bin/ops-agent\"" "log_file = \"$HOME/Library/Logs/ops-centre/collector.log\"" > "$CLT"
      /bin/chmod 600 "$RFL" "$CLT"
      print -r -- "  collector-local.toml and real-fleet-local.toml: this = $MAC, no read key, so only this Mac is read"
    fi
    if "$VENV/bin/python" -c 'import json, sys
cfg, mac, sd, hm = sys.argv[1:5]
try:
    with open(cfg + "/ops-web-live.json") as fh:
        live = json.load(fh)
except (OSError, ValueError):
    live = {"schema": "ops-web-live/1"}
live.pop("mirror_ssh", None)
if mac == "airhub":
    pass
else:
    live["state_dir"] = sd
    live["hostmap"] = hm
sys.stdout.write(json.dumps(live) + "\n")' "$CFG" "$MAC" "$SD" "$HM" > "$WORK/live.json"; then :; else restore_all "writing ops-web-live.json failed (python)"; fi
    /bin/cp "$WORK/live.json" "$CFG/ops-web-live.json"
    /bin/chmod 600 "$CFG/ops-web-live.json"
    if [[ $MAC == airhub ]]; then
      print -r -- "  ops-web-live.json: unchanged on AirHub except that a mirror_ssh entry, if any, is dropped"
    else
      print -r -- "  ops-web-live.json: state_dir is this Mac's own collector cache; mirror_ssh dropped"
      print -r -- "step: local collector LaunchAgent ($MAC)"
      if "$VENV/bin/ops-collector" plist --real-fleet > "$WORK/collector.plist"; then :; else restore_all "ops-collector plist failed"; fi
      /usr/bin/sed -i '' "s#<string>run</string><string>--real-fleet</string>#<string>--config</string><string>$CLT</string><string>run</string><string>--real-fleet</string>#" "$WORK/collector.plist"
      /usr/bin/grep -q 'collector-local.toml' "$WORK/collector.plist" || restore_all "the collector plist does not name collector-local.toml"
      /usr/bin/plutil -lint "$WORK/collector.plist" >/dev/null 2>&1 || restore_all "the collector plist does not pass plutil -lint"
      if "$VENV/bin/ops-agent" launchd write --which collector --from "$WORK/collector.plist" --plist-dir "$LADIR" >/dev/null && "$VENV/bin/ops-agent" launchd load --which collector --plist-dir "$LADIR" --launchctl "$LCTL" >/dev/null; then :; else
        restore_all "installing the collector LaunchAgent failed (ops-agent launchd)"
      fi
      print -r -- "  collector LaunchAgent: loaded (net.secondbrain.ops-collector, read-only, no listener, this Mac only)"
    fi
    restart_all
    if [[ $MAC == airhub ]]; then print -r -- "  collector restarted on 0.13.9"; fi
    print -r -- "  ops-web restarted on 0.14.3"
  fi
  print -r -- "step: check"
  [[ $(iv ops-web) == 0.14.3 && $(iv ops-collector) == 0.13.9 ]] || stop "ops-web 0.14.3 / ops-collector 0.13.9 are not both in venv-s24. $hint"
  print -r -- "  packages: ops-web 0.14.3, ops-collector 0.13.9; Ops.app $(av "$APP") unchanged"
  colloaded || stop "the collector LaunchAgent is not loaded on $MAC. $hint"
  print -r -- "  collector LaunchAgent: loaded"
  webloaded || stop "the ops-web LaunchAgent is not loaded. $hint"
  if /usr/bin/grep -q 'mirror_ssh' "$CFG/ops-web-live.json" 2>/dev/null; then stop "ops-web-live.json still names mirror_ssh. $hint"; fi
  print -r -- "  ops-web-live.json: no mirror_ssh"
  WAITS=${OPS_TEST_WAITS:-30}
  i=0
  hz=""
  while (( i < WAITS )); do
    if hz=$(/usr/bin/curl -fsS -m 2 "http://127.0.0.1:$WEBPORT/healthz" 2>/dev/null) && [[ $hz == *'"version": "0.14.3"'* ]]; then break; fi
    i=$((i+1))
    /bin/sleep 1
  done
  [[ $hz == *'"version": "0.14.3"'* ]] || stop "ops-web 0.14.3 is not answering on 127.0.0.1:$WEBPORT after $WAITS s. $hint"
  print -r -- "  ops-web: answering, 0.14.3 on 127.0.0.1:$WEBPORT"
  SDC=$("$VENV/bin/python" -c 'import json, os, sys
try:
    sd = json.load(open(sys.argv[1])).get("state_dir") or sys.argv[2]
except (OSError, ValueError):
    sd = sys.argv[2]
print(os.path.expanduser(str(sd)))' "$CFG/ops-web-live.json" "$SD" 2>/dev/null || print -r -- "$SD")
  DWAIT=${OPS_TEST_WAITS_DATA:-90}
  i=0
  st=""
  while (( i < DWAIT )); do
    st=$(/usr/bin/curl -fsS -m 3 "http://127.0.0.1:$WEBPORT/api/state" 2>/dev/null | /usr/bin/grep -o '"read_only":true,"status":"[a-z]*"' | /usr/bin/head -1 || true)
    if [[ $st == *'"live"' ]] && /usr/bin/grep -q "\"this_mac\":\"$MAC\"" "$SDC/fleet.json" 2>/dev/null; then break; fi
    i=$((i+1))
    /bin/sleep 1
  done
  if [[ $st == *'"live"' ]]; then :; else stop "the page is not live after $DWAIT s (status: ${st:-no answer}); this Mac's own collector has not written a fresh cache. $hint"; fi
  /usr/bin/grep -q "\"this_mac\":\"$MAC\"" "$SDC/fleet.json" 2>/dev/null || stop "the collector cache does not name $MAC as this Mac. $hint"
  own=$("$VENV/bin/python" -c 'import json, sys
d = json.load(open(sys.argv[1]))
h = [x for x in d.get("hosts", []) if x.get("id") == sys.argv[2]]
print(h[0].get("state") if h else "missing")' "$SDC/fleet.json" "$MAC" 2>/dev/null || print -r -- unreadable)
  [[ $own == ok || $own == undocked ]] || stop "this Mac's own card reads '$own', not ok or undocked. $hint"
  print -r -- "  page: live from this Mac's own collector; own card $own (no other Mac needed)"
  print -r -- "ops-0.14.3: PASS on $MAC (ops-web 0.14.3 on 127.0.0.1:$WEBPORT, ops-collector 0.13.9 local, page live, Ops.app $(av "$APP"))"
)
