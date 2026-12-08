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
  N=ops-centre-s26-0.12.3
  VENV=$HOME/.local/share/ops-centre/venv-s24
  BACKUP=$VENV.before-s26.1
  APP=$HOME/Applications/Ops.app
  APPBK=$HOME/.local/share/ops-centre/Ops.app.before-s26.1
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
  WANT=(ops-core 0.10.3 ops-agent 0.10.4)
  if [[ $MAC == airhub ]]; then
    if [[ $col == 0.12.1 || $col == 0.12.2 ]]; then :; else stop "AirHub runs ops-collector $col; 0.12.3 needs the 0.12.1 collector first (paste the 0.12.1 collector wrapper). Nothing changed."; fi
    WANT+=(ops-web 0.12.3)
  else
    if [[ $(iv ops-web) == absent ]]; then :; else WANT+=(ops-web 0.12.3); fi
  fi
  if [[ $col == 0.12.1 || $col == 0.12.2 ]]; then WANT+=(ops-collector 0.12.2); fi
  if [[ $(iv ops-tui) == absent ]]; then :; else WANT+=(ops-tui 0.1.13); fi
  if [[ $(iv huddy-theme) == absent ]]; then :; else WANT+=(huddy-theme 0.2.1); fi
  print -r -- "installed now: ops-core $(iv ops-core), ops-agent $(iv ops-agent), ops-collector $col, ops-web $(iv ops-web), ops-tui $(iv ops-tui), huddy-theme $(iv huddy-theme), Ops.app $(av "$APP")"
  if WORK=$(/usr/bin/mktemp -d "${TMPDIR:-/tmp}/ops-s261-block.XXXXXX"); then :; else stop "could not make a staging folder in ${TMPDIR:-/tmp} (mktemp). Nothing changed."; fi
  trap '/bin/rm -rf "$WORK"' EXIT
  typed_ok() {
    print -r -- "To go ahead, type exactly:  $1"
    typed=${OPS_TYPED:-}
    if [[ -z $typed ]]; then if read -r typed; then :; else typed=""; fi; fi
    if [[ $typed == "$1" ]]; then :; else stop "the phrase did not match. Nothing changed."; fi
  }
  quit_first() { if running; then stop "Ops.app is open. Quit it (Cmd+Q), then paste again. Nothing changed."; fi; }
  if [[ ${OPS_UNDO:-0} == 1 ]]; then
    print -r -- "step: undo, put the packages and Ops.app from before 0.12.3 back"
    [[ -d $BACKUP && -d $APPBK ]] || stop "there is no venv-s24.before-s26.1 / Ops.app.before-s26.1 backup, so there is nothing to undo. Nothing changed."
    quit_first
    print -r -- "will restore: ops-agent $("$BACKUP/bin/python" -c 'from importlib.metadata import version; print(version("ops-agent"))' 2>/dev/null || print -r -- unknown) and Ops.app $(av "$APPBK") from the backups"
    typed_ok "APPROVE OPS 0.12.3 UNDO"
    if /bin/mv "$VENV" "$WORK/venv-s24-replaced"; then :; else stop "moving venv-s24 aside failed (mv). Nothing changed."; fi
    if /bin/mv "$BACKUP" "$VENV"; then :; else
      /bin/mv "$WORK/venv-s24-replaced" "$VENV" || print -r -- "  and putting it back failed too: run  mv \"$WORK/venv-s24-replaced\" ~/.local/share/ops-centre/venv-s24  before closing this window"
      stop "restoring venv-s24.before-s26.1 failed (mv); 0.12.3 is back in place. Send me this output."
    fi
    if /bin/mv "$APP" "$WORK/Ops.app-replaced" && /bin/mv "$APPBK" "$APP"; then :; else
      stop "the packages are restored, but putting Ops.app back failed (mv). Restore by hand: mv ~/.local/share/ops-centre/Ops.app.before-s26.1 ~/Applications/Ops.app"
    fi
    print -r -- "ops-0.12.3: UNDO PASS (back to ops-agent $(iv ops-agent) and Ops.app $(av "$APP") on $MAC)"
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
    print -r -- "step: already 0.12.3 here, nothing to install"
    hint="Nothing was installed by this run. Send me this output."
  else
    if [[ -e $BACKUP || -e $APPBK ]]; then stop "venv-s24.before-s26.1 or Ops.app.before-s26.1 already exists but 0.12.3 is not fully installed. Move them aside and paste again, or send me this output. Nothing changed."; fi
    quit_first
    print -r -- "step: plan"
    print -r -- "  keep a copy of venv-s24 as venv-s24.before-s26.1 and of Ops.app as ~/.local/share/ops-centre/Ops.app.before-s26.1 (undo puts both back)"
    for w in $TODO; do print -r -- "  install ${${w:t}%-py3-none-any.whl} into venv-s24 (offline, from the zip)"; done
    print -r -- "  replace ~/Applications/Ops.app ($appnow) with Ops.app 0.11.2 (ad-hoc signed)"
    print -r -- "  no LaunchAgent is restarted; your settings in ~/.config/ops-centre are not touched"
    typed_ok "APPROVE OPS 0.12.3 ${zsha[1,8]}"
    if /usr/bin/ditto "$VENV" "$BACKUP"; then :; else
      /bin/rm -rf "$BACKUP"
      stop "copying venv-s24 to venv-s24.before-s26.1 failed (ditto). Nothing changed (the partial copy was removed)."
    fi
    if /usr/bin/ditto "$APP" "$APPBK"; then :; else
      /bin/rm -rf "$BACKUP" "$APPBK"
      stop "copying Ops.app to Ops.app.before-s26.1 failed (ditto). Nothing changed (the partial copies were removed)."
    fi
    restore_all() {
      if /bin/mv "$VENV" "$WORK/venv-s24-failed" && /bin/mv "$BACKUP" "$VENV" && /bin/rm -rf "$APP" && /bin/mv "$APPBK" "$APP"; then
        stop "$1; the previous packages and Ops.app are back in place."
      fi
      stop "$1, and restoring failed too. Restore by hand: rm -rf ~/.local/share/ops-centre/venv-s24; mv ~/.local/share/ops-centre/venv-s24.before-s26.1 ~/.local/share/ops-centre/venv-s24; rm -rf ~/Applications/Ops.app; mv ~/.local/share/ops-centre/Ops.app.before-s26.1 ~/Applications/Ops.app"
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
    hint="Undo: paste again with OPS_UNDO=1 (puts the packages and Ops.app from before 0.12.3 back)."
  fi
  print -r -- "step: check"
  fc=$(/usr/bin/env -i HOME="$HOME" PATH=/usr/bin:/bin:/usr/sbin:/sbin /bin/zsh -f -c '"$HOME/.local/bin/ops-agent" --version' 2>&1) || true
  [[ $fc == 0.10.4 ]] || stop "~/.local/bin/ops-agent does not report 0.10.4 under the forced-command PATH (got: ${fc[1,80]}). $hint"
  print -r -- "  ~/.local/bin/ops-agent resolves in a clean zsh: ops-agent $fc"
  if "$VENV/bin/ops-agent" local-view --html --theme slate >"$WORK/lv.html" 2>"$WORK/lv.err"; then :; else stop "ops-agent local-view --theme slate failed: $(/usr/bin/head -c 160 "$WORK/lv.err"). $hint"; fi
  /usr/bin/grep -q '#06090f' "$WORK/lv.html" && /usr/bin/grep -qi '#78c8dc' "$WORK/lv.html" || stop "the Slate offline view does not use the Slate colours. $hint"
  print -r -- "  offline local view in Slate: OK (Slate background and accent)"
  au=$("$VENV/bin/python" -c 'import sys; from importlib.metadata import metadata; print(metadata(sys.argv[1]).get("Author-email", ""))' ops-agent 2>/dev/null) || au=""
  if [[ $au == *"David P. Rush"* ]]; then :; else stop "the installed ops-agent does not name David P. Rush as its author. $hint"; fi
  print -r -- "  package author: David P. Rush (ops-agent metadata)"
  [[ $(av "$APP") == 0.11.2 ]] && /usr/bin/codesign --verify --deep --strict "$APP" 2>/dev/null || stop "~/Applications/Ops.app is not a valid Ops.app 0.11.2. $hint"
  print -r -- "  Ops.app 0.11.2: signature valid (ad-hoc)"
  if [[ $MAC == airhub ]]; then
    [[ $(iv ops-web) == 0.12.3 ]] || stop "ops-web is not 0.12.3 in venv-s24. $hint"
    if hz=$(/usr/bin/curl -fsS -m 2 "$WEBURL/healthz" 2>/dev/null); then
      if [[ $hz == *'"version": "0.12.3"'* ]]; then print -r -- "  ops-web: answering, 0.12.3"; else
        print -r -- "  ops-web: still answering with the old version; stop it and start it again the way you usually do (for example ~/.local/bin/ops-web serve --state-dir \"\$HOME/Library/Application Support/ops-centre/collector\") so pages get 0.12.3"
      fi
    else print -r -- "  ops-web: not answering now (start it as usual; it will be 0.12.3)"; fi
  fi
  print -r -- "ops-0.12.3: PASS on $MAC (ops-agent 0.10.4$( [[ $MAC == airhub ]] && print -r -- ', ops-web 0.12.3' ), Ops.app 0.11.2; open Ops.app for the Ghostty / Slate check)"
)
