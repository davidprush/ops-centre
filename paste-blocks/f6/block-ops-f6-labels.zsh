( set -e -o pipefail
  cd ~
  stop() { print -r -- "STOP: $*"; exit 1; }
  print -r -- "step: pre-check (F6 LaunchAgent rename), $(TZ=America/New_York /bin/date '+%Y-%m-%d %H:%M ET')"
  here=${OPS_TEST_HOST:-${(L)$(/usr/sbin/scutil --get LocalHostName 2>/dev/null || /bin/hostname -s)}}
  case $here in
    airhub*) MAC=airhub ;;
    alphapro*) MAC=alphapro ;;
    airclient*) MAC=airclient ;;
    *) print -r -- "STOP: this block is for AirHub, AlphaPro or AirClient, and this Mac is '$here'. Nothing changed."; exit 2 ;;
  esac
  print -r -- "this Mac: $MAC"
  LCTL=${OPS_TEST_LAUNCHCTL:-/bin/launchctl}
  UIDN=$(/usr/bin/id -u)
  LADIR=$HOME/Library/LaunchAgents
  MV=$HOME/.local/share/ops-centre/labels-before-f6
  APP=$HOME/Applications/Ops.app
  OLD=(net.secondbrain.ops-agent net.secondbrain.ops-collector net.secondbrain.ops-web)
  NEW=(com.opscentre.agent com.opscentre.collector com.opscentre.web)
  loaded() { "$LCTL" print "gui/$UIDN/$1" >/dev/null 2>&1; }
  running() { /usr/bin/pgrep -u "$UIDN" -f "$APP/Contents/MacOS/Ops" >/dev/null 2>&1; }
  lab() { /usr/bin/plutil -extract Label raw "$1" 2>/dev/null || print -r -- unreadable; }
  [[ -e $MV/manifest ]] && stop "a previous rename is recorded in $MV/manifest. Paste the F6 undo block first if you want to redo it. Nothing changed."
  todo=()
  for i in 1 2 3; do
    o=$LADIR/$OLD[i].plist; nw=$LADIR/$NEW[i].plist
    if [[ -e $nw ]]; then stop "$NEW[i].plist already exists in ~/Library/LaunchAgents. Nothing changed."; fi
    if loaded "$NEW[i]"; then stop "a job named $NEW[i] is already loaded. Nothing changed."; fi
    if [[ -f $o ]]; then
      [[ $(lab "$o") == "$OLD[i]" ]] || stop "$OLD[i].plist does not carry its own label. Nothing changed."
      todo+=($i)
    fi
  done
  (( $#todo )) || stop "no Ops Centre LaunchAgents (net.secondbrain.ops-*) are in ~/Library/LaunchAgents. Nothing changed."
  if running; then stop "Ops.app is open. Quit it (Cmd+Q), then paste again. Nothing changed."; fi
  TD=${TMPDIR:-/tmp}; TD=${TD%/}
  if WORK=$(/usr/bin/mktemp -d "$TD/ops-f6-block.XXXXXX"); then :; else stop "could not make a staging folder in $TD (mktemp). Nothing changed."; fi
  trap '/bin/rm -rf "$WORK"' EXIT
  for i in $todo; do
    /bin/cp "$LADIR/$OLD[i].plist" "$WORK/$NEW[i].plist"
    /usr/bin/plutil -replace Label -string "$NEW[i]" "$WORK/$NEW[i].plist"
    /usr/bin/plutil -lint -s "$WORK/$NEW[i].plist" || stop "the renamed $NEW[i].plist did not pass plutil -lint. Nothing changed."
    if loaded "$OLD[i]"; then st=loaded; else st="not loaded (stays not loaded)"; fi
    print -r -- "  $OLD[i]  ->  $NEW[i]   ($st; same program, arguments and settings)"
  done
  print -r -- "The old plists are moved to ~/.local/share/ops-centre/labels-before-f6 (the F6 undo block puts them back). Nothing else changes."
  print -r -- "To go ahead, type exactly:  rename Ops LaunchAgents on $MAC"
  typed=${OPS_TYPED:-}
  if [[ -z $typed ]]; then if read -r typed; then :; else typed=""; fi; fi
  [[ $typed == "rename Ops LaunchAgents on $MAC" ]] || stop "the phrase did not match. Nothing changed."
  /bin/mkdir -p "$MV"; /bin/chmod 700 "$MV"
  : > "$MV/manifest.part"
  done_i=()
  rollback() {
    print -r -- "health check failed: putting everything back"
    for j in $done_i; do
      w=$(/usr/bin/awk -F'|' -v n="$NEW[j]" '$2==n{print $3}' "$MV/manifest.part")
      loaded "$NEW[j]" && "$LCTL" bootout "gui/$UIDN/$NEW[j]" >/dev/null 2>&1 || true
      /bin/rm -f "$LADIR/$NEW[j].plist"
      [[ -f $MV/$OLD[j].plist ]] && /bin/mv "$MV/$OLD[j].plist" "$LADIR/$OLD[j].plist"
      if [[ $w == 1 ]] && { loaded "$OLD[j]" || "$LCTL" bootstrap "gui/$UIDN" "$LADIR/$OLD[j].plist" >/dev/null 2>&1 || true; }; then :; fi
    done
    /bin/rm -f "$MV/manifest.part"; /bin/rmdir "$MV" 2>/dev/null || true
  }
  healthy() { local k=0; while (( k < ${OPS_TEST_TRIES:-10} )); do loaded "$1" && return 0; k=$((k+1)); /bin/sleep ${OPS_TEST_SLEEP:-1}; done; return 1; }
  for i in $todo; do
    w=0; loaded "$OLD[i]" && w=1
    print -r -- "$OLD[i]|$NEW[i]|$w" >> "$MV/manifest.part"
    done_i+=($i)
    /bin/cp "$WORK/$NEW[i].plist" "$LADIR/$NEW[i].plist"; /bin/chmod 644 "$LADIR/$NEW[i].plist"
    if (( w )); then
      if [[ $NEW[i] == com.opscentre.agent ]]; then
        "$LCTL" bootstrap "gui/$UIDN" "$LADIR/$NEW[i].plist" >/dev/null 2>&1 || { rollback; stop "could not load $NEW[i]. Everything is back as it was."; }
        healthy "$NEW[i]" || { rollback; stop "$NEW[i] did not come up. Everything is back as it was."; }
        "$LCTL" bootout "gui/$UIDN/$OLD[i]" >/dev/null 2>&1 || true
      else
        "$LCTL" bootout "gui/$UIDN/$OLD[i]" >/dev/null 2>&1 || true
        "$LCTL" bootstrap "gui/$UIDN" "$LADIR/$NEW[i].plist" >/dev/null 2>&1 || { rollback; stop "could not load $NEW[i]. Everything is back as it was."; }
        healthy "$NEW[i]" || { rollback; stop "$NEW[i] did not come up. Everything is back as it was."; }
      fi
      loaded "$OLD[i]" && { rollback; stop "$OLD[i] is still loaded after the switch. Everything is back as it was."; }
    fi
    /bin/mv "$LADIR/$OLD[i].plist" "$MV/$OLD[i].plist"
    print -r -- "  $NEW[i]: $([[ $w == 1 ]] && print loaded || print 'in place, not loaded (as before)')"
  done
  /bin/mv "$MV/manifest.part" "$MV/manifest"
  print -r -- "ops-f6: PASS on $MAC (LaunchAgents renamed to com.opscentre.*; undo: the F6 undo block)"
)
