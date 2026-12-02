#!/bin/zsh
# Harness for the Ops Centre S25 0.12.3 universal block (block-ops-0.12.3.zsh) and its swap-STOP-first fetch wrapper
# (wrapper-ops-0.12.3.zsh). BotMachine only; never contacts another host. Throwaway HOMEs under ${TMPDIR:-/tmp}:
# AirHub on 0.12.1 (the installed S25 state), AirHub on 0.11.0 (collector too old: must STOP), AlphaPro on 0.11.0 and
# AirClient on 0.12.1 packages (without ops-web), each with ~/.local/bin/ops-agent and ~/Applications/Ops.app 0.11.0 from
# the start zip. The Mac is set with OPS_TEST_HOST; swap is stubbed (OPS_TEST_SWAPUSAGE) except in the live swap check.
# Usage: test-blocks-s26-0.12.3.zsh <python 3.13> <s26-0.12.3.zip> <s25-0.12.2.zip> <s25-0.12.1.zip> <s24-0.11.0.zip>
set -u
PY=${1:a} ZIP=${2:a} Z122=${3:a} Z121=${4:a} Z11=${5:a}
here=${0:A:h}
B=$here/block-ops-0.12.3.zsh
WR=$here/wrapper-ops-0.12.3.zsh
pass=0 fail=0
ok()  { print -r -- "PASS  $1"; (( pass++ )) }
bad() { print -r -- "FAIL  $1"; (( fail++ )) }
verdict() { if (( $2 == 0 )); then ok "$1"; else bad "$1"; fi }
SAND=$(mktemp -d "${TMPDIR:-/tmp}/ops-s261-blocks.XXXXXX")
stages() { print -rl -- "${TMPDIR:-/tmp}"/ops-s261-block.*(N) "${TMPDIR:-/tmp}"/ops-s261-wrap.*(N) | /usr/bin/grep -c . }
stages_before=$(stages)
realmap() { /bin/launchctl print-disabled "gui/$(id -u)" 2>/dev/null | /usr/bin/grep -F '"' | /usr/bin/sed 's/^[[:space:]]*//' | LC_ALL=C sort }
realmap > "$SAND/map-before"
tree_fp() { [[ -e $1 ]] || { print -r -- absent; return }; (cd "$1" && /usr/bin/find . -type f -print0 | LC_ALL=C sort -z | /usr/bin/xargs -0 /usr/bin/shasum -a 256 | /usr/bin/shasum -a 256 | /usr/bin/cut -c1-64) }
REALAPP=$(tree_fp "$HOME/Applications/Ops.app")
NOSWAP="total = 1024.00M  used = 0.00M  free = 1024.00M  (encrypted)"
DEAD="http://127.0.0.1:9"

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
/usr/bin/grep -qF "exit (s + 0 > 0) ? 0 : 1" "$B" && /usr/bin/grep -qF "exit (s + 0 > 0) ? 0 : 1" "$WR"; verdict "block + wrapper: swap above 0.00M stops" $?
/usr/bin/grep -q 'APPROVE OPS 0.12.3 ${zsha\[1,8\]}' "$B" && /usr/bin/grep -q 'APPROVE OPS 0.12.3 UNDO' "$B"; verdict "block: typed approval for the change and for the undo" $?
/usr/bin/grep -q 'airhub\*) MAC=airhub' "$B" && /usr/bin/grep -q 'alphapro\*) MAC=alphapro' "$B" && /usr/bin/grep -q 'airclient\*) MAC=airclient' "$B"; verdict "block: one universal block, detects AirHub / AlphaPro / AirClient" $?
/usr/bin/grep -qx '  BMH=david@botmachine' "$B" && /usr/bin/grep -qx '  BMH=$BMH.local' "$B"; verdict "block: fallback scp host is david@botmachine.local (built in two steps)" $?
want=$(/usr/bin/awk -F= '/^  WANT=/ {print $2}' "$WR"); got=$(/usr/bin/shasum -a 256 "$B" | /usr/bin/cut -c1-64)
[[ $want == $got ]] && /usr/bin/grep -qx '  H=david@botmachine' "$WR" && /usr/bin/grep -qx '  H=$H.local' "$WR" && /usr/bin/grep -q 'mktemp -d "${TMPDIR:-/tmp}/ops-s261-wrap' "$WR" && /usr/bin/grep -q '/bin/zsh -f "$D/$N"' "$WR"
verdict "wrapper: fetches from david@botmachine.local into \${TMPDIR:-/tmp}, pinned to the block's sha256, runs it with /bin/zsh" $?
/usr/bin/grep -q 'mktemp -d "${TMPDIR:-/tmp}/ops-s261-block' "$B"; verdict "block: staging only in \${TMPDIR:-/tmp}" $?
/usr/bin/grep -q 'restore_all' "$B" && /usr/bin/grep -q 'Ops.app is open. Quit it' "$B"; verdict "block: failed install restores; refuses while Ops.app is open" $?

print -r -- "== fixtures =="
unz() { local d=$SAND/z-${1:t:r}; [[ -d $d ]] || { mkdir -p "$d"; /usr/bin/ditto -x -k "$1" "$d"; }; print -r -- $d/*(/[1]) }
R122=$(unz $Z122); R121=$(unz $Z121); R11=$(unz $Z11)
mkhome() {  # mkhome <name> <mac> <start: 0.12.2 | 0.12.1 | 0.11.0> <web: 1|0>; sets H V
  H=$SAND/$1/h; V=$H/.local/share/ops-centre/venv-s24
  mkdir -p "$H/.local/share/ops-centre" "$H/.local/bin" "$H/.config/ops-centre" "$H/Applications" "$H/Downloads"
  local rc=0 r d
  if [[ $3 == 0.12.2 ]]; then r=$R122; d=$r/dist; elif [[ $3 == 0.12.1 ]]; then r=$R121; d=$r/dist; else r=$R11; d=$r/dist; fi
  local w=()
  if [[ $3 == 0.12.2 ]]; then w=($d/ops_core-0.10.2-*.whl $d/ops_agent-0.10.3-*.whl $d/ops_collector-0.12.1-*.whl); [[ $4 == 1 ]] && w+=($d/huddy_theme-0.2.0-*.whl $d/ops_web-0.12.2-*.whl)
  elif [[ $3 == 0.12.1 ]]; then w=($d/ops_core-0.10.2-*.whl $d/ops_agent-0.10.2-*.whl $d/ops_collector-0.12.1-*.whl); [[ $4 == 1 ]] && w+=($d/huddy_theme-0.2.0-*.whl $d/ops_web-0.12.1-*.whl)
  else w=($d/ops_core-0.10.0-*.whl $d/ops_agent-0.10.0-*.whl $d/ops_collector-0.10.0-*.whl); [[ $4 == 1 ]] && w+=($d/huddy_theme-0.2.0-*.whl $d/ops_web-0.11.0-*.whl); fi
  "$PY" -m venv "$V" || rc=1
  "$V/bin/python" -m pip install -q --disable-pip-version-check $w > "$SAND/$1.pip.log" 2>&1 || rc=1
  for e in ops-agent ops-collector ops-web; do [[ -x $V/bin/$e ]] && ln -sfn "$V/bin/$e" "$H/.local/bin/$e"; done
  print -r -- "host = \"$2\"" > "$H/.config/ops-centre/agent.toml"
  /usr/bin/ditto "$r/app/Ops.app" "$H/Applications/Ops.app" || rc=1
  return $rc
}
ver() { "$V/bin/python" -c 'import sys
from importlib.metadata import version
out = []
for n in ("ops-core", "ops-agent", "ops-collector", "ops-web"):
    try:
        out.append(version(n))
    except Exception:
        out.append("-")
print(" ".join(out))' }
appv() { /usr/bin/plutil -extract CFBundleShortVersionString raw "$H/Applications/Ops.app/Contents/Info.plist" 2>/dev/null }
cp "$ZIP" "$ZIP.sha256" "$SAND/" 2>/dev/null; RZ=$SAND/${ZIP:t}
OUTS=$SAND/all-output.txt; : > "$OUTS"
run_block() {  # run_block <label> [env...]; sets OUT, RC
  local label=$1; shift
  OUT=$(cd "$SAND" && /usr/bin/env -i HOME="$H" USER="$USER" LOGNAME="$USER" PATH=/usr/bin:/bin:/usr/sbin:/sbin TMPDIR="${TMPDIR:-/tmp}" \
        OPS_OLLAMA_URL="$DEAD" OPS_WEB_URL="$DEAD" "$@" /bin/zsh -f "$B" < /dev/null 2>&1); RC=$?
  print -r -- "--- $label (rc=$RC)" >> "$OUTS"; print -r -- "$OUT" >> "$OUTS"
}
last() { local -a l; l=("${(@f)OUT}"); print -r -- "${l[-1]}" }
ZSHA=$(/usr/bin/awk '{print $1}' "$ZIP.sha256"); P="APPROVE OPS 0.12.3 ${ZSHA[1,8]}"; U="APPROVE OPS 0.12.3 UNDO"

mkhome hub airhub 0.12.1 1; verdict "fixture AirHub: venv-s24 on 0.12.1 (+ ops-web), Ops.app 0.11.0" $?
[[ $(ver) == "0.10.2 0.10.2 0.12.1 0.12.1" && $(appv) == 0.11.0 ]]; verdict "fixture AirHub: versions as on AirHub after the 0.12.1 block" $?
HUBH=$H HUBV=$V; HUBAPP=$(tree_fp "$H/Applications/Ops.app")

print -r -- "== stops (nothing changes) =="
run_block other-mac OPS_ZIP="$RZ" OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TEST_HOST=mediaserver
[[ $RC -eq 2 && $(last) == "STOP: this block is for AirHub, AlphaPro or AirClient, and this Mac is 'mediaserver'. Nothing changed." ]]; verdict "another Mac (MediaServer): STOP rc=2" $?
run_block botmachine OPS_ZIP="$RZ" OPS_TEST_SWAPUSAGE="$NOSWAP"
[[ $RC -eq 2 && $(last) == "STOP: this block is for AirHub, AlphaPro or AirClient, and this Mac is "*"Nothing changed." ]]; verdict "BotMachine's own name: STOP rc=2" $?
run_block swap-live OPS_ZIP="$RZ" OPS_TEST_HOST=airhub
if [[ $(/usr/sbin/sysctl -n vm.swapusage | /usr/bin/awk '{print $6}') == 0.00M ]]; then ok "swap is 0.00M here: live swap stop not applicable"
else [[ $RC -eq 2 && $(last) == "STOP: swap in use is "*"(the limit for this step is 0.00M)"* ]]; verdict "swap above 0.00M (BotMachine's real swap): STOP rc=2" $?; fi
run_block swap-stub OPS_ZIP="$RZ" OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="total = 1024.00M  used = 0.25M  free = 1023.75M  (encrypted)"
[[ $RC -eq 2 && $(last) == "STOP: swap in use is 0.25M"* && $OUT == *"docked: "* && $OUT == *"Ollama: "* ]]; verdict "swap 0.25M: STOP after the docked / Ollama report" $?
run_block missing-zip OPS_ZIP="$SAND/none.zip" OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP"
[[ $RC -ne 0 && $(last) == "STOP: missing release zip"*"david@botmachine.local"* ]]; verdict "missing zip: STOP (names david@botmachine.local)" $?
mkdir -p "$SAND/tamper"; cp "$RZ" "$SAND/tamper/"; print -r -- "0000000000000000000000000000000000000000000000000000000000000000  ${ZIP:t}" > "$SAND/tamper/${ZIP:t}.sha256"
run_block tampered OPS_ZIP="$SAND/tamper/${ZIP:t}" OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP"
[[ $RC -ne 0 && $(last) == "STOP: the release zip does not match its .sha256. Nothing changed." ]]; verdict "altered zip: STOP" $?
run_block wrong-phrase OPS_ZIP="$RZ" OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="APPROVE OPS 0.12.3 00000000"
[[ $RC -ne 0 && $(last) == "STOP: the phrase did not match. Nothing changed." && ! -e $V.before-s26.1 && $(ver) == "0.10.2 0.10.2 0.12.1 0.12.1" && $(tree_fp "$H/Applications/Ops.app") == $HUBAPP ]]
verdict "wrong phrase: STOP, no backup, packages and Ops.app unchanged" $?
run_block no-phrase OPS_ZIP="$RZ" OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP"
[[ $RC -ne 0 && $(last) == "STOP: the phrase did not match. Nothing changed." && ! -e $V.before-s26.1 ]]; verdict "no phrase typed (stdin closed): STOP, nothing changed" $?
run_block undo-nothing OPS_UNDO=1 OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP"
[[ $RC -ne 0 && $(last) == "STOP: there is no venv-s24.before-s26.1 / Ops.app.before-s26.1 backup"* ]]; verdict "undo before any 0.12.3 upgrade: STOP" $?
mkdir -p "$V.before-s26.1"
run_block stale-backup OPS_ZIP="$RZ" OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$P"
[[ $RC -ne 0 && $(last) == "STOP: venv-s24.before-s26.1 or Ops.app.before-s26.1 already exists"* && $(ver) == "0.10.2 0.10.2 0.12.1 0.12.1" ]]; verdict "leftover backup folder: STOP, nothing changed" $?
rmdir "$V.before-s26.1"

print -r -- "== AirHub: upgrade from 0.12.1 =="
PASSHUB="ops-0.12.3: PASS on airhub (ops-agent 0.10.4, ops-web 0.12.3, Ops.app 0.11.2; open Ops.app for the Ghostty / Slate check)"
run_block hub-up OPS_ZIP="$RZ" OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$P"
[[ $RC -eq 0 && $(last) == "$PASSHUB" ]]; verdict "AirHub upgrade: expected last line" $?
[[ $(ver) == "0.10.3 0.10.4 0.12.2 0.12.3" && $(appv) == 0.11.2 ]] && /usr/bin/codesign --verify --deep --strict "$H/Applications/Ops.app" 2>/dev/null
verdict "AirHub upgrade: ops-core 0.10.3, ops-agent 0.10.4, collector 0.12.2, ops-web 0.12.3, Ops.app 0.11.2 signature valid" $?
[[ $(tree_fp "$H/.local/share/ops-centre/Ops.app.before-s26.1") == $HUBAPP && -d $V.before-s26.1 ]]; verdict "AirHub upgrade: backups venv-s24.before-s26.1 and Ops.app.before-s26.1 (0.11.0, byte-identical)" $?
[[ $OUT == *"offline local view in Slate: OK"* && $OUT == *"ops-agent resolves in a clean zsh: ops-agent 0.10.4"* && $OUT == *"package author: David P. Rush (ops-agent metadata)"* && $OUT == *"ops-web: not answering now"* ]]; verdict "AirHub upgrade: Slate local view, forced-command ops-agent, package author and ops-web lines" $?
[[ $OUT == *"install ops_core-0.10.3 into venv-s24"* && $OUT == *"install ops_agent-0.10.4 into venv-s24"* && $OUT == *"install ops_collector-0.12.2 into venv-s24"* && $OUT == *"install ops_web-0.12.3 into venv-s24"* && $OUT == *"install huddy_theme-0.2.1 into venv-s24"* && $OUT != *"install ops_tui"* ]]; verdict "AirHub upgrade: every installed package is replaced (core, agent, collector, huddy-theme, web); ops-tui (absent) is not added" $?

print -r -- "== AirHub: rerun, undo, upgrade again =="
run_block hub-rerun OPS_ZIP="$RZ" OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP"
[[ $RC -eq 0 && $OUT == *"already 0.12.3 here, nothing to install"* && $(last) == "$PASSHUB" ]]; verdict "rerun: no phrase needed, nothing reinstalled, PASS" $?
run_block hub-undo-wrong OPS_UNDO=1 OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="APPROVE OPS 0.12.1 UNDO"
[[ $RC -ne 0 && $(ver) == "0.10.3 0.10.4 0.12.2 0.12.3" ]]; verdict "undo, wrong phrase: STOP, still 0.12.3" $?
run_block hub-undo OPS_UNDO=1 OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$U"
[[ $RC -eq 0 && $(last) == "ops-0.12.3: UNDO PASS (back to ops-agent 0.10.2 and Ops.app 0.11.0 on airhub)" && $(ver) == "0.10.2 0.10.2 0.12.1 0.12.1" && $(tree_fp "$H/Applications/Ops.app") == $HUBAPP && ! -e $V.before-s26.1 && ! -e $H/.local/share/ops-centre/Ops.app.before-s26.1 ]]
verdict "undo: 0.12.1 packages and Ops.app 0.11.0 back byte-identical, backups consumed" $?
run_block hub-up-again OPS_ZIP="$RZ" OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$P"
[[ $RC -eq 0 && $(last) == "$PASSHUB" && $(ver) == "0.10.3 0.10.4 0.12.2 0.12.3" ]]; verdict "upgrade after undo: PASS again" $?

print -r -- "== AirHub on 0.12.2 (the previous release): upgrade, undo =="
mkhome hub122 airhub 0.12.2 1; verdict "fixture AirHub: venv-s24 on 0.12.2 (+ ops-web), Ops.app 0.11.1" $?
[[ $(ver) == "0.10.2 0.10.3 0.12.1 0.12.2" && $(appv) == 0.11.1 ]]; verdict "fixture AirHub 0.12.2: versions as after the 0.12.2 block" $?
A122=$(tree_fp "$H/Applications/Ops.app")
run_block hub122-up OPS_ZIP="$RZ" OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$P"
[[ $RC -eq 0 && $(last) == "$PASSHUB" && $(ver) == "0.10.3 0.10.4 0.12.2 0.12.3" && $(appv) == 0.11.2 ]]; verdict "AirHub 0.12.2 -> 0.12.3: PASS, packages and Ops.app 0.11.2" $?
"$V/bin/python" -m pip check > /dev/null 2>&1; verdict "AirHub 0.12.2 -> 0.12.3: pip check clean" $?
run_block hub122-undo OPS_UNDO=1 OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$U"
[[ $RC -eq 0 && $(ver) == "0.10.2 0.10.3 0.12.1 0.12.2" && $(tree_fp "$H/Applications/Ops.app") == $A122 ]]; verdict "AirHub 0.12.2: undo puts the 0.12.2 packages and Ops.app 0.11.1 back byte-identical" $?

print -r -- "== AirHub on 0.11.0: collector too old =="
mkhome hubold airhub 0.11.0 1; verdict "fixture AirHub on 0.11.0" $?
v0=$(ver)
run_block hubold OPS_ZIP="$RZ" OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$P"
[[ $RC -ne 0 && $(last) == "STOP: AirHub runs ops-collector 0.10.0; 0.12.3 needs the 0.12.1 collector first"* && $(ver) == "$v0" ]]; verdict "AirHub with ops-collector 0.10.0: STOP, points to the 0.12.1 collector block" $?

for spec in "alpha alphapro 0.11.0 0.10.0 0.10.0" "client airclient 0.12.1 0.12.1 0.12.2"; do
  set -- ${=spec}; nm=$1 mac=$2 start=$3 col=$4 cola=$5
  print -r -- "== $mac: upgrade from $start, undo =="
  mkhome $nm $mac $start 0; verdict "fixture $mac: venv-s24 on $start (no ops-web), Ops.app 0.11.0" $?
  v0=$(ver); a0=$(tree_fp "$H/Applications/Ops.app")
  run_block $nm-up OPS_ZIP="$RZ" OPS_TEST_HOST=$mac OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$P"
  [[ $RC -eq 0 && $(last) == "ops-0.12.3: PASS on $mac (ops-agent 0.10.4, Ops.app 0.11.2; open Ops.app for the Ghostty / Slate check)" && $(ver) == "0.10.3 0.10.4 $cola -" && $(appv) == 0.11.2 ]]
  verdict "$mac upgrade: PASS, ops-core 0.10.3, ops-agent 0.10.4, collector $cola (an old collector below 0.12.1 is left alone), no ops-web, Ops.app 0.11.2" $?
  "$V/bin/python" -m pip check > /dev/null 2>&1; verdict "$mac upgrade: pip check clean" $?
  run_block $nm-undo OPS_UNDO=1 OPS_TEST_HOST=$mac OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$U"
  [[ $RC -eq 0 && $(last) == "ops-0.12.3: UNDO PASS (back to ops-agent ${v0[(w)2]} and Ops.app 0.11.0 on $mac)" && $(ver) == "$v0" && $(tree_fp "$H/Applications/Ops.app") == $a0 ]]
  verdict "$mac undo: UNDO PASS, $start packages and Ops.app back" $?
done

print -r -- "== wrapper (scp replaced by a local copy; everything else as pasted) =="
H=$HUBH V=$HUBV
mkdir -p "$SAND/bm"; cp "$B" "$SAND/bm/"
/usr/bin/sed "s#/usr/bin/scp -q \"\$H:/Users/Shared/GrokProjects/ops-centre/s26-author-0.12.3/paste-blocks/\$N\"#/bin/cp \"$SAND/bm/\$N\"#" "$WR" > "$SAND/wrap-local.zsh"
! /usr/bin/grep -q 'scp' "$SAND/wrap-local.zsh" && (( $(/usr/bin/diff "$WR" "$SAND/wrap-local.zsh" | /usr/bin/grep -c '^[<>]') == 2 )); verdict "wrapper copy for the test: only the scp line differs" $?
wrun() { OUT=$(cd "$SAND" && /usr/bin/env -i HOME="$H" USER="$USER" PATH=/usr/bin:/bin:/usr/sbin:/sbin TMPDIR="${TMPDIR:-/tmp}" OPS_OLLAMA_URL="$DEAD" OPS_WEB_URL="$DEAD" OPS_ZIP="$RZ" OPS_TEST_HOST=airhub "$@" /bin/zsh -f "$SAND/wrap-local.zsh" < /dev/null 2>&1); RC=$?; print -r -- "--- wrapper (rc=$RC)" >> "$OUTS"; print -r -- "$OUT" >> "$OUTS"; }
wrun OPS_TEST_SWAPUSAGE="$NOSWAP"
[[ $RC -eq 0 && $(last) == "$PASSHUB" ]]; verdict "wrapper: swap 0.00M, sha256 OK, runs the block, PASS last line" $?
wrun OPS_TEST_SWAPUSAGE="total = 1024.00M  used = 461.44M  free = 562.56M  (encrypted)"
[[ $RC -eq 2 && $(last) == "STOP: swap in use is 461.44M"* && $OUT != *"this Mac:"* ]]; verdict "wrapper: swap 461.44M, STOP rc=2 before anything is fetched or run" $?
print -r -- "# altered" >> "$SAND/bm/${B:t}"
wrun OPS_TEST_SWAPUSAGE="$NOSWAP"
[[ $RC -ne 0 && $(last) == "STOP: block-ops-0.12.3.zsh does not match its sha256. Nothing changed." && $OUT != *"this Mac:"* ]]; verdict "wrapper: altered block is refused before it runs" $?

print -r -- "== hygiene =="
! /usr/bin/grep -qE '(^|[^0-9.])([0-9]{1,3}\.){3}[0-9]{1,3}([^0-9.]|$)' "$OUTS"; verdict "no address in any block output" $?
! /usr/bin/grep -qE 'ssh-ed25519 AAAA|PRIVATE KEY|key=' "$OUTS"; verdict "no key text in any block output" $?
realmap > "$SAND/map-after"; /usr/bin/cmp -s "$SAND/map-before" "$SAND/map-after"; verdict "launchd disabled map byte-identical (no label added)" $?
(( $(stages) == stages_before )); verdict "every run removed its \${TMPDIR:-/tmp} staging folder" $?
[[ $(tree_fp "$HOME/Applications/Ops.app") == $REALAPP ]]; verdict "BotMachine's own ~/Applications/Ops.app untouched" $?
if [[ ${OPS_TB_KEEP:-0} == 1 ]]; then print -r -- "kept $SAND"; else rm -rf "$SAND"; fi
print -r -- "test-blocks-s26-0.12.3: $pass passed, $fail failed"
(( fail == 0 ))
