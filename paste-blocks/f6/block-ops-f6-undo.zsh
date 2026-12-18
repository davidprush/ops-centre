( set -e -o pipefail
  cd ~
  stop() { print -r -- "STOP: $*"; exit 1; }
  print -r -- "step: pre-check (F6 undo), $(TZ=America/New_York /bin/date '+%Y-%m-%d %H:%M ET')"
  here=${OPS_TEST_HOST:-${(L)$(/usr/sbin/scutil --get LocalHostName 2>/dev/null || /bin/hostname -s)}}
  case $here in
    airhub*) MAC=airhub ;; alphapro*) MAC=alphapro ;; airclient*) MAC=airclient ;;
    *) print -r -- "STOP: this block is for AirHub, AlphaPro or AirClient, and this Mac is '$here'. Nothing changed."; exit 2 ;;
  esac
  LCTL=${OPS_TEST_LAUNCHCTL:-/bin/launchctl}
  UIDN=$(/usr/bin/id -u)
  LADIR=$HOME/Library/LaunchAgents
  MV=$HOME/.local/share/ops-centre/labels-before-f6
  APP=$HOME/Applications/Ops.app
  loaded() { "$LCTL" print "gui/$UIDN/$1" >/dev/null 2>&1; }
  running() { /usr/bin/pgrep -u "$UIDN" -f "$APP/Contents/MacOS/Ops" >/dev/null 2>&1; }
  [[ -f $MV/manifest ]] || stop "no F6 rename is recorded on this Mac ($MV/manifest is missing). Nothing changed."
  n=0
  while IFS='|' read -r o nw w; do
    [[ $o == net.secondbrain.ops-(agent|collector|web) && $nw == com.opscentre.(agent|collector|web) && $w == [01] ]] || stop "the manifest has an unexpected line. Nothing changed."
    [[ -f $MV/$o.plist ]] || stop "the moved-aside $o.plist is missing from $MV. Nothing changed."
    [[ -e $LADIR/$o.plist ]] && stop "$o.plist is already back in ~/Library/LaunchAgents. Nothing changed."
    n=$((n+1)); print -r -- "  $nw  ->  $o   ($([[ $w == 1 ]] && print 'loaded again' || print 'put back, not loaded (as before)'))"
  done < "$MV/manifest"
  (( n )) || stop "the manifest is empty. Nothing changed."
  if running; then stop "Ops.app is open. Quit it (Cmd+Q), then paste again. Nothing changed."; fi
  print -r -- "To go ahead, type exactly:  undo Ops LaunchAgent rename on $MAC"
  typed=${OPS_TYPED:-}
  if [[ -z $typed ]]; then if read -r typed; then :; else typed=""; fi; fi
  [[ $typed == "undo Ops LaunchAgent rename on $MAC" ]] || stop "the phrase did not match. Nothing changed."
  while IFS='|' read -r o nw w; do
    loaded "$nw" && { "$LCTL" bootout "gui/$UIDN/$nw" >/dev/null 2>&1 || true; }
    /bin/rm -f "$LADIR/$nw.plist"
    /bin/mv "$MV/$o.plist" "$LADIR/$o.plist"
    if [[ $w == 1 ]]; then "$LCTL" bootstrap "gui/$UIDN" "$LADIR/$o.plist" >/dev/null 2>&1 || true; loaded "$o" || stop "$o did not load again; its plist is back in ~/Library/LaunchAgents, load it with: launchctl bootstrap gui/$UIDN ~/Library/LaunchAgents/$o.plist"; fi
    print -r -- "  $o: back"
  done < "$MV/manifest"
  /bin/mv "$MV/manifest" "$MV/manifest.undone-$(/bin/date +%Y%m%d%H%M%S)"
  print -r -- "ops-f6-undo: PASS on $MAC (net.secondbrain.ops-* LaunchAgents restored)"
)
