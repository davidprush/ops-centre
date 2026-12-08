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
  N=ops-centre-s33-0.14.2
  VENV=$HOME/.local/share/ops-centre/venv-s24
  BACKUP=$VENV.before-s33.2
  APP=$HOME/Applications/Ops.app
  APPBK=$HOME/.local/share/ops-centre/Ops.app.before-s33.2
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
  WANT=(ops-core 0.11.2 ops-agent 0.11.4 huddy-theme 0.2.1 ops-web 0.14.2)
  if [[ $MAC == airhub ]]; then
    if [[ $col == 0.12.1 || $col == 0.12.2 || $col == 0.13.0 || $col == 0.13.1 || $col == 0.13.2 || $col == 0.13.3 || $col == 0.13.4 || $col == 0.13.5 || $col == 0.13.6 || $col == 0.13.7 || $col == 0.13.8 ]]; then :; else stop "AirHub runs ops-collector $col; 0.14.2 needs the 0.12.1 collector first (paste the 0.12.1 collector wrapper). Nothing changed."; fi
    WEBPORT=8090
  else
    WEBPORT=8091
  fi
  if [[ $col == absent ]]; then :; else WANT+=(ops-collector 0.13.8); fi
  if [[ $(iv ops-tui) == absent ]]; then :; else WANT+=(ops-tui 0.1.16); fi
  LCTL=${OPS_TEST_LAUNCHCTL:-/bin/launchctl}
  UIDN=$(/usr/bin/id -u)
  CFG=$HOME/.config/ops-centre
  CFGBK=$HOME/.local/share/ops-centre/config.before-s33.2
  LA=$HOME/Library/LaunchAgents/net.secondbrain.ops-web.plist
  AF=$HOME/.local/share/ops-centre/actions-fleet
  AHOST=${OPS_AIRHUB_HOST:-airhub.local}
  AUSER=${OPS_AIRHUB_USER:-$(/usr/bin/id -un)}
  MEX=$CFG/mirror-export
  MSSH=$CFG/mirror-ssh
  AK=$HOME/.ssh/authorized_keys
  XBIN=$HOME/.local/share/ops-centre/bin/ops-cache-export
  HAPP="$HOME/Applications/Ops Web.app"
  HEXE="$HAPP/Contents/MacOS/ops-web-launch"
  LSR=${OPS_TEST_LSREGISTER:-/System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/Support/lsregister}
  LSDONE=0
  treefp() { (cd "$1" && /usr/bin/find . -type f -print0 | LC_ALL=C /usr/bin/sort -z | /usr/bin/xargs -0 /usr/bin/shasum -a 256 | /usr/bin/shasum -a 256 | /usr/bin/cut -c1-64) }
  lsreg() { "$LSR" -f "$HAPP" >/dev/null 2>&1 || true; LSDONE=1; }
  ensure_helper() {
    local src="$R/app/Ops Web.app" had=0
    [[ -d $src ]] || stop "Ops Web.app is not in the zip. ${hint:-}"
    if [[ -d $HAPP ]]; then had=1; fi
    if (( had )) && /usr/bin/codesign --verify --deep --strict "$HAPP" 2>/dev/null && [[ $(treefp "$HAPP") == $(treefp "$src") ]]; then
      print -r -- "  Ops Web.app: already in ~/Applications and identical to the one in the zip, kept (same identity, so macOS does not ask again)"
    else
      if (( had )); then print -r -- "  Ops Web.app: the copy in ~/Applications differs from the zip's (or its signature is not valid): replacing it"; fi
      /bin/rm -rf "$HAPP"
      if /bin/mkdir -p "$HOME/Applications" && /usr/bin/ditto "$src" "$HAPP" && /usr/bin/codesign --verify --deep --strict "$HAPP" 2>/dev/null; then
        if (( had == 0 )) && [[ -d $CFGBK ]]; then : > "$CFGBK/helper-created"; fi
      else
        /bin/rm -rf "$HAPP"
        stop "copying Ops Web.app into ~/Applications failed (ditto / codesign). ${hint:-}"
      fi
    fi
    lsreg
    print -r -- "  Ops Web.app: in ~/Applications, signature valid (ad-hoc), registered with Launch Services (lsregister -f)"
  }
  MJ="$HOME/Library/Application Support/ops-centre/mirror/mirror.json"
  PARGS=()
  if [[ -n ${OPS_TEST_MIRROR_PORT:-} ]]; then PARGS=(-p "$OPS_TEST_MIRROR_PORT"); fi
  LNOK=0
  shaof() { /usr/bin/shasum -a 256 "$1" | /usr/bin/cut -c1-64 }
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
  TD=${TMPDIR:-/tmp}
  TD=${TD%/}
  if WORK=$(/usr/bin/mktemp -d "$TD/ops-s332-block.XXXXXX"); then :; else stop "could not make a staging folder in $TD (mktemp). Nothing changed."; fi
  trap '/bin/rm -rf "$WORK"' EXIT
  typed_ok() {
    print -r -- "To go ahead, type exactly:  $1"
    typed=${OPS_TYPED:-}
    if [[ -z $typed ]]; then if read -r typed; then :; else typed=""; fi; fi
    if [[ $typed == "$1" ]]; then :; else stop "the phrase did not match. Nothing changed."; fi
  }
  quit_first() { if running; then stop "Ops.app is open. Quit it (Cmd+Q), then paste again. Nothing changed."; fi; }
  restore_extra() {
    [[ -d $CFGBK ]] || return 0
    if [[ -f $CFGBK/ak-written ]]; then
      if [[ -f $AK && $(shaof "$AK") == $(<"$CFGBK/ak-written") ]]; then
        if [[ -f $CFGBK/authorized_keys ]]; then /bin/cp -p "$CFGBK/authorized_keys" "$AK"; else /bin/rm -f "$AK"; fi
      elif [[ -f $AK ]]; then
        /usr/bin/grep -v ' ops-mirror-export$' "$AK" > "$CFGBK/ak.filtered" || true
        /bin/cat "$CFGBK/ak.filtered" > "$AK"
      fi
      print -r -- "  authorized_keys: the mirror line is gone"
    fi
    if [[ -f $CFGBK/mirror-export-created ]]; then /bin/rm -rf "$MEX" "$XBIN"; fi
    if [[ -f $CFGBK/mirror-ssh-created ]]; then /bin/rm -rf "$MSSH"; fi
    if [[ -f $CFGBK/helper-created ]]; then "$LSR" -u "$HAPP" >/dev/null 2>&1 || true; /bin/rm -rf "$HAPP"; print -r -- "  Ops Web.app: unregistered from Launch Services and removed from ~/Applications"; fi
    if [[ -f $CFGBK/bridge/hostmap.path ]]; then /bin/cp -p "$CFGBK/bridge/hostmap.json.orig" "$(<"$CFGBK/bridge/hostmap.path")"; fi
    if [[ -f $CFGBK/bridge/real-fleet.path ]]; then /bin/cp -p "$CFGBK/bridge/real-fleet.toml.orig" "$(<"$CFGBK/bridge/real-fleet.path")"; fi
    if [[ -f $CFGBK/hostpin/collector-known_hosts.path ]]; then
      KHP=$(<"$CFGBK/hostpin/collector-known_hosts.path")
      if [[ -f $CFGBK/hostpin/collector-known_hosts.orig ]]; then /bin/cp -p "$CFGBK/hostpin/collector-known_hosts.orig" "$KHP"; else /bin/rm -f "$KHP"; fi
      print -r -- "  collector-known_hosts: back to before 0.14.2"
    fi
  }
  if [[ ${OPS_UNDO:-0} == 1 ]]; then
    print -r -- "step: undo, put the packages and Ops.app from before 0.14.2 back"
    [[ -d $BACKUP && -d $APPBK ]] || stop "there is no venv-s24.before-s33.2 / Ops.app.before-s33.2 backup, so there is nothing to undo. Nothing changed."
    quit_first
    print -r -- "will restore: ops-agent $("$BACKUP/bin/python" -c 'from importlib.metadata import version; print(version("ops-agent"))' 2>/dev/null || print -r -- unknown) and Ops.app $(av "$APPBK") from the backups"
    typed_ok "APPROVE OPS 0.14.2 UNDO"
    if /bin/mv "$VENV" "$WORK/venv-s24-replaced"; then :; else stop "moving venv-s24 aside failed (mv). Nothing changed."; fi
    if /bin/mv "$BACKUP" "$VENV"; then :; else
      /bin/mv "$WORK/venv-s24-replaced" "$VENV" || print -r -- "  and putting it back failed too: run  mv \"$WORK/venv-s24-replaced\" ~/.local/share/ops-centre/venv-s24  before closing this window"
      stop "restoring venv-s24.before-s33.2 failed (mv); 0.14.2 is back in place. Send me this output."
    fi
    if /bin/mv "$APP" "$WORK/Ops.app-replaced" && /bin/mv "$APPBK" "$APP"; then :; else
      stop "the packages are restored, but putting Ops.app back failed (mv). Restore by hand: mv ~/.local/share/ops-centre/Ops.app.before-s33.2 ~/Applications/Ops.app"
    fi
    if webloaded; then "$LCTL" bootout "gui/$UIDN/net.secondbrain.ops-web" >/dev/null 2>&1 || true; fi
    if [[ -d $CFGBK ]]; then
      for f in ops-web-live.json deploy-live.json collector.toml ops-app.json; do
        if [[ -f $CFGBK/$f ]]; then /bin/cp -p "$CFGBK/$f" "$CFG/$f"; else /bin/rm -f "$CFG/$f"; fi
      done
      if [[ -f $CFGBK/net.secondbrain.ops-web.plist ]]; then /bin/cp -p "$CFGBK/net.secondbrain.ops-web.plist" "$LA"; "$LCTL" bootstrap "gui/$UIDN" "$LA" >/dev/null 2>&1 || true; else /bin/rm -f "$LA"; fi
      if [[ -f $CFGBK/actions-fleet-created ]]; then /bin/rm -rf "$AF"; fi
      restore_extra
      /bin/rm -rf "$CFGBK"
      print -r -- "  config and the ops-web LaunchAgent: back to before 0.14.2"
    fi
    if [[ $MAC == airhub ]] && "$LCTL" print "gui/$UIDN/net.secondbrain.ops-collector" >/dev/null 2>&1; then "$LCTL" kickstart -k "gui/$UIDN/net.secondbrain.ops-collector" >/dev/null 2>&1 || true; print -r -- "  collector restarted on the restored packages"; fi
    if "$LCTL" print "gui/$UIDN/net.secondbrain.ops-agent" >/dev/null 2>&1; then "$LCTL" kickstart -k "gui/$UIDN/net.secondbrain.ops-agent" >/dev/null 2>&1 || true; print -r -- "  ops-agent sampler restarted (it runs the restored probe code)"; fi
    print -r -- "ops-0.14.2: UNDO PASS (back to ops-agent $(iv ops-agent) and Ops.app $(av "$APP") on $MAC)"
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
  if (( ${#TODO} == 0 )) && [[ $appnow == 0.12.2 ]]; then
    print -r -- "step: already 0.14.2 here, nothing to install"
    hint="Nothing was installed by this run. Send me this output."
    if webloaded; then :; elif [[ -f $LA ]]; then
      if "$VENV/bin/ops-agent" launchd load --which web --plist-dir "$HOME/Library/LaunchAgents" --launchctl "$LCTL" >/dev/null; then print -r -- "  the ops-web LaunchAgent was not loaded: loaded it again (127.0.0.1:$WEBPORT)"; else stop "loading the ops-web LaunchAgent again failed (ops-agent launchd load). $hint"; fi
    fi
  else
    if [[ -e $BACKUP || -e $APPBK || -e $CFGBK ]]; then stop "venv-s24.before-s33.2 or Ops.app.before-s33.2 already exists but 0.14.2 is not fully installed. Move them aside and paste again, or send me this output. Nothing changed."; fi
    quit_first
    if [[ $MAC == airhub ]]; then :; else
      BUNDLE=$WORK/bundle
      /bin/mkdir -p "$BUNDLE"
      if [[ -n ${OPS_MIRROR_BUNDLE:-} ]]; then
        if /bin/cp "$OPS_MIRROR_BUNDLE/id_ed25519" "$OPS_MIRROR_BUNDLE/known_hosts" "$BUNDLE/" 2>/dev/null; then :; else stop "OPS_MIRROR_BUNDLE does not hold id_ed25519 and known_hosts. Nothing changed."; fi
      else
        if /usr/bin/scp -q -o ConnectTimeout=8 "$AUSER@$AHOST:.config/ops-centre/mirror-export/id_ed25519" "$AUSER@$AHOST:.config/ops-centre/mirror-export/known_hosts" "$BUNDLE/" 2>/dev/null; then :; else
          stop "could not copy the read-only mirror key from AirHub ($AUSER@$AHOST). Paste this block on AirHub first (it makes the key), check that this Mac can ssh to AirHub as that user (or set OPS_AIRHUB_USER / OPS_AIRHUB_HOST), then paste again. Nothing changed."
        fi
      fi
      if /usr/bin/grep -q 'BEGIN OPENSSH PRIVATE KEY' "$BUNDLE/id_ed25519" && /usr/bin/grep -q '^ops-mirror-airhub ssh-ed25519 ' "$BUNDLE/known_hosts"; then :; else stop "what came from AirHub is not a mirror key with its host key line. Nothing changed."; fi
      /bin/chmod 600 "$BUNDLE/id_ed25519" "$BUNDLE/known_hosts"
      KHT=$BUNDLE/known_hosts
      pargs=()
      if [[ -n ${OPS_TEST_MIRROR_PORT:-} ]]; then
        pargs=(-p "$OPS_TEST_MIRROR_PORT")
        print -r -- "[ops-mirror-airhub]:$OPS_TEST_MIRROR_PORT $(/usr/bin/awk 'NR==1 {print $2, $3}' "$KHT")" >> "$KHT"
      fi
      pf=$(/usr/bin/ssh -F /dev/null -o BatchMode=yes -o IdentitiesOnly=yes -o IdentityAgent=none -o StrictHostKeyChecking=yes -o UserKnownHostsFile="$KHT" -o GlobalKnownHostsFile=/dev/null -o HostKeyAlias=ops-mirror-airhub -o CheckHostIP=no -o ConnectTimeout=5 -o LogLevel=ERROR -o ClearAllForwardings=yes -i "$BUNDLE/id_ed25519" -l "$AUSER" "${pargs[@]}" "$AHOST" ops-cache-export 2>/dev/null < /dev/null | /usr/bin/head -c 1 || true)
      if [[ $pf == "{" ]]; then print -r -- "  AirHub answers the mirror key at $AHOST (read-only export): OK"; else print -r -- "  NOTE: AirHub did not answer the mirror key at $AHOST from here yet (AirHub must be on 0.14.2 first); the page shows offline until it does"; fi
    fi
    print -r -- "step: plan"
    print -r -- "  keep a copy of venv-s24 as venv-s24.before-s33.2 and of Ops.app as ~/.local/share/ops-centre/Ops.app.before-s33.2 (undo puts both back)"
    for w in $TODO; do print -r -- "  install ${${w:t}%-py3-none-any.whl} into venv-s24 (offline, from the zip)"; done
    print -r -- "  replace ~/Applications/Ops.app ($appnow) with Ops.app 0.12.2 (one theme: View > Theme and the page switch agree and the choice is kept; ad-hoc signed)"
    print -r -- "  keep copies of ops-web-live.json, deploy-live.json, collector.toml and the ops-web LaunchAgent in ~/.local/share/ops-centre/config.before-s33.2 (undo puts them back)"
    print -r -- "  write ~/.config/ops-centre/ops-web-live.json and deploy-live.json for $MAC (live Deploy, Models and the card launchers on this Mac only; every change still needs its own preview and typed phrase)"
    if [[ -n $SSHUSH ]]; then print -r -- "  Keys card: your SSHush state, read through sshush; key changes stay SSHush's own preview and typed phrase"; else print -r -- "  Keys card: sshush not found, so it stays off"; fi
    print -r -- "  install the ops-web LaunchAgent (net.secondbrain.ops-web) on 127.0.0.1:$WEBPORT only"
    if [[ $MAC == airhub ]]; then :; else
      print -r -- "  only if macOS Local Network blocks the background ops-web (the page cannot read AirHub while Terminal can): put Ops Web.app in ~/Applications (registered with Launch Services; an identical copy already there is kept) and start the ops-web LaunchAgent through it, so macOS asks once for Ops Web (System Settings > Privacy & Security > Local Network); the check step then waits up to 90 s for your Allow. Nothing is granted for you; undo removes it"
    fi
    if [[ $MAC == airhub ]]; then
      print -r -- "  data: ops-web reads the collector's own cache folder (state_dir and hostmap from collector.toml, or what ops-web-live.json already names)"
      print -r -- "  AirHub, mirror key: make a read-only key pair in ~/.config/ops-centre/mirror-export (AlphaPro and AirClient copy it from here), a one-line script ~/.local/share/ops-centre/bin/ops-cache-export, and add ONE line to ~/.ssh/authorized_keys: restrict,command=ops-cache-export. That key can run only that script, which prints the collector cache; it cannot open a shell, forward a port or read anything else. AirHub's ops-web stays on 127.0.0.1 and no listener is added. Undo removes the line (the file goes back byte for byte)"
      print -r -- "  AirHub, tiles: add minecraft_server (BotMachine, port 25565) to collector.toml so the Minecraft tile shows the server state, version and player count (a read-only status ping; undo puts the old file back)"
      print -r -- "  AirHub, BotMachine: pin BotMachine's host key (SHA256:NSSnL1xOOJ1eUHxhMaVSJ5vOxU468zCk7hWJuebQdmU) for the collector in collector-known_hosts, only if BotMachine answers ssh-keyscan with exactly that key (a copy of the old file is kept for undo); the collector then reads BotMachine as grokbot with this Mac's ops-read key (put there by the ops-read installer), and BotMachine's stale Key not installed alert clears after the next good read"
      print -r -- "  AirHub, host map: when a Mac has no Thunderbolt Bridge address, look at bridge0 and write one only after that Mac's own pinned host key answers over ssh (never printed); name BotMachine botmachine.local; copies of the files it changes are kept for undo"
    else
      print -r -- "  data: this Mac has no collector, so ops-web mirrors AirHub's cache (read-only, every 20 s) over ssh: the read-only mirror key is copied from AirHub ($AUSER@$AHOST) into ~/.config/ops-centre/mirror-ssh (private); the Thunderbolt Bridge is tried first, then $AHOST; ops-web stays on 127.0.0.1 only. (0.13.1 asked this Mac's own loopback, which is not AirHub)"
    fi
    print -r -- "  Computer actions: plan and paste block on a scratch (dry-run) fleet in ~/.local/share/ops-centre/actions-fleet; running a live change from the page waits for S31 and your go"
    print -r -- "  Drives and tiles (read only): ops-agent 0.11.4 reports the Work and Models drives it finds (mounted, read-only, not mounted or check failed) (also an smb Work); on AirHub the collector 0.13.8 adds the Dirlume version, its index age and the Work SSD line (dirlume --version or the pipx venv) and the Time Machine latest backup (tmutil destinationinfo first; tmutil latestbackup only for a backup disk that is already mounted, by its mount point when there are several, the newest wins; nothing is ever mounted) to the tiles"
    print -r -- "  0.14.2: the five Mac cards keep their bars, roles, drives and launchers through a reload and every refresh, also on a Mac that mirrors AirHub (a partial or late copy of AirHub's data keeps the last good one), and nothing on the page moves after it first appears (ops-web 0.14.2 only)"
    print -r -- "  0.14.1 (kept): one theme (the page switch and Ops.app's View > Theme agree; the choice survives a click, a reload and a relaunch); Slate has the approved GitHub Dark colours again; a Thunderbolt cable pulled out shows as Wi-Fi on every card, the link strip, the footnote and the alerts within one cycle (ops-agent 0.11.4 reads the live bridge ports); every installed model is listed; Deploy names every out-of-date theme file; words instead of lone dashes; the Grok Bot window button is always beside the theme switch; Keys names Macs by their display names and its disabled buttons say why; the CPU / RAM / Swap rows line up; the actions panel never covers the link strip; 4 of 5 trusted while a host key is not pinned"
    print -r -- "  0.14.0 (kept): BotMachine is read as grokbot with the ops-read key and its stale alerts clear after a fresh read (ops-collector 0.13.8); Install on host refuses BotMachine and its fix text names the ops-read installer (ops-core 0.11.2); card, Live status and header read one status; a Thunderbolt timeout falls back to Wi-Fi; the link alert, link line and TB row agree; one swap threshold source and format (amber 1 GB, red 4 GB; the 300 MB guard is the model load guard) with a real bar scale; Keys and Deploy refresh and show the date; the Keys table names BotMachine for ops-read; Dirlume shows the Work SSD and index age; the default route is an installed model; Use on names the Mac; Deploy names the out-of-date themes; other Macs' cards have no launcher; no lone dashes; the Library rows line up; the Grok Bot window button sits beside the theme switch; GitHub Dark is now Slate"
    print -r -- "  0.13.11 (kept): drive chips say mounted / read-only / not mounted / check failed (ops-agent 0.11.3, never a bare absent), card and link strip agree on Thunderbolt, link labels never overlap, no Temp row without a reading, launcher buttons say why they are off, the keys table fits, Models shows the default route and a 300 MB swap guard (ops-core 0.11.1, now the model load guard), dry-run stand-ins hidden, Backups says why there is no snapshot age (ops-collector 0.13.7 on AirHub then), the key warning says what to do; the ops-agent sampler is restarted so it runs the installed probe code"
    print -r -- "  0.13.10 (kept): the Computer actions panel never covers card content at any window size (Ops.app at 1440x900 included): it follows the cards and is pinned to the bottom only while it fits below them (ops-web 0.14.2 only)"
    print -r -- "  0.13.9 (kept): in a window 800 px tall or less (1024x768) the Computer actions panel follows the cards instead of covering them (still pinned in Ops.app at 1440x900); host and path labels wrap at dots, slashes and spaces instead of an ellipsis (ops-web 0.14.2 only)"
    print -r -- "  0.13.8 (kept): the key-not-installed alert is amber like its badge; the Computer actions buttons stay whole at the bottom of the window (Ops.app at 1440x900); a role's full name wraps instead of an ellipsis (ops-web 0.14.2 only)"
    print -r -- "  0.13.7 (kept): Ops.app 0.12.0 opens this Mac's own ops-web (port $WEBPORT) and its offline view is a HUDdy card (memory in GB); the Thunderbolt route is used through AlphaPro's bridge (AirClient), Wi-Fi only when the cables are out; Work / Models drives read from the mount table (read only); calmer page (no mid-word breaks, key-not-installed points to SSHush, MediaServer neutral, alert dates, LM Studio 'not used' while Ollama answers)"
    print -r -- "  0.13.6 (kept): ops-web answers only a Host header of 127.0.0.1, localhost or [::1] (any other, or none, gets 421: a DNS-rebinding guard); ops-tui 0.1.16 Library tab (no 'ago' without an age, the Dirlume tile and the Drives card) and 16-colour bar contrast"
    if [[ $MAC == airhub ]]; then print -r -- "  collector.toml: add the read-only keys feed (if sshush is here); restart the collector so the models / keys / tiles feeds start"; fi
    typed_ok "APPROVE OPS 0.14.2 ${zsha[1,8]}"
    LNOK=1
    if /usr/bin/ditto "$VENV" "$BACKUP"; then :; else
      /bin/rm -rf "$BACKUP"
      stop "copying venv-s24 to venv-s24.before-s33.2 failed (ditto). Nothing changed (the partial copy was removed)."
    fi
    if /usr/bin/ditto "$APP" "$APPBK"; then :; else
      /bin/rm -rf "$BACKUP" "$APPBK"
      stop "copying Ops.app to Ops.app.before-s33.2 failed (ditto). Nothing changed (the partial copies were removed)."
    fi
    restore_all() {
      if webloaded; then "$LCTL" bootout "gui/$UIDN/net.secondbrain.ops-web" >/dev/null 2>&1 || true; fi
      for f in ops-web-live.json deploy-live.json collector.toml ops-app.json; do
        if [[ -f $CFGBK/$f ]]; then /bin/cp -p "$CFGBK/$f" "$CFG/$f"; elif [[ -d $CFGBK ]]; then /bin/rm -f "$CFG/$f"; fi
      done
      if [[ -f $CFGBK/net.secondbrain.ops-web.plist ]]; then /bin/cp -p "$CFGBK/net.secondbrain.ops-web.plist" "$LA"; elif [[ -d $CFGBK ]]; then /bin/rm -f "$LA"; fi
      if [[ -f $CFGBK/actions-fleet-created ]]; then /bin/rm -rf "$AF"; fi
      restore_extra
      /bin/rm -rf "$CFGBK"
      if /bin/mv "$VENV" "$WORK/venv-s24-failed" && /bin/mv "$BACKUP" "$VENV" && /bin/rm -rf "$APP" && /bin/mv "$APPBK" "$APP"; then
        stop "$1; the previous packages and Ops.app are back in place."
      fi
      stop "$1, and restoring failed too. Restore by hand: rm -rf ~/.local/share/ops-centre/venv-s24; mv ~/.local/share/ops-centre/venv-s24.before-s33.2 ~/.local/share/ops-centre/venv-s24; rm -rf ~/Applications/Ops.app; mv ~/.local/share/ops-centre/Ops.app.before-s33.2 ~/Applications/Ops.app"
    }
    if (( ${#TODO} > 0 )); then
      if "$VENV/bin/python" -m pip install -q --disable-pip-version-check --no-index --no-deps --force-reinstall $TODO >"$WORK/pip.log" 2>&1 && "$VENV/bin/python" -m pip check >>"$WORK/pip.log" 2>&1; then :; else
        print -r -- "  pip said: $(/usr/bin/tail -1 "$WORK/pip.log")"
        restore_all "the package install (pip) did not complete"
      fi
    fi
    if /bin/rm -rf "$APP" && /usr/bin/ditto "$R/app/Ops.app" "$APP" && /usr/bin/codesign --verify --deep --strict "$APP" 2>/dev/null; then :; else
      restore_all "copying Ops.app 0.12.2 into ~/Applications failed (ditto / codesign)"
    fi
    for name ver in $WANT; do [[ $(iv $name) == $ver ]] || restore_all "after the install $name reports $(iv $name), not $ver"; done
    print -r -- "step: config (S26-S30)"
    /bin/mkdir -p "$CFG" "$CFG/deploy/profiles" "$CFGBK" "$HOME/Library/LaunchAgents" "$HOME/Library/Logs/ops-centre"
    for f in ops-web-live.json deploy-live.json collector.toml ops-app.json; do if [[ -f $CFG/$f ]]; then /bin/cp -p "$CFG/$f" "$CFGBK/$f"; fi; done
    if [[ -f $LA ]]; then /bin/cp -p "$LA" "$CFGBK/net.secondbrain.ops-web.plist"; fi
    /bin/mkdir -p "$CFG"
    print -r -- "{\"url\": \"http://127.0.0.1:$WEBPORT/\"}" > "$CFG/ops-app.json"
    print -r -- "  Ops.app: opens this Mac's own ops-web on 127.0.0.1:$WEBPORT (~/.config/ops-centre/ops-app.json; undo puts the earlier file back)"
    print -r -- '{"schema": "ops-deploy-live/1", "this_mac": "'$MAC'"}' > "$CFG/deploy-live.json"
    if [[ -f $AF/fleet.json ]]; then :; else
      if "$VENV/bin/ops-agent" relocate demo-fleet --fleet "$AF" >"$WORK/af.out" 2>&1; then : > "$CFGBK/actions-fleet-created"; else
        print -r -- "  ops-agent relocate demo-fleet said: $(/usr/bin/tail -1 "$WORK/af.out")"
        restore_all "writing the scratch fleet for the Computer actions panel failed (ops-agent relocate demo-fleet)"
      fi
    fi
    if "$VENV/bin/python" -c 'import json, os, sys, tomllib
cfg, mac, sshush, auser, ahost, port = sys.argv[1:7]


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
    ssh = {"user": auser, "identity": "~/.config/ops-centre/mirror-ssh/id_ed25519", "known_hosts": "~/.config/ops-centre/mirror-ssh/known_hosts", "lan": ahost, "alias": "ops-mirror-airhub"}
    if port:
        ssh["port"] = int(port)
    live.update(state_dir=mdir, hostmap=mdir + "/hostmap.json", mirror_ssh=ssh)
live["actions_fleet"] = "~/.local/share/ops-centre/actions-fleet"
live["actions_real_fleet"] = True
sys.stdout.write(json.dumps(live) + "\n")' "$CFG" "$MAC" "$SSHUSH" "$AUSER" "$AHOST" "${OPS_TEST_MIRROR_PORT:-}" > "$WORK/live.json"; then :; else restore_all "writing ops-web-live.json failed (python)"; fi
    /bin/cp "$WORK/live.json" "$CFG/ops-web-live.json"
    /bin/chmod 600 "$CFG/ops-web-live.json" "$CFG/deploy-live.json"
    if [[ $MAC == airhub ]]; then
      print -r -- "step: mirror key and host map (AirHub)"
      /bin/mkdir -p "$MEX" "$HOME/.local/share/ops-centre/bin"
      /bin/chmod 700 "$MEX"
      if [[ -d $HOME/.ssh ]]; then :; else /bin/mkdir -m 700 "$HOME/.ssh"; fi
      if [[ -f $MEX/id_ed25519 && -f $MEX/id_ed25519.pub ]]; then :; else
        /bin/rm -f "$MEX/id_ed25519" "$MEX/id_ed25519.pub"
        if /usr/bin/ssh-keygen -q -t ed25519 -N '' -C ops-mirror-export -f "$MEX/id_ed25519" >/dev/null 2>&1; then : > "$CFGBK/mirror-export-created"; else restore_all "making the mirror key failed (ssh-keygen)"; fi
      fi
      HKP=${OPS_TEST_HOSTKEY_PUB:-/etc/ssh/ssh_host_ed25519_key.pub}
      hk=$(/usr/bin/awk 'NR==1 {print $1, $2}' "$HKP" 2>/dev/null || true)
      if [[ $hk == "ssh-ed25519 "* ]]; then print -r -- "ops-mirror-airhub $hk" > "$MEX/known_hosts"; else restore_all "AirHub's ssh host key ($HKP) is not readable (is Remote Login on?)"; fi
      /bin/chmod 600 "$MEX/known_hosts"
      print -r -- "exec \"$VENV/bin/python\" -m ops_web.mirror export --live \"$CFG/ops-web-live.json\" < /dev/null" > "$XBIN"
      /bin/chmod 755 "$XBIN"
      pub=$(/usr/bin/awk 'NR==1 {print $1, $2}' "$MEX/id_ed25519.pub")
      mline="restrict,command=\"/bin/sh $XBIN\" $pub ops-mirror-export"
      if [[ -f $AK ]] && /usr/bin/grep -qxF "$mline" "$AK"; then
        print -r -- "  authorized_keys: the mirror line is already there"
      else
        if [[ -f $AK ]]; then /bin/cp -p "$AK" "$CFGBK/authorized_keys"; fi
        if [[ -s $AK && -n $(/usr/bin/tail -c 1 "$AK") ]]; then print -r -- "" >> "$AK"; fi
        (umask 077; print -r -- "$mline" >> "$AK")
        /bin/chmod 600 "$AK"
        shaof "$AK" > "$CFGBK/ak-written"
        print -r -- "  authorized_keys: one line added (restrict, forced command ops-cache-export, nothing else)"
      fi
      ex=$(/bin/sh "$XBIN" 2>/dev/null < /dev/null | /usr/bin/head -c 1 || true)
      if [[ $ex == "{" ]]; then print -r -- "  mirror export: the forced command prints the collector cache: OK"; else restore_all "the mirror export (ops-cache-export) printed nothing"; fi
      /bin/mkdir -p "$CFGBK/bridge"
      BARGS=()
      if [[ -f $CFG/collector.toml ]]; then BARGS=(--config "$CFG/collector.toml"); fi
      if "$VENV/bin/python" -m ops_collector.bridge "${BARGS[@]}" --backup-dir "$CFGBK/bridge" >"$WORK/bridge.out" 2>&1; then
        /usr/bin/sed 's/^/  host map: /' "$WORK/bridge.out"
      else
        print -r -- "  NOTE: the host map step did not finish ($(/usr/bin/tail -1 "$WORK/bridge.out" | /usr/bin/cut -c1-120)); it changed nothing"
      fi
      print -r -- "step: BotMachine host key for the collector (AirHub)"
      KH=$CFG/collector-known_hosts
      SSHC=$( { /usr/bin/sed -n 's/^ssh_config *= *"\(.*\)"$/\1/p' "$CFG/collector.toml" 2>/dev/null || true; } | /usr/bin/head -1)
      if [[ -n $SSHC ]]; then SSHC=${SSHC/#\~/$HOME}; KH=${SSHC:h}/collector-known_hosts; fi
      if "$VENV/bin/python" -m ops_collector.hostpin --mac botmachine --host="${OPS_TEST_BM_HOST:-botmachine.local}" --fingerprint SHA256:NSSnL1xOOJ1eUHxhMaVSJ5vOxU468zCk7hWJuebQdmU --known-hosts "$KH" --backup-dir "$CFGBK/hostpin" >"$WORK/hostpin.out" 2>&1; then
        /usr/bin/sed 's/^/  /' "$WORK/hostpin.out"
      else
        print -r -- "  NOTE: BotMachine's host key was not pinned: $(/usr/bin/tail -1 "$WORK/hostpin.out" | /usr/bin/cut -c1-160) (the collector keeps its SSHush pin; nothing else changed)"
      fi
    else
      print -r -- "step: mirror key (copied from AirHub)"
      if [[ -d $MSSH ]]; then :; else : > "$CFGBK/mirror-ssh-created"; fi
      /bin/mkdir -p "$MSSH"
      /bin/chmod 700 "$MSSH"
      if /bin/cp "$BUNDLE/id_ed25519" "$MSSH/id_ed25519" && /bin/cp "$BUNDLE/known_hosts" "$MSSH/known_hosts" && /bin/chmod 600 "$MSSH/id_ed25519" "$MSSH/known_hosts"; then :; else restore_all "copying the mirror key into ~/.config/ops-centre/mirror-ssh failed"; fi
      print -r -- "  mirror key: ~/.config/ops-centre/mirror-ssh (private; AirHub accepts it for the one export command only)"
    fi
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
    if [[ $MAC == airhub && -f $CFG/collector.toml ]]; then
      if /usr/bin/grep -q '^minecraft_server' "$CFG/collector.toml"; then :; elif /usr/bin/grep -q '^\[' "$CFG/collector.toml"; then
        print -r -- "  collector.toml has [sections]; add minecraft_server = botmachine.local:25565 (in quotes) at its top by hand for the Minecraft tile"
      else
        if [[ -n $(/usr/bin/tail -c 1 "$CFG/collector.toml") ]]; then print -r -- "" >> "$CFG/collector.toml"; fi
        print -r -- 'minecraft_server = "botmachine.local:25565"' >> "$CFG/collector.toml"
        print -r -- "  collector.toml: minecraft_server added (the Minecraft tile pings that server read-only: version and player count)"
      fi
    fi
    WASWRAP=0
    if [[ -f $LA && $(/usr/bin/plutil -extract ProgramArguments.0 raw "$LA" 2>/dev/null || true) == "$HEXE" ]]; then WASWRAP=1; fi
    if webloaded; then "$LCTL" bootout "gui/$UIDN/net.secondbrain.ops-web" >/dev/null 2>&1 || true; fi
    if "$VENV/bin/ops-web" plist --live-config "$CFG/ops-web-live.json" --exe "$VENV/bin/ops-web" --port "$WEBPORT" > "$WORK/web.plist" && "$VENV/bin/ops-agent" launchd write --which web --from "$WORK/web.plist" --plist-dir "$HOME/Library/LaunchAgents" >/dev/null && "$VENV/bin/ops-agent" launchd load --which web --plist-dir "$HOME/Library/LaunchAgents" --launchctl "$LCTL" >/dev/null; then :; else
      restore_all "installing the ops-web LaunchAgent failed (ops-web plist / ops-agent launchd)"
    fi
    if (( WASWRAP )); then
      ensure_helper
      /bin/cp "$WORK/web.plist" "$WORK/web-rewrapped.plist"
      if /usr/bin/plutil -insert ProgramArguments.0 -string "$HEXE" "$WORK/web-rewrapped.plist" && /usr/bin/plutil -replace AssociatedBundleIdentifiers -json '["net.secondbrain.ops-web-helper"]' "$WORK/web-rewrapped.plist"; then
        if webloaded; then "$LCTL" bootout "gui/$UIDN/net.secondbrain.ops-web" >/dev/null 2>&1 || true; fi
        if "$VENV/bin/ops-agent" launchd write --which web --from "$WORK/web-rewrapped.plist" --plist-dir "$HOME/Library/LaunchAgents" >/dev/null && "$VENV/bin/ops-agent" launchd load --which web --plist-dir "$HOME/Library/LaunchAgents" --launchctl "$LCTL" >/dev/null; then
          print -r -- "  ops-web LaunchAgent: loaded on 127.0.0.1:$WEBPORT (through Ops Web.app, as before)"
        else
          "$VENV/bin/ops-agent" launchd write --which web --from "$WORK/web.plist" --plist-dir "$HOME/Library/LaunchAgents" >/dev/null || true
          "$VENV/bin/ops-agent" launchd load --which web --plist-dir "$HOME/Library/LaunchAgents" --launchctl "$LCTL" >/dev/null 2>&1 || true
          print -r -- "  ops-web LaunchAgent: loaded on 127.0.0.1:$WEBPORT (plain; the check step puts Ops Web.app back if macOS blocks it)"
        fi
      else
        print -r -- "  ops-web LaunchAgent: loaded on 127.0.0.1:$WEBPORT (plain; the check step puts Ops Web.app back if macOS blocks it)"
      fi
    else
      print -r -- "  ops-web LaunchAgent: loaded on 127.0.0.1:$WEBPORT"
    fi
    if [[ $MAC == airhub ]] && "$LCTL" print "gui/$UIDN/net.secondbrain.ops-collector" >/dev/null 2>&1; then "$LCTL" kickstart -k "gui/$UIDN/net.secondbrain.ops-collector" >/dev/null 2>&1 || true; print -r -- "  collector restarted (models / keys / tiles feeds; BotMachine is read as grokbot from the next cycle)"; fi
    if "$LCTL" print "gui/$UIDN/net.secondbrain.ops-agent" >/dev/null 2>&1; then "$LCTL" kickstart -k "gui/$UIDN/net.secondbrain.ops-agent" >/dev/null 2>&1 || true; print -r -- "  ops-agent sampler restarted (drive and link checks run on the installed probe code, not an older copy in memory)"; fi
    hint="Undo: paste again with OPS_UNDO=1 (puts the packages and Ops.app from before 0.14.2 back)."
  fi
  print -r -- "step: check"
  fc=$(/usr/bin/env -i HOME="$HOME" PATH=/usr/bin:/bin:/usr/sbin:/sbin /bin/zsh -f -c '"$HOME/.local/bin/ops-agent" --version' 2>&1) || true
  [[ $fc == 0.11.4 ]] || stop "~/.local/bin/ops-agent does not report 0.11.4 under the forced-command PATH (got: ${fc[1,80]}). $hint"
  print -r -- "  ~/.local/bin/ops-agent resolves in a clean zsh: ops-agent $fc"
  if "$VENV/bin/ops-agent" local-view --html --theme slate >"$WORK/lv.html" 2>"$WORK/lv.err"; then :; else stop "ops-agent local-view --theme slate failed: $(/usr/bin/head -c 160 "$WORK/lv.err"). $hint"; fi
  /usr/bin/grep -q '#0d1117' "$WORK/lv.html" && /usr/bin/grep -qi '#4493f8' "$WORK/lv.html" || stop "the Slate offline view does not use the Slate (GitHub Dark) colours. $hint"
  print -r -- "  offline local view in Slate: OK (Slate background and accent)"
  au=$("$VENV/bin/python" -c 'import sys; from importlib.metadata import metadata; print(metadata(sys.argv[1]).get("Author-email", ""))' ops-agent 2>/dev/null) || au=""
  if [[ $au == *"David P. Rush"* ]]; then :; else stop "the installed ops-agent does not name David P. Rush as its author. $hint"; fi
  print -r -- "  package author: David P. Rush (ops-agent metadata)"
  [[ $(av "$APP") == 0.12.2 ]] && /usr/bin/codesign --verify --deep --strict "$APP" 2>/dev/null || stop "~/Applications/Ops.app is not a valid Ops.app 0.12.2. $hint"
  print -r -- "  Ops.app 0.12.2: signature valid (ad-hoc)"
  if [[ -f $CFG/ops-app.json ]] && /usr/bin/grep -q "127.0.0.1:$WEBPORT/" "$CFG/ops-app.json"; then :; else
    /bin/mkdir -p "$CFG"
    print -r -- "{\"url\": \"http://127.0.0.1:$WEBPORT/\"}" > "$CFG/ops-app.json"
  fi
  print -r -- "  Ops.app reads 127.0.0.1:$WEBPORT (this Mac's ops-web; ops-app.json checked)"
  if [[ -f $APP/Contents/Resources/AppIcon.icns && -f $APP/Contents/Resources/Assets.car && $(/usr/bin/plutil -extract CFBundleIconName raw "$APP/Contents/Info.plist" 2>/dev/null) == AppIcon ]]; then print -r -- "  Ops.app 0.12.2: icon AppIcon in place (AppIcon.icns and Assets.car, sealed by the signature)"; else stop "~/Applications/Ops.app has no icon files. $hint"; fi
  /usr/bin/touch "$APP"
  [[ $(iv ops-web) == 0.14.2 ]] || stop "ops-web is not 0.14.2 in venv-s24. $hint"
  if [[ $col == absent ]]; then :; else
    [[ $(iv ops-collector) == 0.13.8 ]] || stop "ops-collector is not 0.13.8 in venv-s24. $hint"
    print -r -- "  ops-collector 0.13.8: installed (reads BotMachine as grokbot with the ops-read key; a Thunderbolt timeout falls back to Wi-Fi; stale alerts clear after a fresh read; one swap threshold source: amber from 1 GB, red from 4 GB; Dirlume index age and Work SSD; Time Machine as before: the mount table first, then latestbackup -d <mount point> for each mounted backup disk)"
  fi
  if [[ $MAC == airhub ]]; then
    if bmc=$("$VENV/bin/ops-collector" check botmachine --real-fleet 2>&1); then
      print -r -- "$bmc" | /usr/bin/sed 's/^/  collector check: /'
    else
      print -r -- "$bmc" | /usr/bin/sed 's/^/  collector check: /'
      print -r -- "  WARN: the collector could not read BotMachine yet (the line above says why; the page shows the same). The install itself is fine; send me this output."
    fi
  fi
  webloaded || stop "the ops-web LaunchAgent is not loaded. $hint"
  /usr/bin/grep -q '<string>127.0.0.1</string>' "$LA" || stop "the ops-web LaunchAgent does not bind 127.0.0.1. $hint"
  print -r -- "  ops-web LaunchAgent: loaded, 127.0.0.1:$WEBPORT only (no wildcard bind)"
  hz=""
  hzready() { if [[ $hz == *'"version": "0.14.2"'* ]]; then if [[ $hz == *'"starting": true'* ]]; then return 1; fi; return 0; fi; return 1; }
  WAITS=${OPS_TEST_WAITS:-30}
  i=0
  while (( i < WAITS )); do
    if hz=$(/usr/bin/curl -fsS -m 2 "http://127.0.0.1:$WEBPORT/healthz" 2>/dev/null) && hzready; then break; fi
    i=$((i+1))
    /bin/sleep 1
  done
  onoff() { if [[ $hz == *'"'$1'": "csrf-loopback"'* ]]; then print -r -- on; else print -r -- off; fi }
  if hzready; then
    print -r -- "  ops-web: answering, 0.14.2 (deploy $(onoff deploy), models $(onoff models), keys $(onoff keys), launchers $(onoff launch))"
    hc=$(/usr/bin/curl -s -o /dev/null -m 3 -w '%{http_code}' -H 'Host: evil.example' "http://127.0.0.1:$WEBPORT/healthz" 2>/dev/null || true)
    [[ $hc == 421 ]] || stop "ops-web 0.14.2 answered a request with a foreign Host header with ${hc:-nothing}, not 421 (the DNS-rebinding guard). $hint"
    print -r -- "  ops-web Host allowlist: 127.0.0.1 / localhost / [::1] only; a foreign Host header gets 421 (checked)"
  elif [[ $hz == *'"version": "0.14.2"'* ]]; then
    print -r -- "  ops-web: answering 0.14.2 on 127.0.0.1:$WEBPORT; its live parts are still being prepared (a slow start; check again in a minute with  curl -s 127.0.0.1:$WEBPORT/healthz)"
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
    stop "ops-web 0.14.2 is installed but is not answering on 127.0.0.1:$WEBPORT (details above); this is not a PASS. $hint"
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
  LNWAIT=${OPS_TEST_WAITS_LN:-90}
  LNSTEP=${OPS_TEST_LN_STEP:-2}
  mj_err() { /usr/bin/grep -o '"error":"[^"]*"' "$MJ" 2>/dev/null | /usr/bin/head -1 || true; }
  ln_blocked() { if [[ $MAC == airhub ]]; then return 1; fi; if [[ -f $MJ ]]; then :; else return 1; fi; [[ $(mj_err) == *local-network-blocked* ]]; }
  state_live() { [[ $(/usr/bin/curl -fsS -m 3 "http://127.0.0.1:$WEBPORT/api/state" 2>/dev/null | /usr/bin/grep -o '"read_only":true,"status":"[a-z]*"' | /usr/bin/head -1 || true) == *'"live"' ]]; }
  ln_cleared() { if [[ -f $MJ ]]; then /usr/bin/grep -q '"ok":true' "$MJ" 2>/dev/null; else return 1; fi; }
  wrapped() { [[ -f $LA && $(/usr/bin/plutil -extract ProgramArguments.0 raw "$LA" 2>/dev/null || true) == "$HEXE" ]]; }
  fgprobe() {
    local o
    o=$(/usr/bin/ssh -F /dev/null -o BatchMode=yes -o IdentitiesOnly=yes -o IdentityAgent=none -o StrictHostKeyChecking=yes -o UserKnownHostsFile="$MSSH/known_hosts" -o GlobalKnownHostsFile=/dev/null -o HostKeyAlias=ops-mirror-airhub -o CheckHostIP=no -o ConnectTimeout=5 -o LogLevel=ERROR -o ClearAllForwardings=yes -i "$MSSH/id_ed25519" -l "$AUSER" "${PARGS[@]}" "$AHOST" ops-cache-export 2>/dev/null < /dev/null | /usr/bin/head -c 1) || o=""
    [[ $o == "{" ]]
  }
  idents() {
    local py cs
    py=$("$VENV/bin/python" -c 'import os, sys; print(os.path.realpath(sys.executable))' 2>/dev/null) || py=""
    cs=$(/usr/bin/codesign -dv "$py" 2>&1 | /usr/bin/grep -E '^(Identifier|Signature|TeamIdentifier)=' | /usr/bin/tr '\n' ' ') || cs=""
    print -r -- "  identity: the background program is $(print -r -- "$py" | /usr/bin/sed "s#$HOME#~#g") ($cs)"
    print -r -- "  identity: the LaunchAgent starts $(/usr/bin/plutil -extract ProgramArguments.0 raw "$LA" 2>/dev/null | /usr/bin/sed "s#$HOME#~#g" || true)"
  }
  do_wrap() {
    ensure_helper
    /bin/cp "$LA" "$WORK/web-before-wrap.plist"
    /bin/cp "$LA" "$WORK/web-wrapped.plist"
    if /usr/bin/plutil -insert ProgramArguments.0 -string "$HEXE" "$WORK/web-wrapped.plist" && /usr/bin/plutil -replace AssociatedBundleIdentifiers -json '["net.secondbrain.ops-web-helper"]' "$WORK/web-wrapped.plist"; then :; else stop "editing the ops-web LaunchAgent copy failed (plutil). Nothing was changed there. $hint"; fi
    if webloaded; then "$LCTL" bootout "gui/$UIDN/net.secondbrain.ops-web" >/dev/null 2>&1 || true; fi
    if "$VENV/bin/ops-agent" launchd write --which web --from "$WORK/web-wrapped.plist" --plist-dir "$HOME/Library/LaunchAgents" >/dev/null && "$VENV/bin/ops-agent" launchd load --which web --plist-dir "$HOME/Library/LaunchAgents" --launchctl "$LCTL" >/dev/null; then :; else
      /bin/cp "$WORK/web-before-wrap.plist" "$LA"
      "$VENV/bin/ops-agent" launchd load --which web --plist-dir "$HOME/Library/LaunchAgents" --launchctl "$LCTL" >/dev/null 2>&1 || true
      stop "starting the ops-web LaunchAgent through Ops Web.app failed (ops-agent launchd); the earlier LaunchAgent is back. $hint"
    fi
    print -r -- "  ops-web LaunchAgent: now started through Ops Web.app (still 127.0.0.1:$WEBPORT only)"
  }
  if wrapped && [[ -d $HAPP ]] && (( LSDONE == 0 )); then lsreg; print -r -- "  Ops Web.app: registered with Launch Services (lsregister -f)"; fi
  if [[ $pst == live ]]; then :; elif ln_blocked; then
    print -r -- "step: Local Network (the mirror is blocked from the background)"
    if fgprobe; then
      print -r -- "  this Terminal reaches AirHub with the same read-only key, so the network, the key and ssh are fine: macOS Local Network privacy is blocking the background ops-web"
      idents
      LNMODE=kick
      if wrapped; then
        print -r -- "  the ops-web LaunchAgent already runs through Ops Web.app; restarting it so macOS asks again"
        ensure_helper
      else
        if (( LNOK == 0 )); then
          print -r -- "step: plan (Local Network)"
          print -r -- "  put Ops Web.app (from the verified zip, ad-hoc signed) in ~/Applications and start the ops-web LaunchAgent through it, so macOS asks once for Ops Web and lists it under Local Network; the earlier LaunchAgent is kept for undo; nothing is granted for you"
          typed_ok "APPROVE OPS 0.14.2 LOCAL NETWORK"
        fi
        do_wrap
        LNMODE=wrapped
      fi
      print -r -- "  System Settings: Privacy & Security > Local Network > Ops Web: switch it on (macOS also asks once: choose Allow)"
      print -r -- '  re-check any time:  /bin/cat ~/Library/Application\ Support/ops-centre/mirror/mirror.json  ("ok":true means fixed)'
      if [[ $LNMODE == kick ]]; then "$LCTL" kickstart -k "gui/$UIDN/net.secondbrain.ops-web" >/dev/null 2>&1 || true; fi
      i=0
      kicked=0
      while (( i < LNWAIT )); do
        if state_live || ln_cleared; then break; fi
        /bin/sleep $LNSTEP
        i=$((i+LNSTEP))
        if (( i % 15 == 0 )); then print -r -- "  waiting for Allow (macOS prompt or the Local Network switch): $i s of $LNWAIT s"; fi
        if (( kicked == 0 && i >= LNWAIT / 2 )); then
          "$LCTL" kickstart -k "gui/$UIDN/net.secondbrain.ops-web" >/dev/null 2>&1 || true
          kicked=1
        fi
      done
      LNRE=${OPS_TEST_WAITS_LNRE:-90}
      if state_live || ln_cleared; then :; else
        print -r -- "  re-checking after Allow: restarting the background ops-web and checking again for up to $LNRE s (macOS applies the switch to a fresh start)"
        "$LCTL" kickstart -k "gui/$UIDN/net.secondbrain.ops-web" >/dev/null 2>&1 || true
        i=0
        while (( i < LNRE )); do
          if state_live || ln_cleared; then break; fi
          /bin/sleep $LNSTEP
          i=$((i+LNSTEP))
          if (( i % 30 == 0 )); then
            print -r -- "  still re-checking: $i s of $LNRE s"
            "$LCTL" kickstart -k "gui/$UIDN/net.secondbrain.ops-web" >/dev/null 2>&1 || true
          fi
        done
      fi
      if state_live || ln_cleared; then
        print -r -- "  Local Network: allowed for Ops Web; the background ops-web now reads AirHub's cache"
        i=0
        while (( i < DWAIT )); do
          if state_live; then break; fi
          /bin/sleep 1
          i=$((i+1))
        done
        if state_live; then pst=live; else pst=stale; fi
        page=$(/usr/bin/curl -fsS -m 5 "http://127.0.0.1:$WEBPORT/" 2>/dev/null || true)
      else
        idents
        stop "the background ops-web is still blocked by macOS Local Network after $LNWAIT s and a $LNRE s re-check. Open System Settings > Privacy & Security > Local Network, switch on Ops Web (if it is not listed, send me this output), then paste the wrapper again: it is a safe re-apply and checks again. Nothing else is wrong. $hint"
      fi
    else
      print -r -- "  this Terminal cannot reach AirHub with the mirror key either, so this is not Local Network privacy: check that AirHub is on and awake, that Remote Login is on there, and that both Macs are on the same network"
    fi
  fi
  if [[ -z $page || $pst == offline || ${(L)page} == *"collector offline"* ]]; then
    print -r -- "  page: http://127.0.0.1:$WEBPORT/ shows the collector as offline or has no data after $DWAIT s"
    print -r -- "  live config: $(/usr/bin/grep -oE '"(state_dir|hostmap|lan)": "[^"]*"' "$CFG/ops-web-live.json" | /usr/bin/tr -s '[:space:]' ' ' | /usr/bin/sed "s#$HOME#~#g" || true)"
    if [[ -f $MJ ]]; then print -r -- "  mirror: $(/bin/cat "$MJ")"; fi
    stop "ops-web 0.14.2 is installed and answering, but its page has no data (this is not a PASS). $hint"
  fi
  if [[ ${(L)page} == *"no --actions-fleet"* ]]; then
    stop "ops-web 0.14.2 is installed, but the Computer actions panel is off (this is not a PASS). $hint"
  fi
  if [[ $pst == stale ]]; then print -r -- "  WARN: the page shows the cache as stale (the collector, or AirHub's cache for the mirror, has not updated lately); the install itself is fine"; fi
  if [[ $MAC == airhub ]]; then :; else
    via=$(/usr/bin/grep -o '"via":"[a-z]*"' "$HOME/Library/Application Support/ops-centre/mirror/mirror.json" 2>/dev/null | /usr/bin/head -1 || true)
    print -r -- "  mirror path: ${via:-not fetched yet}"
  fi
  print -r -- "  page: / answers, data $pst, Computer actions panel on"
  print -r -- "ops-0.14.2: PASS on $MAC (ops-agent 0.11.4, ops-web 0.14.2 on 127.0.0.1:$WEBPORT, page data $pst, Ops.app 0.12.2; next: the David test checklist)"
)
