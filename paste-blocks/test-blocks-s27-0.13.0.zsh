#!/bin/zsh
# Harness for the Ops Centre 0.13.0 universal block (block-ops-0.13.0.zsh, S26-S30) and its fetch wrapper
# (wrapper-ops-0.13.0.zsh). Install and update blocks report swap as info only and never stop on it (David, t80u).
# BotMachine only; never contacts another host; never calls the real launchctl. Throwaway HOMEs under ${TMPDIR:-/tmp}:
# AirHub on 0.12.3 (the released state), AirHub on 0.12.1, AirHub on 0.11.0 (collector too old: STOP), AlphaPro and AirClient
# on 0.12.3 packages (no ops-web yet). launchctl is a stub (OPS_TEST_LAUNCHCTL) that really starts the ops-web LaunchAgent's
# ProgramArguments, so the block's healthz check talks to a real ops-web 0.13.0 on 127.0.0.1:8090 / 8091.
# Usage: test-blocks-s27-0.13.0.zsh <python 3.13> <s27-0.13.0.zip> <s26-0.12.3.zip> <s25-0.12.1.zip> <s24-0.11.0.zip>
set -u
PY=${1:a} ZIP=${2:a} Z123=${3:a} Z121=${4:a} Z11=${5:a}
here=${0:A:h}
B=$here/block-ops-0.13.0.zsh
WR=$here/wrapper-ops-0.13.0.zsh
pass=0 fail=0
ok()  { print -r -- "PASS  $1"; (( pass++ )) }
bad() { print -r -- "FAIL  $1"; (( fail++ )) }
verdict() { if (( $2 == 0 )); then ok "$1"; else bad "$1"; fi }
SAND=$(mktemp -d "${TMPDIR:-/tmp}/ops-s27-blocks.XXXXXX")
stages() { print -rl -- "${TMPDIR:-/tmp}"/ops-s271-block.*(N) "${TMPDIR:-/tmp}"/ops-s271-wrap.*(N) | /usr/bin/grep -c . }
stages_before=$(stages)
realmap() { /bin/launchctl print-disabled "gui/$(id -u)" 2>/dev/null | /usr/bin/grep -F '"' | /usr/bin/sed 's/^[[:space:]]*//' | LC_ALL=C sort }
realmap > "$SAND/map-before"
reallist() { /bin/launchctl list 2>/dev/null | /usr/bin/awk '{print $3}' | /usr/bin/grep -F net.secondbrain | LC_ALL=C sort }
reallist > "$SAND/list-before"
tree_fp() { [[ -e $1 ]] || { print -r -- absent; return }; (cd "$1" && /usr/bin/find . -type f -print0 | LC_ALL=C sort -z | /usr/bin/xargs -0 /usr/bin/shasum -a 256 | /usr/bin/shasum -a 256 | /usr/bin/cut -c1-64) }
fsha() { [[ -f $1 ]] && /usr/bin/shasum -a 256 "$1" | /usr/bin/cut -c1-64 || print -r -- absent }
REALAPP=$(tree_fp "$HOME/Applications/Ops.app")
NOSWAP="total = 1024.00M  used = 0.00M  free = 1024.00M  (encrypted)"
SW156="total = 1024.00M  used = 1.56M  free = 1022.44M  (encrypted)"
DEAD="http://127.0.0.1:9"
answers() { /usr/bin/curl -fsS -m 2 "http://127.0.0.1:$1/healthz" >/dev/null 2>&1 }
if answers 8090 || answers 8091; then print -r -- "FAIL  something already answers on 127.0.0.1:8090 or 8091 on BotMachine; stop it first"; exit 1; fi

print -r -- "== static checks =="
/bin/zsh -n "$B"; verdict "block: zsh syntax" $?
/bin/zsh -n "$WR"; verdict "wrapper: zsh syntax" $?
body=("${(@f)$(<"$B")}")
[[ ${body[1]} == '( set -e -o pipefail' && ${body[2]// /} == 'cd~' && ${body[-1]} == ')' ]]; verdict "block: opens with ( set -e -o pipefail, then cd ~; closes with )" $?
wbody=("${(@f)$(<"$WR")}")
[[ ${wbody[1]} == '( set -e -o pipefail' && ${wbody[2]// /} == 'cd~' && ${wbody[-1]} == ')' ]]; verdict "wrapper: opens with ( set -e -o pipefail, then cd ~; closes with )" $?
! /usr/bin/grep -q '!' "$B"; verdict "block: no ! character anywhere (zsh history expansion)" $?
! /usr/bin/grep -q '!' "$WR"; verdict "wrapper: no ! character anywhere" $?
! /usr/bin/grep -qE 'Desktop|/Volumes/Work|\.local"' "$B" "$WR"; verdict "block + wrapper: no ~/Desktop, no /Volumes/Work, no literal .local\"" $?
! /usr/bin/grep -qE '^[[:space:]]*#' "$B"; verdict "block: no comment lines" $?
for f in "$B" "$WR"; do
  pre=$(/usr/bin/grep -n 'vm.swapusage' "$f" | head -1 | cut -d: -f1)
  act=$(/usr/bin/grep -nE 'mktemp|scp |pip install|ditto|/bin/mv|/bin/rm' "$f" | head -1 | cut -d: -f1)
  /usr/bin/grep -q 'bridge0' "$f" && /usr/bin/grep -q '/api/version' "$f" && (( pre < act )); verdict "${f:t}: pre-check (docked, Ollama, swap) before any staging, fetch or change" $?
done
! /usr/bin/grep -qF "STOP: swap in use" "$B" "$WR" && /usr/bin/grep -qF "does not stop on swap" "$B" && /usr/bin/grep -qF "does not stop on swap" "$WR"
verdict "block + wrapper: swap is reported as info only (does not stop)" $?
/usr/bin/grep -q 'APPROVE OPS 0.13.0 ${zsha\[1,8\]}' "$B" && /usr/bin/grep -q 'APPROVE OPS 0.13.0 UNDO' "$B"; verdict "block: typed approval for the change and for the undo" $?
/usr/bin/grep -q 'airhub\*) MAC=airhub' "$B" && /usr/bin/grep -q 'alphapro\*) MAC=alphapro' "$B" && /usr/bin/grep -q 'airclient\*) MAC=airclient' "$B"; verdict "block: one universal block, detects AirHub / AlphaPro / AirClient" $?
/usr/bin/grep -qx '  BMH=david@botmachine' "$B" && /usr/bin/grep -qx '  BMH=$BMH.local' "$B"; verdict "block: fallback scp host is david@botmachine.local (built in two steps)" $?
want=$(/usr/bin/awk -F= '/^  WANT=/ {print $2}' "$WR"); got=$(/usr/bin/shasum -a 256 "$B" | /usr/bin/cut -c1-64)
[[ $want == $got ]] && /usr/bin/grep -qx '  H=david@botmachine' "$WR" && /usr/bin/grep -qx '  H=$H.local' "$WR" && /usr/bin/grep -q 'mktemp -d "${TMPDIR:-/tmp}/ops-s271-wrap' "$WR" && /usr/bin/grep -q '/bin/zsh -f "$D/$N"' "$WR"
verdict "wrapper: fetches from david@botmachine.local into \${TMPDIR:-/tmp}, pinned to the block's sha256, runs it with /bin/zsh -f" $?
/usr/bin/grep -q 'mktemp -d "${TMPDIR:-/tmp}/ops-s271-block' "$B"; verdict "block: staging only in \${TMPDIR:-/tmp}" $?
/usr/bin/grep -q 'restore_all' "$B" && /usr/bin/grep -q 'Ops.app is open. Quit it' "$B"; verdict "block: failed install restores; refuses while Ops.app is open" $?
(( $(/usr/bin/grep -c '/bin/launchctl' "$B") == 1 )) && /usr/bin/grep -q 'LCTL=${OPS_TEST_LAUNCHCTL:-/bin/launchctl}' "$B"; verdict "block: every launchctl call goes through \$LCTL" $?
! /usr/bin/grep -qE '0\.0\.0\.0|--host "?\$|allow_live' "$B"; verdict "block: no wildcard bind, no host variable, never turns on live research" $?

print -r -- "== fixtures =="
unz() { local d=$SAND/z-${1:t:r}; [[ -d $d ]] || { mkdir -p "$d"; /usr/bin/ditto -x -k "$1" "$d"; }; print -r -- $d/*(/[1]) }
R123=$(unz $Z123); R121=$(unz $Z121); R11=$(unz $Z11)
DISTS=($R123/dist $R121/dist $R11/dist)
whl() { local n=$1 v=$2 d; for d in $DISTS; do [[ -f $d/${n}-$v-py3-none-any.whl ]] && { print -r -- $d/${n}-$v-py3-none-any.whl; return }; done; print -r -- MISSING-$n-$v }
LC=$SAND/bin/launchctl; mkdir -p "$SAND/bin"
cat > "$LC" <<STUB
#!/bin/zsh -f
S=\$HOME/.lcstub; /bin/mkdir -p "\$S"
print -r -- "\$*" >> "\$S/calls"
case \$1 in
  print) [[ -f \$S/\${2##*/}.pid ]] ;;
  enable|disable) exit 0 ;;
  kickstart) [[ -f \$S/\${3##*/}.pid ]] ;;
  bootstrap)
    l=\${3:t:r}; [[ -f \$S/\$l.pid ]] && exit 37
    args=("\${(@f)\$(/usr/bin/plutil -extract ProgramArguments json -o - "\$3" | $PY -c 'import json,sys; print(chr(10).join(json.load(sys.stdin)))')}")
    [[ -x \${args[1]} ]] || exit 5
    "\${args[@]}" >> "\$S/\$l.log" 2>&1 < /dev/null &
    print -r -- \$! > "\$S/\$l.pid" ;;
  bootout) l=\${2##*/}; [[ -f \$S/\$l.pid ]] || exit 3; p=\$(<"\$S/\$l.pid"); [[ \$p == <-> ]] && kill \$p 2>/dev/null; /bin/rm -f "\$S/\$l.pid" ;;
  *) exit 0 ;;
esac
STUB
chmod +x "$LC"
FAKESSH=$SAND/bin/sshush; print -r -- $'#!/bin/zsh -f\nexit 1' > "$FAKESSH"; chmod +x "$FAKESSH"
mkhome() {  # mkhome <name> <mac> <start: 0.12.3 | 0.12.1 | 0.11.0> <web 1|0>; sets H V
  H=$SAND/$1/h; V=$H/.local/share/ops-centre/venv-s24
  mkdir -p "$H/.local/share/ops-centre" "$H/.local/bin" "$H/.config/ops-centre" "$H/Applications" "$H/Downloads" "$H/.lcstub"
  local rc=0 r w=()
  case $3 in
    0.12.3) r=$R123; w=($(whl ops_core 0.10.3) $(whl ops_agent 0.10.4)); [[ $2 == airhub ]] && w+=($(whl ops_collector 0.12.2)) || { [[ $2 == alphapro ]] && w+=($(whl ops_collector 0.10.0)) || w+=($(whl ops_collector 0.12.2)) }
            [[ $4 == 1 ]] && w+=($(whl huddy_theme 0.2.1) $(whl ops_web 0.12.3)) ;;
    0.12.1) r=$R121; w=($(whl ops_core 0.10.2) $(whl ops_agent 0.10.2) $(whl ops_collector 0.12.1)); [[ $4 == 1 ]] && w+=($(whl huddy_theme 0.2.0) $(whl ops_web 0.12.1)) ;;
    *) r=$R11; w=($(whl ops_core 0.10.0) $(whl ops_agent 0.10.0) $(whl ops_collector 0.10.0)); [[ $4 == 1 ]] && w+=($(whl huddy_theme 0.2.0) $(whl ops_web 0.11.0)) ;;
  esac
  "$PY" -m venv "$V" || rc=1
  "$V/bin/python" -m pip install -q --disable-pip-version-check --no-index --no-deps $w > "$SAND/$1.pip.log" 2>&1 || rc=1
  for e in ops-agent ops-collector ops-web; do [[ -x $V/bin/$e ]] && ln -sfn "$V/bin/$e" "$H/.local/bin/$e"; done
  print -r -- "host = \"$2\"" > "$H/.config/ops-centre/agent.toml"
  /usr/bin/ditto "$r/app/Ops.app" "$H/Applications/Ops.app" || rc=1
  return $rc
}
ver() { "$V/bin/python" -c 'from importlib.metadata import version
out = []
for n in ("ops-core", "ops-agent", "ops-collector", "ops-web"):
    try:
        out.append(version(n))
    except Exception:
        out.append("-")
print(" ".join(out))' }
appv() { /usr/bin/plutil -extract CFBundleShortVersionString raw "$H/Applications/Ops.app/Contents/Info.plist" 2>/dev/null }
lcdown() { local f; for f in "$H"/.lcstub/*.pid(N); do p=$(<$f); [[ $p == <-> ]] && kill $p 2>/dev/null; rm -f $f; done; sleep 1 }
cp "$ZIP" "$ZIP.sha256" "$SAND/" 2>/dev/null; RZ=$SAND/${ZIP:t}
OUTS=$SAND/all-output.txt; : > "$OUTS"
run_block() {  # run_block <label> [env...]; sets OUT, RC
  local label=$1; shift
  OUT=$(cd "$SAND" && /usr/bin/env -i HOME="$H" USER="$USER" LOGNAME="$USER" PATH=/usr/bin:/bin:/usr/sbin:/sbin TMPDIR="${TMPDIR:-/tmp}" \
        OPS_OLLAMA_URL="$DEAD" OPS_WEB_URL="$DEAD" OPS_TEST_LAUNCHCTL="$LC" "$@" /bin/zsh -f "$B" < /dev/null 2>&1); RC=$?
  print -r -- "--- $label (rc=$RC)" >> "$OUTS"; print -r -- "$OUT" >> "$OUTS"
}
last() { local -a l; l=("${(@f)OUT}"); print -r -- "${l[-1]}" }
ZSHA=$(/usr/bin/awk '{print $1}' "$ZIP.sha256"); P="APPROVE OPS 0.13.0 ${ZSHA[1,8]}"; U="APPROVE OPS 0.13.0 UNDO"
NEW="0.11.0 0.11.0 0.13.0 0.13.0"
passline() { print -r -- "ops-0.13.0: PASS on $1 (ops-agent 0.11.0, ops-web 0.13.0 on 127.0.0.1:$2, Ops.app 0.11.2; next: the David test checklist)" }

mkhome hub airhub 0.12.3 1; verdict "fixture AirHub: venv-s24 on 0.12.3 (ops-web 0.12.3), Ops.app 0.11.2" $?
[[ $(ver) == "0.10.3 0.10.4 0.12.2 0.12.3" && $(appv) == 0.11.2 ]]; verdict "fixture AirHub: versions as after the 0.12.3b block" $?
mkdir -p "$H/.local/share/sshush"; print -r -- 'state_dir = "~/.local/share/ops-centre/state"' > "$H/.config/ops-centre/collector.toml"
print -r -- none > "$H/.lcstub/net.secondbrain.ops-collector.pid"
HUBH=$H HUBV=$V; HUBAPP=$(tree_fp "$H/Applications/Ops.app"); HUBTOML=$(fsha "$H/.config/ops-centre/collector.toml")

print -r -- "== stops (nothing changes) =="
run_block other-mac OPS_ZIP="$RZ" OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TEST_HOST=mediaserver
[[ $RC -eq 2 && $(last) == "STOP: this block is for AirHub, AlphaPro or AirClient, and this Mac is 'mediaserver'. Nothing changed." ]]; verdict "another Mac (MediaServer): STOP rc=2" $?
run_block botmachine OPS_ZIP="$RZ" OPS_TEST_SWAPUSAGE="$NOSWAP"
[[ $RC -eq 2 && $(last) == "STOP: this block is for AirHub, AlphaPro or AirClient, and this Mac is "*"Nothing changed." ]]; verdict "BotMachine's own name: STOP rc=2" $?
run_block swap-live OPS_ZIP="$RZ" OPS_TEST_HOST=airhub OPS_TEST_SSHUSH="$FAKESSH"
[[ $OUT == *"swap: "* && $OUT == *"does not stop on swap"* && $OUT == *"To go ahead, type exactly:"* && $(last) == "STOP: the phrase did not match. Nothing changed." ]]
verdict "live swap is reported as info only; proceeds to the approval prompt" $?
run_block swap-156 OPS_ZIP="$RZ" OPS_TEST_HOST=airhub OPS_TEST_SSHUSH="$FAKESSH" OPS_TEST_SWAPUSAGE="$SW156"
[[ $OUT == *"used = 1.56M"* && $OUT == *"does not stop on swap"* && $OUT == *"this Mac: airhub"* && $OUT == *"To go ahead, type exactly:  $P"* && $(last) == "STOP: the phrase did not match. Nothing changed." && $(ver) == "0.10.3 0.10.4 0.12.2 0.12.3" && ! -e $H/.config/ops-centre/ops-web-live.json ]]
verdict "swap 1.56M: reported as info only, reaches the approval prompt, nothing changed" $?
[[ $OUT == *"install ops_core-0.11.0"* && $OUT == *"install ops_agent-0.11.0"* && $OUT == *"install ops_collector-0.13.0"* && $OUT == *"install ops_web-0.13.0"* && $OUT != *"install huddy_theme"* && $OUT == *"ops-web LaunchAgent (net.secondbrain.ops-web) on 127.0.0.1:8090 only"* && $OUT == *"Keys card: your SSHush state"* ]]
verdict "AirHub plan: core/agent 0.11.0, collector/web 0.13.0, huddy-theme already current, LaunchAgent on 127.0.0.1:8090, Keys card" $?
run_block missing-zip OPS_ZIP="$SAND/none.zip" OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP"
[[ $RC -ne 0 && $(last) == "STOP: missing release zip"*"david@botmachine.local"* ]]; verdict "missing zip: STOP (names david@botmachine.local)" $?
mkdir -p "$SAND/tamper"; cp "$RZ" "$SAND/tamper/"; print -r -- "0000000000000000000000000000000000000000000000000000000000000000  ${ZIP:t}" > "$SAND/tamper/${ZIP:t}.sha256"
run_block tampered OPS_ZIP="$SAND/tamper/${ZIP:t}" OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP"
[[ $RC -ne 0 && $(last) == "STOP: the release zip does not match its .sha256. Nothing changed." ]]; verdict "altered zip: STOP" $?
run_block wrong-phrase OPS_ZIP="$RZ" OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="APPROVE OPS 0.13.0 00000000"
[[ $RC -ne 0 && $(last) == "STOP: the phrase did not match. Nothing changed." && ! -e $V.before-s27.1 && $(ver) == "0.10.3 0.10.4 0.12.2 0.12.3" && $(tree_fp "$H/Applications/Ops.app") == $HUBAPP && $(fsha "$H/.config/ops-centre/collector.toml") == $HUBTOML ]]
verdict "wrong phrase: STOP, no backup, packages, Ops.app and collector.toml unchanged" $?
run_block undo-nothing OPS_UNDO=1 OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP"
[[ $RC -ne 0 && $(last) == "STOP: there is no venv-s24.before-s27.1 / Ops.app.before-s27.1 backup"* ]]; verdict "undo before any 0.13.0 upgrade: STOP" $?
mkdir -p "$V.before-s27.1"
run_block stale-backup OPS_ZIP="$RZ" OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$P"
[[ $RC -ne 0 && $(last) == "STOP: venv-s24.before-s27.1 or Ops.app.before-s27.1 already exists"* && $(ver) == "0.10.3 0.10.4 0.12.2 0.12.3" ]]; verdict "leftover backup folder: STOP, nothing changed" $?
rmdir "$V.before-s27.1"

print -r -- "== AirHub: upgrade from 0.12.3 =="
run_block hub-up OPS_ZIP="$RZ" OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$SW156" OPS_TEST_SSHUSH="$FAKESSH" OPS_TYPED="$P"
[[ $RC -eq 0 && $(last) == "$(passline airhub 8090)" ]]; verdict "AirHub upgrade (swap 1.56M, info only): expected last line" $?
[[ $(ver) == "$NEW" && $(appv) == 0.11.2 ]] && "$V/bin/python" -m pip check >/dev/null 2>&1; verdict "AirHub upgrade: ops-core/agent 0.11.0, collector/web 0.13.0, pip check clean" $?
[[ $OUT == *"ops-web: answering, 0.13.0 (deploy on, models on, keys on)"* ]]; verdict "AirHub upgrade: the LaunchAgent's ops-web 0.13.0 answers healthz with deploy, models and keys on" $?
answers 8090 && ! answers 8091; verdict "AirHub upgrade: ops-web answers on 127.0.0.1:8090 (the S9 route port), nothing on 8091" $?
LA=$H/Library/LaunchAgents/net.secondbrain.ops-web.plist
/usr/bin/plutil -lint "$LA" >/dev/null && /usr/bin/grep -q '<string>127.0.0.1</string>' "$LA" && /usr/bin/grep -q '<string>8090</string>' "$LA" && /usr/bin/grep -q 'ops-web-live.json' "$LA" && ! /usr/bin/grep -q '0.0.0.0' "$LA"
verdict "AirHub upgrade: LaunchAgent plist lints, binds 127.0.0.1:8090, reads ops-web-live.json" $?
lv=$H/.config/ops-centre/ops-web-live.json dl=$H/.config/ops-centre/deploy-live.json
[[ $(stat -f %Lp "$lv") == 600 && $(stat -f %Lp "$dl") == 600 ]] && "$PY" -c 'import json,sys; a=json.load(open(sys.argv[1])); d=json.load(open(sys.argv[2])); assert a["schema"]=="ops-web-live/1" and a["keys_real"] is True and "actions_real_fleet" not in a and "host" not in a; assert d=={"schema":"ops-deploy-live/1","this_mac":"airhub"}' "$lv" "$dl"
verdict "AirHub upgrade: ops-web-live.json / deploy-live.json valid, 0600, this Mac only, no fleet execute, no host" $?
/usr/bin/grep -qx 'keys_sshush = "'"$FAKESSH"'"' "$H/.config/ops-centre/collector.toml" && /usr/bin/grep -qx 'keys_state = "~/.local/share/sshush"' "$H/.config/ops-centre/collector.toml" && /usr/bin/grep -q 'kickstart -k gui/.*/net.secondbrain.ops-collector' "$H/.lcstub/calls"
verdict "AirHub upgrade: collector.toml gains the read-only keys feed; the collector is restarted" $?
[[ $(tree_fp "$H/.local/share/ops-centre/Ops.app.before-s27.1") == $HUBAPP && -d $V.before-s27.1 && $(fsha "$H/.local/share/ops-centre/config.before-s27.1/collector.toml") == $HUBTOML ]]; verdict "AirHub upgrade: backups of venv-s24, Ops.app and collector.toml" $?
[[ $OUT == *"offline local view in Slate: OK"* && $OUT == *"ops-agent resolves in a clean zsh: ops-agent 0.11.0"* && $OUT == *"package author: David P. Rush (ops-agent metadata)"* ]]; verdict "AirHub upgrade: Slate local view, forced-command ops-agent, package author" $?
"$V/bin/ops-agent" models --json >/dev/null 2>&1 && /usr/bin/env -i HOME="$H" PATH=/usr/bin:/bin SSH_ORIGINAL_COMMAND="models --json" "$V/bin/ops-agent" read-only 2>/dev/null | "$PY" -c 'import json,sys; assert json.load(sys.stdin)["schema"]=="ops-models/1"'
verdict "AirHub: the ops-read forced command answers models --json (models feed)" $?

print -r -- "== AirHub: rerun, undo, upgrade again =="
run_block hub-rerun OPS_ZIP="$RZ" OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TEST_SSHUSH="$FAKESSH"
[[ $RC -eq 0 && $OUT == *"already 0.13.0 here, nothing to install"* && $(last) == "$(passline airhub 8090)" ]]; verdict "rerun: no phrase needed, nothing reinstalled, PASS" $?
run_block hub-undo-wrong OPS_UNDO=1 OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="APPROVE OPS 0.12.3 UNDO"
[[ $RC -ne 0 && $(ver) == "$NEW" ]] && answers 8090; verdict "undo, wrong phrase: STOP, still 0.13.0, ops-web still answering" $?
run_block hub-undo OPS_UNDO=1 OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$SW156" OPS_TYPED="$U"
sleep 1
[[ $RC -eq 0 && $(last) == "ops-0.13.0: UNDO PASS (back to ops-agent 0.10.4 and Ops.app 0.11.2 on airhub)" && $(ver) == "0.10.3 0.10.4 0.12.2 0.12.3" && $(tree_fp "$H/Applications/Ops.app") == $HUBAPP && ! -e $V.before-s27.1 && ! -e $H/.local/share/ops-centre/Ops.app.before-s27.1 ]]
verdict "undo (swap 1.56M, info only): 0.12.3 packages and Ops.app back byte-identical, backups consumed" $?
[[ ! -e $LA && ! -e $lv && ! -e $dl && $(fsha "$H/.config/ops-centre/collector.toml") == $HUBTOML && ! -e $H/.local/share/ops-centre/config.before-s27.1 && ! -f $H/.lcstub/net.secondbrain.ops-web.pid ]] && ! answers 8090
verdict "undo: LaunchAgent booted out and removed, live config removed, collector.toml byte-identical, ops-web stopped" $?
run_block hub-up-again OPS_ZIP="$RZ" OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TEST_SSHUSH="$FAKESSH" OPS_TYPED="$P"
[[ $RC -eq 0 && $(last) == "$(passline airhub 8090)" && $(ver) == "$NEW" ]] && answers 8090; verdict "upgrade after undo: PASS again, ops-web answering" $?
lcdown; ! answers 8090; verdict "AirHub fixture: stub launchd stopped its ops-web" $?

print -r -- "== AirHub on 0.12.1: upgrade, undo =="
mkhome hub121 airhub 0.12.1 1; verdict "fixture AirHub: venv-s24 on 0.12.1 (+ ops-web), Ops.app 0.11.0" $?
v0=$(ver); a0=$(tree_fp "$H/Applications/Ops.app")
[[ $v0 == "0.10.2 0.10.2 0.12.1 0.12.1" && $(appv) == 0.11.0 ]]; verdict "fixture AirHub 0.12.1: versions as after the 0.12.1 block" $?
run_block hub121-up OPS_ZIP="$RZ" OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$P"
[[ $RC -eq 0 && $(last) == "$(passline airhub 8090)" && $(ver) == "$NEW" && $(appv) == 0.11.2 && $OUT == *"Keys card: sshush not found, so it stays off"* && $OUT == *"keys off"* ]] && "$V/bin/python" -m pip check >/dev/null 2>&1
verdict "AirHub 0.12.1 -> 0.13.0: PASS, pip check clean; no sshush, so the Keys card stays off" $?
run_block hub121-undo OPS_UNDO=1 OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$U"
sleep 1
[[ $RC -eq 0 && $(ver) == "$v0" && $(tree_fp "$H/Applications/Ops.app") == $a0 ]] && ! answers 8090; verdict "AirHub 0.12.1: undo puts the 0.12.1 packages and Ops.app 0.11.0 back byte-identical, ops-web stopped" $?
lcdown

print -r -- "== AirHub on 0.11.0: collector too old =="
mkhome hubold airhub 0.11.0 1; verdict "fixture AirHub on 0.11.0" $?
v0=$(ver)
run_block hubold OPS_ZIP="$RZ" OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$P"
[[ $RC -ne 0 && $(last) == "STOP: AirHub runs ops-collector 0.10.0; 0.13.0 needs the 0.12.1 collector first"* && $(ver) == "$v0" ]]; verdict "AirHub with ops-collector 0.10.0: STOP, points to the 0.12.1 collector block" $?

for spec in "alpha alphapro 0.10.0" "client airclient 0.12.2"; do
  set -- ${=spec}; nm=$1 mac=$2 col=$3
  print -r -- "== $mac: upgrade from 0.12.3, undo =="
  mkhome $nm $mac 0.12.3 0; verdict "fixture $mac: venv-s24 on 0.12.3 (collector $col, no ops-web), Ops.app 0.11.2" $?
  v0=$(ver); a0=$(tree_fp "$H/Applications/Ops.app")
  if [[ $mac == alphapro ]]; then
    "$HUBV/bin/ops-web" serve --host 127.0.0.1 --port 8091 --state-dir "$SAND/st" >/dev/null 2>&1 &
    hand=$!; for i in 1 2 3 4 5 6; do answers 8091 && break; sleep 1; done
    run_block $nm-hand OPS_ZIP="$RZ" OPS_TEST_HOST=$mac OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$P"
    [[ $RC -ne 0 && $(last) == "STOP: an ops-web started by hand answers on 127.0.0.1:8091"*"Nothing changed." && $(ver) == "$v0" ]]; verdict "$mac: a hand-started ops-web on 8091 stops the block before any change" $?
    kill $hand 2>/dev/null; wait $hand 2>/dev/null; sleep 1
  fi
  run_block $nm-up OPS_ZIP="$RZ" OPS_TEST_HOST=$mac OPS_TEST_SWAPUSAGE="$SW156" OPS_TYPED="$P"
  [[ $RC -eq 0 && $(last) == "$(passline $mac 8091)" && $(ver) == "$NEW" && $(appv) == 0.11.2 && $OUT == *"deploy on, models on, keys off"* ]] && answers 8091 && ! answers 8090
  verdict "$mac upgrade (swap 1.56M, info only): PASS, collector $col -> 0.13.0, ops-web 0.13.0 on 127.0.0.1:8091" $?
  "$V/bin/python" -m pip check > /dev/null 2>&1; verdict "$mac upgrade: pip check clean" $?
  "$PY" -c 'import json,sys; d=json.load(open(sys.argv[1])); assert d=={"schema":"ops-deploy-live/1","this_mac":sys.argv[2]}' "$H/.config/ops-centre/deploy-live.json" $mac; verdict "$mac: deploy-live.json names this Mac only" $?
  ! /usr/bin/grep -q 'kickstart' "$H/.lcstub/calls"; verdict "$mac: no collector restart (AirHub only)" $?
  run_block $nm-undo OPS_UNDO=1 OPS_TEST_HOST=$mac OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$U"
  sleep 1
  [[ $RC -eq 0 && $(last) == "ops-0.13.0: UNDO PASS (back to ops-agent 0.10.4 and Ops.app 0.11.2 on $mac)" && $(ver) == "$v0" && $(tree_fp "$H/Applications/Ops.app") == $a0 && ! -e $H/Library/LaunchAgents/net.secondbrain.ops-web.plist ]] && ! answers 8091
  verdict "$mac undo: UNDO PASS, 0.12.3 packages and Ops.app back, LaunchAgent removed, ops-web stopped" $?
  lcdown
done

print -r -- "== wrapper (scp replaced by a local copy; everything else as pasted) =="
H=$HUBH V=$HUBV
mkdir -p "$SAND/bm"; cp "$B" "$SAND/bm/"
/usr/bin/sed "s#/usr/bin/scp -q \"\$H:/Users/Shared/GrokProjects/ops-centre/s27-live-0.13.0/paste-blocks/\$N\"#/bin/cp \"$SAND/bm/\$N\"#" "$WR" > "$SAND/wrap-local.zsh"
! /usr/bin/grep -q 'scp' "$SAND/wrap-local.zsh" && (( $(/usr/bin/diff "$WR" "$SAND/wrap-local.zsh" | /usr/bin/grep -c '^[<>]') == 2 )); verdict "wrapper copy for the test: only the scp line differs" $?
wrun() { OUT=$(cd "$SAND" && /usr/bin/env -i HOME="$H" USER="$USER" PATH=/usr/bin:/bin:/usr/sbin:/sbin TMPDIR="${TMPDIR:-/tmp}" OPS_OLLAMA_URL="$DEAD" OPS_WEB_URL="$DEAD" OPS_ZIP="$RZ" OPS_TEST_HOST=airhub OPS_TEST_LAUNCHCTL="$LC" OPS_TEST_SSHUSH="$FAKESSH" "$@" /bin/zsh -f "$SAND/wrap-local.zsh" < /dev/null 2>&1); RC=$?; print -r -- "--- wrapper (rc=$RC)" >> "$OUTS"; print -r -- "$OUT" >> "$OUTS"; }
wrun OPS_TEST_SWAPUSAGE="$SW156"
[[ $RC -eq 0 && $OUT == *"used = 1.56M"* && $OUT == *"does not stop on swap"* && $OUT == *"the ops-web LaunchAgent was not loaded: loaded it again"* && $(last) == "$(passline airhub 8090)" ]] && answers 8090
verdict "wrapper: swap 1.56M info only, sha256 OK, runs the block; a stopped LaunchAgent is loaded again; PASS last line" $?
wrun OPS_TEST_SWAPUSAGE="$NOSWAP"
[[ $RC -eq 0 && $(last) == "$(passline airhub 8090)" ]]; verdict "wrapper: rerun PASS" $?
print -r -- "# altered" >> "$SAND/bm/${B:t}"
wrun OPS_TEST_SWAPUSAGE="$NOSWAP"
[[ $RC -ne 0 && $(last) == "STOP: block-ops-0.13.0.zsh does not match its sha256. Nothing changed." && $OUT != *"this Mac:"* ]]; verdict "wrapper: altered block is refused before it runs" $?
lcdown

print -r -- "== hygiene =="
! /usr/bin/sed 's/127\.0\.0\.1//g' "$OUTS" | /usr/bin/grep -qE '(^|[^0-9.])([0-9]{1,3}\.){3}[0-9]{1,3}([^0-9.]|$)'; verdict "no address other than loopback in any block output" $?
! /usr/bin/grep -qE 'ssh-ed25519 AAAA|PRIVATE KEY|key=' "$OUTS"; verdict "no key text in any block output" $?
realmap > "$SAND/map-after"; /usr/bin/cmp -s "$SAND/map-before" "$SAND/map-after"; verdict "real launchd disabled map byte-identical (no label added)" $?
reallist > "$SAND/list-after"; /usr/bin/cmp -s "$SAND/list-before" "$SAND/list-after"; verdict "real launchd: no net.secondbrain job added or removed" $?
! answers 8090 && ! answers 8091; verdict "no test ops-web left running" $?
(( $(stages) == stages_before )); verdict "every run removed its \${TMPDIR:-/tmp} staging folder" $?
[[ $(tree_fp "$HOME/Applications/Ops.app") == $REALAPP ]]; verdict "BotMachine's own ~/Applications/Ops.app untouched" $?
if [[ ${OPS_TB_KEEP:-0} == 1 ]]; then print -r -- "kept $SAND"; else rm -rf "$SAND"; fi
print -r -- "test-blocks-s27-0.13.0: $pass passed, $fail failed"
(( fail == 0 ))
