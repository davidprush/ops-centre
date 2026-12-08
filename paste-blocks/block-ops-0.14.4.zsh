( set -e -o pipefail
  cd ~
  stop() { print -r -- "STOP: $*"; exit 1; }
  print -r -- "step: pre-check, $(TZ=America/New_York /bin/date '+%Y-%m-%d %H:%M ET')"
  VENV=$HOME/.local/share/ops-centre/venv-s24
  BACKUP=$VENV.before-s36.4
  N=ops-centre-s36-0.14.4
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
  [[ -x $VENV/bin/python && -x $VENV/bin/ops-agent && -x $VENV/bin/ops-web ]] || stop "Ops Centre 0.14.3 is not installed here (~/.local/share/ops-centre/venv-s24 with ops-web is missing). Paste the 0.14.3 wrapper first. Nothing changed."
  [[ -d $APP ]] || stop "Ops.app is not in ~/Applications. Paste the 0.14.3 wrapper first. Nothing changed."
  iv() { "$VENV/bin/python" -c 'import sys; from importlib.metadata import version; print(version(sys.argv[1]))' "$1" 2>/dev/null || print -r -- absent; }
  av() { /usr/bin/plutil -extract CFBundleShortVersionString raw "$1/Contents/Info.plist" 2>/dev/null || print -r -- unknown; }
  running() { /usr/bin/pgrep -u "$(/usr/bin/id -u)" -f "$APP/Contents/MacOS/Ops" >/dev/null 2>&1; }
  LCTL=${OPS_TEST_LAUNCHCTL:-/bin/launchctl}
  UIDN=$(/usr/bin/id -u)
  CFG=$HOME/.config/ops-centre
  CFGBK=$HOME/.local/share/ops-centre/config.before-s36.4
  LADIR=$HOME/Library/LaunchAgents
  LCA=$LADIR/net.secondbrain.ops-collector.plist
  SD="$HOME/Library/Application Support/ops-centre"
  CLT=$CFG/collector-local.toml
  RFL=$CFG/real-fleet-local.toml
  AK=$HOME/.ssh/authorized_keys
  AGBIN=$HOME/.local/bin/ops-agent
  SST=${SSHUSH_STATE_DIR:-$HOME/.local/share/sshush}
  SSC=$SST/ssh_config.d/sshush.conf
  MB='# >>> ops-0.14.4 peer-read >>>'
  ME='# <<< ops-0.14.4 peer-read <<<'
  if [[ $MAC == airhub ]]; then WEBPORT=8090; else WEBPORT=8091; fi
  webloaded() { "$LCTL" print "gui/$UIDN/net.secondbrain.ops-web" >/dev/null 2>&1; }
  colloaded() { "$LCTL" print "gui/$UIDN/net.secondbrain.ops-collector" >/dev/null 2>&1; }
  ourcol() { [[ -f $LCA ]] && /usr/bin/grep -q 'collector-local.toml' "$LCA"; }
  web=$(iv ops-web)
  col=$(iv ops-collector)
  print -r -- "installed now: ops-web $web, ops-collector $col, ops-agent $(iv ops-agent), Ops.app $(av "$APP"), ops-web LaunchAgent $(webloaded && print -r -- loaded || print -r -- absent), collector LaunchAgent $(colloaded && print -r -- loaded || print -r -- absent)"
  if [[ $web == 0.14.3 || $web == 0.14.4 ]]; then :; else stop "this Mac runs ops-web $web; 0.14.4 updates 0.14.3 only. Paste the 0.14.3 wrapper first, then this one. Nothing changed."; fi
  if [[ $MAC == airhub ]]; then
    if [[ $col == 0.13.9 || $col == 0.13.10 ]]; then :; else stop "AirHub runs ops-collector $col; 0.14.4 needs 0.14.3 (collector 0.13.9) first. Nothing changed."; fi
    colloaded || stop "AirHub's collector LaunchAgent (net.secondbrain.ops-collector) is not loaded. Nothing changed."
  else
    if ourcol && colloaded; then :; else stop "$MAC has no 0.14.3 local collector LaunchAgent. Paste the 0.14.3 wrapper first. Nothing changed."; fi
  fi
  [[ -x $AGBIN ]] || stop "~/.local/bin/ops-agent is missing, so the read-only forced command could not run. Nothing changed."
  TD=${TMPDIR:-/tmp}
  TD=${TD%/}
  if WORK=$(/usr/bin/mktemp -d "$TD/ops-s364-block.XXXXXX"); then :; else stop "could not make a staging folder in $TD (mktemp). Nothing changed."; fi
  trap '/bin/rm -rf "$WORK"' EXIT
  typed_ok() {
    print -r -- "To go ahead, type exactly:  $1"
    typed=${OPS_TYPED:-}
    if [[ -z $typed ]]; then if read -r typed; then :; else typed=""; fi; fi
    if [[ $typed == "$1" ]]; then :; else stop "the phrase did not match. Nothing changed."; fi
  }
  quit_first() { if running; then stop "Ops.app is open. Quit it (Cmd+Q), then paste again. Nothing changed."; fi; }
  restart_all() {
    if webloaded; then "$LCTL" kickstart -k "gui/$UIDN/net.secondbrain.ops-web" >/dev/null 2>&1 || true; fi
    if colloaded; then "$LCTL" kickstart -k "gui/$UIDN/net.secondbrain.ops-collector" >/dev/null 2>&1 || true; fi
  }
  rm_block() { /usr/bin/awk -v b="$MB" -v e="$ME" '$0 == b { skip = 1; next } skip == 1 && $0 == e { skip = 0; next } skip == 1 { next } { print }' "$1"; }
  in_block() { /usr/bin/awk -v b="$MB" -v e="$ME" '$0 == b { inb = 1; next } inb == 1 && $0 == e { inb = 0; next } inb == 1 { print }' "$1"; }
  put_ak() {
    /bin/mkdir -p "$HOME/.ssh"
    /bin/chmod 700 "$HOME/.ssh"
    /bin/cat "$1" > "$AK"
    /bin/chmod 600 "$AK"
  }
  undo_ak() {
    [[ -f $AK ]] || return 0
    if [[ -n $(in_block "$AK") ]] || /usr/bin/grep -qxF -- "$MB" "$AK"; then
      rm_block "$AK" > "$WORK/ak.undo"
      put_ak "$WORK/ak.undo"
      if [[ -f $CFGBK/ak-created && -z $(/bin/cat "$AK") ]]; then /bin/rm -f "$AK"; fi
      print -r -- "  authorized_keys: the lines this block added are removed (nothing else touched)"
    else
      print -r -- "  authorized_keys: this block has no lines here (nothing to remove)"
    fi
  }
  if [[ ${OPS_UNDO:-0} == 1 ]]; then
    print -r -- "step: undo, put Ops Centre 0.14.3 back (packages, this Mac's peer-read settings, the authorized_keys lines this block added)"
    [[ -d $BACKUP || -d $CFGBK ]] || stop "there is no venv-s24.before-s36.4 or config.before-s36.4 backup, so there is nothing to undo. Nothing changed."
    quit_first
    if [[ -d $BACKUP ]]; then print -r -- "will restore: ops-web $("$BACKUP/bin/python" -c 'from importlib.metadata import version; print(version("ops-web"))' 2>/dev/null || print -r -- unknown) from the backup"; fi
    print -r -- "will remove from ~/.ssh/authorized_keys only the lines between '$MB' and '$ME' (fingerprints: $(in_block "$AK" 2>/dev/null | /usr/bin/awk 'NF >= 3 { print $(NF-1) " " $NF }' | /usr/bin/wc -l | /usr/bin/tr -d ' ') line(s))"
    typed_ok "APPROVE OPS 0.14.4 UNDO"
    undo_ak
    if [[ -f $CFGBK/rfl.before ]]; then /bin/cp -p "$CFGBK/rfl.before" "$RFL"; print -r -- "  real-fleet-local.toml: back to the 0.14.3 file"; fi
    if [[ -d $BACKUP ]]; then
      if /bin/mv "$VENV" "$WORK/venv-s24-replaced"; then :; else stop "moving venv-s24 aside failed (mv). The authorized_keys lines are already removed; send me this output."; fi
      if /bin/mv "$BACKUP" "$VENV"; then :; else
        /bin/mv "$WORK/venv-s24-replaced" "$VENV" || print -r -- "  and putting it back failed too: run  mv \"$WORK/venv-s24-replaced\" ~/.local/share/ops-centre/venv-s24  before closing this window"
        stop "restoring venv-s24.before-s36.4 failed (mv); 0.14.4 is back in place. Send me this output."
      fi
    fi
    /bin/rm -rf "$CFGBK"
    restart_all
    print -r -- "ops-0.14.4: UNDO PASS (back to ops-web $(iv ops-web), ops-collector $(iv ops-collector) on $MAC; peer reading as in 0.14.3)"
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
  WANT=(ops-web 0.14.4 ops-collector 0.13.10)
  TODO=()
  for name ver in $WANT; do
    w=$R/dist/${name//-/_}-$ver-py3-none-any.whl
    [[ -f $w ]] || stop "${w:t} is not in the zip. Nothing changed."
    if [[ $(iv $name) == $ver ]]; then :; else TODO+=("$w"); fi
  done
  print -r -- "step: the peer keys"
  /bin/cat > "$WORK/peer-keys.txt" <<'KEYEOF'
ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIFOi4KuXyinjzC4JUI/a72nDDnSnXWun8PQhH3Z3hlfk sshush:airclient:ops-read
ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIAZCtYQMEIm+Fo77C/E4Ssbum5EZyWeblRMhW2V+gFik sshush:airhub:ops-read
ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIMQ317j3ctIAAVfqamjHLhs8TwkZK+ufCC9knQyXsy7o sshush:alphapro:ops-read
KEYEOF
  typeset -A EXPFP KFP KBLOB HLAN HTB HUSR HPORT
  EXPFP=(airhub 'SHA256:o4ED34Ml31PtuNQls/afM74owTF693b+uBJfBX0WBQs' alphapro 'SHA256:0CIXWwEBTpMBAaKq3gb7d6ZV0nSjzeeYoz0UtZZDNtQ' airclient 'SHA256:YIFZ12HZXi5n5QrZqaVa4OR9DMVOMnOdKkLk4fjTKtQ')
  for m in airhub alphapro airclient; do
    line=$(/usr/bin/grep -F " sshush:$m:ops-read" "$WORK/peer-keys.txt" | /usr/bin/head -1 || true)
    [[ -n $line ]] || stop "the key list inside this block has no key for $m. Nothing changed."
    print -r -- "$line" > "$WORK/k-$m.pub"
    kg=$(/usr/bin/ssh-keygen -lf "$WORK/k-$m.pub" 2>/dev/null || true)
    [[ $kg == *'(ED25519)' ]] || stop "the $m key in this block is not an ed25519 public key. Nothing changed."
    KFP[$m]=$(print -r -- "$kg" | /usr/bin/awk '{ print $2 }')
    [[ ${KFP[$m]} == "${EXPFP[$m]}" ]] || stop "the $m key in this block does not match its fingerprint (the block was altered). Nothing changed."
    KBLOB[$m]=$(print -r -- "$line" | /usr/bin/awk '{ print $2 }')
    print -r -- "  $m ops-read key: ${KFP[$m]}"
  done
  OWNPUB=""
  for f in $SST/keys/ops-read/*.pub(N); do
    if [[ -n $OWNPUB ]]; then stop "found more than one ops-read public key in this Mac's SSHush keys; this block needs exactly one. Nothing changed."; fi
    OWNPUB=$f
  done
  [[ -n $OWNPUB ]] || stop "no ops-read public key found in this Mac's SSHush keys (sshush mesh ops-keys makes it). Nothing changed."
  ofp=$(/usr/bin/ssh-keygen -lf "$OWNPUB" 2>/dev/null | /usr/bin/awk '{ print $2 }' || true)
  [[ $ofp == "${KFP[$MAC]}" ]] || stop "this Mac's own ops-read key is $ofp, not the $MAC key ${KFP[$MAC]} that BotMachine holds. The key list in this block is out of date; send me this output. Nothing changed."
  print -r -- "  this Mac's own ops-read key matches the list ($MAC ${KFP[$MAC]})"
  IDF=""
  if [[ -f $SSC ]]; then
    FACTS=$(/usr/bin/awk '$1 == "Host" { cur = ""; for (i = 2; i <= NF; i++) if ($i ~ /-ops-read$/) cur = $i; next } length(cur) > 0 && NF >= 2 { k = tolower($1); if (k == "hostname" || k == "user" || k == "identityfile" || k == "port") print cur "|" k "|" $2 }' "$SSC")
    while IFS='|' read -r fh fk fv; do
      [[ -n $fh ]] || continue
      fv=${fv//\"/}
      if [[ $fk == identityfile && -z $IDF ]]; then IDF=$fv; fi
      for m in airhub alphapro airclient; do
        if [[ $fh == "$m-ops-read" ]]; then
          if [[ $fk == hostname ]]; then HLAN[$m]=$fv; fi
          if [[ $fk == user ]]; then HUSR[$m]=$fv; fi
          if [[ $fk == port && $fv == <-> ]]; then HPORT[$m]=$fv; fi
        elif [[ $fh == "$m-tb-ops-read" ]]; then
          if [[ $fk == hostname ]]; then HTB[$m]=$fv; fi
          if [[ $fk == user && -z ${HUSR[$m]:-} ]]; then HUSR[$m]=$fv; fi
          if [[ $fk == port && $fv == <-> && -z ${HPORT[$m]:-} ]]; then HPORT[$m]=$fv; fi
        fi
      done
    done <<< "$FACTS"
  fi
  okv() { [[ $1 =~ '^[A-Za-z0-9._:-]+$' ]]; }
  okp() { [[ $1 =~ '^/[A-Za-z0-9._/-]+$' ]]; }
  PEERS=()
  for m in airhub alphapro airclient; do
    [[ $m == $MAC ]] && continue
    PEERS+=($m)
  done
  typeset -a ROUTED
  ROUTED=()
  if [[ $MAC == airhub ]]; then
    print -r -- "  AirHub reads the other Macs with its own settings (unchanged); this block only lets them read AirHub"
  else
    IDOK=0
    if [[ -n $IDF ]] && okp "$IDF" && [[ -f $IDF && -f $IDF.pub ]]; then
      ifp=$(/usr/bin/ssh-keygen -lf "$IDF.pub" 2>/dev/null | /usr/bin/awk '{ print $2 }' || true)
      if [[ $ifp == "${KFP[$MAC]}" && $(/usr/bin/stat -f %Lp "$IDF" 2>/dev/null || print -r -- 0) == 600 ]]; then IDOK=1; fi
    fi
    if (( IDOK )); then
      print -r -- "  read key file for the collector: this Mac's ops-read key (private part never opened)"
    else
      print -r -- "  no usable SSHush ops-read key file for this Mac (missing, not mode 600, or not the key above): peers will not be read from here"
    fi
    for m in $PEERS; do
      ok=1
      for v in ${HLAN[$m]:-} ${HTB[$m]:-} ${HUSR[$m]:-}; do okv "$v" || ok=0; done
      if [[ -n ${HLAN[$m]:-}${HTB[$m]:-} && -n ${HUSR[$m]:-} && $ok == 1 ]]; then ROUTED+=($m); else print -r -- "  $m: SSHush on this Mac has no usable ops-read route to it; it stays not polled yet"; fi
    done
    if (( IDOK )) && (( ${#ROUTED} > 0 )); then
      {
        print -r -- 'schema = "ops-real-fleet/1"'
        print -r -- "this = \"$MAC\""
        print -r -- "read_identity = \"$IDF\""
        print -rn -- 'peers = ['
        first=1
        for m in $ROUTED; do if (( first )); then first=0; else print -rn -- ', '; fi; print -rn -- "\"$m\""; done
        print -r -- ']'
        print -r -- 'no_thunderbolt = [["airclient", "airhub"]]'
        for m in $ROUTED; do
          print -r -- ""
          print -r -- "[hosts.$m]"
          print -r -- "user = \"${HUSR[$m]}\""
          if [[ -n ${HPORT[$m]:-} && ${HPORT[$m]} -ne 22 ]]; then print -r -- "port = ${HPORT[$m]}"; fi
          if [[ -n ${HTB[$m]:-} ]]; then print -r -- "thunderbolt = \"${HTB[$m]}\""; fi
          if [[ -n ${HLAN[$m]:-} ]]; then print -r -- "wifi = \"${HLAN[$m]}\""; fi
        done
      } > "$WORK/rfl.new"
    else
      /bin/cp "$RFL" "$WORK/rfl.new"
    fi
  fi
  AKLINES=()
  AKFP=()
  AKNOTE=()
  if [[ -f $AK ]]; then rm_block "$AK" > "$WORK/ak.base"; else : > "$WORK/ak.base"; fi
  PFX="restrict,command=\"$AGBIN read-only\" ssh-ed25519"
  for m in $PEERS; do
    ex=$(/usr/bin/grep -F -- "${KBLOB[$m]}" "$WORK/ak.base" || true)
    if [[ -z $ex ]]; then
      AKLINES+=("$PFX ${KBLOB[$m]} sshush:$m:ops-read")
      AKFP+=("$m ${KFP[$m]}")
    elif [[ $ex == *"$PFX ${KBLOB[$m]}"* ]]; then
      AKNOTE+=("$m ${KFP[$m]}: already authorised with the read-only forced command (kept as it is)")
    else
      AKNOTE+=("$m ${KFP[$m]}: already in authorized_keys with other options (not touched; tell me)")
    fi
  done
  CUR=""
  if [[ -f $AK ]]; then CUR=$(in_block "$AK"); fi
  WANTBLK=""
  if (( ${#AKLINES} > 0 )); then WANTBLK=${(F)AKLINES}; fi
  AKCHANGE=0
  if [[ "$CUR" == "$WANTBLK" ]]; then :; else AKCHANGE=1; fi
  RFCHANGE=0
  if [[ $MAC == airhub ]]; then :; else if /usr/bin/cmp -s "$WORK/rfl.new" "$RFL"; then :; else RFCHANGE=1; fi; fi
  PKCHANGE=0
  if (( ${#TODO} > 0 )); then PKCHANGE=1; fi
  hint="Undo: paste the 0.14.4 rollback wrapper (puts 0.14.3 back and removes the authorized_keys lines this block added)."
  restore_all() {
    undo_ak
    if [[ -f $CFGBK/rfl.before ]]; then /bin/cp -p "$CFGBK/rfl.before" "$RFL"; fi
    if [[ -d $BACKUP && -f $CFGBK/venv-swapped ]]; then
      if /bin/mv "$VENV" "$WORK/venv-s24-failed" && /bin/mv "$BACKUP" "$VENV"; then restart_all; stop "$1; the 0.14.3 packages and settings are back in place."; fi
      stop "$1, and restoring failed too. Restore by hand: rm -rf ~/.local/share/ops-centre/venv-s24; mv ~/.local/share/ops-centre/venv-s24.before-s36.4 ~/.local/share/ops-centre/venv-s24"
    fi
    /bin/rm -rf "$CFGBK"
    restart_all
    stop "$1; the settings are back as they were."
  }
  if (( PKCHANGE + AKCHANGE + RFCHANGE == 0 )); then
    print -r -- "step: nothing to change here (0.14.4 and the peer keys are already in place)"
    hint="Nothing was changed by this run. Send me this output."
    for t in $AKNOTE; do print -r -- "  $t"; done
  else
    if (( PKCHANGE )) && [[ -e $BACKUP || -e $CFGBK ]]; then stop "venv-s24.before-s36.4 or config.before-s36.4 already exists but 0.14.4 is not fully installed. Paste the 0.14.4 rollback wrapper first, or send me this output. Nothing changed."; fi
    quit_first
    print -r -- "step: plan"
    if (( PKCHANGE )); then
      print -r -- "  keep a copy of venv-s24 as venv-s24.before-s36.4 (the rollback wrapper puts it back)"
      for w in $TODO; do print -r -- "  install ${${w:t}%-py3-none-any.whl} into venv-s24 (offline, from the zip, no other package changes)"; done
    fi
    print -r -- "  Ops.app 0.12.2, ops-agent, ops-core, huddy-theme and ops-tui stay as they are; the look, layout and themes do not change (HUDdy stays the default, Slate is opt-in)"
    print -r -- "  this Mac's own card never waits for another Mac: ops-collector 0.13.10 writes this Mac's reading first, then asks each peer one at a time (20 s at most each)"
    if (( AKCHANGE )); then
      print -r -- "  back up ~/.ssh/authorized_keys, then add ${#AKLINES} line(s) between the marker lines '$MB' and '$ME', and nothing else:"
      for t in $AKFP; do print -r -- "    ops-read public key of $t (restrict, forced command ops-agent read-only; no shell, no forwarding, no pty)"; done
      print -r -- "  no key is created, no other key or line is touched, admin_authorized_keys is not touched, sshush mesh authkeys install is not used"
    else
      print -r -- "  authorized_keys: no change needed"
    fi
    for t in $AKNOTE; do print -r -- "  $t"; done
    if [[ $MAC == airhub ]]; then :; else
      if (( RFCHANGE )); then print -r -- "  real-fleet-local.toml: point this Mac's collector at its own ops-read key file and the peer list: ${ROUTED[*]:-none} (names and addresses taken from this Mac's SSHush config, never printed)"; else print -r -- "  real-fleet-local.toml: no change needed"; fi
    fi
    print -r -- "  restart the collector and ops-web LaunchAgents (still 127.0.0.1:$WEBPORT only)"
    typed_ok "APPROVE OPS 0.14.4 ${zsha[1,8]}"
    /bin/mkdir -p "$CFGBK"
    if (( PKCHANGE )); then
      if /usr/bin/ditto "$VENV" "$BACKUP"; then : > "$CFGBK/venv-swapped"; else
        /bin/rm -rf "$BACKUP" "$CFGBK"
        stop "copying venv-s24 to venv-s24.before-s36.4 failed (ditto). Nothing changed (the partial copy was removed)."
      fi
    fi
    if (( RFCHANGE )); then if [[ -f $CFGBK/rfl.before ]]; then :; else /bin/cp -p "$RFL" "$CFGBK/rfl.before"; fi; fi
    if (( AKCHANGE )); then
      if [[ -f $AK ]]; then
        /bin/cp -p "$AK" "$CFGBK/authorized_keys.before-$(/bin/date +%Y%m%dT%H%M%S)"
      else
        : > "$CFGBK/ak-created"
      fi
    fi
    if (( PKCHANGE )); then
      if "$VENV/bin/python" -m pip install -q --disable-pip-version-check --no-index --no-deps --force-reinstall $TODO >"$WORK/pip.log" 2>&1 && "$VENV/bin/python" -m pip check >>"$WORK/pip.log" 2>&1; then :; else
        print -r -- "  pip said: $(/usr/bin/tail -1 "$WORK/pip.log")"
        restore_all "the package install (pip) did not complete"
      fi
      for name ver in $WANT; do [[ $(iv $name) == $ver ]] || restore_all "after the install $name reports $(iv $name), not $ver"; done
    fi
    print -r -- "step: config"
    if (( AKCHANGE )); then
      /bin/cp "$WORK/ak.base" "$WORK/ak.new"
      if (( ${#AKLINES} > 0 )); then
        { print -r -- "$MB"; for t in $AKLINES; do print -r -- "$t"; done; print -r -- "$ME"; } >> "$WORK/ak.new"
      fi
      put_ak "$WORK/ak.new"
      if /usr/bin/ssh-keygen -lf "$AK" >/dev/null 2>&1; then :; else restore_all "authorized_keys no longer reads as a key file after the change"; fi
      for t in $AKLINES; do
        if /usr/bin/grep -qxF -- "$t" "$AK"; then :; else restore_all "an added line is not in authorized_keys after the change"; fi
      done
      for m in $PEERS; do
        if /usr/bin/grep -qF -- "${KBLOB[$m]}" "$AK"; then :; else restore_all "the $m key is not in authorized_keys after the change"; fi
      done
      print -r -- "  authorized_keys: ${#AKLINES} line(s) added ($(for t in $AKFP; do print -rn -- "${t#* } "; done))"
    fi
    if [[ $MAC == airhub ]]; then :; else
      if (( RFCHANGE )); then
        /bin/cp "$WORK/rfl.new" "$RFL"
        /bin/chmod 600 "$RFL"
        print -r -- "  real-fleet-local.toml: read key and peers set (${ROUTED[*]:-none})"
      fi
    fi
    restart_all
    print -r -- "  collector and ops-web restarted (ops-web 0.14.4, ops-collector 0.13.10)"
  fi
  print -r -- "step: check"
  [[ $(iv ops-web) == 0.14.4 && $(iv ops-collector) == 0.13.10 ]] || stop "ops-web 0.14.4 / ops-collector 0.13.10 are not both in venv-s24. $hint"
  print -r -- "  packages: ops-web 0.14.4, ops-collector 0.13.10; Ops.app $(av "$APP") unchanged"
  colloaded || stop "the collector LaunchAgent is not loaded on $MAC. $hint"
  webloaded || stop "the ops-web LaunchAgent is not loaded. $hint"
  print -r -- "  collector and ops-web LaunchAgents: loaded"
  if [[ $MAC == airhub ]]; then WEBPORT=8090; fi
  WAITS=${OPS_TEST_WAITS:-30}
  hz=""
  i=0
  while (( i < WAITS )); do
    if hz=$(/usr/bin/curl -fsS -m 2 "http://127.0.0.1:$WEBPORT/healthz" 2>/dev/null) && [[ $hz == *'"version": "0.14.4"'* ]]; then break; fi
    i=$((i+1))
    /bin/sleep 1
  done
  [[ $hz == *'"version": "0.14.4"'* ]] || stop "ops-web 0.14.4 is not answering on 127.0.0.1:$WEBPORT after $WAITS s. $hint"
  print -r -- "  ops-web: answering, 0.14.4 on 127.0.0.1:$WEBPORT"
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
  PYST='import json, sys
d = json.load(open(sys.argv[1]))
h = [x for x in d.get("hosts", []) if x.get("id") == sys.argv[2]]
print(h[0].get("state") if h else "missing")'
  own=$("$VENV/bin/python" -c "$PYST" "$SDC/fleet.json" "$MAC" 2>/dev/null || print -r -- unreadable)
  [[ $own == ok || $own == undocked ]] || stop "this Mac's own card reads '$own', not ok or undocked. $hint"
  print -r -- "  page: live from this Mac's own collector; own card $own"
  print -r -- "step: peers (each Mac is asked one at a time; a Mac that is off or has not pasted this block yet does not fail this block)"
  PW=${OPS_TEST_WAITS_PEERS:-90}
  i=0
  while (( i < PW )); do
    pending=0
    for m in $PEERS; do
      ps=$("$VENV/bin/python" -c "$PYST" "$SDC/fleet.json" "$m" 2>/dev/null || print -r -- unreadable)
      if [[ $ps == unknown || $ps == missing || $ps == unreadable ]]; then pending=1; fi
    done
    if (( pending == 0 )); then break; fi
    i=$((i+1))
    /bin/sleep 1
  done
  bad=0
  for m in $PEERS; do
    ps=$("$VENV/bin/python" -c "$PYST" "$SDC/fleet.json" "$m" 2>/dev/null || print -r -- unreadable)
    case $ps in
      ok) print -r -- "  $m: reads fine (ok)" ;;
      undocked) print -r -- "  $m: reads fine (undocked: the Thunderbolt cable is not connected; Wi-Fi is used)" ;;
      key-refused) bad=1; print -r -- "  $m: refused this Mac's key. It has not accepted this Mac's ops-read key yet: paste this block on $m too, then paste it here once more to see it turn ok" ;;
      unknown|missing|unreadable) bad=1; print -r -- "  $m: not polled yet (no route to it on this Mac, or the first read is still running)" ;;
      *) bad=1; print -r -- "  $m: $ps (asleep, off, or not on the network right now; this is about $m, not about this Mac)" ;;
    esac
  done
  if (( bad )); then print -r -- "ops-0.14.4: PASS on $MAC with peers still to settle (ops-web 0.14.4, ops-collector 0.13.10, own card $own). Paste this block on the other Macs, then paste it again on any Mac to see every peer."; else print -r -- "ops-0.14.4: PASS on $MAC (ops-web 0.14.4, ops-collector 0.13.10, own card $own, every peer reads fine)"; fi
)
