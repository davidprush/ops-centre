( set -e -o pipefail
  cd ~
  stop() { print -r -- "STOP: $*"; exit 1; }
  print -r -- "step: pre-check, $(TZ=America/New_York /bin/date '+%Y-%m-%d %H:%M ET')"
  TB=$( { /sbin/ifconfig bridge0 2>/dev/null || true; } | /usr/bin/awk '/status:/ {print $2}')
  if [[ $TB == active ]]; then print -r -- "docked: yes (Thunderbolt Bridge active)"; else print -r -- "docked: no (Thunderbolt Bridge ${TB:-absent}; fine for this step)"; fi
  OLLAMA=${OPS_OLLAMA_URL:-http://127.0.0.1:11434}
  if /usr/bin/curl -fsS -m 2 "$OLLAMA/api/version" >/dev/null 2>&1; then print -r -- "Ollama: answering"; else print -r -- "Ollama: not answering (fine for this step)"; fi
  if SWAPLINE=${OPS_TEST_SWAPUSAGE:-$(/usr/sbin/sysctl -n vm.swapusage)}; then :; else SWAPLINE=; fi
  if [[ -n $SWAPLINE ]]; then print -r -- "swap: $SWAPLINE (info only; this install or update does not stop on swap)"; else print -r -- "swap: could not read (sysctl vm.swapusage failed; info only, this install or update does not stop on swap)"; fi
  N=ops-centre-s28-0.13.1
  VENV=$HOME/.local/share/ops-centre/venv-s24
  BACKUP=$VENV.before-s28.1
  APP=$HOME/Applications/Ops.app
  APPBK=$HOME/.local/share/ops-centre/Ops.app.before-s28.1
  WEBURL=${OPS_WEB_URL:-http://127.0.0.1:8090}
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
  [[ -x $VENV/bin/python && -x $VENV/bin/ops-agent ]] || stop "Ops Centre is not installed here (~/.local/share/ops-centre/venv-s24 is missing). Paste the install block for this Mac first. Nothing changed."
  [[ -d $APP ]] || stop "Ops.app is not in ~/Applications. Paste the install block for this Mac first. Nothing changed."
  iv() { "$VENV/bin/python" -c 'import sys; from importlib.metadata import version; print(version(sys.argv[1]))' "$1" 2>/dev/null || print -r -- absent; }
  av() { /usr/bin/plutil -extract CFBundleShortVersionString raw "$1/Contents/Info.plist" 2>/dev/null || print -r -- unknown; }
  running() { /usr/bin/pgrep -u "$(/usr/bin/id -u)" -f "$APP/Contents/MacOS/Ops" >/dev/null 2>&1; }
  col=$(iv ops-collector)
  WANT=(ops-core 0.11.0 ops-agent 0.11.0 huddy-theme 0.2.1 ops-web 0.13.1)
  if [[ $MAC == airhub ]]; then
    if [[ $col == 0.12.1 || $col == 0.12.2 || $col == 0.13.0 || $col == 0.13.1 ]]; then :; else stop "AirHub runs ops-collector $col; 0.13.1 needs the 0.12.1 collector first (paste the 0.12.1 collector wrapper). Nothing changed."; fi
    WEBPORT=8090
  else
    WEBPORT=8091
  fi
  if [[ $col == absent ]]; then :; else WANT+=(ops-collector 0.13.1); fi
  if [[ $(iv ops-tui) == absent ]]; then :; else WANT+=(ops-tui 0.1.15); fi
  LCTL=${OPS_TEST_LAUNCHCTL:-/bin/launchctl}
  UIDN=$(/usr/bin/id -u)
  CFG=$HOME/.config/ops-centre
  CFGBK=$HOME/.local/share/ops-centre/config.before-s28.1
  LA=$HOME/Library/LaunchAgents/net.secondbrain.ops-web.plist
  AF=$HOME/.local/share/ops-centre/actions-fleet
  MIRROR_SRC=${OPS_MIRROR_SOURCE:-http://127.0.0.1:8090}
  webloaded() { "$LCTL" print "gui/$UIDN/net.secondbrain.ops-web" >/dev/null 2>&1; }
  SSHUSH=${OPS_TEST_SSHUSH:-$(command -v sshush 2>/dev/null || print -r -- "")}
  if [[ -z $SSHUSH && -x $HOME/.local/bin/sshush ]]; then SSHUSH=$HOME/.local/bin/sshush; fi
  if [[ -n $SSHUSH && -d $HOME/.local/share/sshush ]]; then :; else SSHUSH=; fi
  if webloaded; then :; else
    if /usr/bin/curl -fsS -m 2 "http://127.0.0.1:$WEBPORT/healthz" >/dev/null 2>&1; then
      stop "an ops-web started by hand answers on 127.0.0.1:$WEBPORT. Stop it (Ctrl-C in its window), then paste again, so the new LaunchAgent can serve that port. Nothing changed."
    fi
  fi
  if webloaded; then :; else
    PL=$(/usr/sbin/lsof -nP -iTCP:$WEBPORT -sTCP:LISTEN 2>/dev/null | /usr/bin/awk 'NR>1 {print $1; exit}' || true)
    if [[ -n $PL ]]; then stop "something else ($PL) already listens on 127.0.0.1:$WEBPORT, the port for the ops-web LaunchAgent on $MAC. Stop it or tell me, then paste again. Nothing changed."; fi
  fi
  print -r -- "installed now: ops-core $(iv ops-core), ops-agent $(iv ops-agent), ops-collector $col, ops-web $(iv ops-web), ops-tui $(iv ops-tui), huddy-theme $(iv huddy-theme), Ops.app $(av "$APP"), ops-web LaunchAgent $(webloaded && print -r -- loaded || print -r -- absent)"
  if WORK=$(/usr/bin/mktemp -d "${TMPDIR:-/tmp}/ops-s281-block.XXXXXX"); then :; else stop "could not make a staging folder in ${TMPDIR:-/tmp} (mktemp). Nothing changed."; fi
  trap '/bin/rm -rf "$WORK"' EXIT
  typed_ok() {
    print -r -- "To go ahead, type exactly:  $1"
    typed=${OPS_TYPED:-}
    if [[ -z $typed ]]; then if read -r typed; then :; else typed=""; fi; fi
    if [[ $typed == "$1" ]]; then :; else stop "the phrase did not match. Nothing changed."; fi
  }
  quit_first() { if running; then stop "Ops.app is open. Quit it (Cmd+Q), then paste again. Nothing changed."; fi; }
  if [[ ${OPS_UNDO:-0} == 1 ]]; then
    print -r -- "step: undo, put the packages and Ops.app from before 0.13.1 back"
    [[ -d $BACKUP && -d $APPBK ]] || stop "there is no venv-s24.before-s28.1 / Ops.app.before-s28.1 backup, so there is nothing to undo. Nothing changed."
    quit_first
    print -r -- "will restore: ops-agent $("$BACKUP/bin/python" -c 'from importlib.metadata import version; print(version("ops-agent"))' 2>/dev/null || print -r -- unknown) and Ops.app $(av "$APPBK") from the backups"
    typed_ok "APPROVE OPS 0.13.1 UNDO"
    if /bin/mv "$VENV" "$WORK/venv-s24-replaced"; then :; else stop "moving venv-s24 aside failed (mv). Nothing changed."; fi
    if /bin/mv "$BACKUP" "$VENV"; then :; else
      /bin/mv "$WORK/venv-s24-replaced" "$VENV" || print -r -- "  and putting it back failed too: run  mv \"$WORK/venv-s24-replaced\" ~/.local/share/ops-centre/venv-s24  before closing this window"
      stop "restoring venv-s24.before-s28.1 failed (mv); 0.13.1 is back in place. Send me this output."
    fi
    if /bin/mv "$APP" "$WORK/Ops.app-replaced" && /bin/mv "$APPBK" "$APP"; then :; else
      stop "the packages are restored, but putting Ops.app back failed (mv). Restore by hand: mv ~/.local/share/ops-centre/Ops.app.before-s28.1 ~/Applications/Ops.app"
    fi
    if webloaded; then "$LCTL" bootout "gui/$UIDN/net.secondbrain.ops-web" >/dev/null 2>&1 || true; fi
    if [[ -d $CFGBK ]]; then
      for f in ops-web-live.json deploy-live.json collector.toml; do
        if [[ -f $CFGBK/$f ]]; then /bin/cp -p "$CFGBK/$f" "$CFG/$f"; else /bin/rm -f "$CFG/$f"; fi
      done
      if [[ -f $CFGBK/net.secondbrain.ops-web.plist ]]; then /bin/cp -p "$CFGBK/net.secondbrain.ops-web.plist" "$LA"; "$LCTL" bootstrap "gui/$UIDN" "$LA" >/dev/null 2>&1 || true; else /bin/rm -f "$LA"; fi
      if [[ -f $CFGBK/actions-fleet-created ]]; then /bin/rm -rf "$AF"; fi
      /bin/rm -rf "$CFGBK"
      print -r -- "  config and the ops-web LaunchAgent: back to before 0.13.1"
    fi
    if [[ $MAC == airhub ]] && "$LCTL" print "gui/$UIDN/net.secondbrain.ops-collector" >/dev/null 2>&1; then "$LCTL" kickstart -k "gui/$UIDN/net.secondbrain.ops-collector" >/dev/null 2>&1 || true; print -r -- "  collector restarted on the restored packages"; fi
    print -r -- "ops-0.13.1: UNDO PASS (back to ops-agent $(iv ops-agent) and Ops.app $(av "$APP") on $MAC)"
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
  if /usr/bin/codesign --verify --deep --strict "$R/app/Ops.app" 2>/dev/null; then :; else stop "Ops.app in the zip fails its signature check (codesign). Nothing changed."; fi
  TODO=()
  for name ver in $WANT; do
    w=$R/dist/${name//-/_}-$ver-py3-none-any.whl
    [[ -f $w ]] || stop "${w:t} is not in the zip. Nothing changed."
    if [[ $(iv $name) == $ver ]]; then :; else TODO+=("$w"); fi
  done
  appnow=$(av "$APP")
  if (( ${#TODO} == 0 )) && [[ $appnow == 0.11.2 ]]; then
    print -r -- "step: already 0.13.1 here, nothing to install"
    hint="Nothing was installed by this run. Send me this output."
    if webloaded; then :; elif [[ -f $LA ]]; then
      if "$VENV/bin/ops-agent" launchd load --which web --plist-dir "$HOME/Library/LaunchAgents" --launchctl "$LCTL" >/dev/null; then print -r -- "  the ops-web LaunchAgent was not loaded: loaded it again (127.0.0.1:$WEBPORT)"; else stop "loading the ops-web LaunchAgent again failed (ops-agent launchd load). $hint"; fi
    fi
  else
    if [[ -e $BACKUP || -e $APPBK || -e $CFGBK ]]; then stop "venv-s24.before-s28.1 or Ops.app.before-s28.1 already exists but 0.13.1 is not fully installed. Move them aside and paste again, or send me this output. Nothing changed."; fi
    quit_first
    print -r -- "step: plan"
    print -r -- "  keep a copy of venv-s24 as venv-s24.before-s28.1 and of Ops.app as ~/.local/share/ops-centre/Ops.app.before-s28.1 (undo puts both back)"
    for w in $TODO; do print -r -- "  install ${${w:t}%-py3-none-any.whl} into venv-s24 (offline, from the zip)"; done
    print -r -- "  replace ~/Applications/Ops.app ($appnow) with Ops.app 0.11.2 (ad-hoc signed)"
    print -r -- "  keep copies of ops-web-live.json, deploy-live.json, collector.toml and the ops-web LaunchAgent in ~/.local/share/ops-centre/config.before-s28.1 (undo puts them back)"
    print -r -- "  write ~/.config/ops-centre/ops-web-live.json and deploy-live.json for $MAC (live Deploy, Models and the card launchers on this Mac only; every change still needs its own preview and typed phrase)"
    if [[ -n $SSHUSH ]]; then print -r -- "  Keys card: your SSHush state, read through sshush; key changes stay SSHush's own preview and typed phrase"; else print -r -- "  Keys card: sshush not found, so it stays off"; fi
    print -r -- "  install the ops-web LaunchAgent (net.secondbrain.ops-web) on 127.0.0.1:$WEBPORT only"
    if [[ $MAC == airhub ]]; then
      print -r -- "  data: ops-web reads the collector's own cache folder (state_dir and hostmap from collector.toml, or what ops-web-live.json already names); 0.13.0 left them out, which is why its page was empty"
    else
      print -r -- "  data: this Mac has no collector, so ops-web mirrors AirHub's cache (read-only, every 20 s) from AirHub's ops-web at $MIRROR_SRC into ~/Library/Application Support/ops-centre/mirror"
      mc=$(/usr/bin/curl -s -m 3 -o /dev/null -w '%{http_code}' "$MIRROR_SRC/api/cache" 2>/dev/null || true)
      if [[ $mc == 200 ]]; then print -r -- "  AirHub's ops-web answers at $MIRROR_SRC (0.13.1 cache export): OK"; else print -r -- "  NOTE: AirHub's ops-web 0.13.1 does not answer at $MIRROR_SRC from here yet; the page shows offline until it does (paste this block on AirHub first, and check the route to AirHub)"; fi
    fi
    print -r -- "  Computer actions: plan and paste block on a scratch (dry-run) fleet in ~/.local/share/ops-centre/actions-fleet; running a live change from the page waits for S31 and your go"
    if [[ $MAC == airhub ]]; then print -r -- "  collector.toml: add the read-only keys feed (if sshush is here); restart the collector so the models / keys / tiles feeds start"; fi
    typed_ok "APPROVE OPS 0.13.1 ${zsha[1,8]}"
    if /usr/bin/ditto "$VENV" "$BACKUP"; then :; else
      /bin/rm -rf "$BACKUP"
      stop "copying venv-s24 to venv-s24.before-s28.1 failed (ditto). Nothing changed (the partial copy was removed)."
    fi
    if /usr/bin/ditto "$APP" "$APPBK"; then :; else
      /bin/rm -rf "$BACKUP" "$APPBK"
      stop "copying Ops.app to Ops.app.before-s28.1 failed (ditto). Nothing changed (the partial copies were removed)."
    fi
    restore_all() {
      if webloaded; then "$LCTL" bootout "gui/$UIDN/net.secondbrain.ops-web" >/dev/null 2>&1 || true; fi
      for f in ops-web-live.json deploy-live.json collector.toml; do
        if [[ -f $CFGBK/$f ]]; then /bin/cp -p "$CFGBK/$f" "$CFG/$f"; elif [[ -d $CFGBK ]]; then /bin/rm -f "$CFG/$f"; fi
      done
      if [[ -f $CFGBK/net.secondbrain.ops-web.plist ]]; then /bin/cp -p "$CFGBK/net.secondbrain.ops-web.plist" "$LA"; elif [[ -d $CFGBK ]]; then /bin/rm -f "$LA"; fi
      if [[ -f $CFGBK/actions-fleet-created ]]; then /bin/rm -rf "$AF"; fi
      /bin/rm -rf "$CFGBK"
      if /bin/mv "$VENV" "$WORK/venv-s24-failed" && /bin/mv "$BACKUP" "$VENV" && /bin/rm -rf "$APP" && /bin/mv "$APPBK" "$APP"; then
        stop "$1; the previous packages and Ops.app are back in place."
      fi
      stop "$1, and restoring failed too. Restore by hand: rm -rf ~/.local/share/ops-centre/venv-s24; mv ~/.local/share/ops-centre/venv-s24.before-s28.1 ~/.local/share/ops-centre/venv-s24; rm -rf ~/Applications/Ops.app; mv ~/.local/share/ops-centre/Ops.app.before-s28.1 ~/Applications/Ops.app"
    }
    if (( ${#TODO} > 0 )); then
      if "$VENV/bin/python" -m pip install -q --disable-pip-version-check --no-index --no-deps --force-reinstall $TODO >"$WORK/pip.log" 2>&1 && "$VENV/bin/python" -m pip check >>"$WORK/pip.log" 2>&1; then :; else
        print -r -- "  pip said: $(/usr/bin/tail -1 "$WORK/pip.log")"
        restore_all "the package install (pip) did not complete"
      fi
    fi
    if /bin/rm -rf "$APP" && /usr/bin/ditto "$R/app/Ops.app" "$APP" && /usr/bin/codesign --verify --deep --strict "$APP" 2>/dev/null; then :; else
      restore_all "copying Ops.app 0.11.2 into ~/Applications failed (ditto / codesign)"
    fi
    for name ver in $WANT; do [[ $(iv $name) == $ver ]] || restore_all "after the install $name reports $(iv $name), not $ver"; done
    print -r -- "step: config (S26-S30)"
    /bin/mkdir -p "$CFG" "$CFG/deploy/profiles" "$CFGBK" "$HOME/Library/LaunchAgents" "$HOME/Library/Logs/ops-centre"
    for f in ops-web-live.json deploy-live.json collector.toml; do if [[ -f $CFG/$f ]]; then /bin/cp -p "$CFG/$f" "$CFGBK/$f"; fi; done
    if [[ -f $LA ]]; then /bin/cp -p "$LA" "$CFGBK/net.secondbrain.ops-web.plist"; fi
    print -r -- '{"schema": "ops-deploy-live/1", "this_mac": "'$MAC'"}' > "$CFG/deploy-live.json"
    if [[ -f $AF/fleet.json ]]; then :; else
      if "$VENV/bin/ops-agent" relocate demo-fleet --fleet "$AF" >"$WORK/af.out" 2>&1; then : > "$CFGBK/actions-fleet-created"; else
        print -r -- "  ops-agent relocate demo-fleet said: $(/usr/bin/tail -1 "$WORK/af.out")"
        restore_all "writing the scratch fleet for the Computer actions panel failed (ops-agent relocate demo-fleet)"
      fi
    fi
    if "$VENV/bin/python" -c 'import json, os, sys, tomllib
cfg, mac, sshush, mirror_src = sys.argv[1:5]


def load(path, binary=False):
    try:
        with open(path, "rb" if binary else "r") as fh:
            return tomllib.load(fh) if binary else json.load(fh)
    except (OSError, ValueError):
        return {}


old = load(cfg + "/ops-web-live.json")
col = load(cfg + "/collector.toml", True)
agent = "~/.local/share/ops-centre/venv-s24/bin/ops-agent"
live = {"schema": "ops-web-live/1", "deploy_fleet": "~/.config/ops-centre/deploy-live.json", "models_agent": agent, "launch_agent": agent}
for key in ("research", "grokbot"):
    if os.path.isfile(cfg + "/" + key + ".json"):
        live[key + "_config"] = "~/.config/ops-centre/" + key + ".json"
if sshush:
    live.update(keys_sshush=sshush, keys_state="~/.local/share/sshush", keys_real=True)
if mac == "airhub":
    sd = col.get("state_dir") or old.get("state_dir")
    hm = col.get("hostmap") or old.get("hostmap") or "~/.config/ops-centre/hostmap.json"
    if sd:
        live["state_dir"] = str(sd)
    if os.path.isfile(os.path.expanduser(str(hm))):
        live["hostmap"] = str(hm)
else:
    mdir = "~/Library/Application Support/ops-centre/mirror"
    live.update(state_dir=mdir, hostmap=mdir + "/hostmap.json", mirror_source=mirror_src)
live["actions_fleet"] = "~/.local/share/ops-centre/actions-fleet"
live["actions_real_fleet"] = True
sys.stdout.write(json.dumps(live) + "\n")' "$CFG" "$MAC" "$SSHUSH" "$MIRROR_SRC" > "$WORK/live.json"; then :; else restore_all "writing ops-web-live.json failed (python)"; fi
    /bin/cp "$WORK/live.json" "$CFG/ops-web-live.json"
    /bin/chmod 600 "$CFG/ops-web-live.json" "$CFG/deploy-live.json"
    if [[ $MAC == airhub && -n $SSHUSH ]]; then
      if [[ -f $CFG/collector.toml ]] && /usr/bin/grep -q '^keys_sshush' "$CFG/collector.toml"; then :; else
        if [[ -f $CFG/collector.toml ]] && /usr/bin/grep -q '^\[' "$CFG/collector.toml"; then
          print -r -- "  collector.toml has [sections]; add keys_sshush / keys_state at its top by hand to turn the keys feed on"
        else
          print -r -- "keys_sshush = \"$SSHUSH\"" >> "$CFG/collector.toml"
          print -r -- 'keys_state = "~/.local/share/sshush"' >> "$CFG/collector.toml"
        fi
      fi
    fi
    if webloaded; then "$LCTL" bootout "gui/$UIDN/net.secondbrain.ops-web" >/dev/null 2>&1 || true; fi
    if "$VENV/bin/ops-web" plist --live-config "$CFG/ops-web-live.json" --exe "$VENV/bin/ops-web" --port "$WEBPORT" > "$WORK/web.plist" && "$VENV/bin/ops-agent" launchd write --which web --from "$WORK/web.plist" --plist-dir "$HOME/Library/LaunchAgents" >/dev/null && "$VENV/bin/ops-agent" launchd load --which web --plist-dir "$HOME/Library/LaunchAgents" --launchctl "$LCTL" >/dev/null; then :; else
      restore_all "installing the ops-web LaunchAgent failed (ops-web plist / ops-agent launchd)"
    fi
    print -r -- "  ops-web LaunchAgent: loaded on 127.0.0.1:$WEBPORT"
    if [[ $MAC == airhub ]] && "$LCTL" print "gui/$UIDN/net.secondbrain.ops-collector" >/dev/null 2>&1; then "$LCTL" kickstart -k "gui/$UIDN/net.secondbrain.ops-collector" >/dev/null 2>&1 || true; print -r -- "  collector restarted (models / keys / tiles feeds)"; fi
    hint="Undo: paste again with OPS_UNDO=1 (puts the packages and Ops.app from before 0.13.1 back)."
  fi
  print -r -- "step: check"
  fc=$(/usr/bin/env -i HOME="$HOME" PATH=/usr/bin:/bin:/usr/sbin:/sbin /bin/zsh -f -c '"$HOME/.local/bin/ops-agent" --version' 2>&1) || true
  [[ $fc == 0.11.0 ]] || stop "~/.local/bin/ops-agent does not report 0.11.0 under the forced-command PATH (got: ${fc[1,80]}). $hint"
  print -r -- "  ~/.local/bin/ops-agent resolves in a clean zsh: ops-agent $fc"
  if "$VENV/bin/ops-agent" local-view --html --theme slate >"$WORK/lv.html" 2>"$WORK/lv.err"; then :; else stop "ops-agent local-view --theme slate failed: $(/usr/bin/head -c 160 "$WORK/lv.err"). $hint"; fi
  /usr/bin/grep -q '#06090f' "$WORK/lv.html" && /usr/bin/grep -qi '#78c8dc' "$WORK/lv.html" || stop "the Slate offline view does not use the Slate colours. $hint"
  print -r -- "  offline local view in Slate: OK (Slate background and accent)"
  au=$("$VENV/bin/python" -c 'import sys; from importlib.metadata import metadata; print(metadata(sys.argv[1]).get("Author-email", ""))' ops-agent 2>/dev/null) || au=""
  if [[ $au == *"David P. Rush"* ]]; then :; else stop "the installed ops-agent does not name David P. Rush as its author. $hint"; fi
  print -r -- "  package author: David P. Rush (ops-agent metadata)"
  [[ $(av "$APP") == 0.11.2 ]] && /usr/bin/codesign --verify --deep --strict "$APP" 2>/dev/null || stop "~/Applications/Ops.app is not a valid Ops.app 0.11.2. $hint"
  print -r -- "  Ops.app 0.11.2: signature valid (ad-hoc)"
  [[ $(iv ops-web) == 0.13.1 ]] || stop "ops-web is not 0.13.1 in venv-s24. $hint"
  webloaded || stop "the ops-web LaunchAgent is not loaded. $hint"
  /usr/bin/grep -q '<string>127.0.0.1</string>' "$LA" || stop "the ops-web LaunchAgent does not bind 127.0.0.1. $hint"
  print -r -- "  ops-web LaunchAgent: loaded, 127.0.0.1:$WEBPORT only (no wildcard bind)"
  hz=""
  hzready() { if [[ $hz == *'"version": "0.13.1"'* ]]; then if [[ $hz == *'"starting": true'* ]]; then return 1; fi; return 0; fi; return 1; }
  WAITS=${OPS_TEST_WAITS:-30}
  i=0
  while (( i < WAITS )); do
    if hz=$(/usr/bin/curl -fsS -m 2 "http://127.0.0.1:$WEBPORT/healthz" 2>/dev/null) && hzready; then break; fi
    i=$((i+1))
    /bin/sleep 1
  done
  onoff() { if [[ $hz == *'"'$1'": "csrf-loopback"'* ]]; then print -r -- on; else print -r -- off; fi }
  if hzready; then
    print -r -- "  ops-web: answering, 0.13.1 (deploy $(onoff deploy), models $(onoff models), keys $(onoff keys), launchers $(onoff launch))"
  elif [[ $hz == *'"version": "0.13.1"'* ]]; then
    print -r -- "  ops-web: answering 0.13.1 on 127.0.0.1:$WEBPORT; its live parts are still being prepared (a slow start; check again in a minute with  curl -s 127.0.0.1:$WEBPORT/healthz)"
  else
    print -r -- "  ops-web: NOT answering on 127.0.0.1:$WEBPORT after $WAITS s"
    LP=$(/usr/sbin/lsof -nP -iTCP:$WEBPORT -sTCP:LISTEN 2>/dev/null | /usr/bin/awk 'NR>1 {print $1 " pid " $2}' | /usr/bin/head -2 || true)
    if [[ -n $LP ]]; then print -r -- "  port: $LP listens on 127.0.0.1:$WEBPORT"; else print -r -- "  port: nothing listens on 127.0.0.1:$WEBPORT"; fi
    LS=$("$LCTL" print "gui/$UIDN/net.secondbrain.ops-web" 2>/dev/null | /usr/bin/grep -E 'state =|runs =|last exit code' | /usr/bin/head -3 || true)
    if [[ -n $LS ]]; then print -r -- "  launchd: ${LS//$'\n'/; }"; fi
    IMP=$("$VENV/bin/python" -c 'import ops_web.cli' 2>&1 | /usr/bin/tail -1 || true)
    if [[ -z $IMP ]]; then print -r -- "  python: ops_web imports fine"; else print -r -- "  python: ${IMP[1,160]}"; fi
    LOGF=$HOME/Library/Logs/ops-centre/ops-web.log
    if [[ -f $LOGF ]]; then
      print -r -- "  log tail (redacted):"
      /usr/bin/tail -n 12 "$LOGF" | /usr/bin/sed -E -e 's/127[.]0[.]0[.]1/LOOP/g' -e 's/([0-9]{1,3}[.]){3}[0-9]{1,3}/<ip>/g' -e 's/LOOP/127.0.0.1/g' -e "s#$HOME#~#g" -e 's#/Users/[A-Za-z0-9._-]+#/Users/<user>#g' -e 's/[A-Za-z0-9-]+[.](local|ts[.]net)/<host>/g' -e 's/(key|token|secret|password|passwd)=[^ ]*/\1=<redacted>/g' | /usr/bin/cut -c1-200 | /usr/bin/sed 's/^/    | /'
    else
      print -r -- "  log: ~/Library/Logs/ops-centre/ops-web.log does not exist yet"
    fi
    stop "ops-web 0.13.1 is installed but is not answering on 127.0.0.1:$WEBPORT (details above); this is not a PASS. $hint"
  fi
  DWAIT=${OPS_TEST_WAITS_DATA:-60}
  i=0
  st=""
  while (( i < DWAIT )); do
    st=$(/usr/bin/curl -fsS -m 3 "http://127.0.0.1:$WEBPORT/api/state" 2>/dev/null | /usr/bin/grep -o '"read_only":true,"status":"[a-z]*"' | /usr/bin/head -1 || true)
    if [[ $st == *'"live"' ]]; then break; fi
    i=$((i+1))
    /bin/sleep 1
  done
  pst=offline
  if [[ $st == *'"live"' ]]; then pst=live; elif [[ $st == *'"stale"' ]]; then pst=stale; fi
  i=0
  page=""
  while (( i < WAITS )); do
    page=$(/usr/bin/curl -fsS -m 5 "http://127.0.0.1:$WEBPORT/" 2>/dev/null || true)
    if [[ -n $page ]]; then if [[ ${(L)page} == *"no --actions-fleet"* ]]; then :; else break; fi; fi
    i=$((i+1))
    /bin/sleep 1
  done
  if [[ -z $page || $pst == offline || ${(L)page} == *"collector offline"* ]]; then
    print -r -- "  page: http://127.0.0.1:$WEBPORT/ shows the collector as offline or has no data after $DWAIT s"
    print -r -- "  live config: $(/usr/bin/grep -oE '"(state_dir|hostmap|mirror_source)": "[^"]*"' "$CFG/ops-web-live.json" | /usr/bin/tr -s '[:space:]' ' ' | /usr/bin/sed "s#$HOME#~#g" || true)"
    MJ="$HOME/Library/Application Support/ops-centre/mirror/mirror.json"
    if [[ -f $MJ ]]; then print -r -- "  mirror: $(/bin/cat "$MJ")"; fi
    stop "ops-web 0.13.1 is installed and answering, but its page has no data (this is not a PASS). $hint"
  fi
  if [[ ${(L)page} == *"no --actions-fleet"* ]]; then
    stop "ops-web 0.13.1 is installed, but the Computer actions panel is off (this is not a PASS). $hint"
  fi
  if [[ $pst == stale ]]; then print -r -- "  WARN: the page shows the cache as stale (the collector, or AirHub's cache for the mirror, has not updated lately); the install itself is fine"; fi
  print -r -- "  page: / answers, data $pst, Computer actions panel on"
  print -r -- "ops-0.13.1: PASS on $MAC (ops-agent 0.11.0, ops-web 0.13.1 on 127.0.0.1:$WEBPORT, page data $pst, Ops.app 0.11.2; next: the David test checklist)"
)
