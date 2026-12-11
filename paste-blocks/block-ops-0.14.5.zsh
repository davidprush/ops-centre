( set -e -o pipefail
  cd ~
  stop() { print -r -- "STOP: $*"; exit 1; }
  print -r -- "step: pre-check, $(TZ=America/New_York /bin/date '+%Y-%m-%d %H:%M ET')"
  VENV=$HOME/.local/share/ops-centre/venv-s24
  BACKUP=$VENV.before-s37
  N=ops-centre-s37-0.14.5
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
  SW=${OPS_TEST_SWAPUSAGE:-$(/usr/sbin/sysctl -n vm.swapusage 2>/dev/null || print -r -- unknown)}
  print -r -- "swap (information only, never a stop): $SW"
  APP=$HOME/Applications/Ops.app
  [[ -x $VENV/bin/python && -x $VENV/bin/ops-web ]] || stop "Ops Centre is not installed here (~/.local/share/ops-centre/venv-s24 with ops-web is missing). Nothing changed."
  [[ -d $APP ]] || stop "Ops.app is not in ~/Applications. Nothing changed."
  iv() { "$VENV/bin/python" -c 'import sys; from importlib.metadata import version; print(version(sys.argv[1]))' "$1" 2>/dev/null || print -r -- absent; }
  av() { /usr/bin/plutil -extract CFBundleShortVersionString raw "$1/Contents/Info.plist" 2>/dev/null || print -r -- unknown; }
  running() { /usr/bin/pgrep -u "$(/usr/bin/id -u)" -f "$APP/Contents/MacOS/Ops" >/dev/null 2>&1; }
  LCTL=${OPS_TEST_LAUNCHCTL:-/bin/launchctl}
  UIDN=$(/usr/bin/id -u)
  CFG=$HOME/.config/ops-centre
  LADIR=$HOME/Library/LaunchAgents
  AK=$HOME/.ssh/authorized_keys
  if [[ $MAC == airhub ]]; then WEBPORT=8090; else WEBPORT=8091; fi
  webloaded() { "$LCTL" print "gui/$UIDN/net.secondbrain.ops-web" >/dev/null 2>&1; }
  colloaded() { "$LCTL" print "gui/$UIDN/net.secondbrain.ops-collector" >/dev/null 2>&1; }
  web=$(iv ops-web)
  print -r -- "installed now: ops-web $web, ops-collector $(iv ops-collector), Ops.app $(av "$APP"), ops-web LaunchAgent $(webloaded && print -r -- loaded || print -r -- absent), collector LaunchAgent $(colloaded && print -r -- loaded || print -r -- absent)"
  TD=${TMPDIR:-/tmp}
  TD=${TD%/}
  if WORK=$(/usr/bin/mktemp -d "$TD/ops-s375-block.XXXXXX"); then :; else stop "could not make a staging folder in $TD (mktemp). Nothing changed."; fi
  trap '/bin/rm -rf "$WORK"' EXIT
  typed_ok() {
    print -r -- "To go ahead, type exactly:  $1"
    typed=${OPS_TYPED:-}
    if [[ -z $typed ]]; then if read -r typed; then :; else typed=""; fi; fi
    if [[ $typed == "$1" ]]; then :; else stop "the phrase did not match. Nothing changed."; fi
  }
  quit_first() { if running; then stop "Ops.app is open. Quit it (Cmd+Q), then paste again. Nothing changed."; fi; }
  restart_web() { if webloaded; then "$LCTL" kickstart -k "gui/$UIDN/net.secondbrain.ops-web" >/dev/null 2>&1 || true; fi; }
  fp() {
    if [[ -d $CFG ]]; then (cd "$CFG" && /usr/bin/find . -type f -print0 | LC_ALL=C /usr/bin/sort -z | /usr/bin/xargs -0 /usr/bin/shasum -a 256) | /usr/bin/sed 's#  \./#  config/#'; fi
    if [[ -d $APP ]]; then (cd "$APP" && /usr/bin/find . -type f -print0 | LC_ALL=C /usr/bin/sort -z | /usr/bin/xargs -0 /usr/bin/shasum -a 256) | /usr/bin/sed 's#  \./#  Ops.app/#'; fi
    if [[ -f $AK ]]; then /usr/bin/shasum -a 256 "$AK" | /usr/bin/sed 's#  .*#  authorized_keys#'; fi
    for f in $LADIR/net.secondbrain.*.plist(N); do /usr/bin/shasum -a 256 "$f" | /usr/bin/sed "s#  .*#  LaunchAgents/${f:t}#"; done
  }
  same() {
    if /usr/bin/cmp -s "$WORK/f0.txt" "$WORK/f1.txt"; then print -r -- "  settings, keys, LaunchAgents and Ops.app: byte-identical before and after ($(/usr/bin/wc -l < "$WORK/f0.txt" | /usr/bin/tr -d ' ') files compared)"; return 0; fi
    print -r -- "  these files differ after the run (names only):"
    /usr/bin/diff "$WORK/f0.txt" "$WORK/f1.txt" | /usr/bin/awk '/^[<>]/ { print "    " $3 }' | LC_ALL=C /usr/bin/sort -u | /usr/bin/head -12
    return 1
  }
  WAITS=${OPS_TEST_WAITS:-30}
  waitver() {
    local want=$1 hz="" i=0
    while (( i < WAITS )); do
      if hz=$(/usr/bin/curl -fsS -m 2 "http://127.0.0.1:$WEBPORT/healthz" 2>/dev/null) && [[ $hz == *"\"version\": \"$want\""* ]]; then return 0; fi
      i=$((i+1))
      /bin/sleep 1
    done
    return 1
  }
  if [[ ${OPS_UNDO:-0} == 1 ]]; then
    print -r -- "step: undo, put ops-web 0.14.4 back (the packages only; settings, keys and Ops.app are not touched)"
    [[ -d $BACKUP ]] || stop "there is no venv-s24.before-s37 backup, so there is nothing to undo. Nothing changed."
    bv=$("$BACKUP/bin/python" -c 'from importlib.metadata import version; print(version("ops-web"))' 2>/dev/null || print -r -- unknown)
    quit_first
    print -r -- "will restore: ops-web $bv from the backup"
    typed_ok "APPROVE OPS 0.14.5 UNDO"
    fp > "$WORK/f0.txt"
    if /bin/mv "$VENV" "$WORK/venv-s24-replaced"; then :; else stop "moving venv-s24 aside failed (mv). Nothing changed."; fi
    if /bin/mv "$BACKUP" "$VENV"; then :; else
      /bin/mv "$WORK/venv-s24-replaced" "$VENV" || print -r -- "  and putting it back failed too: run  mv \"$WORK/venv-s24-replaced\" ~/.local/share/ops-centre/venv-s24  before closing this window"
      stop "restoring venv-s24.before-s37 failed (mv); 0.14.5 is back in place. Send me this output."
    fi
    restart_web
    waitver "$bv" || stop "ops-web $bv is not answering on 127.0.0.1:$WEBPORT after $WAITS s. Send me this output."
    fp > "$WORK/f1.txt"
    if same; then :; else stop "settings changed during the undo. Send me this output."; fi
    print -r -- "ops-0.14.5: UNDO PASS (back to ops-web $(iv ops-web) on $MAC; settings unchanged)"
    exit 0
  fi
  if [[ $web == 0.14.4 || $web == 0.14.5 ]]; then :; else stop "this Mac runs ops-web $web; 0.14.5 updates 0.14.4 only. Nothing changed."; fi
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
  W=$R/dist/ops_web-0.14.5-py3-none-any.whl
  [[ -f $W ]] || stop "ops_web-0.14.5-py3-none-any.whl is not in the zip. Nothing changed."
  PKCHANGE=0
  if [[ $web == 0.14.5 ]]; then :; else PKCHANGE=1; fi
  hint="Undo: paste the 0.14.5 rollback wrapper (puts ops-web 0.14.4 back; settings are not touched)."
  SWAPPED=0
  restore_all() {
    if (( SWAPPED )); then
      if /bin/mv "$VENV" "$WORK/venv-s24-failed" && /bin/mv "$BACKUP" "$VENV"; then restart_web; stop "$1; the 0.14.4 packages are back in place."; fi
      stop "$1, and restoring failed too. Restore by hand: rm -rf ~/.local/share/ops-centre/venv-s24; mv ~/.local/share/ops-centre/venv-s24.before-s37 ~/.local/share/ops-centre/venv-s24"
    fi
    /bin/rm -rf "$BACKUP"
    restart_web
    stop "$1; nothing was changed."
  }
  fp > "$WORK/f0.txt"
  if (( PKCHANGE == 0 )); then
    print -r -- "step: nothing to change here (ops-web 0.14.5 is already installed)"
  else
    if [[ -e $BACKUP ]]; then stop "venv-s24.before-s37 already exists but ops-web is not 0.14.5. Paste the 0.14.5 rollback wrapper first, or send me this output. Nothing changed."; fi
    quit_first
    print -r -- "step: plan"
    print -r -- "  keep a copy of venv-s24 as venv-s24.before-s37 (the rollback wrapper puts it back)"
    print -r -- "  install ops_web-0.14.5 into venv-s24 (offline, from the zip, no other package changes)"
    print -r -- "  ops-collector, ops-agent, ops-core, huddy-theme, ops-tui and Ops.app $(av "$APP") stay as they are; no setting, key, LaunchAgent or authorized_keys line is touched"
    print -r -- "  what changes is the page layout only: six tabs (Fleet, Actions, Models, Status, Keys, Deploy and Research) and a page per computer, so nothing scrolls; colours, themes, data and operations are as in 0.14.4"
    print -r -- "  restart the ops-web LaunchAgent only (still 127.0.0.1:$WEBPORT); Ops.app opens on Fleet when you start it again"
    typed_ok "APPROVE OPS 0.14.5 ${zsha[1,8]}"
    if /usr/bin/ditto "$VENV" "$BACKUP"; then SWAPPED=1; else
      /bin/rm -rf "$BACKUP"
      stop "copying venv-s24 to venv-s24.before-s37 failed (ditto). Nothing changed (the partial copy was removed)."
    fi
    if "$VENV/bin/python" -m pip install -q --disable-pip-version-check --no-index --no-deps --force-reinstall "$W" >"$WORK/pip.log" 2>&1 && "$VENV/bin/python" -m pip check >>"$WORK/pip.log" 2>&1; then :; else
      print -r -- "  pip said: $(/usr/bin/tail -1 "$WORK/pip.log")"
      restore_all "the package install (pip) did not complete"
    fi
    [[ $(iv ops-web) == 0.14.5 ]] || restore_all "after the install ops-web reports $(iv ops-web), not 0.14.5"
    restart_web
    print -r -- "  ops-web restarted (0.14.5)"
  fi
  print -r -- "step: check"
  fp > "$WORK/f1.txt"
  if same; then :; else stop "settings changed during this run (an ops-web package install does not touch them). $hint"; fi
  [[ $(iv ops-web) == 0.14.5 ]] || stop "ops-web 0.14.5 is not in venv-s24. $hint"
  print -r -- "  packages: ops-web 0.14.5, ops-collector $(iv ops-collector); Ops.app $(av "$APP") unchanged"
  webloaded || stop "the ops-web LaunchAgent is not loaded. $hint"
  print -r -- "  ops-web LaunchAgent: loaded; collector LaunchAgent $(colloaded && print -r -- loaded || print -r -- absent), not touched"
  waitver 0.14.5 || stop "ops-web 0.14.5 is not answering on 127.0.0.1:$WEBPORT after $WAITS s. $hint"
  print -r -- "  ops-web: answering, 0.14.5 on 127.0.0.1:$WEBPORT"
  DWAIT=${OPS_TEST_WAITS_DATA:-90}
  i=0
  st=""
  while (( i < DWAIT )); do
    st=$(/usr/bin/curl -fsS -m 3 "http://127.0.0.1:$WEBPORT/api/state" 2>/dev/null | /usr/bin/grep -o '"read_only":true,"status":"[a-z]*"' | /usr/bin/head -1 || true)
    if [[ $st == *'"live"' ]]; then break; fi
    i=$((i+1))
    /bin/sleep 1
  done
  [[ $st == *'"live"' ]] || stop "the page is not live after $DWAIT s (status: ${st:-no answer}). $hint"
  page=$(/usr/bin/curl -fsS -m 5 "http://127.0.0.1:$WEBPORT/" 2>/dev/null || true)
  [[ $page == *'class="tabbar"'* && $page == *'role="tablist"'* ]] || stop "the page does not show the tab bar. $hint"
  nt=$(print -r -- "$page" | /usr/bin/grep -o 'data-view-set=' | /usr/bin/wc -l | /usr/bin/tr -d ' ')
  print -r -- "  page: live, tab bar present ($nt view links), HUDdy default"
  print -r -- "ops-0.14.5: PASS on $MAC (ops-web 0.14.5; ops-collector $(iv ops-collector) and every setting untouched)"
)
