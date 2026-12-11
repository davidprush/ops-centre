#!/bin/zsh
# Harness for the Ops Centre 0.14.5 universal block (block-ops-0.14.5.zsh), its wrapper and its rollback wrapper. Three fixture Macs are first brought to the real 0.14.4 state with the shipped 0.14.3 and 0.14.4 blocks; then 0.14.5 is applied and rolled back.
# BotMachine only; contacts no other Mac. launchctl is a stub that really starts the LaunchAgents' ProgramArguments in
# throwaway HOMEs under TMPDIR. Three fixture Macs (AirHub, AlphaPro, AirClient) start as real 0.14.3 installs (the shipped
# 0.14.3 block is run on a 0.14.2 fixture), each with its own FRESH ops-read key pair, an SSHush config naming its peers and a
# throwaway sshd on 127.0.0.1 (own port, own authorized_keys, the forced command of the real lines), so peer reads are real ssh.
# The block under test is rebuilt from its template with the fresh public keys (the production block's key list is checked
# separately: its fingerprints, and that a Mac with another key is refused).
# Usage: test-blocks-s37-0.14.5.zsh <python 3.13> <s36-0.14.4.zip> <s35-0.14.3.zip> <s33-0.14.2.zip> <s37-0.14.5.zip>
set -u
PY=${1:a} ZIP=${2:a} Z143=${3:a} Z142=${4:a} Z145=${5:a}
here=${0:A:h}
B=$here/block-ops-0.14.4.zsh
BIN=$here/block-ops-0.14.4.zsh.in
WR=$here/wrapper-ops-0.14.4.zsh
RB=$here/rollback-ops-0.14.4.zsh
pass=0 fail=0
ok()  { print -r -- "PASS  $1"; (( pass++ )) }
bad() { print -r -- "FAIL  $1"; (( fail++ )) }
verdict() { if (( $2 == 0 )); then ok "$1"; else bad "$1"; [[ -n ${OUT:-} ]] && print -r -- "$OUT" | tail -16 | cut -c1-260 | /usr/bin/sed "s#$HOME#~#g"; fi }
SAND=$(mktemp -d "${TMPDIR:-/tmp}/ops-s36-blocks.XXXXXX")
answers() { /usr/bin/curl -fsS -m 2 "http://127.0.0.1:$1/healthz" >/dev/null 2>&1 }
if answers 8090 || answers 8091 || /usr/bin/nc -z 127.0.0.1 2201 2>/dev/null || /usr/bin/nc -z 127.0.0.1 2202 2>/dev/null || /usr/bin/nc -z 127.0.0.1 2203 2>/dev/null; then print -r -- "FAIL  something already answers on 127.0.0.1 8090, 8091 or 2201-2203 on BotMachine; stop it first"; exit 1; fi
reallist() { /bin/launchctl list 2>/dev/null | /usr/bin/awk '{print $3}' | /usr/bin/grep -F net.secondbrain | LC_ALL=C sort }
reallist > "$SAND/list-before"
tree_fp() { [[ -e $1 ]] || { print -r -- absent; return }; (cd "$1" && /usr/bin/find . -type f -print0 | LC_ALL=C sort -z | /usr/bin/xargs -0 /usr/bin/shasum -a 256 | /usr/bin/shasum -a 256 | /usr/bin/cut -c1-64) }
fsha() { [[ -f $1 ]] && /usr/bin/shasum -a 256 "$1" | /usr/bin/cut -c1-64 || print -r -- absent }
NOSWAP="total = 1024.00M  used = 0.00M  free = 1024.00M  (encrypted)"
unz() { local d=$SAND/z-${1:t:r}; [[ -d $d ]] || { mkdir -p "$d"; /usr/bin/ditto -x -k "$1" "$d"; }; print -r -- $d/*(/[1]) }
R=$(unz $ZIP); R143=$(unz $Z143); R142=$(unz $Z142)
B143=$R143/paste-blocks/block-ops-0.14.3.zsh

print -r -- "== static checks: the 0.14.5 block and its two wrappers =="
B5=$here/block-ops-0.14.5.zsh WR5=$here/wrapper-ops-0.14.5.zsh RB5=$here/rollback-ops-0.14.5.zsh
/bin/zsh -n "$B5"; verdict "block: zsh syntax (zsh -n)" $?
/bin/zsh -n "$WR5"; verdict "wrapper: zsh syntax (zsh -n)" $?
/bin/zsh -n "$RB5"; verdict "rollback wrapper: zsh syntax (zsh -n)" $?
for f in "$B5" "$WR5" "$RB5"; do
  body=("${(@f)$(<"$f")}")
  [[ ${body[1]} == '( set -e -o pipefail' && ${body[2]// /} == 'cd~' && ${body[-1]} == ')' ]]; verdict "${f:t}: opens with ( set -e -o pipefail, then cd ~; closes with )" $?
  /usr/bin/grep -q '!' "$f"; (( $? == 1 )); verdict "${f:t}: no ! character anywhere (zsh history expansion)" $?
  /usr/bin/grep -qE '^[[:space:]]*#' "$f"; (( $? == 1 )); verdict "${f:t}: no line starts with #" $?
  /usr/bin/grep -qE 'Desktop|/Volumes/Work|\.local"' "$f"; (( $? == 1 )); verdict "${f:t}: no ~/Desktop, no /Volumes/Work, no literal .local\"" $?
  /usr/bin/grep -qE '(^|[^0-9.])([0-9]{1,3}[.]){3}[0-9]{1,3}([^0-9.]|$)|([0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}|BEGIN [A-Z ]*PRIVATE|key=' "$f"; (( $? == 1 )); verdict "${f:t}: no IP address, no MAC address, no private key material, no ?key= URL" $?
done
/usr/bin/grep -q 'airhub\*) MAC=airhub' "$B5" && /usr/bin/grep -q 'alphapro\*) MAC=alphapro' "$B5" && /usr/bin/grep -q 'airclient\*) MAC=airclient' "$B5"; verdict "block: one universal block, detects AirHub / AlphaPro / AirClient" $?
/usr/bin/grep -qx '  BMH=david@botmachine' "$B5" && /usr/bin/grep -qx '  BMH=$BMH.local' "$B5"; verdict "block: fetches from david@botmachine.local (built in two steps)" $?
got5=$(/usr/bin/shasum -a 256 "$B5" | /usr/bin/cut -c1-64)
for f in "$WR5" "$RB5"; do
  want=$(/usr/bin/awk -F= '/^  WANT=/ {print $2}' "$f")
  [[ $want == $got5 ]] && /usr/bin/grep -qx '  H=david@botmachine' "$f" && /usr/bin/grep -qx '  H=$H.local' "$f" && /usr/bin/grep -qx '  TD=${TD%/}' "$f" && /usr/bin/grep -q 'mktemp -d "$TD/ops-s375-wrap' "$f"
  verdict "${f:t}: fetches from david@botmachine.local into \${TMPDIR:-/tmp}, pinned to the block's sha256 ($got5[1,12])" $?
done
/usr/bin/grep -q '^  /bin/zsh -f "$D/$N"$' "$WR5"; verdict "wrapper: runs the block with /bin/zsh -f" $?
/usr/bin/grep -q '^  /usr/bin/env OPS_UNDO=1 /bin/zsh -f "$D/$N"$' "$RB5"; verdict "rollback wrapper: runs the block with OPS_UNDO=1 and /bin/zsh -f" $?
(( $(/usr/bin/grep -c '/bin/launchctl' "$B5") == 1 )) && /usr/bin/grep -q 'LCTL=${OPS_TEST_LAUNCHCTL:-/bin/launchctl}' "$B5"; verdict "block: every launchctl call goes through \$LCTL" $?
/usr/bin/grep -q 'APPROVE OPS 0.14.5 ${zsha\[1,8\]}' "$B5" && /usr/bin/grep -q 'APPROVE OPS 0.14.5 UNDO' "$B5"; verdict "block: typed approval for the change and for the rollback" $?
/usr/bin/grep -qE '0\.0\.0\.0|mesh authkeys install|admin_authorized|administrators_authorized|ssh-keygen|authorized_keys\"? *>|keys/ops-read' "$B5"; (( $? == 1 )); verdict "block: no wildcard bind, never runs mesh authkeys install, never names admin_authorized_keys, makes or reads no key, never writes authorized_keys" $?
/usr/bin/grep -q 'swap (information only, never a stop)' "$B5" && ! /usr/bin/grep -qi 'swap.*stop "' "$B5"; verdict "block: swap is shown for information and never stops" $?

print -r -- "== zip =="
R5=$(unz $Z145)
Z145N=${Z145:t}
[[ -f $R5/dist/ops_web-0.14.5-py3-none-any.whl && ! -e $R5/dist/ops_web-0.14.4-py3-none-any.whl && -f $R5/dist/ops_collector-0.13.10-py3-none-any.whl ]]; verdict "zip: ops-web 0.14.5 replaces 0.14.4 in dist; ops-collector 0.13.10 stays" $?
same=0; for f in "$R"/dist/*(.); do b=${f:t}; case $b in ops_web-*) ;; *) /usr/bin/cmp -s "$f" "$R5/dist/$b" || same=1 ;; esac; done
(( same == 0 )); verdict "zip: every other dist file is byte-identical to the shipped 0.14.4 zip" $?
[[ $(tree_fp "$R5/app/Ops.app") == $(tree_fp "$R/app/Ops.app") && $(tree_fp "$R5/app/Ops Web.app") == $(tree_fp "$R/app/Ops Web.app") ]]; verdict "zip: Ops.app and Ops Web.app byte-identical to 0.14.4 (no new macOS prompt)" $?
(cd "$R5" && /usr/bin/shasum -a 256 -c MANIFEST.sha256 >/dev/null 2>&1); verdict "zip: MANIFEST.sha256 checks" $?
(cd "$SAND" && cp "$Z145" "$Z145.sha256" . && /usr/bin/shasum -a 256 -c "$Z145N.sha256" >/dev/null 2>&1); verdict "zip: matches its own .sha256" $?
/usr/bin/cmp -s "$R5/dist/ops_web-0.14.5-py3-none-any.whl" "${here:h}/dist/ops_web-0.14.5-py3-none-any.whl"; verdict "zip: the ops-web wheel is the one committed in the 0.14.5 tree (dist/)" $?

print -r -- "== the production key list =="
PK=$SAND/prod-keys.txt
/usr/bin/sed -n "/<<'KEYEOF'/,/^KEYEOF\$/p" "$B" | /usr/bin/sed '1d;$d' > "$PK"
(( $(/usr/bin/grep -c '^ssh-ed25519 ' "$PK") == 3 )); verdict "block: carries exactly three ops-read public keys (airhub, alphapro, airclient)" $?
for m in airhub alphapro airclient; do
  /usr/bin/grep " sshush:$m:ops-read\$" "$PK" > "$SAND/pk-$m.pub"
  fp=$(/usr/bin/ssh-keygen -lf "$SAND/pk-$m.pub" | /usr/bin/awk '{print $2}')
  /usr/bin/grep -qF "'$fp'" "$B"; verdict "block: $m key $fp is the fingerprint it checks" $?
done

LC=$SAND/bin/launchctl; mkdir -p "$SAND/bin"
cat > "$LC" <<STUB
#!/bin/zsh -f
S=\$HOME/.lcstub; /bin/mkdir -p "\$S"
print -r -- "\$*" >> "\$S/calls"
startit() {
  local l=\$1 pl=\$2
  args=("\${(@f)\$(/usr/bin/plutil -extract ProgramArguments json -o - "\$pl" | $PY -c 'import json,sys; print(chr(10).join(json.load(sys.stdin)))')}")
  [[ -x \${args[1]} ]] || exit 5
  /usr/bin/env XPC_SERVICE_NAME=\$l "\${args[@]}" >> "\$S/\$l.log" 2>&1 < /dev/null &
  print -r -- \$! > "\$S/\$l.pid"; print -r -- "\$pl" > "\$S/\$l.plist"
}
case \$1 in
  print) [[ -f \$S/\${2##*/}.pid ]] ;;
  enable|disable) exit 0 ;;
  kickstart)
    l=\${3##*/}; [[ -f \$S/\$l.pid ]] || exit 3
    p=\$(<"\$S/\$l.pid"); if [[ \$p == <-> ]]; then kill \$p 2>/dev/null; sleep 1; fi
    if [[ -f \$S/\$l.plist ]]; then startit \$l "\$(<"\$S/\$l.plist")"; fi ;;
  bootstrap) l=\${3:t:r}; [[ -f \$S/\$l.pid ]] && exit 37; startit \$l "\$3" ;;
  bootout) l=\${2##*/}; [[ -f \$S/\$l.pid ]] || exit 3; p=\$(<"\$S/\$l.pid"); [[ \$p == <-> ]] && kill \$p 2>/dev/null; /bin/rm -f "\$S/\$l.pid" "\$S/\$l.plist" ;;
  *) exit 0 ;;
esac
STUB
chmod +x "$LC"
W142=$R142/dist
mkhome() {  # mkhome <name> <mac> <collector 1|0>; sets H V; a 0.14.2 install as the 0.14.2 block leaves it
  H=$SAND/$1/h; V=$H/.local/share/ops-centre/venv-s24
  mkdir -p "$H/.local/share/ops-centre" "$H/.local/bin" "$H/.config/ops-centre" "$H/Applications" "$H/Downloads" "$H/.lcstub" "$H/Library/LaunchAgents" "$H/Library/Logs/ops-centre"
  local rc=0 w=($W142/huddy_theme-0.2.1-py3-none-any.whl $W142/ops_core-0.11.2-py3-none-any.whl $W142/ops_agent-0.11.4-py3-none-any.whl $W142/ops_web-0.14.2-py3-none-any.whl)
  [[ $3 == 1 ]] && w+=($W142/ops_collector-0.13.8-py3-none-any.whl)
  "$PY" -m venv "$V" || rc=1
  "$V/bin/python" -m pip install -q --disable-pip-version-check $w > "$SAND/$1.pip.log" 2>&1 || rc=1
  for e in ops-agent ops-collector ops-web; do [[ -x $V/bin/$e ]] && ln -sfn "$V/bin/$e" "$H/.local/bin/$e"; done
  print -r -- "host = \"$2\"" > "$H/.config/ops-centre/agent.toml"
  /usr/bin/ditto "$R142/app/Ops.app" "$H/Applications/Ops.app" || rc=1
  print -r -- '{"url": "http://127.0.0.1:'$4'/"}' > "$H/.config/ops-centre/ops-app.json"
  "$V/bin/ops-agent" relocate demo-fleet --fleet "$H/.local/share/ops-centre/actions-fleet" >/dev/null 2>&1 || rc=1
  return $rc
}
web_up() {  # web_up <port>: write and start the ops-web LaunchAgent the way 0.14.2 does
  (HOME=$H; "$V/bin/ops-web" plist --live-config "$H/.config/ops-centre/ops-web-live.json" --exe "$V/bin/ops-web" --port "$1" > "$SAND/web.plist" && "$V/bin/ops-agent" launchd write --which web --from "$SAND/web.plist" --plist-dir "$H/Library/LaunchAgents" >/dev/null && HOME=$H "$V/bin/ops-agent" launchd load --which web --plist-dir "$H/Library/LaunchAgents" --launchctl "$LC" >/dev/null)
  local n; for n in {1..30}; do answers $1 && return 0; sleep 1; done; return 1
}
mirror_cfg() {  # the 0.14.2 config on AlphaPro / AirClient: mirror of AirHub over ssh; the AirHub name does not resolve
  local md="$H/Library/Application Support/ops-centre/mirror"
  mkdir -p "$md" "$H/.config/ops-centre/mirror-ssh" "$H/.config/ops-centre/deploy/profiles"
  : > "$H/.config/ops-centre/deploy/profiles/Brewfile.core"
  : > "$H/.config/ops-centre/mirror-ssh/id_ed25519"; : > "$H/.config/ops-centre/mirror-ssh/known_hosts"; chmod 600 "$H"/.config/ops-centre/mirror-ssh/*
  print -r -- '{"schema": "ops-deploy-live/1", "this_mac": "'$1'"}' > "$H/.config/ops-centre/deploy-live.json"
  print -r -- '{"schema": "ops-web-live/1", "deploy_fleet": "~/.config/ops-centre/deploy-live.json", "models_agent": "~/.local/share/ops-centre/venv-s24/bin/ops-agent", "launch_agent": "~/.local/share/ops-centre/venv-s24/bin/ops-agent", "state_dir": "~/Library/Application Support/ops-centre/mirror", "hostmap": "~/Library/Application Support/ops-centre/mirror/hostmap.json", "mirror_ssh": {"user": "david", "identity": "~/.config/ops-centre/mirror-ssh/id_ed25519", "known_hosts": "~/.config/ops-centre/mirror-ssh/known_hosts", "lan": "airhub.invalid", "alias": "ops-mirror-airhub"}, "actions_fleet": "~/.local/share/ops-centre/actions-fleet", "actions_real_fleet": true}' > "$H/.config/ops-centre/ops-web-live.json"
  chmod 600 "$H/.config/ops-centre/ops-web-live.json"
}
ver() { "$V/bin/python" -c 'from importlib.metadata import version
out = []
for n in ("ops-web", "ops-collector"):
    try:
        out.append(version(n))
    except Exception:
        out.append("-")
print(" ".join(out))' }
lcdown() { local f p; for f in "$H"/.lcstub/*.pid(N); do p=$(<$f); [[ $p == <-> ]] && kill $p 2>/dev/null; rm -f $f; done; sleep 1 }
sw() { H=${HH[$1]}; V=$H/.local/share/ops-centre/venv-s24; }

cp "$ZIP" "$ZIP.sha256" "$SAND/"; RZ=$SAND/${ZIP:t}
cp "$Z143" "$Z143.sha256" "$SAND/"; RZ143=$SAND/${Z143:t}
ZSHA=$(/usr/bin/awk '{print $1}' "$ZIP.sha256"); P="APPROVE OPS 0.14.4 ${ZSHA[1,8]}"; U="APPROVE OPS 0.14.4 UNDO"
ZSHA3=$(/usr/bin/awk '{print $1}' "$Z143.sha256"); P3="APPROVE OPS 0.14.3 ${ZSHA3[1,8]}"
OUTS=$SAND/all-output.txt; : > "$OUTS"
run_block() {  # run_block <label> <block> <host> <zip> [env...]; sets OUT, RC
  local label=$1 blk=$2 hn=$3 zp=$4; shift 4
  OUT=$(cd "$SAND" && /usr/bin/env -i HOME="$H" USER="$USER" LOGNAME="$USER" PATH=/usr/bin:/bin:/usr/sbin:/sbin TMPDIR="${TMPDIR:-/tmp}" \
        OPS_OLLAMA_URL=http://127.0.0.1:9 OPS_TEST_LAUNCHCTL="$LC" OPS_TEST_HOST="$hn" OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_ZIP="$zp" OPS_TEST_WAITS_PEERS=${PEERWAIT:-60} "$@" /bin/zsh -f "$blk" < /dev/null 2>&1); RC=$?
  print -r -- "--- $label (rc=$RC)" >> "$OUTS"; print -r -- "$OUT" >> "$OUTS"
}
last() { local -a l; l=("${(@f)OUT}"); print -r -- "${l[-1]}" }
state_of() { /usr/bin/curl -fsS -m 3 "http://127.0.0.1:$1/api/state" 2>/dev/null }
host_state() {  # host_state <home> <id>: the state of one card in that Mac's collector cache
  "$PY" -c 'import json,sys
try:
    d = json.load(open(sys.argv[1]))
    h = [x for x in d["hosts"] if x["id"] == sys.argv[2]]
    print(h[0]["state"] if h else "missing")
except Exception:
    print("unreadable")' "$1/Library/Application Support/ops-centre/fleet.json" "$2"
}
wait_state() {  # wait_state <home> <id> <state> <seconds>
  local n; for (( n = 0; n < $4; n++ )); do { local s=$(host_state "$1" "$2"); [[ $s == $3 || ( $3 == ok && $s == undocked ) ]] && return 0; }; sleep 1; done; return 1
}

print -r -- "== fresh keys, fixture Macs, throwaway sshd =="
KD=$SAND/keys; mkdir -p $KD
typeset -A PORT HH FP BLOB SSHPID
PORT=(airhub 2201 alphapro 2202 airclient 2203)
for m in airhub alphapro airclient; do
  /usr/bin/ssh-keygen -q -t ed25519 -N '' -C "sshush:$m:ops-read" -f $KD/$m-opsread
  /usr/bin/ssh-keygen -q -t ed25519 -N '' -C "host-$m" -f $KD/$m-host
  FP[$m]=$(/usr/bin/ssh-keygen -lf $KD/$m-opsread.pub | /usr/bin/awk '{print $2}')
  BLOB[$m]=$(/usr/bin/awk '{print $2}' $KD/$m-opsread.pub)
done
/usr/bin/ssh-keygen -q -t ed25519 -N '' -C "David-AirClient" -f $KD/admin
[[ ${FP[airhub]} != ${FP[alphapro]} && ${FP[alphapro]} != ${FP[airclient]} && ${FP[airhub]} != $(/usr/bin/awk '{print $2}' <<< "$(/usr/bin/ssh-keygen -lf $SAND/pk-airhub.pub)") ]]; verdict "fresh ops-read keys: three new key pairs, none of them a production key" $?
FK=$SAND/fresh-keys.txt; for m in airhub alphapro airclient; do print -r -- "ssh-ed25519 ${BLOB[$m]} sshush:$m:ops-read" >> $FK; done
/opt/homebrew/bin/python3.13 "$here/mkblock144.py" "$BIN" "$SAND/block-fresh.zsh" "$FK" > /dev/null; verdict "block variant built from the template with the fresh public keys" $?
BF=$SAND/block-fresh.zsh
/usr/bin/diff <(/usr/bin/sed -E "s#ssh-ed25519 [A-Za-z0-9+/=]+ sshush:#K sshush:#; s#SHA256:[A-Za-z0-9+/]+#FP#g" "$B") <(/usr/bin/sed -E "s#ssh-ed25519 [A-Za-z0-9+/=]+ sshush:#K sshush:#; s#SHA256:[A-Za-z0-9+/]+#FP#g" "$BF") > /dev/null; verdict "fresh-key variant differs from the production block only in the key lines and fingerprints" $?
sshush_fx() {  # sshush_fx <mac>; H set: this fixture Mac's SSHush state (its own fresh ops-read key, a stanza per peer)
  local m=$1 S=$H/.local/share/sshush p id=k$1
  mkdir -p $S/keys/ops-read $S/ssh_config.d; chmod 700 $S $S/keys $S/keys/ops-read
  /bin/cp $KD/$m-opsread $S/keys/ops-read/$id; /bin/cp $KD/$m-opsread.pub $S/keys/ops-read/$id.pub; chmod 600 $S/keys/ops-read/$id
  : > $S/known_hosts; : > $S/ssh_config.d/sshush.conf
  for p in airhub alphapro airclient; do
    [[ $p == $m ]] && continue
    [[ $m == airclient && $p == airhub ]] && continue
    print -r -- "fx-$p $(/usr/bin/awk '{print $1, $2}' $KD/$p-host.pub)" >> $S/known_hosts
    local kinds=("")
    [[ ( $m == airhub && $p == alphapro ) || ( $m == alphapro && $p == airhub ) ]] && kinds+=("-tb")
    local k; for k in "${kinds[@]}"; do
      print -rl -- "Host $p$k-ops-read" "  HostName 127.0.0.1" "  HostKeyAlias fx-$p" "  User $USER" "  Port ${PORT[$p]}" "  IdentityFile $S/keys/ops-read/$id" "  IdentitiesOnly yes" "  IdentityAgent none" "  StrictHostKeyChecking yes" "" >> $S/ssh_config.d/sshush.conf
    done
  done
  chmod 600 $S/known_hosts $S/ssh_config.d/sshush.conf
}
ak_fx() {  # ak_fx <mac>; H set: the authorized_keys that Mac has today
  mkdir -p $H/.ssh; chmod 700 $H/.ssh
  local pre="restrict,command=\"$H/.local/bin/ops-agent read-only\" ssh-ed25519" adm="ssh-ed25519 $(/usr/bin/awk '{print $2}' $KD/admin.pub) David-AirClient"
  case $1 in
    airhub) { print -r -- "# mac-ssh-mesh (not ours)"; print -r -- "$adm"; print -r -- "ssh-ed25519 ${BLOB[airclient]} sshush:airclient:ops-read"; } > $H/.ssh/authorized_keys ;;
    alphapro) { print -r -- "# mac-ssh-mesh (not ours)"; print -r -- "$adm"; print -r -- "$pre ${BLOB[airhub]} sshush:airhub:ops-read"; } > $H/.ssh/authorized_keys ;;
    airclient) { print -r -- "$adm"; print -rn -- "$pre ${BLOB[airhub]} sshush:airhub:ops-read"; } > $H/.ssh/authorized_keys ;;
  esac
  chmod 600 $H/.ssh/authorized_keys
  print -r -- "admin-only file, never ours" > $H/.ssh/administrators_authorized_keys
}
sshd_up() {  # sshd_up <mac>: a throwaway sshd on 127.0.0.1 for that fixture Mac (own authorized_keys, own host key)
  local m=$1 c=$SAND/sshd-$1.conf
  print -rl -- "Port ${PORT[$m]}" "ListenAddress 127.0.0.1" "HostKey $KD/$m-host" "PidFile $SAND/sshd-$m.pid" "AuthorizedKeysFile ${HH[$m]}/.ssh/authorized_keys" "UsePAM no" "PasswordAuthentication no" "KbdInteractiveAuthentication no" "StrictModes no" "LogLevel ERROR" "SetEnv HOME=${HH[$m]}" "AllowUsers $USER" > $c
  /usr/sbin/sshd -f $c -E $SAND/sshd-$m.log
  local n; for n in {1..10}; do /usr/bin/nc -z 127.0.0.1 ${PORT[$m]} 2>/dev/null && return 0; sleep 1; done; return 1
}
sshd_down() { local f p; for f in $SAND/sshd-*.pid(N); do p=$(<$f); [[ $p == <-> ]] && kill -CONT $p 2>/dev/null; [[ $p == <-> ]] && kill $p 2>/dev/null; rm -f $f; done }
lcup() {  # bring a fixture Mac's LaunchAgents back up with the stub
  local pl; for pl in "$H"/Library/LaunchAgents/*.plist(N); do HOME=$H "$LC" bootstrap "gui/$(id -u)" "$pl" >/dev/null 2>&1; done
  sleep 2
}
mk143() {  # mk143 <name> <mac> <collector 1|0> <web port>: a real 0.14.3 install (0.14.2 fixture + the shipped 0.14.3 block)
  mkhome $1 $2 $3 $4 || return 1
  HH[$2]=$H
  if [[ $2 == airhub ]]; then
    SDH="$H/Library/Application Support/ops-centre"; mkdir -p "$SDH"
print -rl -- 'schema = "ops-real-fleet/1"' 'this = "airhub"' > "$H/.config/ops-centre/real-fleet.toml"
print -rl -- "state_dir = \"$SDH\"" "agent = \"$V/bin/ops-agent\"" "loopback_only = false" > "$H/.config/ops-centre/collector.toml"
"$PY" -c 'import json, sys
ms = [{"name": n, "display_name": n, "model": None, "lan_address": None, "local_name": None, "thunderbolt_address": None, "link": "unknown", "ssh_alias": None, "status": "active"} for n in ("airhub", "alphapro", "airclient")]
print(json.dumps({"schema": "ops-hostmap/1", "machines": ms}))' > "$H/.config/ops-centre/hostmap.json"
(HOME=$H; "$V/bin/ops-collector" plist --real-fleet > "$SAND/hubcol.plist" && "$V/bin/ops-agent" launchd write --which collector --from "$SAND/hubcol.plist" --plist-dir "$H/Library/LaunchAgents" >/dev/null) && print -r -- none > "$H/.lcstub/net.secondbrain.ops-collector.pid" && print -r -- "$H/Library/LaunchAgents/net.secondbrain.ops-collector.plist" > "$H/.lcstub/net.secondbrain.ops-collector.plist"; verdict "fixture AirHub: collector LaunchAgent written and marked loaded (0.13.8 not started: it would ssh; kickstart starts the installed one)" $?
print -r -- "{\"schema\": \"ops-web-live/1\", \"state_dir\": \"$SDH\", \"actions_fleet\": \"~/.local/share/ops-centre/actions-fleet\", \"actions_real_fleet\": true}" > "$H/.config/ops-centre/ops-web-live.json"
web_up 8090; verdict "fixture AirHub: ops-web 0.14.2 answers on 8090" $?
  else
    mirror_cfg $2; web_up $4 || return 1
  fi
  run_block "$1-0.14.3" "$B143" $2 "$RZ143" OPS_TYPED="$P3"
  (( RC == 0 )) && [[ $(last) == *"PASS on $2"* ]]
}
mk143 ap alphapro 1 8091; verdict "fixture AlphaPro: a real 0.14.3 install (own local collector, page live)" $?
lcdown
mk143 ac airclient 0 8091; verdict "fixture AirClient: a real 0.14.3 install (own local collector, page live)" $?
lcdown
mk143 hub airhub 1 8090; verdict "fixture AirHub: a real 0.14.3 install" $?
lcdown
for m in airhub alphapro airclient; do H=${HH[$m]}; sshush_fx $m; ak_fx $m; done
sshd_up airhub && sshd_up alphapro && sshd_up airclient; verdict "fixture sshd: three throwaway sshd on 127.0.0.1 (own port, own authorized_keys)" $?
# AirHub's own settings (David's real-fleet.toml): its own ops-read key and the other two Macs
sw airhub; HUBRF=$H/.config/ops-centre/real-fleet.toml
print -rl -- 'schema = "ops-real-fleet/1"' 'this = "airhub"' "read_identity = \"$H/.local/share/sshush/keys/ops-read/kairhub\"" 'peers = ["alphapro", "airclient"]' '' '[hosts.alphapro]' "user = \"$USER\"" 'wifi = "127.0.0.1"' "wifi_port = ${PORT[alphapro]}" '' '[hosts.airclient]' "user = \"$USER\"" 'wifi = "127.0.0.1"' "wifi_port = ${PORT[airclient]}" > $HUBRF; chmod 600 $HUBRF
AKH0=$SAND/ak-hub.orig; AKP0=$SAND/ak-ap.orig; AKC0=$SAND/ak-ac.orig
/bin/cp ${HH[airhub]}/.ssh/authorized_keys $AKH0; /bin/cp ${HH[alphapro]}/.ssh/authorized_keys $AKP0; /bin/cp ${HH[airclient]}/.ssh/authorized_keys $AKC0
ADM0=$(fsha ${HH[alphapro]}/.ssh/administrators_authorized_keys)

cp "$Z145" "$Z145.sha256" "$SAND/"; RZ5=$SAND/${Z145:t}
ZSHA5=$(/usr/bin/awk '{print $1}' "$Z145.sha256"); P5="APPROVE OPS 0.14.5 ${ZSHA5[1,8]}"; U5="APPROVE OPS 0.14.5 UNDO"
HIGHSWAP="total = 9216.00M  used = 8700.00M  free = 516.00M  (encrypted)"
snap() {  # snap <mac>: everything the 0.14.5 block must leave alone, as one line of fingerprints
  local h=${HH[$1]}
  print -r -- "$(tree_fp $h/.config/ops-centre) $(tree_fp $h/Applications/Ops.app) $(fsha $h/.ssh/authorized_keys) $(fsha $h/.ssh/administrators_authorized_keys) $(tree_fp $h/.local/share/sshush) $(tree_fp $h/Library/LaunchAgents) $(tree_fp $h/.local/bin)"
}
hz() { /usr/bin/curl -fsS -m 2 "http://127.0.0.1:$1/healthz" 2>/dev/null }
bring144() {  # bring144 <mac> <port>: the shipped 0.14.4 block, on the fixture as it stands (the real 0.14.4 state)
  sw $1; lcup
  PEERWAIT=45 run_block "$1-0.14.4" "$BF" $1 "$RZ" OPS_TYPED="$P"
  (( RC == 0 )) && [[ $(last) == *"PASS on $1"* && $(ver) == "0.14.4 0.13.10" ]]
}

print -r -- "== the three fixture Macs, at their real 0.14.4 state =="
bring144 alphapro; verdict "fixture AlphaPro: the shipped 0.14.4 block applied (ops-web 0.14.4, collector 0.13.10, own SSHush key, one peer line)" $?
lcdown
bring144 airclient; verdict "fixture AirClient: the shipped 0.14.4 block applied (no trailing newline in authorized_keys, no SSHush route to AirHub)" $?
lcdown
bring144 airhub; verdict "fixture AirHub: the shipped 0.14.4 block applied (an unrestricted AirClient line left alone)" $?
lcdown

print -r -- "== wrong Mac =="
sw alphapro; lcup
run_block wrong "$B5" botmachine "$RZ5" OPS_TYPED="$P5"
(( RC == 2 )) && [[ $OUT == *"this Mac is 'botmachine'. Nothing changed."* ]]; verdict "BotMachine (or any other Mac): STOP before anything changes" $?
lcdown

for m in alphapro airclient airhub; do
  sw $m; lcup
  [[ $m == airhub ]] && PT=8090 || PT=8091
  print -r -- "== $m: update to 0.14.5 =="
  S0=$(snap $m); V0=$(tree_fp "$V"); LC0=$(ver)
  AK0=$(fsha $H/.ssh/authorized_keys)
  run_block "$m-badphrase" "$B5" $m "$RZ5" OPS_TYPED="APPROVE OPS 0.14.5 00000000"
  (( RC == 1 )) && [[ $(last) == "STOP: the phrase did not match. Nothing changed." && $(tree_fp "$V") == $V0 && ! -e $V.before-s37 && $(snap $m) == $S0 ]]; verdict "$m: a wrong phrase changes nothing (packages, backup, settings)" $?
  if [[ $m == alphapro ]]; then
    /bin/cp "$RZ5.sha256" "$SAND/good5.sha"; print -r -- "0000000000000000000000000000000000000000000000000000000000000000  ${RZ5:t}" > "$RZ5.sha256"
    run_block "$m-badsha" "$B5" $m "$RZ5" OPS_TYPED="$P5"
    /bin/cp "$SAND/good5.sha" "$RZ5.sha256"
    (( RC == 1 )) && [[ $OUT == *"does not match its .sha256. Nothing changed."* && $(tree_fp "$V") == $V0 ]]; verdict "$m: a zip that does not match its sha256 stops, nothing changed" $?
    ( exec -a "$H/Applications/Ops.app/Contents/MacOS/Ops" /bin/sleep 40 ) &
    OPSPID=$!; sleep 1
    run_block "$m-open" "$B5" $m "$RZ5" OPS_TYPED="$P5"
    kill $OPSPID 2>/dev/null; wait $OPSPID 2>/dev/null
    (( RC == 1 )) && [[ $OUT == *"Ops.app is open. Quit it (Cmd+Q), then paste again. Nothing changed."* && $(tree_fp "$V") == $V0 && ! -e $V.before-s37 ]]; verdict "$m: with Ops.app open the block asks to quit it first, nothing changed" $?
  fi
  SWOPT="$NOSWAP"; [[ $m == airclient ]] && SWOPT="$HIGHSWAP"
  run_block "$m-apply" "$B5" $m "$RZ5" OPS_TYPED="$P5" OPS_TEST_SWAPUSAGE="$SWOPT"
  (( RC == 0 )) && [[ $(last) == "ops-0.14.5: PASS on $m (ops-web 0.14.5;"* ]]; verdict "$m: apply PASS" $?
  [[ $(ver) == "0.14.5 0.13.10" && $OUT == *"swap (information only, never a stop): $SWOPT"* ]]; verdict "$m: ops-web 0.14.5, ops-collector 0.13.10 as before; swap printed for information ($m: $([[ $m == airclient ]] && print -r -- 'high swap, still PASS' || print -r -- 'no swap'))" $?
  [[ $(snap $m) == $S0 ]]; verdict "$m: settings, SSHush state, authorized_keys, administrators_authorized_keys, LaunchAgents, Ops.app and ~/.local/bin are byte-identical to before" $?
  [[ $OUT == *"byte-identical before and after"* ]]; verdict "$m: the block itself reports the byte-identical settings check" $?
  /usr/bin/curl -fsS -m 5 http://127.0.0.1:$PT/healthz | /usr/bin/grep -q '"version": "0.14.5"'; verdict "$m: ops-web 0.14.5 answers on $PT" $?
  pg=$(/usr/bin/curl -fsS -m 5 http://127.0.0.1:$PT/ 2>/dev/null); st=$(state_of $PT)
  [[ $pg == *'class="tabbar"'* && $pg == *data-view-set=* ]] && [[ $st == *'"status":"live"'* && $st == *'"banner":null'* && $pg != *"Collector stale"* && ${(L)pg} != *mirror* ]]; verdict "$m: page live from this Mac's own collector, no banner, tab bar present" $?
  [[ $(host_state $H $m) == (ok|undocked) ]]; verdict "$m: own card ok" $?
  [[ -d $V.before-s37 && $("$V.before-s37/bin/python" -c 'from importlib.metadata import version; print(version("ops-web"))') == 0.14.4 ]]; verdict "$m: venv-s24.before-s37 holds ops-web 0.14.4" $?
  run_block "$m-again" "$B5" $m "$RZ5" OPS_TYPED="$P5"
  (( RC == 0 )) && [[ $OUT == *"nothing to change here"* && $(snap $m) == $S0 ]]; verdict "$m: pasting again changes nothing" $?
  RUN=$(cd "$SAND" && /usr/bin/env -i HOME="$H" USER="$USER" PATH=/usr/bin:/bin:/usr/sbin:/sbin TMPDIR="${TMPDIR:-/tmp}" OPS_TEST_LAUNCHCTL="$LC" OPS_TEST_HOST=$m OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_UNDO=1 OPS_TYPED="$U5" /bin/zsh -f "$B5" < /dev/null 2>&1); RC=$?; OUT=$RUN
  print -r -- "--- $m-undo (rc=$RC)" >> "$OUTS"; print -r -- "$OUT" >> "$OUTS"
  (( RC == 0 )) && [[ $(last) == "ops-0.14.5: UNDO PASS (back to ops-web 0.14.4 on $m; settings unchanged)" ]]; verdict "$m: rollback UNDO PASS" $?
  [[ $(tree_fp "$V") == $V0 && $(ver) == $LC0 && ! -e $V.before-s37 && $(snap $m) == $S0 ]]; verdict "$m: after the rollback the packages are byte-identical to the 0.14.4 install and the settings are untouched" $?
  for n in {1..30}; do hz $PT | /usr/bin/grep -q '"version": "0.14.4"' && break; sleep 1; done
  hz $PT | /usr/bin/grep -q '"version": "0.14.4"'; verdict "$m: after the rollback ops-web 0.14.4 answers on $PT" $?
  RUN=$(cd "$SAND" && /usr/bin/env -i HOME="$H" USER="$USER" PATH=/usr/bin:/bin:/usr/sbin:/sbin TMPDIR="${TMPDIR:-/tmp}" OPS_TEST_LAUNCHCTL="$LC" OPS_TEST_HOST=$m OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_UNDO=1 OPS_TYPED="$U5" /bin/zsh -f "$B5" < /dev/null 2>&1); RC=$?; OUT=$RUN
  (( RC == 1 )) && [[ $(last) == *"nothing to undo"* ]]; verdict "$m: a second rollback says there is nothing to undo" $?
  if [[ $m == airclient ]]; then
    print -r -- "== airclient: a failed package install puts 0.14.4 back =="
    BZ=$SAND/broken; /bin/rm -rf $BZ; mkdir -p $BZ; /usr/bin/ditto -x -k "$RZ5" $BZ
    BR=$BZ/ops-centre-s37-0.14.5; print -r -- "not a wheel" > $BR/dist/ops_web-0.14.5-py3-none-any.whl
    (cd $BR && /bin/rm -f MANIFEST.sha256 && /usr/bin/find . -type f | LC_ALL=C sort | sed 's#^\./##' | while IFS= read -r f; do /usr/bin/shasum -a 256 -- "$f"; done > $BZ/M && mv $BZ/M MANIFEST.sha256)
    (cd $BZ && /usr/bin/ditto -c -k --keepParent ops-centre-s37-0.14.5 $BZ/ops-centre-s37-0.14.5.zip && /usr/bin/shasum -a 256 ops-centre-s37-0.14.5.zip > ops-centre-s37-0.14.5.zip.sha256)
    BP="APPROVE OPS 0.14.5 $(/usr/bin/awk '{print substr($1,1,8)}' $BZ/ops-centre-s37-0.14.5.zip.sha256)"
    run_block "$m-broken" "$B5" $m "$BZ/ops-centre-s37-0.14.5.zip" OPS_TYPED="$BP"
    (( RC == 1 )) && [[ $OUT == *"the package install (pip) did not complete; the 0.14.4 packages are back in place."* && $(tree_fp "$V") == $V0 && ! -e $V.before-s37 && $(snap $m) == $S0 ]]; verdict "$m: a wheel that cannot install: STOP, venv-s24 back byte-identical, no backup left, settings untouched" $?
    for n in {1..30}; do hz $PT | /usr/bin/grep -q '"version": "0.14.4"' && break; sleep 1; done
    hz $PT | /usr/bin/grep -q '"version": "0.14.4"'; verdict "$m: ops-web 0.14.4 still answers after the failed install" $?
  fi
  if [[ $m == alphapro ]]; then
    run_block "$m-reapply" "$B5" $m "$RZ5" OPS_TYPED="$P5"
    (( RC == 0 )) && [[ $(ver) == "0.14.5 0.13.10" && $(snap $m) == $S0 ]]; verdict "$m: apply again after a rollback passes (settings still identical)" $?
  fi
  lcdown
done

reallist > "$SAND/list-after"
/usr/bin/cmp -s "$SAND/list-before" "$SAND/list-after"; verdict "BotMachine's real launchd list is unchanged (the stub was used throughout)" $?
left=$(print -rl -- "${TMPDIR:-/tmp}"/ops-s375-block.*(N) | /usr/bin/grep -c . || true)
(( left == 0 )); verdict "no ops-s375-block staging folder is left in TMPDIR" $?
sshd_down
! answers 8090 && ! answers 8091 && ! /usr/bin/nc -z 127.0.0.1 2201 2>/dev/null && ! /usr/bin/nc -z 127.0.0.1 2202 2>/dev/null && ! /usr/bin/nc -z 127.0.0.1 2203 2>/dev/null; verdict "every ops-web and sshd the harness started is stopped" $?
print -r -- "outputs: $OUTS"
print -r -- "test-blocks-s37-0.14.5: $pass passed, $fail failed"
(( fail == 0 ))
