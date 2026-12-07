#!/bin/zsh
# Harness for the Ops Centre 0.14.2 universal block (S33) (block-ops-0.14.2.zsh, S26-S30) and its fetch wrapper
# (wrapper-ops-0.14.2.zsh). Install and update blocks report swap as info only and never stop on it (David, t80u).
# BotMachine only; never contacts another host; never calls the real launchctl. Throwaway HOMEs under ${TMPDIR:-/tmp}:
# AirHub on 0.12.3 (the released state), AirHub on 0.12.1, AirHub on 0.11.0 (collector too old: STOP), AlphaPro and AirClient
# on 0.12.3 packages (no ops-web yet). launchctl is a stub (OPS_TEST_LAUNCHCTL) that really starts the ops-web LaunchAgent's
# ProgramArguments, so the block's healthz check talks to a real ops-web 0.14.2 on 127.0.0.1:8090 / 8091.
# Usage: test-blocks-s33-0.14.2.zsh <python 3.13> <s33-0.14.2.zip> <s26-0.12.3.zip> <s25-0.12.1.zip> <s24-0.11.0.zip> <s27-0.13.0.zip> <block-ops-0.13.0.zsh> <dev-venv python> <s28-0.13.1.zip> <block-ops-0.13.1.zsh> <s29-0.13.2.zip> <block-ops-0.13.2.zsh> <s30-0.13.3.zip> <block-ops-0.13.3.zsh> <s30-0.13.4.zip> <block-ops-0.13.4.zsh> <s30-0.13.5.zip> <block-ops-0.13.5.zsh> <s30-0.13.6.zip> <block-ops-0.13.6.zsh> <s30-0.13.7.zip> <block-ops-0.13.7.zsh> <s30-0.13.8.zip> <block-ops-0.13.8.zsh> <s30-0.13.9.zip> <block-ops-0.13.9.zsh> <s30-0.13.10.zip> <block-ops-0.13.10.zsh> <s30-0.13.11.zip> <block-ops-0.13.11.zsh> <s31-0.14.0.zip> <block-ops-0.14.0.zsh> <s32-0.14.1.zip> <block-ops-0.14.1.zsh>
set -u
PY=${1:a} ZIP=${2:a} Z123=${3:a} Z121=${4:a} Z11=${5:a} Z130=${6:a} OLDB=${7:a} DEVPY=${8:a} Z131=${9:a} B131=${10:a} Z132=${11:a} B132=${12:a} Z133=${13:a} B133=${14:a} Z134=${15:a} B134=${16:a} Z135=${17:a} B135=${18:a} Z136=${19:a} B136=${20:a} Z137=${21:a} B137=${22:a} Z138=${23:a} B138=${24:a} Z139=${25:a} B139=${26:a} Z1310=${27:a} B1310=${28:a} Z1311=${29:a} B1311=${30:a} Z140=${31:a} B140=${32:a} Z141=${33:a} B141=${34:a}
here=${0:A:h}
B=$here/block-ops-0.14.2.zsh
WR=$here/wrapper-ops-0.14.2.zsh
pass=0 fail=0
ok()  { print -r -- "PASS  $1"; (( pass++ )) }
bad() { print -r -- "FAIL  $1"; (( fail++ )) }
verdict() { if (( $2 == 0 )); then ok "$1"; else bad "$1"; [[ -n ${OUT:-} ]] && print -r -- "$OUT" | tail -14 | cut -c1-240 | /usr/bin/sed "s#$HOME#~#g"; fi }
SAND=$(mktemp -d "${TMPDIR:-/tmp}/ops-s33-blocks.XXXXXX")
stages() { print -rl -- "${TMPDIR:-/tmp}"/ops-s332-block.*(N) "${TMPDIR:-/tmp}"/ops-s332-wrap.*(N) "${TMPDIR:-/tmp}"/ops-s321-block.*(N) "${TMPDIR:-/tmp}"/ops-s321-wrap.*(N) "${TMPDIR:-/tmp}"/ops-s310-block.*(N) "${TMPDIR:-/tmp}"/ops-s310-wrap.*(N) "${TMPDIR:-/tmp}"/ops-s3011-block.*(N) "${TMPDIR:-/tmp}"/ops-s3011-wrap.*(N) "${TMPDIR:-/tmp}"/ops-s304-block.*(N) "${TMPDIR:-/tmp}"/ops-s305-block.*(N) "${TMPDIR:-/tmp}"/ops-s306-block.*(N) "${TMPDIR:-/tmp}"/ops-s306-wrap.*(N) "${TMPDIR:-/tmp}"/ops-s307-block.*(N) "${TMPDIR:-/tmp}"/ops-s307-wrap.*(N) "${TMPDIR:-/tmp}"/ops-s308-block.*(N) "${TMPDIR:-/tmp}"/ops-s308-wrap.*(N) "${TMPDIR:-/tmp}"/ops-s309-block.*(N) "${TMPDIR:-/tmp}"/ops-s309-wrap.*(N) "${TMPDIR:-/tmp}"/ops-s3010-block.*(N) "${TMPDIR:-/tmp}"/ops-s3010-wrap.*(N) | /usr/bin/grep -c . }
stages_before=$(stages)
realmap() { /bin/launchctl print-disabled "gui/$(id -u)" 2>/dev/null | /usr/bin/grep -F '"' | /usr/bin/sed 's/^[[:space:]]*//' | LC_ALL=C sort }
realmap > "$SAND/map-before"
reallist() { /bin/launchctl list 2>/dev/null | /usr/bin/awk '{print $3}' | /usr/bin/grep -F net.secondbrain | LC_ALL=C sort }
reallist > "$SAND/list-before"
tree_fp() { [[ -e $1 ]] || { print -r -- absent; return }; (cd "$1" && /usr/bin/find . -type f -print0 | LC_ALL=C sort -z | /usr/bin/xargs -0 /usr/bin/shasum -a 256 | /usr/bin/shasum -a 256 | /usr/bin/cut -c1-64) }
fsha() { [[ -f $1 ]] && /usr/bin/shasum -a 256 "$1" | /usr/bin/cut -c1-64 || print -r -- absent }
REALAPP=$(tree_fp "$HOME/Applications/Ops.app")
REALHELPER=$(tree_fp "$HOME/Applications/Ops Web.app")
NOSWAP="total = 1024.00M  used = 0.00M  free = 1024.00M  (encrypted)"
SW156="total = 1024.00M  used = 1.56M  free = 1022.44M  (encrypted)"
DEAD="http://127.0.0.1:9"
answers() { /usr/bin/curl -fsS -m 2 "http://127.0.0.1:$1/healthz" >/dev/null 2>&1 }
mkcache() { "$DEVPY" "$here/fixture-cache.py" "$1" "$2" >/dev/null 2>&1; }
startair() { "$PY" "$SD/decoy.py" "$DECOYLOG" >/dev/null 2>&1 &
  AIRPID=$!; local n; for n in 1 2 3 4 5 6 7 8; do /usr/bin/nc -z 127.0.0.1 8090 2>/dev/null && break; sleep 1; done }
stopair() { kill $AIRPID 2>/dev/null; wait $AIRPID 2>/dev/null; sleep 1 }
CACHEDIR="" CACHEHM=""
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
for f in "$B"; do
  pre=$(/usr/bin/grep -n 'vm.swapusage' "$f" | head -1 | cut -d: -f1)
  act=$(/usr/bin/grep -nE 'mktemp|scp |pip install|ditto|/bin/mv|/bin/rm' "$f" | head -1 | cut -d: -f1)
  /usr/bin/grep -q 'bridge0' "$f" && /usr/bin/grep -q '/api/version' "$f" && (( pre < act )); verdict "${f:t}: pre-check (docked, Ollama, swap) before any staging, fetch or change" $?
done
! /usr/bin/grep -qF "STOP: swap in use" "$B" "$WR" && /usr/bin/grep -qF "does not stop on swap" "$B"
verdict "block: swap is reported as info only (does not stop)" $?
! /usr/bin/grep -qE 'vm.swapusage|pre-check,|/api/version' "$WR" && /usr/bin/grep -q 'the block runs the pre-check' "$WR"; verdict "wrapper: no pre-check of its own (0.14.2: it printed twice); the block's is the only one" $?
/usr/bin/grep -q 'APPROVE OPS 0.14.2 ${zsha\[1,8\]}' "$B" && /usr/bin/grep -q 'APPROVE OPS 0.14.2 UNDO' "$B"; verdict "block: typed approval for the change and for the undo" $?
/usr/bin/grep -q 'airhub\*) MAC=airhub' "$B" && /usr/bin/grep -q 'alphapro\*) MAC=alphapro' "$B" && /usr/bin/grep -q 'airclient\*) MAC=airclient' "$B"; verdict "block: one universal block, detects AirHub / AlphaPro / AirClient" $?
/usr/bin/grep -qx '  BMH=david@botmachine' "$B" && /usr/bin/grep -qx '  BMH=$BMH.local' "$B"; verdict "block: fallback scp host is david@botmachine.local (built in two steps)" $?
want=$(/usr/bin/awk -F= '/^  WANT=/ {print $2}' "$WR"); got=$(/usr/bin/shasum -a 256 "$B" | /usr/bin/cut -c1-64)
[[ $want == $got ]] && /usr/bin/grep -qx '  H=david@botmachine' "$WR" && /usr/bin/grep -qx '  H=$H.local' "$WR" && /usr/bin/grep -qx '  TD=${TD%/}' "$WR" && /usr/bin/grep -q 'mktemp -d "$TD/ops-s332-wrap' "$WR" && /usr/bin/grep -q '/bin/zsh -f "$D/$N"' "$WR"
verdict "wrapper: fetches from david@botmachine.local into \${TMPDIR:-/tmp}, pinned to the block's sha256, runs it with /bin/zsh -f" $?
/usr/bin/grep -qx '  TD=${TMPDIR:-/tmp}' "$B" && /usr/bin/grep -qx '  TD=${TD%/}' "$B" && /usr/bin/grep -q 'mktemp -d "$TD/ops-s332-block' "$B"; verdict "block: staging only in \${TMPDIR:-/tmp}, its trailing / stripped (no T//)" $?
/usr/bin/grep -q 'restore_all' "$B" && /usr/bin/grep -q 'Ops.app is open. Quit it' "$B"; verdict "block: failed install restores; refuses while Ops.app is open" $?
(( $(/usr/bin/grep -c '/bin/launchctl' "$B") == 1 )) && /usr/bin/grep -q 'LCTL=${OPS_TEST_LAUNCHCTL:-/bin/launchctl}' "$B"; verdict "block: every launchctl call goes through \$LCTL" $?
! /usr/bin/grep -qE '0\.0\.0\.0|--host "?\$|allow_live' "$B"; verdict "block: no wildcard bind, no host variable, never turns on live research" $?

! /usr/bin/grep -qE 'mirror_source|OPS_MIRROR_SOURCE|:8090' "$B"; verdict "block: no loopback mirror source and no port 8090 fetch (the 0.13.1 design error)" $?
/usr/bin/grep -q 'restrict,command=' "$B" && /usr/bin/grep -q 'ops-mirror-export' "$B" && /usr/bin/grep -q 'restore_extra' "$B"; verdict "block: one restrict,command line, restored by undo" $?
! /usr/bin/grep -qE '169[.]254|192[.]168|10[.]0[.]' "$B" "$WR"; verdict "block + wrapper: no house address" $?

/usr/bin/grep -q 'APPROVE OPS 0.14.2 LOCAL NETWORK' "$B" && /usr/bin/grep -q 'step: Local Network' "$B" && /usr/bin/grep -q 'Privacy & Security > Local Network' "$B" && /usr/bin/grep -q 'AssociatedBundleIdentifiers' "$B"; verdict "block: the Local Network step names the setting, has its own phrase, links the bundle id" $?
/usr/bin/grep -q 'helper-created' "$B" && /usr/bin/grep -q 'Ops Web.app: unregistered from Launch Services and removed' "$B"; verdict "block: undo removes the helper app it put in ~/Applications" $?
(( $(/usr/bin/grep -c 'LaunchServices.framework/Support/lsregister' "$B") == 1 )) && /usr/bin/grep -q 'LSR=${OPS_TEST_LSREGISTER:-' "$B" && /usr/bin/grep -q '"$LSR" -f "$HAPP"' "$B" && /usr/bin/grep -q '"$LSR" -u "$HAPP"' "$B"; verdict "block: Launch Services registration (-f after the install, -u before the removal) goes through \$LSR" $?
! /usr/bin/grep -qE '/usr/bin/tmutil|startbackup' "$B"; verdict "block: the block itself never calls tmutil" $?
/usr/bin/grep -q 'ops-collector is not 0.13.8 in venv-s24' "$B" && /usr/bin/grep -q 'latestbackup -d <mount point>' "$B"; verdict "block: the check step confirms ops-collector 0.13.8 where the collector package is present" $?
/usr/bin/grep -q 'ops-core 0.11.2 ops-agent 0.11.4 huddy-theme 0.2.1 ops-web 0.14.2)' "$B" && /usr/bin/grep -q 'WANT+=(ops-tui 0.1.16)' "$B" && /usr/bin/grep -q 'WANT+=(ops-collector 0.13.8)' "$B"; verdict "block: ops-core 0.11.2, ops-agent 0.11.4, ops-web 0.14.2 and ops-collector 0.13.8 move; ops-tui (paused) stays 0.1.16, checked only where installed" $?
/usr/bin/grep -q 'collector.toml ops-app.json; do' "$B" && (( $(/usr/bin/grep -c 'collector.toml ops-app.json; do' "$B") == 3 )) && /usr/bin/grep -q 'ops-app.json' "$B"; verdict "block: Ops.app's port file (ops-app.json) is written, backed up and restored by undo" $?
/usr/bin/grep -q 'OPS_TEST_WAITS_LNRE' "$B" && /usr/bin/grep -q 're-checking after Allow' "$B"; verdict "block: the Local Network step re-checks after Allow before it stops" $?
/usr/bin/grep -q "Host: evil.example" "$B" && /usr/bin/grep -q 'hc == 421' "$B"; verdict "block: the check step proves the Host allowlist (a foreign Host header must get 421, else STOP)" $?

print -r -- "== fixtures =="
unz() { local d=$SAND/z-${1:t:r}; [[ -d $d ]] || { mkdir -p "$d"; /usr/bin/ditto -x -k "$1" "$d"; }; print -r -- $d/*(/[1]) }
R123=$(unz $Z123); R121=$(unz $Z121); R11=$(unz $Z11); R133=$(unz $Z133); R134=$(unz $ZIP); R134S=$(unz $Z134); R135S=$(unz $Z135); R136S=$(unz $Z136); R137S=$(unz $Z137); R138S=$(unz $Z138); R139S=$(unz $Z139); R1310S=$(unz $Z1310); R1311S=$(unz $Z1311); R140S=$(unz $Z140); R141S=$(unz $Z141)
/usr/bin/cmp -s "$R133/app/Ops Web.app/Contents/MacOS/ops-web-launch" "$R134/app/Ops Web.app/Contents/MacOS/ops-web-launch" && [[ $(tree_fp "$R133/app/Ops Web.app") == $(tree_fp "$R134/app/Ops Web.app") ]]; verdict "Ops Web.app in this zip is byte-identical to the one in 0.13.3 (same identity for macOS, so no new prompt)" $?
cshow() { /usr/bin/codesign -dvvv "$1" 2>&1 | /usr/bin/grep -E '^(Identifier|CDHash|TeamIdentifier|Signature)=' }
/usr/bin/cmp -s "$R134S/app/Ops Web.app/Contents/MacOS/ops-web-launch" "$R134/app/Ops Web.app/Contents/MacOS/ops-web-launch" && [[ $(tree_fp "$R134S/app/Ops Web.app") == $(tree_fp "$R134/app/Ops Web.app") && $(/usr/bin/plutil -extract CFBundleIdentifier raw "$R134/app/Ops Web.app/Contents/Info.plist") == net.secondbrain.ops-web-helper && $(/usr/bin/plutil -extract CFBundleIdentifier raw "$R134S/app/Ops Web.app/Contents/Info.plist") == net.secondbrain.ops-web-helper && -n $(cshow "$R134/app/Ops Web.app") && $(cshow "$R134/app/Ops Web.app") == $(cshow "$R134S/app/Ops Web.app") ]] && /usr/bin/codesign --verify --strict "$R134/app/Ops Web.app" 2>/dev/null; verdict "Ops Web.app in this zip is byte-identical to the one in the shipped 0.13.4 zip (same bundle id net.secondbrain.ops-web-helper, same signature: Identifier and CDHash)" $?
/usr/bin/cmp -s "$R135S/app/Ops Web.app/Contents/MacOS/ops-web-launch" "$R134/app/Ops Web.app/Contents/MacOS/ops-web-launch" && [[ $(tree_fp "$R135S/app/Ops Web.app") == $(tree_fp "$R134/app/Ops Web.app") && $(/usr/bin/plutil -extract CFBundleIdentifier raw "$R134/app/Ops Web.app/Contents/Info.plist") == net.secondbrain.ops-web-helper && $(/usr/bin/plutil -extract CFBundleIdentifier raw "$R135S/app/Ops Web.app/Contents/Info.plist") == net.secondbrain.ops-web-helper && -n $(cshow "$R134/app/Ops Web.app") && $(cshow "$R134/app/Ops Web.app") == $(cshow "$R135S/app/Ops Web.app") ]] && /usr/bin/codesign --verify --strict "$R134/app/Ops Web.app" 2>/dev/null; verdict "Ops Web.app in this zip is byte-identical to the one in the shipped 0.13.5 zip (same bundle id net.secondbrain.ops-web-helper, same signature: Identifier and CDHash)" $?
/usr/bin/cmp -s "$R136S/app/Ops Web.app/Contents/MacOS/ops-web-launch" "$R134/app/Ops Web.app/Contents/MacOS/ops-web-launch" && [[ $(tree_fp "$R136S/app/Ops Web.app") == $(tree_fp "$R134/app/Ops Web.app") && $(/usr/bin/plutil -extract CFBundleIdentifier raw "$R134/app/Ops Web.app/Contents/Info.plist") == net.secondbrain.ops-web-helper && $(/usr/bin/plutil -extract CFBundleIdentifier raw "$R136S/app/Ops Web.app/Contents/Info.plist") == net.secondbrain.ops-web-helper && -n $(cshow "$R134/app/Ops Web.app") && $(cshow "$R134/app/Ops Web.app") == $(cshow "$R136S/app/Ops Web.app") ]] && /usr/bin/codesign --verify --strict "$R134/app/Ops Web.app" 2>/dev/null; verdict "Ops Web.app in this zip is byte-identical to the one in the shipped 0.13.6 zip (same bundle id net.secondbrain.ops-web-helper, same signature: Identifier and CDHash)" $?
/usr/bin/cmp -s "$R137S/app/Ops Web.app/Contents/MacOS/ops-web-launch" "$R134/app/Ops Web.app/Contents/MacOS/ops-web-launch" && [[ $(tree_fp "$R137S/app/Ops Web.app") == $(tree_fp "$R134/app/Ops Web.app") && $(/usr/bin/plutil -extract CFBundleIdentifier raw "$R134/app/Ops Web.app/Contents/Info.plist") == net.secondbrain.ops-web-helper && $(/usr/bin/plutil -extract CFBundleIdentifier raw "$R137S/app/Ops Web.app/Contents/Info.plist") == net.secondbrain.ops-web-helper && -n $(cshow "$R134/app/Ops Web.app") && $(cshow "$R134/app/Ops Web.app") == $(cshow "$R137S/app/Ops Web.app") ]] && /usr/bin/codesign --verify --strict "$R134/app/Ops Web.app" 2>/dev/null; verdict "Ops Web.app in this zip is byte-identical to the one in the shipped 0.13.7 zip (same bundle id net.secondbrain.ops-web-helper, same signature: Identifier and CDHash)" $?
/usr/bin/cmp -s "$R138S/app/Ops Web.app/Contents/MacOS/ops-web-launch" "$R134/app/Ops Web.app/Contents/MacOS/ops-web-launch" && [[ $(tree_fp "$R138S/app/Ops Web.app") == $(tree_fp "$R134/app/Ops Web.app") && $(/usr/bin/plutil -extract CFBundleIdentifier raw "$R134/app/Ops Web.app/Contents/Info.plist") == net.secondbrain.ops-web-helper && $(/usr/bin/plutil -extract CFBundleIdentifier raw "$R138S/app/Ops Web.app/Contents/Info.plist") == net.secondbrain.ops-web-helper && -n $(cshow "$R134/app/Ops Web.app") && $(cshow "$R134/app/Ops Web.app") == $(cshow "$R138S/app/Ops Web.app") ]] && /usr/bin/codesign --verify --strict "$R134/app/Ops Web.app" 2>/dev/null; verdict "Ops Web.app in this zip is byte-identical to the one in the shipped 0.13.8 zip (same bundle id net.secondbrain.ops-web-helper, same signature: Identifier and CDHash)" $?
/usr/bin/cmp -s "$R139S/app/Ops Web.app/Contents/MacOS/ops-web-launch" "$R134/app/Ops Web.app/Contents/MacOS/ops-web-launch" && [[ $(tree_fp "$R139S/app/Ops Web.app") == $(tree_fp "$R134/app/Ops Web.app") && $(/usr/bin/plutil -extract CFBundleIdentifier raw "$R134/app/Ops Web.app/Contents/Info.plist") == net.secondbrain.ops-web-helper && $(/usr/bin/plutil -extract CFBundleIdentifier raw "$R139S/app/Ops Web.app/Contents/Info.plist") == net.secondbrain.ops-web-helper && -n $(cshow "$R134/app/Ops Web.app") && $(cshow "$R134/app/Ops Web.app") == $(cshow "$R139S/app/Ops Web.app") ]] && /usr/bin/codesign --verify --strict "$R134/app/Ops Web.app" 2>/dev/null; verdict "Ops Web.app in this zip is byte-identical to the one in the shipped 0.13.9 zip (same bundle id net.secondbrain.ops-web-helper, same signature: Identifier and CDHash)" $?
/usr/bin/cmp -s "$R1310S/app/Ops Web.app/Contents/MacOS/ops-web-launch" "$R134/app/Ops Web.app/Contents/MacOS/ops-web-launch" && [[ $(tree_fp "$R1310S/app/Ops Web.app") == $(tree_fp "$R134/app/Ops Web.app") && $(/usr/bin/plutil -extract CFBundleIdentifier raw "$R134/app/Ops Web.app/Contents/Info.plist") == net.secondbrain.ops-web-helper && $(/usr/bin/plutil -extract CFBundleIdentifier raw "$R1310S/app/Ops Web.app/Contents/Info.plist") == net.secondbrain.ops-web-helper && -n $(cshow "$R134/app/Ops Web.app") && $(cshow "$R134/app/Ops Web.app") == $(cshow "$R1310S/app/Ops Web.app") ]] && /usr/bin/codesign --verify --strict "$R134/app/Ops Web.app" 2>/dev/null; verdict "Ops Web.app in this zip is byte-identical to the one in the shipped 0.13.10 zip (same bundle id net.secondbrain.ops-web-helper, same signature: Identifier and CDHash)" $?
/usr/bin/cmp -s "$R1311S/app/Ops Web.app/Contents/MacOS/ops-web-launch" "$R134/app/Ops Web.app/Contents/MacOS/ops-web-launch" && [[ $(tree_fp "$R1311S/app/Ops Web.app") == $(tree_fp "$R134/app/Ops Web.app") && $(/usr/bin/plutil -extract CFBundleIdentifier raw "$R134/app/Ops Web.app/Contents/Info.plist") == net.secondbrain.ops-web-helper && $(/usr/bin/plutil -extract CFBundleIdentifier raw "$R1311S/app/Ops Web.app/Contents/Info.plist") == net.secondbrain.ops-web-helper && -n $(cshow "$R134/app/Ops Web.app") && $(cshow "$R134/app/Ops Web.app") == $(cshow "$R1311S/app/Ops Web.app") ]] && /usr/bin/codesign --verify --strict "$R134/app/Ops Web.app" 2>/dev/null; verdict "Ops Web.app in this zip is byte-identical to the one in the shipped 0.13.11 zip (same bundle id net.secondbrain.ops-web-helper, same signature: Identifier and CDHash)" $?
/usr/bin/cmp -s "$R140S/app/Ops Web.app/Contents/MacOS/ops-web-launch" "$R134/app/Ops Web.app/Contents/MacOS/ops-web-launch" && [[ $(tree_fp "$R140S/app/Ops Web.app") == $(tree_fp "$R134/app/Ops Web.app") && $(/usr/bin/plutil -extract CFBundleIdentifier raw "$R134/app/Ops Web.app/Contents/Info.plist") == net.secondbrain.ops-web-helper && $(/usr/bin/plutil -extract CFBundleIdentifier raw "$R140S/app/Ops Web.app/Contents/Info.plist") == net.secondbrain.ops-web-helper && -n $(cshow "$R134/app/Ops Web.app") && $(cshow "$R134/app/Ops Web.app") == $(cshow "$R140S/app/Ops Web.app") ]] && /usr/bin/codesign --verify --strict "$R134/app/Ops Web.app" 2>/dev/null; verdict "Ops Web.app in this zip is byte-identical to the one in the shipped 0.14.0 zip (same bundle id net.secondbrain.ops-web-helper, same signature: Identifier and CDHash)" $?
/usr/bin/cmp -s "$R141S/app/Ops Web.app/Contents/MacOS/ops-web-launch" "$R134/app/Ops Web.app/Contents/MacOS/ops-web-launch" && [[ $(tree_fp "$R141S/app/Ops Web.app") == $(tree_fp "$R134/app/Ops Web.app") && $(/usr/bin/plutil -extract CFBundleIdentifier raw "$R134/app/Ops Web.app/Contents/Info.plist") == net.secondbrain.ops-web-helper && $(/usr/bin/plutil -extract CFBundleIdentifier raw "$R141S/app/Ops Web.app/Contents/Info.plist") == net.secondbrain.ops-web-helper && -n $(cshow "$R134/app/Ops Web.app") && $(cshow "$R134/app/Ops Web.app") == $(cshow "$R141S/app/Ops Web.app") ]] && /usr/bin/codesign --verify --strict "$R134/app/Ops Web.app" 2>/dev/null; verdict "Ops Web.app in this zip is byte-identical to the one in the shipped 0.14.1 zip (same bundle id net.secondbrain.ops-web-helper, same signature: Identifier and CDHash)" $?
distsame() { local f b; for f in "$R136S"/dist/*(.); do b=${f:t}; case $b in ops_web-*|ops_agent-*|ops_collector-*|ops_core-*) ;; *) /usr/bin/cmp -s "$f" "$R134/dist/$b" || return 1 ;; esac; done; [[ -f $R134/dist/ops_web-0.14.2-py3-none-any.whl && -f $R134/dist/ops_agent-0.11.4-py3-none-any.whl && -f $R134/dist/ops_collector-0.13.8-py3-none-any.whl && -f $R134/dist/ops_core-0.11.2-py3-none-any.whl && -f $R134/dist/ops_tui-0.1.16-py3-none-any.whl && ! -e $R134/dist/ops_web-0.13.6-py3-none-any.whl && ! -e $R134/dist/ops_agent-0.11.2-py3-none-any.whl && ! -e $R134/dist/ops_collector-0.13.6-py3-none-any.whl ]] }
distsame; verdict "zip: ops-web 0.14.2, ops-core 0.11.2, ops-agent 0.11.4 and ops-collector 0.13.8 are new in dist against the shipped 0.13.6 zip; every other file there (ops-tui 0.1.16 included) is byte-identical to it" $?
distsame137() { local f b; for f in "$R137S"/dist/*(.); do b=${f:t}; case $b in ops_web-*|ops_core-*|ops_collector-*|ops_agent-*) ;; *) /usr/bin/cmp -s "$f" "$R134/dist/$b" || return 1 ;; esac; done; [[ -f $R134/dist/ops_web-0.14.2-py3-none-any.whl && -f $R134/dist/ops_web-0.14.2.tar.gz && ! -e $R134/dist/ops_web-0.13.7-py3-none-any.whl ]] && ! /usr/bin/cmp -s "$R137S/app/Ops.app/Contents/MacOS/Ops" "$R134/app/Ops.app/Contents/MacOS/Ops" && [[ $(/usr/bin/plutil -extract CFBundleShortVersionString raw "$R134/app/Ops.app/Contents/Info.plist") == 0.12.2 && $(/usr/bin/shasum -a 256 < "$R137S/app/Ops.app/Contents/Resources/AppIcon.icns") == $(/usr/bin/shasum -a 256 < "$R134/app/Ops.app/Contents/Resources/AppIcon.icns") ]]; }
distsame137; verdict "zip: ops-web 0.14.2, ops-core 0.11.2, ops-agent 0.11.4 and ops-collector 0.13.8 are new in dist against the shipped 0.13.7 zip; every other dist file is byte-identical to it; Ops.app is the new 0.12.2 (same icon)" $?
distsame138() { local f b; for f in "$R138S"/dist/*(.); do b=${f:t}; case $b in ops_web-*|ops_core-*|ops_collector-*|ops_agent-*) ;; *) /usr/bin/cmp -s "$f" "$R134/dist/$b" || return 1 ;; esac; done; [[ -f $R134/dist/ops_web-0.14.2-py3-none-any.whl && -f $R134/dist/ops_web-0.14.2.tar.gz && ! -e $R134/dist/ops_web-0.13.8-py3-none-any.whl ]] && ! /usr/bin/cmp -s "$R138S/app/Ops.app/Contents/MacOS/Ops" "$R134/app/Ops.app/Contents/MacOS/Ops" && [[ $(/usr/bin/plutil -extract CFBundleShortVersionString raw "$R134/app/Ops.app/Contents/Info.plist") == 0.12.2 && $(/usr/bin/shasum -a 256 < "$R138S/app/Ops.app/Contents/Resources/AppIcon.icns") == $(/usr/bin/shasum -a 256 < "$R134/app/Ops.app/Contents/Resources/AppIcon.icns") ]]; }
distsame138; verdict "zip: ops-web 0.14.2, ops-core 0.11.2, ops-agent 0.11.4 and ops-collector 0.13.8 are new in dist against the shipped 0.13.8 zip; every other dist file is byte-identical to it; Ops.app is the new 0.12.2 (same icon)" $?
distsame139() { local f b; for f in "$R139S"/dist/*(.); do b=${f:t}; case $b in ops_web-*|ops_core-*|ops_collector-*|ops_agent-*) ;; *) /usr/bin/cmp -s "$f" "$R134/dist/$b" || return 1 ;; esac; done; [[ -f $R134/dist/ops_web-0.14.2-py3-none-any.whl && -f $R134/dist/ops_web-0.14.2.tar.gz && ! -e $R134/dist/ops_web-0.13.9-py3-none-any.whl ]] && ! /usr/bin/cmp -s "$R139S/app/Ops.app/Contents/MacOS/Ops" "$R134/app/Ops.app/Contents/MacOS/Ops" && [[ $(/usr/bin/plutil -extract CFBundleShortVersionString raw "$R134/app/Ops.app/Contents/Info.plist") == 0.12.2 && $(/usr/bin/shasum -a 256 < "$R139S/app/Ops.app/Contents/Resources/AppIcon.icns") == $(/usr/bin/shasum -a 256 < "$R134/app/Ops.app/Contents/Resources/AppIcon.icns") ]]; }
distsame139; verdict "zip: ops-web 0.14.2, ops-core 0.11.2, ops-agent 0.11.4 and ops-collector 0.13.8 are new in dist against the shipped 0.13.9 zip; every other dist file is byte-identical to it; Ops.app is the new 0.12.2 (same icon)" $?
distsame1310() { local f b; for f in "$R1310S"/dist/*(.); do b=${f:t}; case $b in ops_web-*|ops_core-*|ops_collector-*|ops_agent-*) ;; *) /usr/bin/cmp -s "$f" "$R134/dist/$b" || return 1 ;; esac; done; [[ -f $R134/dist/ops_web-0.14.2-py3-none-any.whl && -f $R134/dist/ops_web-0.14.2.tar.gz && -f $R134/dist/ops_core-0.11.2-py3-none-any.whl && -f $R134/dist/ops_collector-0.13.8-py3-none-any.whl && ! -e $R134/dist/ops_web-0.13.10-py3-none-any.whl ]] && ! /usr/bin/cmp -s "$R1310S/app/Ops.app/Contents/MacOS/Ops" "$R134/app/Ops.app/Contents/MacOS/Ops" && [[ $(/usr/bin/plutil -extract CFBundleShortVersionString raw "$R134/app/Ops.app/Contents/Info.plist") == 0.12.2 && $(/usr/bin/shasum -a 256 < "$R1310S/app/Ops.app/Contents/Resources/AppIcon.icns") == $(/usr/bin/shasum -a 256 < "$R134/app/Ops.app/Contents/Resources/AppIcon.icns") ]]; }
distsame1310; verdict "zip: ops-web 0.14.2, ops-core 0.11.2, ops-agent 0.11.4 and ops-collector 0.13.8 are new in dist against the shipped 0.13.10 zip; every other dist file is byte-identical to it; Ops.app is the new 0.12.2 (same icon)" $?
distsame1311() { local f b; for f in "$R1311S"/dist/*(.); do b=${f:t}; case $b in ops_web-*|ops_core-*|ops_collector-*|ops_agent-*) ;; *) /usr/bin/cmp -s "$f" "$R134/dist/$b" || return 1 ;; esac; done; [[ -f $R134/dist/ops_web-0.14.2-py3-none-any.whl && -f $R134/dist/ops_web-0.14.2.tar.gz && -f $R134/dist/ops_core-0.11.2-py3-none-any.whl && -f $R134/dist/ops_collector-0.13.8-py3-none-any.whl && ! -e $R134/dist/ops_web-0.13.11-py3-none-any.whl ]] && ! /usr/bin/cmp -s "$R1311S/app/Ops.app/Contents/MacOS/Ops" "$R134/app/Ops.app/Contents/MacOS/Ops" && [[ $(/usr/bin/plutil -extract CFBundleShortVersionString raw "$R1311S/app/Ops.app/Contents/Info.plist") == 0.12.0 && $(/usr/bin/plutil -extract CFBundleShortVersionString raw "$R134/app/Ops.app/Contents/Info.plist") == 0.12.2 ]]; }
distsame1311; verdict "zip: ops-web 0.14.2, ops-core 0.11.2, ops-agent 0.11.4 and ops-collector 0.13.8 are new in dist against the shipped 0.13.11 zip (every other dist file byte-identical); Ops.app 0.12.0 -> 0.12.2" $?
distsame140() { local f b; for f in "$R140S"/dist/*(.); do b=${f:t}; case $b in ops_web-*|ops_agent-*) ;; *) /usr/bin/cmp -s "$f" "$R134/dist/$b" || return 1 ;; esac; done; [[ -f $R134/dist/ops_web-0.14.2-py3-none-any.whl && -f $R134/dist/ops_web-0.14.2.tar.gz && -f $R134/dist/ops_agent-0.11.4-py3-none-any.whl && -f $R134/dist/ops_agent-0.11.4.tar.gz && ! -e $R134/dist/ops_web-0.14.0-py3-none-any.whl && ! -e $R134/dist/ops_agent-0.11.3-py3-none-any.whl ]] && ! /usr/bin/cmp -s "$R140S/app/Ops.app/Contents/MacOS/Ops" "$R134/app/Ops.app/Contents/MacOS/Ops" && [[ $(/usr/bin/plutil -extract CFBundleShortVersionString raw "$R140S/app/Ops.app/Contents/Info.plist") == 0.12.1 && $(/usr/bin/plutil -extract CFBundleShortVersionString raw "$R134/app/Ops.app/Contents/Info.plist") == 0.12.2 && $(/usr/bin/shasum -a 256 < "$R140S/app/Ops.app/Contents/Resources/AppIcon.icns") == $(/usr/bin/shasum -a 256 < "$R134/app/Ops.app/Contents/Resources/AppIcon.icns") ]]; }
distsame140; verdict "zip: only ops-web 0.14.2 and ops-agent 0.11.4 are new in dist against the shipped 0.14.0 zip (ops-core 0.11.2, ops-collector 0.13.8, huddy-theme, ops-tui and every other dist file byte-identical); Ops.app 0.12.1 -> 0.12.2 (same icon)" $?
distsame141() { local f b; for f in "$R141S"/dist/*(.); do b=${f:t}; case $b in ops_web-*) ;; *) /usr/bin/cmp -s "$f" "$R134/dist/$b" || return 1 ;; esac; done; [[ -f $R134/dist/ops_web-0.14.2-py3-none-any.whl && -f $R134/dist/ops_web-0.14.2.tar.gz && ! -e $R134/dist/ops_web-0.14.1-py3-none-any.whl && ! -e $R134/dist/ops_web-0.14.1.tar.gz ]] && /usr/bin/cmp -s "$R141S/app/Ops.app/Contents/MacOS/Ops" "$R134/app/Ops.app/Contents/MacOS/Ops" && [[ $(/usr/bin/plutil -extract CFBundleShortVersionString raw "$R134/app/Ops.app/Contents/Info.plist") == 0.12.2 ]]; }
distsame141; verdict "zip: only ops-web 0.14.2 is new in dist against the shipped 0.14.1 zip (ops-agent 0.11.4, ops-core, ops-collector, huddy-theme, ops-tui and every other dist file byte-identical); Ops.app 0.12.2 unchanged" $?
DISTS=($R123/dist $R121/dist $R11/dist)
whl() { local n=$1 v=$2 d; for d in $DISTS; do [[ -f $d/${n}-$v-py3-none-any.whl ]] && { print -r -- $d/${n}-$v-py3-none-any.whl; return }; done; print -r -- MISSING-$n-$v }
mkdir -p "$SAND/tcc"
cat > "$SAND/tcc/sitecustomize.py" <<'TCCPY'
# Test model of macOS Local Network privacy (harness only). Active only when $OPS_TEST_TCC/tcc-on exists.
# A bare python is never asked and never listed; a program whose parent is Ops Web.app is asked once (tcc-prompts)
# and is let through only once tcc-allow lists Ops Web. A blocked ssh answers what macOS answers: No route to host.
import os
import subprocess

_t = os.environ.get("OPS_TEST_TCC", "")
if _t and os.path.exists(os.path.join(_t, "tcc-on")):
    _real = subprocess.run

    def _who():
        try:
            p = _real(["/bin/ps", "-o", "comm=", "-p", str(os.getppid())], capture_output=True, text=True).stdout.strip()
        except Exception:
            p = ""
        return "Ops Web" if p.endswith("/Ops Web.app/Contents/MacOS/ops-web-launch") else "python"

    def _run(argv, *a, **k):
        if isinstance(argv, (list, tuple)) and argv and str(argv[0]).endswith("/ssh"):
            who = _who()
            allow = os.path.join(_t, "tcc-allow")
            allowed = open(allow).read().split("\n") if os.path.exists(allow) else []
            if who not in allowed:
                if who == "Ops Web":
                    with open(os.path.join(_t, "tcc-prompts"), "a") as f:
                        f.write("Ops Web\n")
                return subprocess.CompletedProcess(argv, 255, b"", b"ssh: connect to host x port 22: No route to host\r\n")
        return _real(argv, *a, **k)

    subprocess.run = _run
TCCPY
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
    if [[ -n \${OPS_TEST_DEADWEB:-} && \$l == *ops-web ]]; then
      /bin/mkdir -p "\$HOME/Library/Logs/ops-centre"
      print -rl -- "ops-web 0.14.2: starting (reading the live config)" "connect to 192.0.2.7 port 22 failed for airhub.local" "File /Users/someone/x.py line 3 Error secret=abcd1234" > "\$HOME/Library/Logs/ops-centre/ops-web.log"
      /bin/sleep 600 < /dev/null > /dev/null 2>&1 &
      print -r -- \$! > "\$S/\$l.pid"; exit 0
    fi
    args=("\${(@f)\$(/usr/bin/plutil -extract ProgramArguments json -o - "\$3" | $PY -c 'import json,sys; print(chr(10).join(json.load(sys.stdin)))')}")
    [[ -x \${args[1]} ]] || exit 5
    /usr/bin/env XPC_SERVICE_NAME=\$l OPS_TEST_TCC=\$S PYTHONPATH=$SAND/tcc "\${args[@]}" >> "\$S/\$l.log" 2>&1 < /dev/null &
    print -r -- \$! > "\$S/\$l.pid" ;;
  bootout) l=\${2##*/}; [[ -f \$S/\$l.pid ]] || exit 3; p=\$(<"\$S/\$l.pid"); [[ \$p == <-> ]] && kill \$p 2>/dev/null; /bin/rm -f "\$S/\$l.pid" ;;
  *) exit 0 ;;
esac
STUB
chmod +x "$LC"
LSR=$SAND/bin/lsregister; LSLOG=$SAND/lsr.calls; : > "$LSLOG"
print -r -- '#!/bin/zsh -f' > "$LSR"; print -r -- 'print -r -- "$*" >> "'"$LSLOG"'"' >> "$LSR"; chmod +x "$LSR"
export OPS_TEST_LSREGISTER=$LSR
SD=$SAND/sshd; mkdir -p "$SD"; /usr/bin/ssh-keygen -q -t ed25519 -N '' -f "$SD/host" >/dev/null 2>&1; HKPUB=$SD/host.pub
SSHP=$(( 21000 + RANDOM % 9000 )); SSHPID=""
startsshd() {  # AirHub: a real sshd on its own port; its authorized_keys and HOME are the AirHub sandbox's
  print -rl -- "Port $SSHP" "ListenAddress 127.0.0.1" "HostKey $SD/host" "PidFile $SD/pid" "AuthorizedKeysFile $HUBH/.ssh/authorized_keys" "StrictModes no" "UsePAM no" "PasswordAuthentication no" "KbdInteractiveAuthentication no" "AuthenticationMethods publickey" "SetEnv HOME=$HUBH" "LogLevel ERROR" > "$SD/sshd_config"
  /usr/sbin/sshd -D -f "$SD/sshd_config" -E "$SD/log" < /dev/null > /dev/null 2>&1 &
  SSHPID=$!; local n; for n in 1 2 3 4 5 6 7 8; do /usr/bin/nc -z 127.0.0.1 $SSHP 2>/dev/null && break; sleep 1; done
}
stopsshd() { [[ -n $SSHPID ]] && { kill $SSHPID 2>/dev/null; wait $SSHPID 2>/dev/null }; SSHPID=""; sleep 1 }
DECOYLOG=$SAND/decoy.log; : > "$DECOYLOG"
print -rl -- 'import http.server, sys' 'class H(http.server.BaseHTTPRequestHandler):' '    def do_GET(self):' '        open(sys.argv[1], "a").write(self.path + chr(10))' '        self.send_response(404)' '        self.end_headers()' '    log_message = lambda *a: None' 'http.server.HTTPServer(("127.0.0.1", 8090), H).serve_forever()' > "$SD/decoy.py"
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
  "$V/bin/python" -m pip install -q --disable-pip-version-check $w > "$SAND/$1.pip.log" 2>&1 || rc=1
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
  [[ -n ${CACHEDIR:-} ]] && mkcache "$CACHEDIR" "$CACHEHM"
  OUT=$(cd "$SAND" && /usr/bin/env -i HOME="$H" USER="$USER" LOGNAME="$USER" PATH=/usr/bin:/bin:/usr/sbin:/sbin TMPDIR="${TMPDIR:-/tmp}" \
        OPS_OLLAMA_URL="$DEAD" OPS_WEB_URL="$DEAD" OPS_TEST_LAUNCHCTL="$LC" OPS_TEST_LSREGISTER="$LSR" OPS_TEST_HOSTKEY_PUB="$HKPUB" OPS_TEST_BM_HOST=127.0.0.1 "$@" /bin/zsh -f "${BLK:-$B}" < /dev/null 2>&1); RC=$?
  print -r -- "--- $label (rc=$RC)" >> "$OUTS"; print -r -- "$OUT" >> "$OUTS"
}
last() { local -a l; l=("${(@f)OUT}"); print -r -- "${l[-1]}" }
ZSHA=$(/usr/bin/awk '{print $1}' "$ZIP.sha256"); P="APPROVE OPS 0.14.2 ${ZSHA[1,8]}"; U="APPROVE OPS 0.14.2 UNDO"
NEW="0.11.2 0.11.4 0.13.8 0.14.2"
CL=(OPS_AIRHUB_HOST=127.0.0.1 OPS_AIRHUB_USER="$USER" OPS_TEST_MIRROR_PORT="$SSHP")
passline() { print -r -- "ops-0.14.2: PASS on $1 (ops-agent 0.11.4, ops-web 0.14.2 on 127.0.0.1:$2, page data live, Ops.app 0.12.2; next: the David test checklist)" }

mkhome hub airhub 0.12.3 1; verdict "fixture AirHub: venv-s24 on 0.12.3 (ops-web 0.12.3), Ops.app 0.11.2" $?
[[ $(ver) == "0.10.3 0.10.4 0.12.2 0.12.3" && $(appv) == 0.11.2 ]]; verdict "fixture AirHub: versions as after the 0.12.3b block" $?
mkdir -p "$H/.local/share/sshush"; print -r -- 'state_dir = "~/.local/share/ops-centre/state"' > "$H/.config/ops-centre/collector.toml"
print -r -- none > "$H/.lcstub/net.secondbrain.ops-collector.pid"
CACHEDIR=$H/.local/share/ops-centre/state CACHEHM=$H/.config/ops-centre/hostmap.json; mkcache "$CACHEDIR" "$CACHEHM"
HUBH=$H HUBV=$V; mkdir -p "$H/.ssh"; HUBAPP=$(tree_fp "$H/Applications/Ops.app"); HUBTOML=$(fsha "$H/.config/ops-centre/collector.toml")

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
[[ $OUT == *"install ops_core-0.11.2"* && $OUT == *"install ops_agent-0.11.4"* && $OUT == *"install ops_collector-0.13.8"* && $OUT == *"install ops_web-0.14.2"* && $OUT != *"install huddy_theme"* && $OUT == *"ops-web LaunchAgent (net.secondbrain.ops-web) on 127.0.0.1:8090 only"* && $OUT == *"Keys card: your SSHush state"* ]]
verdict "AirHub plan: core/agent 0.11.0, collector 0.13.6, web 0.14.2, huddy-theme already current, LaunchAgent on 127.0.0.1:8090, Keys card" $?
run_block missing-zip OPS_ZIP="$SAND/none.zip" OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP"
[[ $RC -ne 0 && $(last) == "STOP: missing release zip"*"david@botmachine.local"* ]]; verdict "missing zip: STOP (names david@botmachine.local)" $?
mkdir -p "$SAND/tamper"; cp "$RZ" "$SAND/tamper/"; print -r -- "0000000000000000000000000000000000000000000000000000000000000000  ${ZIP:t}" > "$SAND/tamper/${ZIP:t}.sha256"
run_block tampered OPS_ZIP="$SAND/tamper/${ZIP:t}" OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP"
[[ $RC -ne 0 && $(last) == "STOP: the release zip does not match its .sha256. Nothing changed." ]]; verdict "altered zip: STOP" $?
run_block wrong-phrase OPS_ZIP="$RZ" OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="APPROVE OPS 0.14.2 00000000"
[[ $RC -ne 0 && $(last) == "STOP: the phrase did not match. Nothing changed." && ! -e $V.before-s33.2 && $(ver) == "0.10.3 0.10.4 0.12.2 0.12.3" && $(tree_fp "$H/Applications/Ops.app") == $HUBAPP && $(fsha "$H/.config/ops-centre/collector.toml") == $HUBTOML ]]
verdict "wrong phrase: STOP, no backup, packages, Ops.app and collector.toml unchanged" $?
run_block undo-nothing OPS_UNDO=1 OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP"
[[ $RC -ne 0 && $(last) == "STOP: there is no venv-s24.before-s33.2 / Ops.app.before-s33.2 backup"* ]]; verdict "undo before any 0.14.2 upgrade: STOP" $?
mkdir -p "$V.before-s33.2"
run_block stale-backup OPS_ZIP="$RZ" OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$P"
[[ $RC -ne 0 && $(last) == "STOP: venv-s24.before-s33.2 or Ops.app.before-s33.2 already exists"* && $(ver) == "0.10.3 0.10.4 0.12.2 0.12.3" ]]; verdict "leftover backup folder: STOP, nothing changed" $?
rmdir "$V.before-s33.2"

print -r -- "== AirHub: upgrade from 0.12.3 =="
run_block hub-up OPS_ZIP="$RZ" OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$SW156" OPS_TEST_SSHUSH="$FAKESSH" OPS_TYPED="$P"
[[ $RC -eq 0 && $(last) == "$(passline airhub 8090)" ]]; verdict "AirHub upgrade (swap 1.56M, info only): expected last line" $?
[[ $(ver) == "$NEW" && $(appv) == 0.12.2 ]] && "$V/bin/python" -m pip check >/dev/null 2>&1; verdict "AirHub upgrade: ops-core/agent 0.11.0, collector 0.13.6, web 0.14.2, pip check clean" $?
[[ $OUT == *"ops-web: answering, 0.14.2 (deploy on, models on, keys on, launchers on)"* ]]; verdict "AirHub upgrade: the LaunchAgent's ops-web 0.14.2 answers healthz with deploy, models and keys on" $?
answers 8090 && ! answers 8091; verdict "AirHub upgrade: ops-web answers on 127.0.0.1:8090 (the S9 route port), nothing on 8091" $?
LA=$H/Library/LaunchAgents/net.secondbrain.ops-web.plist
/usr/bin/plutil -lint "$LA" >/dev/null && /usr/bin/grep -q '<string>127.0.0.1</string>' "$LA" && /usr/bin/grep -q '<string>8090</string>' "$LA" && /usr/bin/grep -q 'ops-web-live.json' "$LA" && ! /usr/bin/grep -q '0.0.0.0' "$LA"
verdict "AirHub upgrade: LaunchAgent plist lints, binds 127.0.0.1:8090, reads ops-web-live.json" $?
lv=$H/.config/ops-centre/ops-web-live.json dl=$H/.config/ops-centre/deploy-live.json
[[ $(stat -f %Lp "$lv") == 600 && $(stat -f %Lp "$dl") == 600 ]] && "$PY" -c 'import json,sys; a=json.load(open(sys.argv[1])); d=json.load(open(sys.argv[2])); assert a["schema"]=="ops-web-live/1" and a["keys_real"] is True and a["actions_real_fleet"] is True and a["launch_agent"].endswith("ops-agent") and a["state_dir"]=="~/.local/share/ops-centre/state" and a["actions_fleet"].endswith("actions-fleet") and "mirror_source" not in a and "host" not in a; assert d=={"schema":"ops-deploy-live/1","this_mac":"airhub"}' "$lv" "$dl"
verdict "AirHub upgrade: ops-web-live.json / deploy-live.json valid, 0600, this Mac only, state_dir from collector.toml, Computer actions on, no host" $?
/usr/bin/grep -qx 'keys_sshush = "'"$FAKESSH"'"' "$H/.config/ops-centre/collector.toml" && /usr/bin/grep -qx 'keys_state = "~/.local/share/sshush"' "$H/.config/ops-centre/collector.toml" && /usr/bin/grep -q 'kickstart -k gui/.*/net.secondbrain.ops-collector' "$H/.lcstub/calls"
verdict "AirHub upgrade: collector.toml gains the read-only keys feed; the collector is restarted" $?
/usr/bin/grep -qx 'minecraft_server = "botmachine.local:25565"' "$H/.config/ops-centre/collector.toml" && [[ $OUT == *"collector.toml: minecraft_server added"* ]]; verdict "AirHub upgrade: collector.toml gains the Minecraft tile source (a read-only status ping of BotMachine)" $?
[[ $(tree_fp "$H/.local/share/ops-centre/Ops.app.before-s33.2") == $HUBAPP && -d $V.before-s33.2 && $(fsha "$H/.local/share/ops-centre/config.before-s33.2/collector.toml") == $HUBTOML ]]; verdict "AirHub upgrade: backups of venv-s24, Ops.app and collector.toml" $?
[[ $OUT == *"offline local view in Slate: OK"* && $OUT == *"ops-agent resolves in a clean zsh: ops-agent 0.11.4"* && $OUT == *"package author: David P. Rush (ops-agent metadata)"* ]]; verdict "AirHub upgrade: Slate local view, forced-command ops-agent, package author" $?
[[ $("$V/bin/python" -c 'from ops_agent.probes import volume_path; print(volume_path("NoSuchVolumeXyzzy", None))' 2>/dev/null) == None ]] && \
  "$V/bin/python" -c 'from ops_collector.tiles_extra import dirlume_installed, timemachine_status' >/dev/null 2>&1 && \
  [[ $("$V/bin/ops-agent" --version 2>/dev/null) == 0.11.4 ]]; verdict "AirHub upgrade: ops-agent 0.11.4 finds drives (Work, Models, an smb Work); ops-collector 0.13.7 has the Dirlume and Time Machine writers" $?
AP=$H/Applications/Ops.app; RS=$AP/Contents/Resources
[[ $(fsha "$RS/AppIcon.icns") == 8a047f127532530d4559051efcf1a4e0b97ab30166598daf043d30e0eb06cdf6 && $(fsha "$RS/Assets.car") == 4dfdde3b5d5a941ed05b65be47ca5176ac9eeaa1d84203754012b1b220c939ba && $(/usr/bin/plutil -extract CFBundleIconFile raw "$AP/Contents/Info.plist") == AppIcon && $(/usr/bin/plutil -extract CFBundleIconName raw "$AP/Contents/Info.plist") == AppIcon && $(/usr/bin/plutil -extract CFBundleShortVersionString raw "$AP/Contents/Info.plist") == 0.12.2 && $OUT == *"icon AppIcon in place"* ]] && /usr/bin/codesign --verify --deep --strict "$AP" 2>/dev/null && /usr/bin/assetutil -I "$RS/Assets.car" 2>/dev/null | /usr/bin/grep -q AppIcon; verdict "AirHub upgrade: Ops.app 0.12.2 carries the approved icon (icns and Assets.car sha256 as approved, both plist keys), signature valid, the icon resolves in the catalog" $?
AKF=$H/.ssh/authorized_keys
[[ -f $AKF && $(/usr/bin/grep -c . "$AKF") == 1 && $(<"$AKF") == 'restrict,command="/bin/sh '*'/.local/share/ops-centre/bin/ops-cache-export" ssh-ed25519 '*' ops-mirror-export' && $(stat -f %Lp "$AKF") == 600 && -s $H/.config/ops-centre/mirror-export/id_ed25519 && $(stat -f %Lp "$H/.config/ops-centre/mirror-export") == 700 && $OUT == *"authorized_keys: one line added"* && $OUT == *"mirror export: the forced command prints the collector cache: OK"* ]]; verdict "AirHub upgrade: one restrict,command line in authorized_keys, key pair 0700, the export prints the cache; ops-web still on 127.0.0.1 only" $?
/usr/bin/grep -q '<string>127.0.0.1</string>' "$LA" && ! /usr/bin/grep -q '0.0.0.0' "$LA" && [[ $(/usr/sbin/lsof -nP -iTCP -sTCP:LISTEN -a -p $(<"$H/.lcstub/net.secondbrain.ops-web.pid") 2>/dev/null | /usr/bin/awk 'NR>1 {print $9}' | /usr/bin/sort -u | /usr/bin/tr '\n' ' ') == '127.0.0.1:8090 ' ]]; verdict "AirHub upgrade: no new listener (ops-web listens on 127.0.0.1:8090 and nothing else)" $?
"$V/bin/ops-agent" models --json >/dev/null 2>&1 && /usr/bin/env -i HOME="$H" PATH=/usr/bin:/bin SSH_ORIGINAL_COMMAND="models --json" "$V/bin/ops-agent" read-only 2>/dev/null | "$PY" -c 'import json,sys; assert json.load(sys.stdin)["schema"]=="ops-models/1"'
verdict "AirHub: the ops-read forced command answers models --json (models feed)" $?

print -r -- "== AirHub: rerun, undo, upgrade again =="
run_block hub-rerun OPS_ZIP="$RZ" OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TEST_SSHUSH="$FAKESSH"
[[ $RC -eq 0 && $OUT == *"already 0.14.2 here, nothing to install"* && $(last) == "$(passline airhub 8090)" ]]; verdict "rerun: no phrase needed, nothing reinstalled, PASS" $?
run_block hub-undo-wrong OPS_UNDO=1 OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="APPROVE OPS 0.12.3 UNDO"
[[ $RC -ne 0 && $(ver) == "$NEW" ]] && answers 8090; verdict "undo, wrong phrase: STOP, still 0.14.2, ops-web still answering" $?
run_block hub-undo OPS_UNDO=1 OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$SW156" OPS_TYPED="$U"
sleep 1
[[ $RC -eq 0 && $(last) == "ops-0.14.2: UNDO PASS (back to ops-agent 0.10.4 and Ops.app 0.11.2 on airhub)" && $(ver) == "0.10.3 0.10.4 0.12.2 0.12.3" && $(tree_fp "$H/Applications/Ops.app") == $HUBAPP && ! -e $V.before-s33.2 && ! -e $H/.local/share/ops-centre/Ops.app.before-s33.2 ]]
verdict "undo (swap 1.56M, info only): 0.12.3 packages and Ops.app back byte-identical, backups consumed" $?
[[ ! -e $AKF && ! -e $H/.config/ops-centre/mirror-export && ! -e $H/.local/share/ops-centre/bin/ops-cache-export && ! -e $LA && ! -e $lv && ! -e $dl && ! -e $H/.local/share/ops-centre/actions-fleet && $(fsha "$H/.config/ops-centre/collector.toml") == $HUBTOML && ! -e $H/.local/share/ops-centre/config.before-s33.2 && ! -f $H/.lcstub/net.secondbrain.ops-web.pid ]] && ! answers 8090
verdict "undo: authorized_keys line and mirror key removed, LaunchAgent booted out and removed, live config removed, collector.toml byte-identical, ops-web stopped" $?
run_block hub-up-again OPS_ZIP="$RZ" OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TEST_SSHUSH="$FAKESSH" OPS_TYPED="$P"
[[ $RC -eq 0 && $(last) == "$(passline airhub 8090)" && $(ver) == "$NEW" ]] && answers 8090; verdict "upgrade after undo: PASS again, ops-web answering" $?
startsshd; /usr/bin/nc -z 127.0.0.1 $SSHP; verdict "AirHub fixture: a real sshd (its own port, forced-command key only) stands in for the separate AirHub host" $?
lcdown; ! answers 8090; verdict "AirHub fixture: stub launchd stopped its ops-web" $?

print -r -- "== AirHub on 0.12.1: upgrade, undo =="
mkhome hub121 airhub 0.12.1 1; verdict "fixture AirHub: venv-s24 on 0.12.1 (+ ops-web), Ops.app 0.11.0" $?; CACHEDIR="$H/Library/Application Support/ops-centre" CACHEHM=$H/.config/ops-centre/hostmap.json
v0=$(ver); a0=$(tree_fp "$H/Applications/Ops.app")
[[ $v0 == "0.10.2 0.10.2 0.12.1 0.12.1" && $(appv) == 0.11.0 ]]; verdict "fixture AirHub 0.12.1: versions as after the 0.12.1 block" $?
run_block hub121-up OPS_ZIP="$RZ" OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$P"
[[ $RC -eq 0 && $(last) == "$(passline airhub 8090)" && $(ver) == "$NEW" && $(appv) == 0.12.2 && $OUT == *"Keys card: sshush not found, so it stays off"* && $OUT == *"keys off"* ]] && "$V/bin/python" -m pip check >/dev/null 2>&1
verdict "AirHub 0.12.1 -> 0.14.2: PASS, pip check clean; no sshush, so the Keys card stays off" $?
run_block hub121-undo OPS_UNDO=1 OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$U"
sleep 1
[[ $RC -eq 0 && $(ver) == "$v0" && $(tree_fp "$H/Applications/Ops.app") == $a0 ]] && ! answers 8090; verdict "AirHub 0.12.1: undo puts the 0.12.1 packages and Ops.app 0.11.0 back byte-identical, ops-web stopped" $?
lcdown

print -r -- "== AirHub on 0.11.0: collector too old =="
mkhome hubold airhub 0.11.0 1; verdict "fixture AirHub on 0.11.0" $?; CACHEDIR="" CACHEHM=""
v0=$(ver)
run_block hubold OPS_ZIP="$RZ" OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$P"
[[ $RC -ne 0 && $(last) == "STOP: AirHub runs ops-collector 0.10.0; 0.14.2 needs the 0.12.1 collector first"* && $(ver) == "$v0" ]]; verdict "AirHub with ops-collector 0.10.0: STOP, points to the 0.12.1 collector block" $?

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
    "$PY" -c 'import socket, time; s = socket.socket(); s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1); s.bind(("127.0.0.1", 8091)); s.listen(1); time.sleep(60)' &
    squat=$!; sleep 2
    run_block $nm-squat OPS_ZIP="$RZ" OPS_TEST_HOST=$mac OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$P"
    [[ $RC -ne 0 && $(last) == "STOP: something else ("*") already listens on 127.0.0.1:8091"*"Nothing changed." && $(ver) == "$v0" && ! -e $H/.config/ops-centre/ops-web-live.json ]]; verdict "$mac: another program on 8091 stops the block before any change" $?
    kill $squat 2>/dev/null; wait $squat 2>/dev/null; sleep 1
  fi
  startair; mkcache "$HUBH/.local/share/ops-centre/state" "$HUBH/.config/ops-centre/hostmap.json"  # fixh2
  : > "$DECOYLOG"
  run_block $nm-up "${CL[@]}" OPS_MIRROR_BUNDLE="$HUBH/.config/ops-centre/mirror-export" OPS_ZIP="$RZ" OPS_TEST_HOST=$mac OPS_TEST_SWAPUSAGE="$SW156" OPS_TYPED="$P"
  [[ $RC -eq 0 && $(last) == "$(passline $mac 8091)" && $(ver) == "$NEW" && $(appv) == 0.12.2 && $OUT == *"deploy on, models on, keys off"* ]] && answers 8091
  verdict "$mac upgrade (swap 1.56M, info only): PASS, collector $col -> 0.13.7, ops-web 0.14.2 on 127.0.0.1:8091" $?
  "$V/bin/python" -m pip check > /dev/null 2>&1; verdict "$mac upgrade: pip check clean" $?
  "$PY" -c 'import json,sys; d=json.load(open(sys.argv[1])); assert d=={"schema":"ops-deploy-live/1","this_mac":sys.argv[2]}' "$H/.config/ops-centre/deploy-live.json" $mac; verdict "$mac: deploy-live.json names this Mac only" $?
  ! /usr/bin/grep -q 'kickstart' "$H/.lcstub/calls"; verdict "$mac: no collector restart (AirHub only)" $?
  MSD=$H/.config/ops-centre/mirror-ssh
  [[ $OUT == *"page data live"* && $OUT == *"mirror path: "* && -s "$H/Library/Application Support/ops-centre/mirror/fleet.json" && -s "$H/Library/Application Support/ops-centre/mirror/hostmap.json" ]] && "$PY" -c 'import json,sys; a=json.load(open(sys.argv[1])); s=a["mirror_ssh"]; assert "mirror_source" not in a and s["alias"]=="ops-mirror-airhub" and s["identity"].endswith("mirror-ssh/id_ed25519") and a["state_dir"].endswith("/mirror") and a["actions_real_fleet"] is True and "keys_real" not in a' "$H/.config/ops-centre/ops-web-live.json"
  verdict "$mac: the page mirrors AirHub's cache over ssh (fleet + host map copied from the separate AirHub host), page data live" $?
  [[ $(stat -f %Lp "$MSD/id_ed25519") == 600 && $(stat -f %Lp "$MSD/known_hosts") == 600 && $(stat -f %Lp "$MSD") == 700 ]]; verdict "$mac: the mirror key is private (0600 in a 0700 folder)" $?
  [[ ! -s $DECOYLOG ]]; verdict "$mac: its own 127.0.0.1:8090 was never asked for anything (a decoy there saw 0 requests), so the data came from AirHub over ssh" $?
  [[ $(/usr/bin/grep -o '"via":"[a-z]*"' "$H/Library/Application Support/ops-centre/mirror/mirror.json") == '"via":"lan"' && $OUT == *"mirror path: "* ]]; verdict "$mac: the mirror says honestly which path it used (the fixture has no bridge, so the LAN name)" $?
  /usr/bin/curl -fsS -m 3 http://127.0.0.1:8091/api/state | /usr/bin/grep -q '"read_only":true,"status":"live"' && /usr/bin/curl -fsS -m 3 http://127.0.0.1:8091/ | /usr/bin/grep -qi 'computer actions' && ! /usr/bin/curl -fsS -m 3 http://127.0.0.1:8091/ | /usr/bin/grep -q 'no --actions-fleet'; verdict "$mac: the page itself (/ and /api/state) shows live data and the Computer actions panel" $?
  /usr/bin/curl -fsS -m 3 http://127.0.0.1:8091/healthz | /usr/bin/grep -q '"actions": "csrf-loopback"' && /usr/bin/curl -fsS -m 3 http://127.0.0.1:8091/healthz | /usr/bin/grep -q '"mirror": "on"'; verdict "$mac: healthz shows Computer actions and the mirror on" $?
  stopair
  run_block $nm-undo OPS_UNDO=1 OPS_TEST_HOST=$mac OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$U"
  sleep 1
  [[ $RC -eq 0 && $(last) == "ops-0.14.2: UNDO PASS (back to ops-agent 0.10.4 and Ops.app 0.11.2 on $mac)" && $(ver) == "$v0" && $(tree_fp "$H/Applications/Ops.app") == $a0 && ! -e $H/Library/LaunchAgents/net.secondbrain.ops-web.plist ]] && ! answers 8091
  verdict "$mac undo: UNDO PASS, 0.12.3 packages and Ops.app back, LaunchAgent removed, ops-web stopped" $?
  if [[ $mac == airclient ]]; then
    stopsshd
    /bin/rm -rf "$H/Library/Application Support/ops-centre/mirror"; run_block client-nohub "${CL[@]}" OPS_MIRROR_BUNDLE="$HUBH/.config/ops-centre/mirror-export" OPS_ZIP="$RZ" OPS_TEST_HOST=$mac OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$P" OPS_TEST_WAITS=3 OPS_TEST_WAITS_DATA=4
    [[ $RC -ne 0 && $OUT == *"AirHub did not answer the mirror key"* && $OUT == *"shows the collector as offline or has no data"* && $OUT == *'"ok":false'* && $OUT != *"PASS on"* && $(last) == "STOP: ops-web 0.14.2 is installed and answering, but its page has no data (this is not a PASS)."* ]]
    verdict "$mac with AirHub not answering: FAIL (not a PASS), says the page has no data, shows the mirror note" $?
    run_block client-nohub-undo OPS_UNDO=1 OPS_TEST_HOST=$mac OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$U"; sleep 1
    [[ $RC -eq 0 && $(ver) == "$v0" && ! -e $H/.config/ops-centre/mirror-ssh ]] && ! answers 8091; verdict "$mac: undo after that FAIL works and removes the copied key" $?
    startsshd
    mkdir -p "$SAND/wrongkey"; /usr/bin/ssh-keygen -q -t ed25519 -N '' -f "$SAND/wrongkey/id_ed25519" >/dev/null 2>&1; cp "$HUBH/.config/ops-centre/mirror-export/known_hosts" "$SAND/wrongkey/known_hosts"
    /bin/rm -rf "$H/Library/Application Support/ops-centre/mirror"; run_block client-wrongkey "${CL[@]}" OPS_MIRROR_BUNDLE="$SAND/wrongkey" OPS_ZIP="$RZ" OPS_TEST_HOST=$mac OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$P" OPS_TEST_WAITS=3 OPS_TEST_WAITS_DATA=4
    [[ $RC -ne 0 && $OUT == *"key not accepted"* && $OUT != *"PASS on"* ]]; verdict "$mac with a key AirHub does not accept: FAIL, the note says 'key not accepted'" $?
    run_block client-wrongkey-undo OPS_UNDO=1 OPS_TEST_HOST=$mac OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$U"; sleep 1
    [[ $RC -eq 0 && $(ver) == "$v0" ]]; verdict "$mac: undo after the wrong-key FAIL works" $?
    run_block client-nokey OPS_AIRHUB_HOST=127.0.0.1 OPS_AIRHUB_USER=no-such-user-here OPS_ZIP="$RZ" OPS_TEST_HOST=$mac OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$P"
    [[ $RC -ne 0 && $OUT == *"could not copy the read-only mirror key from AirHub"* && $(ver) == "$v0" && ! -e $H/.config/ops-centre/ops-web-live.json && ! -e $H/.config/ops-centre/mirror-ssh ]]; verdict "$mac: the key cannot be copied from AirHub: STOP before any change" $?
  fi
  lcdown
done

print -r -- "== AlphaPro: the failed 0.13.1 mirror (David's state), upgrade to 0.14.2, undo =="
mkhome fm alphapro 0.12.3 0; verdict "fixture AlphaPro on 0.12.3" $?
Z131SHA=$(/usr/bin/awk '{print $1}' "$Z131.sha256"); cp "$Z131" "$Z131.sha256" "$SAND/"
BLK=$B131 run_block old131 OPS_ZIP="$SAND/${Z131:t}" OPS_TEST_HOST=alphapro OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="APPROVE OPS 0.13.1 ${Z131SHA[1,8]}" OPS_TEST_WAITS=3 OPS_TEST_WAITS_DATA=4
[[ $RC -ne 0 && $OUT == *"mirror"* && $OUT != *"PASS on"* && $(ver) == "0.11.0 0.11.0 0.13.1 0.13.1" ]]; verdict "the real 0.13.1 block reproduces the field failure here (its mirror asks this Mac's own 8090: no data, no PASS)" $?
lv=$H/.config/ops-centre/ops-web-live.json; LA=$H/Library/LaunchAgents/net.secondbrain.ops-web.plist
LIVE131=$(fsha "$lv"); LA131=$(fsha "$LA"); FMAPP=$(tree_fp "$H/Applications/Ops.app")
mkcache "$HUBH/.local/share/ops-centre/state" "$HUBH/.config/ops-centre/hostmap.json"
HOME=$H "$LC" bootout "gui/$(id -u)/net.secondbrain.ops-web" >/dev/null 2>&1; sleep 1
startair; : > "$DECOYLOG"
run_block up131 "${CL[@]}" OPS_MIRROR_BUNDLE="$HUBH/.config/ops-centre/mirror-export" OPS_ZIP="$RZ" OPS_TEST_HOST=alphapro OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$P"
[[ $RC -eq 0 && $(last) == "$(passline alphapro 8091)" && $(ver) == "$NEW" && $OUT == *"mirror path: "* ]]; verdict "failed 0.13.1 mirror -> 0.14.2: PASS, page data live over ssh" $?
"$PY" -c 'import json,sys; a=json.load(open(sys.argv[1])); assert "mirror_source" not in a and "mirror_ssh" in a' "$lv" && [[ ! -s $DECOYLOG ]]; verdict "failed 0.13.1 mirror -> 0.14.2: mirror_source gone, mirror_ssh in, AlphaPro's own 127.0.0.1:8090 never read (decoy saw 0 requests)" $?
stopair
run_block undo131 OPS_UNDO=1 OPS_TEST_HOST=alphapro OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$U"; sleep 2
[[ $RC -eq 0 && $(ver) == "0.11.0 0.11.0 0.13.1 0.13.1" && $(fsha "$lv") == $LIVE131 && $(fsha "$LA") == $LA131 && $(tree_fp "$H/Applications/Ops.app") == $FMAPP && ! -e $H/.config/ops-centre/mirror-ssh ]]; verdict "undo: back to the 0.13.1 state (live config, LaunchAgent, Ops.app byte-identical; the copied key removed)" $?
lcdown

print -r -- "== AirHub: upgrade from 0.13.0 (the hotfixed state David has), undo =="
mkhome h130 airhub 0.12.3 1; verdict "fixture AirHub for the 0.13.0 path" $?
mkdir -p "$H/.local/share/sshush"; print -r -- 'state_dir = "~/.local/share/ops-centre/state"' > "$H/.config/ops-centre/collector.toml"
print -r -- none > "$H/.lcstub/net.secondbrain.ops-collector.pid"
CACHEDIR=$H/.local/share/ops-centre/state CACHEHM=$H/.config/ops-centre/hostmap.json; mkcache "$CACHEDIR" "$CACHEHM"
Z130SHA=$(/usr/bin/awk '{print $1}' "$Z130.sha256")
BLK=$OLDB run_block old130 OPS_ZIP="$Z130" OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TEST_SSHUSH="$FAKESSH" OPS_TYPED="APPROVE OPS 0.13.0 ${Z130SHA[1,8]}"
[[ $RC -eq 0 && $(ver) == "0.11.0 0.11.0 0.13.0 0.13.0" ]]; verdict "the real 0.13.0 block installs 0.13.0 here (the state David tested)" $?
lv=$H/.config/ops-centre/ops-web-live.json; LA=$H/Library/LaunchAgents/net.secondbrain.ops-web.plist
/bin/cp -p "$lv" "$lv.before-hotfix"; "$PY" -c 'import json,sys; p=sys.argv[1]; d=json.load(open(p)); d["state_dir"]="~/.local/share/ops-centre/state"; json.dump(d, open(p, "w"))' "$lv"
LIVE130=$(fsha "$lv"); LA130=$(fsha "$LA"); "$V/bin/python" -c 'import json,sys; assert "launch_agent" not in json.load(open(sys.argv[1]))' "$lv"; verdict "the 0.13.0 state has no launch_agent and the hand-hotfixed state_dir" $?
mkdir -p "$H/.ssh"; printf '%s' 'ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIEXISTINGKEYEXISTINGKEYEXISTINGKEYEXIST david@elsewhere' > "$H/.ssh/authorized_keys"; chmod 644 "$H/.ssh/authorized_keys"; AK130=$(fsha "$H/.ssh/authorized_keys"); HM130=$(fsha "$H/.config/ops-centre/hostmap.json")
run_block up130 OPS_ZIP="$RZ" OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TEST_SSHUSH="$FAKESSH" OPS_TYPED="$P"
[[ $RC -eq 0 && $(last) == "$(passline airhub 8090)" && $(ver) == "$NEW" && $OUT == *"page: / answers, data live, Computer actions panel on"* ]]; verdict "0.13.0 (hotfixed) -> 0.14.2: PASS with live page data and the Computer actions panel" $?
[[ $(/usr/bin/grep -c . "$H/.ssh/authorized_keys") == 2 && $(/usr/bin/head -1 "$H/.ssh/authorized_keys") == 'ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIEXISTINGKEYEXISTINGKEYEXISTINGKEYEXIST david@elsewhere' && $(/usr/bin/tail -1 "$H/.ssh/authorized_keys") == 'restrict,command='* ]]; verdict "0.13.0 -> 0.14.2: the existing authorized_keys line is kept, one restricted line added after it" $?
"$PY" -c 'import json,sys; a=json.load(open(sys.argv[1])); assert a["state_dir"]=="~/.local/share/ops-centre/state" and a["launch_agent"] and a["actions_real_fleet"] is True' "$lv" && [[ $(fsha "$H/.local/share/ops-centre/config.before-s33.2/ops-web-live.json") == $LIVE130 ]] && /usr/bin/curl -fsS -m 3 http://127.0.0.1:8090/healthz | /usr/bin/grep -q '"version": "0.14.2"'; verdict "0.13.0 -> 0.14.2: live config rewritten with state_dir and launchers, the hotfixed file is in the backup, ops-web 0.14.2 answers" $?
run_block undo130 OPS_UNDO=1 OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$U"; sleep 2; for _w in {1..20}; do /usr/bin/curl -fsS -m 1 http://127.0.0.1:8090/healthz 2>/dev/null | /usr/bin/grep -q '"version": "0.13.0"' && break; sleep 0.5; done  # fixh1
[[ $RC -eq 0 && $(last) == "ops-0.14.2: UNDO PASS (back to ops-agent 0.11.0 and Ops.app 0.11.2 on airhub)" && $(ver) == "0.11.0 0.11.0 0.13.0 0.13.0" && $(fsha "$lv") == $LIVE130 && $(fsha "$LA") == $LA130 && ! -e $H/.local/share/ops-centre/actions-fleet && $(fsha "$H/.ssh/authorized_keys") == $AK130 && $(stat -f %Lp "$H/.ssh/authorized_keys") == 644 && $(fsha "$H/.config/ops-centre/hostmap.json") == $HM130 && ! -e $H/.config/ops-centre/mirror-export ]] && /usr/bin/curl -fsS -m 3 http://127.0.0.1:8090/healthz | /usr/bin/grep -q '"version": "0.13.0"'; verdict "undo: back to the 0.13.0 state (authorized_keys, host map, hotfixed live config and LaunchAgent byte-identical, 0.13.0 answers again)" $?
lcdown

print -r -- "== AirHub: empty cache folder and dead ops-web are FAILs, not PASSes =="
mkhome hubneg airhub 0.12.3 1; verdict "fixture AirHub for the failure cases" $?
mkdir -p "$H/.local/share/ops-centre/empty"; print -r -- 'state_dir = "~/.local/share/ops-centre/empty"' > "$H/.config/ops-centre/collector.toml"
CACHEDIR="" CACHEHM=""
run_block neg-empty OPS_ZIP="$RZ" OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$P" OPS_TEST_WAITS=3 OPS_TEST_WAITS_DATA=4
[[ $RC -ne 0 && $OUT == *"shows the collector as offline or has no data after 4 s"* && $OUT == *'"state_dir": "~/.local/share/ops-centre/empty"'* && $OUT != *"PASS on"* && $(last) == "STOP: ops-web 0.14.2 is installed and answering, but its page has no data (this is not a PASS)."* ]]; verdict "empty collector cache (the 0.13.0 field bug): FAIL, names the state folder, no PASS line" $?
run_block neg-empty-undo OPS_UNDO=1 OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$U"; sleep 1
[[ $RC -eq 0 && $(ver) == "0.10.3 0.10.4 0.12.2 0.12.3" ]]; verdict "undo after the empty-cache FAIL works" $?
run_block neg-dead OPS_ZIP="$RZ" OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$P" OPS_TEST_DEADWEB=1 OPS_TEST_WAITS=3 OPS_TEST_WAITS_DATA=3
[[ $RC -ne 0 && $OUT == *"ops-web: NOT answering on 127.0.0.1:8090 after 3 s"* && $OUT == *"log tail (redacted):"* && $OUT == *"<ip>"* && $OUT == *"/Users/<user>"* && $OUT == *"<host>"* && $OUT == *"secret=<redacted>"* && $OUT != *"192.0.2.7"* && $OUT != *"abcd1234"* && $OUT != *"someone"* && $OUT != *"PASS on"* && $(last) == "STOP: ops-web 0.14.2 is installed but is not answering on 127.0.0.1:8090 (details above); this is not a PASS."* ]]; verdict "dead ops-web: FAIL after the wait, diagnostics and a redacted log tail, no PASS line" $?
run_block neg-dead-undo OPS_UNDO=1 OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$U"; sleep 1
[[ $RC -eq 0 && $(ver) == "0.10.3 0.10.4 0.12.2 0.12.3" && ! -f $H/.lcstub/net.secondbrain.ops-web.pid ]]; verdict "undo after the dead-ops-web FAIL works (the stuck process is booted out)" $?
lcdown

print -r -- "== AirClient from 0.13.2 (David's AirClient): macOS Local Network blocks the background ops-web =="
# The model of macOS here (sitecustomize in the ops-web python, a flag file for TCC): a bare command line python is never
# listed and never asked; a program started through Ops Web.app is asked once (the harness plays the user who clicks
# Allow); a blocked ssh answers exactly what macOS answers: No route to host. Terminal (this shell) is never blocked.
mkhome lnb airclient 0.12.3 0; verdict "fixture AirClient on 0.12.3 (Local Network case)" $?
TCC=$H/.lcstub
lnfresh() { mkcache "$HUBH/.local/share/ops-centre/state" "$HUBH/.config/ops-centre/hostmap.json"; }
lnclean() { HOME=$H "$LC" bootout "gui/$(id -u)/net.secondbrain.ops-web" >/dev/null 2>&1; /bin/rm -rf "$H/Library/Application Support/ops-centre/mirror"; sleep 1; }  # a mirror that never worked, like the field one
"$V/bin/python" -m pip uninstall -q -y ops-collector >/dev/null 2>&1; /bin/rm -f "$H/.local/bin/ops-collector"
print -r -- "Python.app" > "$TCC/tcc-allow"; : > "$TCC/tcc-prompts"
Z132SHA=$(/usr/bin/awk '{print $1}' "$Z132.sha256"); cp "$Z132" "$Z132.sha256" "$SAND/"
clicker() { local n=0; while (( n < 80 )); do if [[ -s $TCC/tcc-prompts ]]; then print -r -- "Ops Web" >> "$TCC/tcc-allow"; return 0; fi; sleep 1; n=$((n+1)); done; return 0 }
MBUN=$HUBH/.config/ops-centre/mirror-export
HXE=$H/Applications/Ops\ Web.app/Contents/MacOS/ops-web-launch
LNENV=(OPS_TEST_WAITS=8 OPS_TEST_WAITS_DATA=4 OPS_TEST_WAITS_LN=40 OPS_TEST_LN_STEP=1)
startair; : > "$DECOYLOG"
lnfresh
BLK=$B132 run_block lnb-132 "${CL[@]}" OPS_MIRROR_BUNDLE="$MBUN" OPS_ZIP="$SAND/${Z132:t}" OPS_TEST_HOST=airclient OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="APPROVE OPS 0.13.2 ${Z132SHA[1,8]}"
[[ $RC -eq 0 && $(ver) == "0.11.0 0.11.0 - 0.13.2" && $(last) == "ops-0.13.2: PASS on airclient"* ]]; verdict "AirClient on the real 0.13.2 block (no collector): PASS while Local Network is not blocking" $?
: > "$TCC/tcc-on"
# the 0.13.2 step above mirrored fine (Local Network was not blocking yet): stop that ops-web and drop its cache, so the 0.14.2 block meets what David had, a mirror that never worked
HOME=$H "$LC" bootout "gui/$(id -u)/net.secondbrain.ops-web" >/dev/null 2>&1; /bin/rm -rf "$H/Library/Application Support/ops-centre/mirror"; sleep 1

# 1. blocked, then the user clicks Allow for Ops Web while the block waits
: > "$LSLOG"
clicker & CLK=$!
lnfresh
run_block lnb-up "${CL[@]}" "${LNENV[@]}" OPS_MIRROR_BUNDLE="$MBUN" OPS_ZIP="$RZ" OPS_TEST_HOST=airclient OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$P"
wait $CLK
[[ $RC -eq 0 && $(last) == "$(passline airclient 8091)" && $(ver) == "0.11.2 0.11.4 - 0.14.2" ]]; verdict "AirClient 0.13.2 -> 0.14.2 with Local Network blocking: PASS after the Allow" $?
[[ $OUT == *"only if macOS Local Network blocks the background ops-web"* && $OUT == *"step: Local Network (the mirror is blocked from the background)"* && $OUT == *"this Terminal reaches AirHub with the same read-only key"* && $OUT == *"macOS Local Network privacy is blocking the background ops-web"* && $OUT == *"identity: the background program is "* && $OUT == *"identity: the LaunchAgent starts "* ]]; verdict "AirClient: the plan says what may happen; the step names the cause and the identities" $?
[[ $OUT == *"System Settings: Privacy & Security > Local Network > Ops Web: switch it on"* && $OUT == *"re-check any time:  /bin/cat ~/Library/Application\\ Support/ops-centre/mirror/mirror.json"* && $OUT == *"Ops Web.app: in ~/Applications, signature valid"* && $OUT == *"now started through Ops Web.app"* && $OUT == *"Local Network: allowed for Ops Web"* ]]; verdict "AirClient: prints the exact System Settings path and the re-check line, installs Ops Web.app, waits, then reports the Allow" $?
[[ $OUT != *"APPROVE OPS 0.14.2 LOCAL NETWORK"* ]]; verdict "AirClient: one approval covered the plan (no second phrase when the plan already named the step)" $?
LAW=$H/Library/LaunchAgents/net.secondbrain.ops-web.plist
[[ $(/usr/bin/plutil -extract ProgramArguments.0 raw "$LAW") == "$H/Applications/Ops Web.app/Contents/MacOS/ops-web-launch" && $(/usr/bin/plutil -extract AssociatedBundleIdentifiers.0 raw "$LAW") == net.secondbrain.ops-web-helper && $(/usr/bin/plutil -extract ProgramArguments.1 raw "$LAW") == "$V/bin/ops-web" ]] && /usr/bin/grep -q '<string>127.0.0.1</string>' "$LAW" && ! /usr/bin/grep -q '0.0.0.0' "$LAW" && /usr/bin/codesign --verify --deep --strict "$H/Applications/Ops Web.app" 2>/dev/null; verdict "AirClient: the LaunchAgent starts ops-web through the signed Ops Web.app (bundle id linked), still 127.0.0.1 only" $?
[[ -s $TCC/tcc-prompts && $(/usr/bin/grep -c 'Ops Web' "$TCC/tcc-prompts") -ge 1 && $(/usr/bin/grep -c 'Ops Web' "$TCC/tcc-allow") -ge 1 && $(<"$H/.local/share/ops-centre/config.before-s33.2/helper-created") == "" && ! -s $DECOYLOG ]] && /usr/bin/grep -q '"ok":true' "$H/Library/Application Support/ops-centre/mirror/mirror.json"; verdict "AirClient: the program asked as Ops Web (not as python), the mirror is ok, its own 8090 never asked" $?
mkdir -p "$SAND/sink"; print -r -- "$OUT" > "$SAND/sink/lnb-up.txt"
! /usr/bin/grep -qE 'ssh-ed25519 AAAA|PRIVATE KEY|169[.]254' "$SAND/sink/lnb-up.txt"; verdict "AirClient: the step prints no key text and no link-local address" $?
/usr/bin/grep -qxF -- "-f $H/Applications/Ops Web.app" "$LSLOG" && [[ $OUT == *"registered with Launch Services (lsregister -f)"* ]]; verdict "AirClient: Ops Web.app is registered with Launch Services after it is installed (lsregister -f)" $?

# 2. undo takes the helper app away and puts the 0.13.2 LaunchAgent back
: > "$LSLOG"
lnfresh
run_block lnb-undo OPS_UNDO=1 OPS_TEST_HOST=airclient OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$U"; sleep 1
[[ $RC -eq 0 && $(last) == "ops-0.14.2: UNDO PASS (back to ops-agent 0.11.0 and Ops.app 0.11.3 on airclient)" && $(ver) == "0.11.0 0.11.0 - 0.13.2" && ! -e $H/Applications/Ops\ Web.app && $OUT == *"Ops Web.app: unregistered from Launch Services and removed from ~/Applications"* ]] && [[ $(/usr/bin/plutil -extract ProgramArguments.0 raw "$LAW") == "$V/bin/ops-web" ]]; verdict "AirClient undo: Ops Web.app removed, the plain 0.13.2 LaunchAgent and packages are back" $?
[[ $(/usr/bin/grep -c . "$LSLOG") == 1 ]] && /usr/bin/grep -qxF -- "-u $H/Applications/Ops Web.app" "$LSLOG"; verdict "AirClient undo: Ops Web.app is unregistered from Launch Services (lsregister -u) before it is removed" $?
lcdown

# 3. blocked and nobody clicks: an actionable STOP, and the page says which switch
print -r -- "Python.app" > "$TCC/tcc-allow"; : > "$TCC/tcc-prompts"
lnfresh; lnclean
run_block lnb-nogo "${CL[@]}" OPS_TEST_WAITS=8 OPS_TEST_WAITS_DATA=4 OPS_TEST_WAITS_LN=6 OPS_TEST_LN_STEP=1 OPS_TEST_WAITS_LNRE=4 OPS_MIRROR_BUNDLE="$MBUN" OPS_ZIP="$RZ" OPS_TEST_HOST=airclient OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$P"
[[ $RC -ne 0 && $OUT != *"PASS on"* && $(last) == "STOP: the background ops-web is still blocked by macOS Local Network after 6 s and a 4 s re-check. Open System Settings > Privacy & Security > Local Network, switch on Ops Web"*"paste the wrapper again"* && $OUT == *"identity: the background program is "* ]]; verdict "AirClient, nobody allows: STOP names the switch (Ops Web) and says to paste the wrapper again, never a PASS" $?
MJL="$H/Library/Application Support/ops-centre/mirror/mirror.json"
[[ $(/usr/bin/grep -o '"error":"[^"]*"' "$MJL") == '"error":"local-network-blocked"' && $(/usr/bin/grep -o '"ok":[a-z]*' "$MJL") == '"ok":false' && -s $TCC/tcc-prompts ]]; verdict "AirClient, blocked: mirror.json says local-network-blocked (the helper app made the request macOS would prompt for)" $?
BANNER=$(/usr/bin/curl -fsS -m 5 http://127.0.0.1:8091/api/state; /usr/bin/curl -fsS -m 5 http://127.0.0.1:8091/)
[[ $BANNER == *"Local Network is off for ops-web"* && $BANNER == *"Privacy & Security"* && $BANNER == *"Privacy &amp; Security &gt; Local Network"* ]]; verdict "AirClient, blocked: the page and /api/state show the Local Network instruction naming the setting" $?

# 4. the foreground probe fails too: not Local Network, and the block says so
stopsshd
lnfresh; lnclean
run_block lnb-nohub "${CL[@]}" OPS_TEST_WAITS=8 OPS_TEST_WAITS_DATA=4 OPS_TEST_WAITS_LN=6 OPS_TEST_LN_STEP=1 OPS_TEST_WAITS_LNRE=4 OPS_MIRROR_BUNDLE="$MBUN" OPS_ZIP="$RZ" OPS_TEST_HOST=airclient OPS_TEST_SWAPUSAGE="$NOSWAP"
[[ $OUT == *"already 0.14.2 here"* && $OUT == *"this Terminal cannot reach AirHub with the mirror key either, so this is not Local Network privacy"* && $OUT != *"page data live"* && $OUT != *"switch it on"* && $OUT != *"waiting for Allow"* ]]; verdict "AirClient, AirHub unreachable from Terminal too: says it is not Local Network, no Allow wait, no PASS" $?
startsshd

# 5. re-paste after the user switched it on: a safe re-apply that restarts the LaunchAgent and reports PASS
: > "$TCC/tcc-prompts"  # fixh1
clicker & CLK=$!
lnfresh
run_block lnb-reapply "${CL[@]}" "${LNENV[@]}" OPS_MIRROR_BUNDLE="$MBUN" OPS_ZIP="$RZ" OPS_TEST_HOST=airclient OPS_TEST_SWAPUSAGE="$NOSWAP"
wait $CLK
[[ $RC -eq 0 && $OUT == *"already 0.14.2 here, nothing to install"* && $OUT == *"already runs through Ops Web.app; restarting it so macOS asks again"* && $OUT == *"Local Network: allowed for Ops Web"* && $(last) == "$(passline airclient 8091)" ]]; verdict "AirClient re-paste: no approval needed, restarts the agent, waits, PASS once Ops Web is allowed" $?
lnfresh
run_block lnb-again OPS_ZIP="$RZ" "${CL[@]}" OPS_TEST_HOST=airclient OPS_TEST_SWAPUSAGE="$NOSWAP"
[[ $RC -eq 0 && $OUT != *"step: Local Network"* && $(last) == "$(passline airclient 8091)" ]]; verdict "AirClient: once allowed, a third paste is a plain no-op PASS (no Local Network step)" $?
lnfresh
run_block lnb-undo2 OPS_UNDO=1 OPS_TEST_HOST=airclient OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$U"; sleep 1
[[ $RC -eq 0 && ! -e $H/Applications/Ops\ Web.app && $(ver) == "0.11.0 0.11.0 - 0.13.2" ]]; verdict "AirClient: undo again" $?
lcdown

# 6. a Mac that is not blocked (AlphaPro today): 0.14.2 changes nothing about how ops-web starts
/bin/rm -f "$TCC/tcc-on"; print -r -- "Python.app" > "$TCC/tcc-allow"; : > "$TCC/tcc-prompts"
run_block ok-up "${CL[@]}" OPS_MIRROR_BUNDLE="$MBUN" OPS_ZIP="$RZ" OPS_TEST_HOST=airclient OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$P"
[[ $RC -eq 0 && $(last) == "$(passline airclient 8091)" && $OUT != *"step: Local Network"* && ! -e $H/Applications/Ops\ Web.app && $(/usr/bin/plutil -extract ProgramArguments.0 raw "$LAW") == "$V/bin/ops-web" && ! -f $H/.local/share/ops-centre/config.before-s33.2/helper-created ]]; verdict "not blocked: PASS the old way (no Local Network step, no Ops Web.app, the LaunchAgent starts ops-web directly)" $?

# 7. the same Mac becomes blocked later; the re-paste asks for its own approval (the plan did not cover it)
lcdown; : > "$TCC/tcc-on"; : > "$TCC/tcc-prompts"
lnfresh; lnclean
run_block lnb-late-wrong "${CL[@]}" OPS_TEST_WAITS=8 OPS_TEST_WAITS_DATA=4 OPS_TEST_WAITS_LN=6 OPS_TEST_LN_STEP=1 OPS_TEST_WAITS_LNRE=4 OPS_ZIP="$RZ" OPS_TEST_HOST=airclient OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="nope"
[[ $RC -ne 0 && $OUT == *"To go ahead, type exactly:  APPROVE OPS 0.14.2 LOCAL NETWORK"* && $(last) == "STOP: the phrase did not match. Nothing changed." && ! -e $H/Applications/Ops\ Web.app && $(/usr/bin/plutil -extract ProgramArguments.0 raw "$LAW") == "$V/bin/ops-web" ]]; verdict "blocked later: a wrong phrase changes nothing (no helper app, the LaunchAgent unchanged)" $?
clicker & CLK=$!
lnfresh; lnclean
run_block lnb-late "${CL[@]}" "${LNENV[@]}" OPS_ZIP="$RZ" OPS_TEST_HOST=airclient OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="APPROVE OPS 0.14.2 LOCAL NETWORK"
wait $CLK
[[ $RC -eq 0 && $(last) == "$(passline airclient 8091)" && -d $H/Applications/Ops\ Web.app && $OUT == *"Local Network: allowed for Ops Web"* ]]; verdict "blocked later: its own approval phrase, then Ops Web.app, Allow, PASS" $?
lnfresh
run_block lnb-undo3 OPS_UNDO=1 OPS_TEST_HOST=airclient OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$U"; sleep 1
[[ $RC -eq 0 && ! -e $H/Applications/Ops\ Web.app && $(/usr/bin/plutil -extract ProgramArguments.0 raw "$LAW" 2>/dev/null || print -r -- none) != *"Ops Web"* ]]; verdict "blocked later: undo removes Ops Web.app" $?
# 8. David's real path: the shipped 0.13.3 first, then 0.14.2 (the helper is kept and registered, no new prompt), undo, a changed helper
print -r -- "== AirClient from the shipped 0.13.3: the helper is kept, registered, replaced only when it differs =="
cp "$Z133" "$Z133.sha256" "$SAND/"; Z133SHA=$(/usr/bin/awk '{print $1}' "$Z133.sha256")
print -r -- "Python.app" > "$TCC/tcc-allow"; : > "$TCC/tcc-prompts"; : > "$TCC/tcc-on"
lcdown; lnfresh; lnclean
clicker & CLK=$!
BLK=$B133 run_block lnb-133 "${CL[@]}" "${LNENV[@]}" OPS_MIRROR_BUNDLE="$MBUN" OPS_ZIP="$SAND/${Z133:t}" OPS_TEST_HOST=airclient OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="APPROVE OPS 0.13.3 ${Z133SHA[1,8]}"
wait $CLK
[[ $RC -eq 0 && $(last) == "ops-0.13.3: PASS on airclient"* && $(ver) == "0.11.0 0.11.1 - 0.13.3" && -d $H/Applications/Ops\ Web.app ]]; verdict "AirClient: the shipped 0.13.3 block installs the helper and PASSes after the Allow (David's state)" $?
APPFP=$(tree_fp "$H/Applications/Ops Web.app")
: > "$LSLOG"; : > "$TCC/tcc-prompts"
lnfresh
run_block lnb-134 "${CL[@]}" "${LNENV[@]}" OPS_MIRROR_BUNDLE="$MBUN" OPS_ZIP="$RZ" OPS_TEST_HOST=airclient OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$P"
[[ $RC -eq 0 && $(last) == "$(passline airclient 8091)" && $(ver) == "0.11.2 0.11.4 - 0.14.2" && $OUT != *"APPROVE OPS 0.14.2 LOCAL NETWORK"* ]]; verdict "AirClient 0.13.3 -> 0.14.2: PASS, one approval, the helper survives the upgrade" $?
[[ $OUT == *"already in ~/Applications and identical to the one in the zip, kept"* && $OUT == *"(through Ops Web.app, as before)"* && $(tree_fp "$H/Applications/Ops Web.app") == $APPFP && $APPFP == $(tree_fp "$R134/app/Ops Web.app") && $(/usr/bin/plutil -extract ProgramArguments.0 raw "$LAW") == "$HXE" && $(/usr/bin/plutil -extract AssociatedBundleIdentifiers.0 raw "$LAW") == net.secondbrain.ops-web-helper ]]; verdict "AirClient 0.13.3 -> 0.14.2: an identical Ops Web.app is kept (same identity, same cdhash) and the LaunchAgent still starts through it" $?
/usr/bin/grep -qxF -- "-f $H/Applications/Ops Web.app" "$LSLOG" && [[ ! -s $TCC/tcc-prompts ]]; verdict "AirClient 0.13.3 -> 0.14.2: the helper is registered with Launch Services and macOS is not asked again" $?
: > "$LSLOG"
lnfresh
run_block lnb-134-undo OPS_UNDO=1 OPS_TEST_HOST=airclient OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$U"; sleep 1
[[ $RC -eq 0 && $(ver) == "0.11.0 0.11.1 - 0.13.3" && $(tree_fp "$H/Applications/Ops Web.app") == $APPFP && ! -s $LSLOG && $(/usr/bin/plutil -extract ProgramArguments.0 raw "$LAW") == "$HXE" ]]; verdict "AirClient undo of 0.14.2: back on 0.13.3, the helper it did not create stays and is not unregistered" $?
print -r -- tamper > "$H/Applications/Ops Web.app/Contents/Resources/extra-file"
: > "$LSLOG"
lnfresh
run_block lnb-134-fix "${CL[@]}" "${LNENV[@]}" OPS_MIRROR_BUNDLE="$MBUN" OPS_ZIP="$RZ" OPS_TEST_HOST=airclient OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$P"
[[ $RC -eq 0 && $OUT == *"differs from the zip's"* && $(tree_fp "$H/Applications/Ops Web.app") == $APPFP && ! -e "$H/Applications/Ops Web.app/Contents/Resources/extra-file" && $(last) == "$(passline airclient 8091)" ]] && /usr/bin/grep -qxF -- "-f $H/Applications/Ops Web.app" "$LSLOG"; verdict "AirClient: a helper that differs from the zip's is replaced, then registered" $?
lnfresh
run_block lnb-134-undo2 OPS_UNDO=1 OPS_TEST_HOST=airclient OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$U"; sleep 1
BLK=$B133 run_block lnb-133-undo OPS_UNDO=1 OPS_TEST_HOST=airclient OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="APPROVE OPS 0.13.3 UNDO"; sleep 1
[[ $RC -eq 0 && $(ver) == "0.11.0 0.11.0 - 0.13.2" && ! -e $H/Applications/Ops\ Web.app ]]; verdict "AirClient: undo of 0.14.2, then undo of 0.13.3, put the 0.13.2 state back" $?
stopair
lcdown
/bin/rm -f "$TCC/tcc-on"
[[ ! -e $HUBH/Applications/Ops\ Web.app ]]; verdict "AirHub never gets Ops Web.app (it has no mirror)" $?

cat > "$SAND/tmcheck.py" <<'TMPY'
"""Harness only: drive the INSTALLED ops_collector Time Machine writer with a fake tmutil (two destinations listed)."""
import plistlib
import sys
import time

from ops_collector.tiles_extra import timemachine_status

mode = sys.argv[1]
TM = "/usr/bin/tmutil"
dests = [{"ID": "AAAA-1111", "MountPoint": "/Volumes/TM A", "Kind": "Local"},
         {"ID": "BBBB-2222", "MountPoint": "/Volumes/NAS", "Kind": "Network"}]
mounted = {"/Volumes/TM A", "/Volumes/NAS"} if mode in ("two", "old") else {"/Volumes/TM A"}
stamps = {"/Volumes/TM A": "2026-12-01-101010", "/Volumes/NAS": "2026-12-02-090000"}
seen = []


class R:
    def __init__(self, rc, out="", err=""):
        self.returncode, self.stdout, self.stderr = rc, out, err


def run(argv, **k):
    seen.append(list(argv))
    if argv == [TM, "destinationinfo", "-X"]:
        return R(0, plistlib.dumps({"Destinations": dests}).decode("utf-8"))
    if argv[:2] == [TM, "latestbackup"] and len(argv) == 4 and argv[2] == "-d" and argv[3] in stamps:
        return R(0, f"{argv[3]}/Backups.backupdb/m/{stamps[argv[3]]}\n")
    return R(1, "", "tmutil: no such destination")


now = time.time()
st = timemachine_status(now, run=run, is_mounted=lambda p: p in mounted)
flat = [a for v in seen for a in v]
assert seen[0] == [TM, "destinationinfo", "-X"], seen
assert not {"-m", "-t", "mount", "startbackup", "-a"} & set(flat), seen
if mode == "old":
    assert "AAAA-1111" in flat, seen
    print("0.13.4 asked by destination ID:", st)
    sys.exit(0)
assert "AAAA-1111" not in flat and "BBBB-2222" not in flat, seen
want = [[TM, "latestbackup", "-d", m] for m in ("/Volumes/TM A", "/Volumes/NAS") if m in mounted]
assert seen[1:] == want, seen
newest = max(time.mktime(time.strptime(stamps[m], "%Y-%m-%d-%H%M%S")) for m in mounted)
assert st is not None and st["check"] is None and abs(st["last_snapshot_age_s"] - int(now - newest)) <= 2, st
print("ok", mode, st)
TMPY
/bin/cat > "$SAND/tbroute.py" <<'PYEOF'
"""0.14.2 Thunderbolt route, checked in the installed packages (prints no address)."""
import json
import sys
import tempfile
from pathlib import Path

d = Path(tempfile.mkdtemp(dir=sys.argv[2] if len(sys.argv) > 2 else None))
if sys.argv[1] == "collector":
    from ops_collector.bridge import reported
    from ops_collector.fleetsrc import load_fleet
    from ops_collector.transport import endpoints
    (d / "real-fleet.toml").write_text('schema = "ops-real-fleet/1"\nthis = "airhub"\nread_identity = "~/.ssh/ops-read"\n'
                                       'no_thunderbolt = [["airclient", "airhub"]]\n\n[hosts.airclient]\nuser = "david"\n'
                                       'thunderbolt = "169.254.40.7"\nwifi = "airclient.local"\n')
    (d / "hostmap.json").write_text(json.dumps({"schema": "ops-hostmap/1", "machines": [
        {"name": n, "display_name": n, "lan_address": f"{n}.local", "thunderbolt_address": None, "ssh_alias": None,
         "status": "active"} for n in ("airhub", "alphapro", "airclient")]}))
    src = load_fleet(str(d / "hostmap.json"), str(d / "real-fleet.toml"), True)
    ac = next(m for m in src.machines if m["name"] == "airclient")
    assert [k for k, _ in endpoints(ac)] == ["thunderbolt", "wifi"], "endpoint order"
    st = d / "state"
    st.mkdir()
    (st / "fleet.json").write_text(json.dumps({"hosts": [
        {"id": "airclient", "sample": {"network": {"thunderbolt": {"address": "169.254.40.7", "link": "up"}}}}]}))
    assert reported(st) == {"airclient": "169.254.40.7"}, "reported"
else:
    from ops_web.mirror import SshSource
    (d / "fleet.json").write_text(json.dumps({"hosts": [
        {"id": "airhub", "sample": {"network": {"thunderbolt": {"address": "169.254.40.1", "link": "up"}}}}]}))
    calls = []

    class R:
        def __init__(self, rc, out=b"", err=b""):
            self.returncode, self.stdout, self.stderr = rc, out, err

    def runner(argv, **kw):
        if str(argv[0]).endswith("arp"):
            return R(0, "", "")
        calls.append(argv[-2])
        if argv[-2].startswith("169.254"):
            return R(255, b"", b"ssh: connect to host x port 22: Operation timed out")
        return R(0, b'{"schema":"ops-cache-export/1","files":{}}')

    t = [1000.0]
    s = SshSource({"user": "david", "lan": "airhub.local", "alias": "ops-mirror-airhub", "name": "airhub",
                   "identity": "~/.ssh/ops-mirror", "known_hosts": "~/.ssh/known_hosts"}, d, runner=runner,
                  launchd=lambda: False)
    s.clock = lambda: t[0]
    c = s.candidates()
    assert c[0] == ("thunderbolt", "169.254.40.1") and c[-1] == ("lan", "airhub.local"), "order"
    s.fetch()
    assert calls == ["169.254.40.1", "airhub.local"], "tried Thunderbolt, then Wi-Fi"
    assert s.candidates() == [("lan", "airhub.local")], "Wi-Fi only inside 60 s"
    t[0] += 61
    assert s.candidates()[0] == ("thunderbolt", "169.254.40.1"), "Thunderbolt again after 60 s"
print("thunderbolt route: ok (" + sys.argv[1] + ")")
PYEOF

# 10. The shipped 0.13.6 first, then straight to 0.14.2 (skipping 0.13.7, 0.13.8, 0.13.9, 0.13.10 and 0.13.11): ops-agent 0.11.2, ops-collector 0.13.6 (where the package is), ops-web 0.14.2 and Ops.app 0.12.0 move; ops-tui stays 0.1.16 (paused); Ops Web.app is kept byte-identical.
print -r -- "== the shipped 0.13.6 first, then 0.14.2, undo back to 0.13.6 =="
cp "$Z136" "$Z136.sha256" "$SAND/"; Z136SHA=$(/usr/bin/awk '{print $1}' "$Z136.sha256"); P136="APPROVE OPS 0.13.6 ${Z136SHA[1,8]}"
OLD136="0.11.0 0.11.1 0.13.5 0.13.6"; NEW137="0.11.2 0.11.4 0.13.8 0.14.2"
hostcode() { /usr/bin/curl -s -o /dev/null -m 3 -w '%{http_code}' -H "Host: $2" "http://127.0.0.1:$1/healthz" }
nohost() { printf 'GET /healthz HTTP/1.0\r\n\r\n' | /usr/bin/nc 127.0.0.1 $1 2>/dev/null | /usr/bin/head -1 | /usr/bin/awk '{print $2}' }
! answers 8090 && ! answers 8091; verdict "ports 8090 and 8091 are free before the 0.13.6 -> 0.14.2 runs" $?

# 10a. AirHub
mkhome h136 airhub 0.12.3 1; verdict "fixture AirHub for the 0.13.6 -> 0.14.2 path" $?
mkdir -p "$H/.local/share/sshush" "$H/.ssh"; print -r -- 'state_dir = "~/.local/share/ops-centre/state"' > "$H/.config/ops-centre/collector.toml"
print -r -- none > "$H/.lcstub/net.secondbrain.ops-collector.pid"
CACHEDIR=$H/.local/share/ops-centre/state CACHEHM=$H/.config/ops-centre/hostmap.json; mkcache "$CACHEDIR" "$CACHEHM"
BLK=$B136 run_block x-old136 OPS_ZIP="$SAND/${Z136:t}" OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TEST_SSHUSH="$FAKESSH" OPS_TYPED="$P136"
[[ $RC -eq 0 && $(last) == "ops-0.13.6: PASS on airhub"* && $(ver) == "$OLD136" && -d $V.before-s30.6 ]]; verdict "AirHub: the shipped 0.13.6 block installs 0.13.6 here (David's state, with its before-s30.6 backups)" $?
[[ $(hostcode 8090 evil.example) == 421 && $(/usr/bin/curl -s -m 3 http://127.0.0.1:8090/healthz) == *'"version": "0.13.6"'* && ! -e $H/.config/ops-centre/ops-app.json ]]; verdict "AirHub on 0.13.6: its ops-web 0.13.6 answers (Host allowlist on); no ops-app.json yet" $?
lv=$H/.config/ops-centre/ops-web-live.json; LA=$H/Library/LaunchAgents/net.secondbrain.ops-web.plist
B5LV=$(fsha "$lv"); B5LA=$(fsha "$LA"); B5TOML=$(fsha "$H/.config/ops-centre/collector.toml"); B5APP=$(tree_fp "$H/Applications/Ops.app")
B5BK=$(tree_fp "$V.before-s30.6"); B5OBK=$(tree_fp "$H/.local/share/ops-centre/Ops.app.before-s30.6")
: > "$H/.lcstub/calls"
run_block x-up137 OPS_ZIP="$RZ" OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$SW156" OPS_TEST_SSHUSH="$FAKESSH" OPS_TYPED="$P"
[[ $RC -eq 0 && $(last) == "$(passline airhub 8090)" && $(ver) == "$NEW137" && $(appv) == 0.12.2 ]] && "$V/bin/python" -m pip check >/dev/null 2>&1; verdict "AirHub 0.13.6 -> 0.14.2 (swap 1.56M, info only): PASS; ops-web 0.14.2, ops-agent 0.11.4, ops-collector 0.13.7, Ops.app 0.12.2, pip check clean" $?
[[ $OUT == *"install ops_web-0.14.2"* && $OUT == *"install ops_collector-0.13.8"* && $OUT == *"install ops_agent-0.11.4"* && $OUT == *"install ops_core-0.11.2"* && $OUT != *"install huddy_theme"* && $OUT != *"install ops_tui"* && $OUT == *"ops-web Host allowlist: 127.0.0.1 / localhost / [::1] only; a foreign Host header gets 421 (checked)"* ]]; verdict "AirHub 0.13.6 -> 0.14.2: ops-agent, ops-collector and ops-web are installed (core, huddy-theme, ops-tui are not); the Host allowlist still proved" $?
[[ $(<"$H/.config/ops-centre/ops-app.json") == '{"url": "http://127.0.0.1:8090/"}' && $OUT == *"Ops.app reads 127.0.0.1:8090 (this Mac's ops-web; ops-app.json checked)"* ]]; verdict "AirHub 0.14.2: Ops.app's port file names 8090 (this Mac's ops-web)" $?
"$V/bin/python" "$SAND/tbroute.py" collector "$SAND" > "$SAND/tb-airhub.txt" 2>&1; verdict "AirHub 0.14.2 (installed packages): a no_thunderbolt pair tries Thunderbolt first, Wi-Fi second; the bridge step uses each Mac's own reported bridge address" $?
[[ $(hostcode 8090 127.0.0.1:8090) == 200 && $(hostcode 8090 localhost:8090) == 200 && $(hostcode 8090 localhost) == 200 && $(hostcode 8090 127.0.0.1) == 200 && $(hostcode 8090 '[::1]:8090') == 200 && $(hostcode 8090 LOCALHOST:8090) == 200 ]]; verdict "AirHub 0.14.2: ops-web answers Host 127.0.0.1 / localhost / [::1], with or without :8090 (200)" $?
[[ $(hostcode 8090 evil.example) == 421 && $(hostcode 8090 evil.example:8090) == 421 && $(hostcode 8090 localhost:8091) == 421 && $(hostcode 8090 0.0.0.0:8090) == 421 && $(hostcode 8090 airhub.local:8090) == 421 && $(nohost 8090) == 421 ]]; verdict "AirHub 0.14.2: a foreign name, a LAN name, another port, 0.0.0.0 or no Host header at all gets 421 Misdirected Request" $?
[[ $(/usr/bin/curl -s -m 3 -H 'Host: evil.example' http://127.0.0.1:8090/) == '{"error":"misdirected"'* && $(/usr/bin/curl -s -m 3 -H 'Host: evil.example' http://127.0.0.1:8090/api/state) != *'"hosts"'* ]]; verdict "AirHub 0.14.2: the 421 body is a short JSON error; no page or fleet data goes to a foreign Host" $?
[[ -d $V.before-s33.2 && -d $H/.local/share/ops-centre/Ops.app.before-s33.2 && $(tree_fp "$V.before-s30.6") == $B5BK && $(tree_fp "$H/.local/share/ops-centre/Ops.app.before-s30.6") == $B5OBK ]]; verdict "AirHub 0.13.6 -> 0.14.2: new before-s33.2 backups; the 0.13.6 backups (before-s30.6) untouched" $?
[[ ! -e "$H/Applications/Ops Web.app" && $OUT != *"step: Local Network"* ]] && answers 8090 && ! answers 8091; verdict "AirHub 0.13.6 -> 0.14.2: no Ops Web.app, no Local Network step; ops-web 0.14.2 answers on 8090" $?
"$V/bin/python" "$SAND/tmcheck.py" two > "$SAND/tm-two-137.txt" 2>&1; verdict "AirHub 0.14.2: ops-collector 0.13.7 keeps the Time Machine reading (latestbackup -d <mount point> for each mounted disk, the newest wins)" $?
run_block x-rerun137 OPS_ZIP="$RZ" OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TEST_SSHUSH="$FAKESSH"
[[ $RC -eq 0 && $OUT == *"already 0.14.2 here, nothing to install"* && $(last) == "$(passline airhub 8090)" ]]; verdict "AirHub rerun of 0.14.2: no phrase, nothing reinstalled, PASS" $?
run_block x-undo137 OPS_UNDO=1 OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$U"; sleep 1
[[ $RC -eq 0 && $(last) == "ops-0.14.2: UNDO PASS (back to ops-agent 0.11.1 and Ops.app 0.11.3 on airhub)" && $(ver) == "$OLD136" && $(tree_fp "$H/Applications/Ops.app") == $B5APP && $(fsha "$H/.config/ops-centre/collector.toml") == $B5TOML && $(fsha "$lv") == $B5LV && $(fsha "$LA") == $B5LA ]]; verdict "AirHub undo of 0.14.2: back to 0.13.6 exactly (packages, Ops.app, collector.toml, live config, LaunchAgent byte-identical)" $?
[[ ! -e $V.before-s33.2 && ! -e $H/.local/share/ops-centre/Ops.app.before-s33.2 && $(tree_fp "$V.before-s30.6") == $B5BK ]] && "$V/bin/python" -m pip check >/dev/null 2>&1; verdict "AirHub undo of 0.14.2: backups consumed, the 0.13.6 backups untouched, pip check clean" $?
for i in 1 2 3 4 5 6 7 8; do answers 8090 && break; sleep 1; done; answers 8090 && [[ $(/usr/bin/curl -s -m 3 http://127.0.0.1:8090/healthz) == *'"version": "0.13.6"'* && ! -e $H/.config/ops-centre/ops-app.json ]]; verdict "AirHub after the undo: ops-web 0.13.6 answers on 8090 again and the ops-app.json it never had is gone" $?
BLK=$B136 run_block x-undo136 OPS_UNDO=1 OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="APPROVE OPS 0.13.6 UNDO"; sleep 1
[[ $RC -eq 0 && $(last) == "ops-0.13.6: UNDO PASS (back to ops-agent 0.10.4 and Ops.app 0.11.2 on airhub)" && $(ver) == "0.10.3 0.10.4 0.12.2 0.12.3" ]]; verdict "AirHub: the 0.13.6 undo still works after 0.14.2 was undone (back to 0.12.3)" $?
lcdown

# 10b. AlphaPro (has the ops-collector package, does not run it)
CACHEDIR=$HUBH/.local/share/ops-centre/state CACHEHM=$HUBH/.config/ops-centre/hostmap.json
mkhome a136 alphapro 0.12.3 0; verdict "fixture AlphaPro (ops-collector package present, not running) for the 0.13.6 -> 0.14.2 path" $?
startair; : > "$DECOYLOG"
BLK=$B136 run_block xa-old136 "${CL[@]}" OPS_MIRROR_BUNDLE="$MBUN" OPS_ZIP="$SAND/${Z136:t}" OPS_TEST_HOST=alphapro OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$P136"
[[ $RC -eq 0 && $(last) == "ops-0.13.6: PASS on alphapro"* && $(ver) == "$OLD136" ]]; verdict "AlphaPro: the shipped 0.13.6 block installs 0.13.6 here" $?
lv=$H/.config/ops-centre/ops-web-live.json; LA=$H/Library/LaunchAgents/net.secondbrain.ops-web.plist
A5LV=$(fsha "$lv"); A5LA=$(fsha "$LA"); A5APP=$(tree_fp "$H/Applications/Ops.app")
run_block xa-up137 "${CL[@]}" OPS_MIRROR_BUNDLE="$MBUN" OPS_ZIP="$RZ" OPS_TEST_HOST=alphapro OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$P"
[[ $RC -eq 0 && $(last) == "$(passline alphapro 8091)" && $(ver) == "$NEW137" && $OUT == *"install ops_web-0.14.2"* && $OUT == *"install ops_collector-0.13.8"* && $OUT == *"install ops_agent-0.11.4"* && $(<"$H/.config/ops-centre/ops-app.json") == '{"url": "http://127.0.0.1:8091/"}' && ! -e "$H/Applications/Ops Web.app" ]] && answers 8091 && [[ $(hostcode 8091 evil.example) == 421 && $(hostcode 8091 localhost:8091) == 200 && $(hostcode 8091 127.0.0.1:8090) == 421 ]]; verdict "AlphaPro 0.13.6 -> 0.14.2: PASS; ops-web 0.14.2 on 8091 refuses a foreign Host or the wrong port (421); no Ops Web.app" $?
[[ ! -s $DECOYLOG ]]; verdict "AlphaPro 0.14.2: its own 127.0.0.1:8090 was never asked (the data still comes from AirHub over ssh)" $?
run_block xa-undo137 OPS_UNDO=1 OPS_TEST_HOST=alphapro OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$U"; sleep 1
[[ $RC -eq 0 && $(last) == "ops-0.14.2: UNDO PASS (back to ops-agent 0.11.1 and Ops.app 0.11.3 on alphapro)" && $(ver) == "$OLD136" && $(fsha "$lv") == $A5LV && $(fsha "$LA") == $A5LA && $(tree_fp "$H/Applications/Ops.app") == $A5APP ]]; verdict "AlphaPro undo of 0.14.2: back to 0.13.6 exactly" $?
stopair; lcdown

# 10c. AirClient (no ops-collector) running ops-web through the 0.13.6 helper
mkhome c136 airclient 0.12.3 0; verdict "fixture AirClient (no collector) for the 0.13.6 -> 0.14.2 path" $?
"$V/bin/python" -m pip uninstall -q -y ops-collector >/dev/null 2>&1; /bin/rm -f "$H/.local/bin/ops-collector"
TCC=$H/.lcstub; print -r -- "Python.app" > "$TCC/tcc-allow"; : > "$TCC/tcc-prompts"; : > "$TCC/tcc-on"
LAW=$H/Library/LaunchAgents/net.secondbrain.ops-web.plist; HXE=$H/Applications/Ops\ Web.app/Contents/MacOS/ops-web-launch
startair; : > "$DECOYLOG"; : > "$LSLOG"
clicker & CLK=$!
lnfresh
BLK=$B136 run_block xc-old136 "${CL[@]}" "${LNENV[@]}" OPS_MIRROR_BUNDLE="$MBUN" OPS_ZIP="$SAND/${Z136:t}" OPS_TEST_HOST=airclient OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$P136"
wait $CLK
[[ $RC -eq 0 && $(last) == "ops-0.13.6: PASS on airclient"* && $(ver) == "0.11.0 0.11.1 - 0.13.6" && -d $H/Applications/Ops\ Web.app && $(/usr/bin/plutil -extract ProgramArguments.0 raw "$LAW") == "$HXE" ]]; verdict "AirClient: the shipped 0.13.6 block installs the helper and PASSes after the Allow (David's state)" $?
CAPP=$(tree_fp "$H/Applications/Ops Web.app"); CLAUNCH=$(fsha "$HXE")
: > "$LSLOG"; : > "$TCC/tcc-prompts"; lnfresh
run_block xc-up137 "${CL[@]}" "${LNENV[@]}" OPS_MIRROR_BUNDLE="$MBUN" OPS_ZIP="$RZ" OPS_TEST_HOST=airclient OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$P"
[[ $RC -eq 0 && $(last) == "$(passline airclient 8091)" && $(ver) == "0.11.2 0.11.4 - 0.14.2" && $OUT == *"install ops_web-0.14.2"* && $OUT != *"APPROVE OPS 0.14.2 LOCAL NETWORK"* ]] && [[ $(hostcode 8091 evil.example) == 421 && $(hostcode 8091 localhost:8091) == 200 ]]; verdict "AirClient 0.13.6 -> 0.14.2: PASS with one approval; ops-web 0.14.2 (started through the helper) refuses a foreign Host (421)" $?
[[ $OUT == *"already in ~/Applications and identical to the one in the zip, kept"* && $(tree_fp "$H/Applications/Ops Web.app") == $CAPP && $CAPP == $(tree_fp "$R134/app/Ops Web.app") && $(fsha "$HXE") == $CLAUNCH && $(/usr/bin/plutil -extract ProgramArguments.0 raw "$LAW") == "$HXE" && $(/usr/bin/plutil -extract AssociatedBundleIdentifiers.0 raw "$LAW") == net.secondbrain.ops-web-helper && ! -s $TCC/tcc-prompts && ! -s $DECOYLOG ]]; verdict "AirClient: the 0.13.6 helper is kept byte-identical (same as the 0.14.2 zip's), still starts ops-web, macOS is not asked again" $?
lnfresh
run_block xc-undo137 OPS_UNDO=1 OPS_TEST_HOST=airclient OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$U"; sleep 1
[[ $RC -eq 0 && $(last) == "ops-0.14.2: UNDO PASS"* && $(ver) == "0.11.0 0.11.1 - 0.13.6" && $(tree_fp "$H/Applications/Ops Web.app") == $CAPP && $(/usr/bin/plutil -extract ProgramArguments.0 raw "$LAW") == "$HXE" ]]; verdict "AirClient undo of 0.14.2: back on 0.13.6, the helper kept and still the LaunchAgent's program" $?
lnfresh
BLK=$B136 run_block xc-undo136 OPS_UNDO=1 OPS_TEST_HOST=airclient OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="APPROVE OPS 0.13.6 UNDO"; sleep 1
[[ $RC -eq 0 && $(last) == "ops-0.13.6: UNDO PASS"* && ! -e $H/Applications/Ops\ Web.app ]]; verdict "AirClient: the 0.13.6 undo still works afterwards (its helper unregistered and removed)" $?
stopair; lcdown; /bin/rm -f "$TCC/tcc-on"
[[ ! -e $HUBH/Applications/Ops\ Web.app ]]; verdict "AirHub still never gets Ops Web.app" $?


# 11. 0.13.7 additions: the Allow re-check (David's AirClient stopped right after he clicked Allow), the Thunderbolt
# route in the installed ops-web, and a TMPDIR that ends in / (David saw 'T//'). ops-tui is paused: nothing here.
print -r -- "== 0.13.7: AirClient re-checks after Allow, the mirror tries Thunderbolt first, no doubled slash =="
mkhome lnr airclient 0.12.3 0; verdict "fixture AirClient on 0.12.3 (Allow re-check case)" $?
"$V/bin/python" -m pip uninstall -q -y ops-collector >/dev/null 2>&1; /bin/rm -f "$H/.local/bin/ops-collector"
TCC=$H/.lcstub; print -r -- "Python.app" > "$TCC/tcc-allow"; : > "$TCC/tcc-prompts"
LAW=$H/Library/LaunchAgents/net.secondbrain.ops-web.plist; HXE=$H/Applications/Ops\ Web.app/Contents/MacOS/ops-web-launch
startair; : > "$DECOYLOG"; : > "$LSLOG"
lnfresh
BLK=$B132 run_block lnr-132 "${CL[@]}" OPS_MIRROR_BUNDLE="$MBUN" OPS_ZIP="$SAND/${Z132:t}" OPS_TEST_HOST=airclient OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="APPROVE OPS 0.13.2 ${Z132SHA[1,8]}"
[[ $RC -eq 0 && $(ver) == "0.11.0 0.11.0 - 0.13.2" ]]; verdict "AirClient on the real 0.13.2 block first (as David's was)" $?
: > "$TCC/tcc-on"
HOME=$H "$LC" bootout "gui/$(id -u)/net.secondbrain.ops-web" >/dev/null 2>&1; /bin/rm -rf "$H/Library/Application Support/ops-centre/mirror"; sleep 1
# the user clicks Allow 12 s after the prompt, after the block's first 6 s wait has run out (what David did)
lateclicker() { local n=0; while (( n < 80 )); do if [[ -s $TCC/tcc-prompts ]]; then sleep 12; print -r -- "Ops Web" >> "$TCC/tcc-allow"; return 0; fi; sleep 1; n=$((n+1)); done; return 0 }
TSL="${${TMPDIR:-/tmp}%/}/"
lateclicker & CLK=$!
lnfresh
TMPDIR=$TSL run_block lnr-up "${CL[@]}" OPS_TEST_WAITS=8 OPS_TEST_WAITS_DATA=4 OPS_TEST_WAITS_LN=6 OPS_TEST_LN_STEP=1 OPS_TEST_WAITS_LNRE=40 OPS_MIRROR_BUNDLE="$MBUN" OPS_ZIP="$RZ" OPS_TEST_HOST=airclient OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$P"
wait $CLK
[[ $RC -eq 0 && $(last) == "$(passline airclient 8091)" && $(ver) == "0.11.2 0.11.4 - 0.14.2" && $OUT == *"re-checking after Allow: restarting the background ops-web"* && $OUT == *"Local Network: allowed for Ops Web"* && $OUT != *"STOP:"* ]]; verdict "AirClient: Allow clicked after the first wait ran out: the block restarts ops-web, re-checks and PASSes instead of stopping" $?
/usr/bin/grep -q 'Ops Web' "$TCC/tcc-allow" && /usr/bin/grep -q '"ok":true' "$H/Library/Application Support/ops-centre/mirror/mirror.json"; verdict "AirClient after the re-check: the mirror is ok" $?
[[ $OUT != *'//ops-s332'* && $OUT != *'T//'* && $(stages) == $stages_before ]]; verdict "TMPDIR ending in / (macOS): no doubled slash anywhere and the staging folder is removed" $?
[[ $(<"$H/.config/ops-centre/ops-app.json") == '{"url": "http://127.0.0.1:8091/"}' && $OUT == *"Ops.app reads 127.0.0.1:8091 (this Mac's ops-web; ops-app.json checked)"* ]]; verdict "AirClient: Ops.app's port file names this Mac's ops-web on 8091 (it used to look at 8090 and showed OFFLINE)" $?
"$V/bin/python" "$SAND/tbroute.py" web "$SAND" > "$SAND/tb-airclient.txt" 2>&1; verdict "AirClient 0.14.2 (installed ops-web): the mirror tries AirHub's Thunderbolt address first and Wi-Fi last; after a Wi-Fi-only fetch it tries Thunderbolt again 60 s later" $?
! /usr/bin/grep -qE '169[.]254|([0-9]{1,3}[.]){3}[0-9]{1,3}' "$SAND/tb-airclient.txt" "$SAND/tb-airhub.txt"; verdict "the Thunderbolt route checks print no address" $?
lnfresh
run_block lnr-undo OPS_UNDO=1 OPS_TEST_HOST=airclient OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$U"; sleep 1
[[ $RC -eq 0 && $(last) == "ops-0.14.2: UNDO PASS"* && $(ver) == "0.11.0 0.11.0 - 0.13.2" && ! -e $H/.config/ops-centre/ops-app.json ]]; verdict "AirClient undo after the re-check: back on 0.13.2, no ops-app.json left" $?
stopair; lcdown; /bin/rm -f "$TCC/tcc-on"
[[ ! -e $HUBH/Applications/Ops\ Web.app ]]; verdict "AirHub still never gets Ops Web.app" $?

# 12. The shipped 0.13.7 first, then straight to 0.14.2 (skipping 0.13.8, 0.13.9, 0.13.10 and 0.13.11). Only ops-web moves (0.13.7 -> 0.14.2); ops-agent 0.11.2, ops-collector 0.13.6, Ops.app 0.12.0, ops-tui 0.1.16 and Ops Web.app stay as they are.
print -r -- "== the shipped 0.13.7 first, then 0.14.2 (ops-web, ops-agent and ops-collector move), undo back to 0.13.7 =="
cp "$Z137" "$Z137.sha256" "$SAND/"; Z137SHA=$(/usr/bin/awk '{print $1}' "$Z137.sha256"); P137="APPROVE OPS 0.13.7 ${Z137SHA[1,8]}"
OLD137="0.11.0 0.11.2 0.13.6 0.13.7"; NEW138="0.11.2 0.11.4 0.13.8 0.14.2"
hostcode() { /usr/bin/curl -s -o /dev/null -m 3 -w '%{http_code}' -H "Host: $2" "http://127.0.0.1:$1/healthz" }
nohost() { printf 'GET /healthz HTTP/1.0\r\n\r\n' | /usr/bin/nc 127.0.0.1 $1 2>/dev/null | /usr/bin/head -1 | /usr/bin/awk '{print $2}' }
! answers 8090 && ! answers 8091; verdict "ports 8090 and 8091 are free before the 0.13.7 -> 0.14.2 runs" $?

# 12a. AirHub
mkhome k137 airhub 0.12.3 1; verdict "fixture AirHub for the 0.13.7 -> 0.14.2 path" $?
mkdir -p "$H/.local/share/sshush" "$H/.ssh"; print -r -- 'state_dir = "~/.local/share/ops-centre/state"' > "$H/.config/ops-centre/collector.toml"
print -r -- none > "$H/.lcstub/net.secondbrain.ops-collector.pid"
CACHEDIR=$H/.local/share/ops-centre/state CACHEHM=$H/.config/ops-centre/hostmap.json; mkcache "$CACHEDIR" "$CACHEHM"
BLK=$B137 run_block y-old137 OPS_ZIP="$SAND/${Z137:t}" OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TEST_SSHUSH="$FAKESSH" OPS_TYPED="$P137"
[[ $RC -eq 0 && $(last) == "ops-0.13.7: PASS on airhub"* && $(ver) == "$OLD137" && -d $V.before-s30.7 ]]; verdict "AirHub: the shipped 0.13.7 block installs 0.13.7 here (David's state, with its before-s30.7 backups)" $?
[[ $(hostcode 8090 evil.example) == 421 && $(/usr/bin/curl -s -m 3 http://127.0.0.1:8090/healthz) == *'"version": "0.13.7"'* && $(<"$H/.config/ops-centre/ops-app.json") == '{"url": "http://127.0.0.1:8090/"}' ]]; verdict "AirHub on 0.13.7: its ops-web 0.13.7 answers (Host allowlist on); its ops-app.json names 8090" $?
lv=$H/.config/ops-centre/ops-web-live.json; LA=$H/Library/LaunchAgents/net.secondbrain.ops-web.plist
B5LV=$(fsha "$lv"); B5LA=$(fsha "$LA"); B5TOML=$(fsha "$H/.config/ops-centre/collector.toml"); B5APP=$(tree_fp "$H/Applications/Ops.app")
B5BK=$(tree_fp "$V.before-s30.7"); B5OBK=$(tree_fp "$H/.local/share/ops-centre/Ops.app.before-s30.7")
: > "$H/.lcstub/calls"
run_block y-up138 OPS_ZIP="$RZ" OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$SW156" OPS_TEST_SSHUSH="$FAKESSH" OPS_TYPED="$P"
[[ $RC -eq 0 && $(last) == "$(passline airhub 8090)" && $(ver) == "$NEW138" && $(appv) == 0.12.2 ]] && "$V/bin/python" -m pip check >/dev/null 2>&1; verdict "AirHub 0.13.7 -> 0.14.2 (swap 1.56M, info only): PASS; ops-web 0.14.2, ops-agent 0.11.4, ops-collector 0.13.7, Ops.app 0.12.2, pip check clean" $?
[[ $OUT == *"install ops_web-0.14.2"* && $OUT == *"install ops_collector-0.13.8"* && $OUT == *"install ops_agent-0.11.4"* && $OUT == *"install ops_core-0.11.2"* && $OUT != *"install huddy_theme"* && $OUT != *"install ops_tui"* && $OUT == *"ops-web Host allowlist: 127.0.0.1 / localhost / [::1] only; a foreign Host header gets 421 (checked)"* ]]; verdict "AirHub 0.13.7 -> 0.14.2: ops-agent, ops-collector and ops-web are installed (core, huddy-theme, ops-tui are not); the Host allowlist still proved" $?
[[ $(<"$H/.config/ops-centre/ops-app.json") == '{"url": "http://127.0.0.1:8090/"}' && $OUT == *"Ops.app reads 127.0.0.1:8090 (this Mac's ops-web; ops-app.json checked)"* ]]; verdict "AirHub 0.14.2: Ops.app's port file names 8090 (this Mac's ops-web)" $?
"$V/bin/python" "$SAND/tbroute.py" collector "$SAND" > "$SAND/tb-airhub-138.txt" 2>&1; verdict "AirHub 0.14.2 (installed packages): a no_thunderbolt pair tries Thunderbolt first, Wi-Fi second; the bridge step uses each Mac's own reported bridge address" $?
[[ $(hostcode 8090 127.0.0.1:8090) == 200 && $(hostcode 8090 localhost:8090) == 200 && $(hostcode 8090 localhost) == 200 && $(hostcode 8090 127.0.0.1) == 200 && $(hostcode 8090 '[::1]:8090') == 200 && $(hostcode 8090 LOCALHOST:8090) == 200 ]]; verdict "AirHub 0.14.2: ops-web answers Host 127.0.0.1 / localhost / [::1], with or without :8090 (200)" $?
[[ $(hostcode 8090 evil.example) == 421 && $(hostcode 8090 evil.example:8090) == 421 && $(hostcode 8090 localhost:8091) == 421 && $(hostcode 8090 0.0.0.0:8090) == 421 && $(hostcode 8090 airhub.local:8090) == 421 && $(nohost 8090) == 421 ]]; verdict "AirHub 0.14.2: a foreign name, a LAN name, another port, 0.0.0.0 or no Host header at all gets 421 Misdirected Request" $?
[[ $(/usr/bin/curl -s -m 3 -H 'Host: evil.example' http://127.0.0.1:8090/) == '{"error":"misdirected"'* && $(/usr/bin/curl -s -m 3 -H 'Host: evil.example' http://127.0.0.1:8090/api/state) != *'"hosts"'* ]]; verdict "AirHub 0.14.2: the 421 body is a short JSON error; no page or fleet data goes to a foreign Host" $?
[[ -d $V.before-s33.2 && -d $H/.local/share/ops-centre/Ops.app.before-s33.2 && $(tree_fp "$V.before-s30.7") == $B5BK && $(tree_fp "$H/.local/share/ops-centre/Ops.app.before-s30.7") == $B5OBK ]]; verdict "AirHub 0.13.7 -> 0.14.2: new before-s33.2 backups; the 0.13.7 backups (before-s30.7) untouched" $?
[[ ! -e "$H/Applications/Ops Web.app" && $OUT != *"step: Local Network"* ]] && answers 8090 && ! answers 8091; verdict "AirHub 0.13.7 -> 0.14.2: no Ops Web.app, no Local Network step; ops-web 0.14.2 answers on 8090" $?
CSS138=$(/usr/bin/curl -s -m 5 http://127.0.0.1:8090/static/ops.css); [[ $CSS138 == *"0.13.8: a role's full name wraps"* && $CSS138 == *"0.13.8: when the Computer actions panel"* ]] && "$V/bin/python" -c 'from ops_web.view import key_not_installed as k; assert k({"rule": "key-refused"})'; verdict "AirHub 0.14.2: the page serves the 0.14.2 stylesheet (role names wrap, the actions button row stays whole) and the key-not-installed alert is amber" $?
"$V/bin/python" "$SAND/tmcheck.py" two > "$SAND/tm-two-138b.txt" 2>&1; verdict "AirHub 0.14.2: ops-collector 0.13.7 keeps the Time Machine reading (latestbackup -d <mount point> for each mounted disk, the newest wins)" $?
run_block y-rerun138 OPS_ZIP="$RZ" OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TEST_SSHUSH="$FAKESSH"
[[ $RC -eq 0 && $OUT == *"already 0.14.2 here, nothing to install"* && $(last) == "$(passline airhub 8090)" ]]; verdict "AirHub rerun of 0.14.2: no phrase, nothing reinstalled, PASS" $?
run_block y-undo138 OPS_UNDO=1 OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$U"; sleep 1
[[ $RC -eq 0 && $(last) == "ops-0.14.2: UNDO PASS (back to ops-agent 0.11.2 and Ops.app 0.12.0 on airhub)" && $(ver) == "$OLD137" && $(tree_fp "$H/Applications/Ops.app") == $B5APP && $(fsha "$H/.config/ops-centre/collector.toml") == $B5TOML && $(fsha "$lv") == $B5LV && $(fsha "$LA") == $B5LA ]]; verdict "AirHub undo of 0.14.2: back to 0.13.7 exactly (packages, Ops.app, collector.toml, live config, LaunchAgent byte-identical)" $?
[[ ! -e $V.before-s33.2 && ! -e $H/.local/share/ops-centre/Ops.app.before-s33.2 && $(tree_fp "$V.before-s30.7") == $B5BK ]] && "$V/bin/python" -m pip check >/dev/null 2>&1; verdict "AirHub undo of 0.14.2: backups consumed, the 0.13.7 backups untouched, pip check clean" $?
for i in 1 2 3 4 5 6 7 8; do answers 8090 && break; sleep 1; done; answers 8090 && [[ $(/usr/bin/curl -s -m 3 http://127.0.0.1:8090/healthz) == *'"version": "0.13.7"'* && $(<"$H/.config/ops-centre/ops-app.json") == '{"url": "http://127.0.0.1:8090/"}' ]]; verdict "AirHub after the undo: ops-web 0.13.7 answers on 8090 again and 0.13.7's ops-app.json is back" $?
BLK=$B137 run_block y-undo137 OPS_UNDO=1 OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="APPROVE OPS 0.13.7 UNDO"; sleep 1
[[ $RC -eq 0 && $(last) == "ops-0.13.7: UNDO PASS (back to ops-agent 0.10.4 and Ops.app 0.11.2 on airhub)" && $(ver) == "0.10.3 0.10.4 0.12.2 0.12.3" ]]; verdict "AirHub: the 0.13.7 undo still works after 0.14.2 was undone (back to 0.12.3)" $?
lcdown

# 12b. AlphaPro (has the ops-collector package, does not run it)
CACHEDIR=$HUBH/.local/share/ops-centre/state CACHEHM=$HUBH/.config/ops-centre/hostmap.json
mkhome m137 alphapro 0.12.3 0; verdict "fixture AlphaPro (ops-collector package present, not running) for the 0.13.7 -> 0.14.2 path" $?
startair; : > "$DECOYLOG"
BLK=$B137 run_block ya-old137 "${CL[@]}" OPS_MIRROR_BUNDLE="$MBUN" OPS_ZIP="$SAND/${Z137:t}" OPS_TEST_HOST=alphapro OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$P137"
[[ $RC -eq 0 && $(last) == "ops-0.13.7: PASS on alphapro"* && $(ver) == "$OLD137" ]]; verdict "AlphaPro: the shipped 0.13.7 block installs 0.13.7 here" $?
lv=$H/.config/ops-centre/ops-web-live.json; LA=$H/Library/LaunchAgents/net.secondbrain.ops-web.plist
A5LV=$(fsha "$lv"); A5LA=$(fsha "$LA"); A5APP=$(tree_fp "$H/Applications/Ops.app")
run_block ya-up138 "${CL[@]}" OPS_MIRROR_BUNDLE="$MBUN" OPS_ZIP="$RZ" OPS_TEST_HOST=alphapro OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$P"
[[ $RC -eq 0 && $(last) == "$(passline alphapro 8091)" && $(ver) == "$NEW138" && $OUT == *"install ops_web-0.14.2"* && $OUT == *"install ops_collector-0.13.8"* && $OUT == *"install ops_agent-0.11.4"* && $(<"$H/.config/ops-centre/ops-app.json") == '{"url": "http://127.0.0.1:8091/"}' && ! -e "$H/Applications/Ops Web.app" ]] && answers 8091 && [[ $(hostcode 8091 evil.example) == 421 && $(hostcode 8091 localhost:8091) == 200 && $(hostcode 8091 127.0.0.1:8090) == 421 ]]; verdict "AlphaPro 0.13.7 -> 0.14.2: PASS; ops-web 0.14.2 on 8091 refuses a foreign Host or the wrong port (421); no Ops Web.app" $?
[[ ! -s $DECOYLOG ]]; verdict "AlphaPro 0.14.2: its own 127.0.0.1:8090 was never asked (the data still comes from AirHub over ssh)" $?
run_block ya-undo138 OPS_UNDO=1 OPS_TEST_HOST=alphapro OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$U"; sleep 1
[[ $RC -eq 0 && $(last) == "ops-0.14.2: UNDO PASS (back to ops-agent 0.11.2 and Ops.app 0.12.0 on alphapro)" && $(ver) == "$OLD137" && $(fsha "$lv") == $A5LV && $(fsha "$LA") == $A5LA && $(tree_fp "$H/Applications/Ops.app") == $A5APP ]]; verdict "AlphaPro undo of 0.14.2: back to 0.13.7 exactly" $?
stopair; lcdown

# 12c. AirClient (no ops-collector) running ops-web through the helper
mkhome n137 airclient 0.12.3 0; verdict "fixture AirClient (no collector) for the 0.13.7 -> 0.14.2 path" $?
"$V/bin/python" -m pip uninstall -q -y ops-collector >/dev/null 2>&1; /bin/rm -f "$H/.local/bin/ops-collector"
TCC=$H/.lcstub; print -r -- "Python.app" > "$TCC/tcc-allow"; : > "$TCC/tcc-prompts"; : > "$TCC/tcc-on"
LAW=$H/Library/LaunchAgents/net.secondbrain.ops-web.plist; HXE=$H/Applications/Ops\ Web.app/Contents/MacOS/ops-web-launch
startair; : > "$DECOYLOG"; : > "$LSLOG"
clicker & CLK=$!
lnfresh
BLK=$B137 run_block yc-old137 "${CL[@]}" "${LNENV[@]}" OPS_MIRROR_BUNDLE="$MBUN" OPS_ZIP="$SAND/${Z137:t}" OPS_TEST_HOST=airclient OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$P137"
wait $CLK
[[ $RC -eq 0 && $(last) == "ops-0.13.7: PASS on airclient"* && $(ver) == "0.11.0 0.11.2 - 0.13.7" && -d $H/Applications/Ops\ Web.app && $(/usr/bin/plutil -extract ProgramArguments.0 raw "$LAW") == "$HXE" ]]; verdict "AirClient: the shipped 0.13.7 block installs the helper and PASSes after the Allow (David's state)" $?
CAPP=$(tree_fp "$H/Applications/Ops Web.app"); CLAUNCH=$(fsha "$HXE")
: > "$LSLOG"; : > "$TCC/tcc-prompts"; lnfresh
run_block yc-up138 "${CL[@]}" "${LNENV[@]}" OPS_MIRROR_BUNDLE="$MBUN" OPS_ZIP="$RZ" OPS_TEST_HOST=airclient OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$P"
[[ $RC -eq 0 && $(last) == "$(passline airclient 8091)" && $(ver) == "0.11.2 0.11.4 - 0.14.2" && $OUT == *"install ops_web-0.14.2"* && $OUT != *"APPROVE OPS 0.14.2 LOCAL NETWORK"* ]] && [[ $(hostcode 8091 evil.example) == 421 && $(hostcode 8091 localhost:8091) == 200 ]]; verdict "AirClient 0.13.7 -> 0.14.2: PASS with one approval; ops-web 0.14.2 (started through the helper) refuses a foreign Host (421)" $?
[[ $OUT == *"already in ~/Applications and identical to the one in the zip, kept"* && $(tree_fp "$H/Applications/Ops Web.app") == $CAPP && $CAPP == $(tree_fp "$R134/app/Ops Web.app") && $(fsha "$HXE") == $CLAUNCH && $(/usr/bin/plutil -extract ProgramArguments.0 raw "$LAW") == "$HXE" && $(/usr/bin/plutil -extract AssociatedBundleIdentifiers.0 raw "$LAW") == net.secondbrain.ops-web-helper && ! -s $TCC/tcc-prompts && ! -s $DECOYLOG ]]; verdict "AirClient: the 0.13.7 helper is kept byte-identical (same as the 0.14.2 zip's), still starts ops-web, macOS is not asked again" $?
lnfresh
run_block yc-undo138 OPS_UNDO=1 OPS_TEST_HOST=airclient OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$U"; sleep 1
[[ $RC -eq 0 && $(last) == "ops-0.14.2: UNDO PASS"* && $(ver) == "0.11.0 0.11.2 - 0.13.7" && $(tree_fp "$H/Applications/Ops Web.app") == $CAPP && $(/usr/bin/plutil -extract ProgramArguments.0 raw "$LAW") == "$HXE" ]]; verdict "AirClient undo of 0.14.2: back on 0.13.7, the helper kept and still the LaunchAgent's program" $?
lnfresh
BLK=$B137 run_block yc-undo137 OPS_UNDO=1 OPS_TEST_HOST=airclient OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="APPROVE OPS 0.13.7 UNDO"; sleep 1
[[ $RC -eq 0 && $(last) == "ops-0.13.7: UNDO PASS"* && ! -e $H/Applications/Ops\ Web.app ]]; verdict "AirClient: the 0.13.7 undo still works afterwards (its helper unregistered and removed)" $?
stopair; lcdown; /bin/rm -f "$TCC/tcc-on"
[[ ! -e $HUBH/Applications/Ops\ Web.app ]]; verdict "AirHub still never gets Ops Web.app" $?

# 13. The shipped 0.13.8 first, then straight to 0.14.2 (skipping 0.13.9). Only ops-web moves (0.13.8 -> 0.14.2); ops-agent 0.11.2, ops-collector 0.13.6, Ops.app 0.12.0, ops-tui 0.1.16 and Ops Web.app stay as they are.
print -r -- "== the shipped 0.13.8 first, then 0.14.2 (ops-web, ops-agent and ops-collector move), undo back to 0.13.8 =="
cp "$Z138" "$Z138.sha256" "$SAND/"; Z138SHA=$(/usr/bin/awk '{print $1}' "$Z138.sha256"); P138="APPROVE OPS 0.13.8 ${Z138SHA[1,8]}"
OLD138="0.11.0 0.11.2 0.13.6 0.13.8"; NEW139="0.11.2 0.11.4 0.13.8 0.14.2"
hostcode() { /usr/bin/curl -s -o /dev/null -m 3 -w '%{http_code}' -H "Host: $2" "http://127.0.0.1:$1/healthz" }
nohost() { printf 'GET /healthz HTTP/1.0\r\n\r\n' | /usr/bin/nc 127.0.0.1 $1 2>/dev/null | /usr/bin/head -1 | /usr/bin/awk '{print $2}' }
! answers 8090 && ! answers 8091; verdict "ports 8090 and 8091 are free before the 0.13.8 -> 0.14.2 runs" $?

# 13a. AirHub
mkhome k138 airhub 0.12.3 1; verdict "fixture AirHub for the 0.13.8 -> 0.14.2 path" $?
mkdir -p "$H/.local/share/sshush" "$H/.ssh"; print -r -- 'state_dir = "~/.local/share/ops-centre/state"' > "$H/.config/ops-centre/collector.toml"
print -r -- none > "$H/.lcstub/net.secondbrain.ops-collector.pid"
CACHEDIR=$H/.local/share/ops-centre/state CACHEHM=$H/.config/ops-centre/hostmap.json; mkcache "$CACHEDIR" "$CACHEHM"
BLK=$B138 run_block z-old138 OPS_ZIP="$SAND/${Z138:t}" OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TEST_SSHUSH="$FAKESSH" OPS_TYPED="$P138"
[[ $RC -eq 0 && $(last) == "ops-0.13.8: PASS on airhub"* && $(ver) == "$OLD138" && -d $V.before-s30.8 ]]; verdict "AirHub: the shipped 0.13.8 block installs 0.13.8 here (David's state, with its before-s30.8 backups)" $?
[[ $(hostcode 8090 evil.example) == 421 && $(/usr/bin/curl -s -m 3 http://127.0.0.1:8090/healthz) == *'"version": "0.13.8"'* && $(<"$H/.config/ops-centre/ops-app.json") == '{"url": "http://127.0.0.1:8090/"}' ]]; verdict "AirHub on 0.13.8: its ops-web 0.13.8 answers (Host allowlist on); its ops-app.json names 8090" $?
lv=$H/.config/ops-centre/ops-web-live.json; LA=$H/Library/LaunchAgents/net.secondbrain.ops-web.plist
B5LV=$(fsha "$lv"); B5LA=$(fsha "$LA"); B5TOML=$(fsha "$H/.config/ops-centre/collector.toml"); B5APP=$(tree_fp "$H/Applications/Ops.app")
B5BK=$(tree_fp "$V.before-s30.8"); B5OBK=$(tree_fp "$H/.local/share/ops-centre/Ops.app.before-s30.8")
: > "$H/.lcstub/calls"
run_block z-up139 OPS_ZIP="$RZ" OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$SW156" OPS_TEST_SSHUSH="$FAKESSH" OPS_TYPED="$P"
[[ $RC -eq 0 && $(last) == "$(passline airhub 8090)" && $(ver) == "$NEW139" && $(appv) == 0.12.2 ]] && "$V/bin/python" -m pip check >/dev/null 2>&1; verdict "AirHub 0.13.8 -> 0.14.2 (swap 1.56M, info only): PASS; ops-web 0.14.2, ops-agent 0.11.4, ops-collector 0.13.7, Ops.app 0.12.2, pip check clean" $?
[[ $OUT == *"install ops_web-0.14.2"* && $OUT == *"install ops_collector-0.13.8"* && $OUT == *"install ops_agent-0.11.4"* && $OUT == *"install ops_core-0.11.2"* && $OUT != *"install huddy_theme"* && $OUT != *"install ops_tui"* && $OUT == *"ops-web Host allowlist: 127.0.0.1 / localhost / [::1] only; a foreign Host header gets 421 (checked)"* ]]; verdict "AirHub 0.13.8 -> 0.14.2: ops-agent, ops-collector and ops-web are installed (core, huddy-theme, ops-tui are not); the Host allowlist still proved" $?
[[ $(<"$H/.config/ops-centre/ops-app.json") == '{"url": "http://127.0.0.1:8090/"}' && $OUT == *"Ops.app reads 127.0.0.1:8090 (this Mac's ops-web; ops-app.json checked)"* ]]; verdict "AirHub 0.14.2: Ops.app's port file names 8090 (this Mac's ops-web)" $?
"$V/bin/python" "$SAND/tbroute.py" collector "$SAND" > "$SAND/tb-airhub-139.txt" 2>&1; verdict "AirHub 0.14.2 (installed packages): a no_thunderbolt pair tries Thunderbolt first, Wi-Fi second; the bridge step uses each Mac's own reported bridge address" $?
[[ $(hostcode 8090 127.0.0.1:8090) == 200 && $(hostcode 8090 localhost:8090) == 200 && $(hostcode 8090 localhost) == 200 && $(hostcode 8090 127.0.0.1) == 200 && $(hostcode 8090 '[::1]:8090') == 200 && $(hostcode 8090 LOCALHOST:8090) == 200 ]]; verdict "AirHub 0.14.2: ops-web answers Host 127.0.0.1 / localhost / [::1], with or without :8090 (200)" $?
[[ $(hostcode 8090 evil.example) == 421 && $(hostcode 8090 evil.example:8090) == 421 && $(hostcode 8090 localhost:8091) == 421 && $(hostcode 8090 0.0.0.0:8090) == 421 && $(hostcode 8090 airhub.local:8090) == 421 && $(nohost 8090) == 421 ]]; verdict "AirHub 0.14.2: a foreign name, a LAN name, another port, 0.0.0.0 or no Host header at all gets 421 Misdirected Request" $?
[[ $(/usr/bin/curl -s -m 3 -H 'Host: evil.example' http://127.0.0.1:8090/) == '{"error":"misdirected"'* && $(/usr/bin/curl -s -m 3 -H 'Host: evil.example' http://127.0.0.1:8090/api/state) != *'"hosts"'* ]]; verdict "AirHub 0.14.2: the 421 body is a short JSON error; no page or fleet data goes to a foreign Host" $?
[[ -d $V.before-s33.2 && -d $H/.local/share/ops-centre/Ops.app.before-s33.2 && $(tree_fp "$V.before-s30.8") == $B5BK && $(tree_fp "$H/.local/share/ops-centre/Ops.app.before-s30.8") == $B5OBK ]]; verdict "AirHub 0.13.8 -> 0.14.2: new before-s33.2 backups; the 0.13.8 backups (before-s30.8) untouched" $?
[[ ! -e "$H/Applications/Ops Web.app" && $OUT != *"step: Local Network"* ]] && answers 8090 && ! answers 8091; verdict "AirHub 0.13.8 -> 0.14.2: no Ops Web.app, no Local Network step; ops-web 0.14.2 answers on 8090" $?
CSS139=$(/usr/bin/curl -s -m 5 http://127.0.0.1:8090/static/ops.css); [[ $CSS139 == *"0.13.9: windows 800 px tall or less"* && $CSS139 == *"@media (max-width: 1599px) and (max-height: 800px)"* && $CSS139 == *"0.13.9: host and path labels"* && $CSS139 == *"0.13.8: when the Computer actions panel"* ]] && "$V/bin/python" -c 'from ops_web.render import breakable as b; assert b("tb.host-a.example.test") == "tb.<wbr>host-a.<wbr>example.<wbr>test"'; verdict "AirHub 0.14.2: the page serves the 0.14.2 stylesheet (the actions panel flows after the cards at 800 px tall or less, still pinned above that; host and path labels wrap at dots, slashes and spaces)" $?
"$V/bin/python" "$SAND/tmcheck.py" two > "$SAND/tm-two-139b.txt" 2>&1; verdict "AirHub 0.14.2: ops-collector 0.13.7 keeps the Time Machine reading (latestbackup -d <mount point> for each mounted disk, the newest wins)" $?
run_block z-rerun139 OPS_ZIP="$RZ" OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TEST_SSHUSH="$FAKESSH"
[[ $RC -eq 0 && $OUT == *"already 0.14.2 here, nothing to install"* && $(last) == "$(passline airhub 8090)" ]]; verdict "AirHub rerun of 0.14.2: no phrase, nothing reinstalled, PASS" $?
run_block z-undo139 OPS_UNDO=1 OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$U"; sleep 1
[[ $RC -eq 0 && $(last) == "ops-0.14.2: UNDO PASS (back to ops-agent 0.11.2 and Ops.app 0.12.0 on airhub)" && $(ver) == "$OLD138" && $(tree_fp "$H/Applications/Ops.app") == $B5APP && $(fsha "$H/.config/ops-centre/collector.toml") == $B5TOML && $(fsha "$lv") == $B5LV && $(fsha "$LA") == $B5LA ]]; verdict "AirHub undo of 0.14.2: back to 0.13.8 exactly (packages, Ops.app, collector.toml, live config, LaunchAgent byte-identical)" $?
[[ ! -e $V.before-s33.2 && ! -e $H/.local/share/ops-centre/Ops.app.before-s33.2 && $(tree_fp "$V.before-s30.8") == $B5BK ]] && "$V/bin/python" -m pip check >/dev/null 2>&1; verdict "AirHub undo of 0.14.2: backups consumed, the 0.13.8 backups untouched, pip check clean" $?
for i in 1 2 3 4 5 6 7 8; do answers 8090 && break; sleep 1; done; answers 8090 && [[ $(/usr/bin/curl -s -m 3 http://127.0.0.1:8090/healthz) == *'"version": "0.13.8"'* && $(<"$H/.config/ops-centre/ops-app.json") == '{"url": "http://127.0.0.1:8090/"}' ]]; verdict "AirHub after the undo: ops-web 0.13.8 answers on 8090 again and 0.13.8's ops-app.json is back" $?
BLK=$B138 run_block z-undo138 OPS_UNDO=1 OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="APPROVE OPS 0.13.8 UNDO"; sleep 1
[[ $RC -eq 0 && $(last) == "ops-0.13.8: UNDO PASS (back to ops-agent 0.10.4 and Ops.app 0.11.2 on airhub)" && $(ver) == "0.10.3 0.10.4 0.12.2 0.12.3" ]]; verdict "AirHub: the 0.13.8 undo still works after 0.14.2 was undone (back to 0.12.3)" $?
lcdown

# 13b. AlphaPro (has the ops-collector package, does not run it)
CACHEDIR=$HUBH/.local/share/ops-centre/state CACHEHM=$HUBH/.config/ops-centre/hostmap.json
mkhome m138 alphapro 0.12.3 0; verdict "fixture AlphaPro (ops-collector package present, not running) for the 0.13.8 -> 0.14.2 path" $?
startair; : > "$DECOYLOG"
BLK=$B138 run_block za-old138 "${CL[@]}" OPS_MIRROR_BUNDLE="$MBUN" OPS_ZIP="$SAND/${Z138:t}" OPS_TEST_HOST=alphapro OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$P138"
[[ $RC -eq 0 && $(last) == "ops-0.13.8: PASS on alphapro"* && $(ver) == "$OLD138" ]]; verdict "AlphaPro: the shipped 0.13.8 block installs 0.13.8 here" $?
lv=$H/.config/ops-centre/ops-web-live.json; LA=$H/Library/LaunchAgents/net.secondbrain.ops-web.plist
A5LV=$(fsha "$lv"); A5LA=$(fsha "$LA"); A5APP=$(tree_fp "$H/Applications/Ops.app")
run_block za-up139 "${CL[@]}" OPS_MIRROR_BUNDLE="$MBUN" OPS_ZIP="$RZ" OPS_TEST_HOST=alphapro OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$P"
[[ $RC -eq 0 && $(last) == "$(passline alphapro 8091)" && $(ver) == "$NEW139" && $OUT == *"install ops_web-0.14.2"* && $OUT == *"install ops_collector-0.13.8"* && $OUT == *"install ops_agent-0.11.4"* && $(<"$H/.config/ops-centre/ops-app.json") == '{"url": "http://127.0.0.1:8091/"}' && ! -e "$H/Applications/Ops Web.app" ]] && answers 8091 && [[ $(hostcode 8091 evil.example) == 421 && $(hostcode 8091 localhost:8091) == 200 && $(hostcode 8091 127.0.0.1:8090) == 421 ]]; verdict "AlphaPro 0.13.8 -> 0.14.2: PASS; ops-web 0.14.2 on 8091 refuses a foreign Host or the wrong port (421); no Ops Web.app" $?
[[ ! -s $DECOYLOG ]]; verdict "AlphaPro 0.14.2: its own 127.0.0.1:8090 was never asked (the data still comes from AirHub over ssh)" $?
run_block za-undo139 OPS_UNDO=1 OPS_TEST_HOST=alphapro OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$U"; sleep 1
[[ $RC -eq 0 && $(last) == "ops-0.14.2: UNDO PASS (back to ops-agent 0.11.2 and Ops.app 0.12.0 on alphapro)" && $(ver) == "$OLD138" && $(fsha "$lv") == $A5LV && $(fsha "$LA") == $A5LA && $(tree_fp "$H/Applications/Ops.app") == $A5APP ]]; verdict "AlphaPro undo of 0.14.2: back to 0.13.8 exactly" $?
stopair; lcdown

# 13c. AirClient (no ops-collector) running ops-web through the helper
mkhome n138 airclient 0.12.3 0; verdict "fixture AirClient (no collector) for the 0.13.8 -> 0.14.2 path" $?
"$V/bin/python" -m pip uninstall -q -y ops-collector >/dev/null 2>&1; /bin/rm -f "$H/.local/bin/ops-collector"
TCC=$H/.lcstub; print -r -- "Python.app" > "$TCC/tcc-allow"; : > "$TCC/tcc-prompts"; : > "$TCC/tcc-on"
LAW=$H/Library/LaunchAgents/net.secondbrain.ops-web.plist; HXE=$H/Applications/Ops\ Web.app/Contents/MacOS/ops-web-launch
startair; : > "$DECOYLOG"; : > "$LSLOG"
clicker & CLK=$!
lnfresh
BLK=$B138 run_block zc-old138 "${CL[@]}" "${LNENV[@]}" OPS_MIRROR_BUNDLE="$MBUN" OPS_ZIP="$SAND/${Z138:t}" OPS_TEST_HOST=airclient OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$P138"
wait $CLK
[[ $RC -eq 0 && $(last) == "ops-0.13.8: PASS on airclient"* && $(ver) == "0.11.0 0.11.2 - 0.13.8" && -d $H/Applications/Ops\ Web.app && $(/usr/bin/plutil -extract ProgramArguments.0 raw "$LAW") == "$HXE" ]]; verdict "AirClient: the shipped 0.13.8 block installs the helper and PASSes after the Allow (David's state)" $?
CAPP=$(tree_fp "$H/Applications/Ops Web.app"); CLAUNCH=$(fsha "$HXE")
: > "$LSLOG"; : > "$TCC/tcc-prompts"; lnfresh
run_block zc-up139 "${CL[@]}" "${LNENV[@]}" OPS_MIRROR_BUNDLE="$MBUN" OPS_ZIP="$RZ" OPS_TEST_HOST=airclient OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$P"
[[ $RC -eq 0 && $(last) == "$(passline airclient 8091)" && $(ver) == "0.11.2 0.11.4 - 0.14.2" && $OUT == *"install ops_web-0.14.2"* && $OUT != *"APPROVE OPS 0.14.2 LOCAL NETWORK"* ]] && [[ $(hostcode 8091 evil.example) == 421 && $(hostcode 8091 localhost:8091) == 200 ]]; verdict "AirClient 0.13.8 -> 0.14.2: PASS with one approval; ops-web 0.14.2 (started through the helper) refuses a foreign Host (421)" $?
[[ $OUT == *"already in ~/Applications and identical to the one in the zip, kept"* && $(tree_fp "$H/Applications/Ops Web.app") == $CAPP && $CAPP == $(tree_fp "$R134/app/Ops Web.app") && $(fsha "$HXE") == $CLAUNCH && $(/usr/bin/plutil -extract ProgramArguments.0 raw "$LAW") == "$HXE" && $(/usr/bin/plutil -extract AssociatedBundleIdentifiers.0 raw "$LAW") == net.secondbrain.ops-web-helper && ! -s $TCC/tcc-prompts && ! -s $DECOYLOG ]]; verdict "AirClient: the 0.13.8 helper is kept byte-identical (same as the 0.14.2 zip's), still starts ops-web, macOS is not asked again" $?
lnfresh
run_block zc-undo139 OPS_UNDO=1 OPS_TEST_HOST=airclient OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$U"; sleep 1
[[ $RC -eq 0 && $(last) == "ops-0.14.2: UNDO PASS"* && $(ver) == "0.11.0 0.11.2 - 0.13.8" && $(tree_fp "$H/Applications/Ops Web.app") == $CAPP && $(/usr/bin/plutil -extract ProgramArguments.0 raw "$LAW") == "$HXE" ]]; verdict "AirClient undo of 0.14.2: back on 0.13.8, the helper kept and still the LaunchAgent's program" $?
lnfresh
BLK=$B138 run_block zc-undo138 OPS_UNDO=1 OPS_TEST_HOST=airclient OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="APPROVE OPS 0.13.8 UNDO"; sleep 1
[[ $RC -eq 0 && $(last) == "ops-0.13.8: UNDO PASS"* && ! -e $H/Applications/Ops\ Web.app ]]; verdict "AirClient: the 0.13.8 undo still works afterwards (its helper unregistered and removed)" $?
stopair; lcdown; /bin/rm -f "$TCC/tcc-on"
[[ ! -e $HUBH/Applications/Ops\ Web.app ]]; verdict "AirHub still never gets Ops Web.app" $?

# 14. The shipped 0.13.9 first, then straight to 0.14.2 (skipping 0.13.10 and 0.13.11). Only ops-web moves (0.13.9 -> 0.14.2); ops-agent 0.11.2, ops-collector 0.13.6, Ops.app 0.12.0, ops-tui 0.1.16 and Ops Web.app stay as they are.
print -r -- "== the shipped 0.13.9 first, then 0.14.2 (ops-web, ops-agent and ops-collector move), undo back to 0.13.9 =="
cp "$Z139" "$Z139.sha256" "$SAND/"; Z139SHA=$(/usr/bin/awk '{print $1}' "$Z139.sha256"); P139="APPROVE OPS 0.13.9 ${Z139SHA[1,8]}"
OLD139="0.11.0 0.11.2 0.13.6 0.13.9"; NEW1310="0.11.2 0.11.4 0.13.8 0.14.2"
hostcode() { /usr/bin/curl -s -o /dev/null -m 3 -w '%{http_code}' -H "Host: $2" "http://127.0.0.1:$1/healthz" }
nohost() { printf 'GET /healthz HTTP/1.0\r\n\r\n' | /usr/bin/nc 127.0.0.1 $1 2>/dev/null | /usr/bin/head -1 | /usr/bin/awk '{print $2}' }
! answers 8090 && ! answers 8091; verdict "ports 8090 and 8091 are free before the 0.13.9 -> 0.14.2 runs" $?

# 14a. AirHub
mkhome k139 airhub 0.12.3 1; verdict "fixture AirHub for the 0.13.9 -> 0.14.2 path" $?
mkdir -p "$H/.local/share/sshush" "$H/.ssh"; print -r -- 'state_dir = "~/.local/share/ops-centre/state"' > "$H/.config/ops-centre/collector.toml"
print -r -- none > "$H/.lcstub/net.secondbrain.ops-collector.pid"
CACHEDIR=$H/.local/share/ops-centre/state CACHEHM=$H/.config/ops-centre/hostmap.json; mkcache "$CACHEDIR" "$CACHEHM"
BLK=$B139 run_block w-old139 OPS_ZIP="$SAND/${Z139:t}" OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TEST_SSHUSH="$FAKESSH" OPS_TYPED="$P139"
[[ $RC -eq 0 && $(last) == "ops-0.13.9: PASS on airhub"* && $(ver) == "$OLD139" && -d $V.before-s30.9 ]]; verdict "AirHub: the shipped 0.13.9 block installs 0.13.9 here (David's state, with its before-s30.9 backups)" $?
[[ $(hostcode 8090 evil.example) == 421 && $(/usr/bin/curl -s -m 3 http://127.0.0.1:8090/healthz) == *'"version": "0.13.9"'* && $(<"$H/.config/ops-centre/ops-app.json") == '{"url": "http://127.0.0.1:8090/"}' ]]; verdict "AirHub on 0.13.9: its ops-web 0.13.9 answers (Host allowlist on); its ops-app.json names 8090" $?
lv=$H/.config/ops-centre/ops-web-live.json; LA=$H/Library/LaunchAgents/net.secondbrain.ops-web.plist
B5LV=$(fsha "$lv"); B5LA=$(fsha "$LA"); B5TOML=$(fsha "$H/.config/ops-centre/collector.toml"); B5APP=$(tree_fp "$H/Applications/Ops.app")
B5BK=$(tree_fp "$V.before-s30.9"); B5OBK=$(tree_fp "$H/.local/share/ops-centre/Ops.app.before-s30.9")
: > "$H/.lcstub/calls"
run_block w-up1310 OPS_ZIP="$RZ" OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$SW156" OPS_TEST_SSHUSH="$FAKESSH" OPS_TYPED="$P"
[[ $RC -eq 0 && $(last) == "$(passline airhub 8090)" && $(ver) == "$NEW1310" && $(appv) == 0.12.2 ]] && "$V/bin/python" -m pip check >/dev/null 2>&1; verdict "AirHub 0.13.9 -> 0.14.2 (swap 1.56M, info only): PASS; ops-web 0.14.2, ops-agent 0.11.4, ops-collector 0.13.7, Ops.app 0.12.2, pip check clean" $?
[[ $OUT == *"install ops_web-0.14.2"* && $OUT == *"install ops_collector-0.13.8"* && $OUT == *"install ops_agent-0.11.4"* && $OUT == *"install ops_core-0.11.2"* && $OUT != *"install huddy_theme"* && $OUT != *"install ops_tui"* && $OUT == *"ops-web Host allowlist: 127.0.0.1 / localhost / [::1] only; a foreign Host header gets 421 (checked)"* ]]; verdict "AirHub 0.13.9 -> 0.14.2: ops-agent, ops-collector and ops-web are installed (core, huddy-theme, ops-tui are not); the Host allowlist still proved" $?
[[ $(<"$H/.config/ops-centre/ops-app.json") == '{"url": "http://127.0.0.1:8090/"}' && $OUT == *"Ops.app reads 127.0.0.1:8090 (this Mac's ops-web; ops-app.json checked)"* ]]; verdict "AirHub 0.14.2: Ops.app's port file names 8090 (this Mac's ops-web)" $?
"$V/bin/python" "$SAND/tbroute.py" collector "$SAND" > "$SAND/tb-airhub-1310.txt" 2>&1; verdict "AirHub 0.14.2 (installed packages): a no_thunderbolt pair tries Thunderbolt first, Wi-Fi second; the bridge step uses each Mac's own reported bridge address" $?
[[ $(hostcode 8090 127.0.0.1:8090) == 200 && $(hostcode 8090 localhost:8090) == 200 && $(hostcode 8090 localhost) == 200 && $(hostcode 8090 127.0.0.1) == 200 && $(hostcode 8090 '[::1]:8090') == 200 && $(hostcode 8090 LOCALHOST:8090) == 200 ]]; verdict "AirHub 0.14.2: ops-web answers Host 127.0.0.1 / localhost / [::1], with or without :8090 (200)" $?
[[ $(hostcode 8090 evil.example) == 421 && $(hostcode 8090 evil.example:8090) == 421 && $(hostcode 8090 localhost:8091) == 421 && $(hostcode 8090 0.0.0.0:8090) == 421 && $(hostcode 8090 airhub.local:8090) == 421 && $(nohost 8090) == 421 ]]; verdict "AirHub 0.14.2: a foreign name, a LAN name, another port, 0.0.0.0 or no Host header at all gets 421 Misdirected Request" $?
[[ $(/usr/bin/curl -s -m 3 -H 'Host: evil.example' http://127.0.0.1:8090/) == '{"error":"misdirected"'* && $(/usr/bin/curl -s -m 3 -H 'Host: evil.example' http://127.0.0.1:8090/api/state) != *'"hosts"'* ]]; verdict "AirHub 0.14.2: the 421 body is a short JSON error; no page or fleet data goes to a foreign Host" $?
[[ -d $V.before-s33.2 && -d $H/.local/share/ops-centre/Ops.app.before-s33.2 && $(tree_fp "$V.before-s30.9") == $B5BK && $(tree_fp "$H/.local/share/ops-centre/Ops.app.before-s30.9") == $B5OBK ]]; verdict "AirHub 0.13.9 -> 0.14.2: new before-s33.2 backups; the 0.13.9 backups (before-s30.9) untouched" $?
[[ ! -e "$H/Applications/Ops Web.app" && $OUT != *"step: Local Network"* ]] && answers 8090 && ! answers 8091; verdict "AirHub 0.13.9 -> 0.14.2: no Ops Web.app, no Local Network step; ops-web 0.14.2 answers on 8090" $?
CSS1310=$(/usr/bin/curl -s -m 5 http://127.0.0.1:8090/static/ops.css); JS1310=$(/usr/bin/curl -s -m 5 http://127.0.0.1:8090/static/ops.js); [[ $CSS1310 == *"0.13.10: the Computer actions panel never covers card content"* && $CSS1310 == *".fleet > .actions.pin {"* && $CSS1310 == *"0.13.9: host and path labels"* && $JS1310 == *"classList.toggle('pin', pin)"* ]] && "$V/bin/python" -c 'from ops_web.render import breakable as b; assert b("tb.host-a.example.test") == "tb.<wbr>host-a.<wbr>example.<wbr>test"'; verdict "AirHub 0.14.2: the page serves the 0.14.2 stylesheet and script (the actions panel is pinned only while it fits below the cards) and keeps the 0.13.9 label wrapping" $?
"$V/bin/python" "$SAND/tmcheck.py" two > "$SAND/tm-two-1310b.txt" 2>&1; verdict "AirHub 0.14.2: ops-collector 0.13.7 keeps the Time Machine reading (latestbackup -d <mount point> for each mounted disk, the newest wins)" $?
run_block w-rerun1310 OPS_ZIP="$RZ" OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TEST_SSHUSH="$FAKESSH"
[[ $RC -eq 0 && $OUT == *"already 0.14.2 here, nothing to install"* && $(last) == "$(passline airhub 8090)" ]]; verdict "AirHub rerun of 0.14.2: no phrase, nothing reinstalled, PASS" $?
run_block w-undo1310 OPS_UNDO=1 OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$U"; sleep 1
[[ $RC -eq 0 && $(last) == "ops-0.14.2: UNDO PASS (back to ops-agent 0.11.2 and Ops.app 0.12.0 on airhub)" && $(ver) == "$OLD139" && $(tree_fp "$H/Applications/Ops.app") == $B5APP && $(fsha "$H/.config/ops-centre/collector.toml") == $B5TOML && $(fsha "$lv") == $B5LV && $(fsha "$LA") == $B5LA ]]; verdict "AirHub undo of 0.14.2: back to 0.13.9 exactly (packages, Ops.app, collector.toml, live config, LaunchAgent byte-identical)" $?
[[ ! -e $V.before-s33.2 && ! -e $H/.local/share/ops-centre/Ops.app.before-s33.2 && $(tree_fp "$V.before-s30.9") == $B5BK ]] && "$V/bin/python" -m pip check >/dev/null 2>&1; verdict "AirHub undo of 0.14.2: backups consumed, the 0.13.9 backups untouched, pip check clean" $?
for i in 1 2 3 4 5 6 7 8; do answers 8090 && break; sleep 1; done; answers 8090 && [[ $(/usr/bin/curl -s -m 3 http://127.0.0.1:8090/healthz) == *'"version": "0.13.9"'* && $(<"$H/.config/ops-centre/ops-app.json") == '{"url": "http://127.0.0.1:8090/"}' ]]; verdict "AirHub after the undo: ops-web 0.13.9 answers on 8090 again and 0.13.9's ops-app.json is back" $?
BLK=$B139 run_block w-undo139 OPS_UNDO=1 OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="APPROVE OPS 0.13.9 UNDO"; sleep 1
[[ $RC -eq 0 && $(last) == "ops-0.13.9: UNDO PASS (back to ops-agent 0.10.4 and Ops.app 0.11.2 on airhub)" && $(ver) == "0.10.3 0.10.4 0.12.2 0.12.3" ]]; verdict "AirHub: the 0.13.9 undo still works after 0.14.2 was undone (back to 0.12.3)" $?
lcdown

# 14b. AlphaPro (has the ops-collector package, does not run it)
CACHEDIR=$HUBH/.local/share/ops-centre/state CACHEHM=$HUBH/.config/ops-centre/hostmap.json
mkhome m139 alphapro 0.12.3 0; verdict "fixture AlphaPro (ops-collector package present, not running) for the 0.13.9 -> 0.14.2 path" $?
startair; : > "$DECOYLOG"
BLK=$B139 run_block wa-old139 "${CL[@]}" OPS_MIRROR_BUNDLE="$MBUN" OPS_ZIP="$SAND/${Z139:t}" OPS_TEST_HOST=alphapro OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$P139"
[[ $RC -eq 0 && $(last) == "ops-0.13.9: PASS on alphapro"* && $(ver) == "$OLD139" ]]; verdict "AlphaPro: the shipped 0.13.9 block installs 0.13.9 here" $?
lv=$H/.config/ops-centre/ops-web-live.json; LA=$H/Library/LaunchAgents/net.secondbrain.ops-web.plist
A5LV=$(fsha "$lv"); A5LA=$(fsha "$LA"); A5APP=$(tree_fp "$H/Applications/Ops.app")
run_block wa-up1310 "${CL[@]}" OPS_MIRROR_BUNDLE="$MBUN" OPS_ZIP="$RZ" OPS_TEST_HOST=alphapro OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$P"
[[ $RC -eq 0 && $(last) == "$(passline alphapro 8091)" && $(ver) == "$NEW1310" && $OUT == *"install ops_web-0.14.2"* && $OUT == *"install ops_collector-0.13.8"* && $OUT == *"install ops_agent-0.11.4"* && $(<"$H/.config/ops-centre/ops-app.json") == '{"url": "http://127.0.0.1:8091/"}' && ! -e "$H/Applications/Ops Web.app" ]] && answers 8091 && [[ $(hostcode 8091 evil.example) == 421 && $(hostcode 8091 localhost:8091) == 200 && $(hostcode 8091 127.0.0.1:8090) == 421 ]]; verdict "AlphaPro 0.13.9 -> 0.14.2: PASS; ops-web 0.14.2 on 8091 refuses a foreign Host or the wrong port (421); no Ops Web.app" $?
[[ ! -s $DECOYLOG ]]; verdict "AlphaPro 0.14.2: its own 127.0.0.1:8090 was never asked (the data still comes from AirHub over ssh)" $?
run_block wa-undo1310 OPS_UNDO=1 OPS_TEST_HOST=alphapro OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$U"; sleep 1
[[ $RC -eq 0 && $(last) == "ops-0.14.2: UNDO PASS (back to ops-agent 0.11.2 and Ops.app 0.12.0 on alphapro)" && $(ver) == "$OLD139" && $(fsha "$lv") == $A5LV && $(fsha "$LA") == $A5LA && $(tree_fp "$H/Applications/Ops.app") == $A5APP ]]; verdict "AlphaPro undo of 0.14.2: back to 0.13.9 exactly" $?
stopair; lcdown

# 14c. AirClient (no ops-collector) running ops-web through the helper
mkhome n139 airclient 0.12.3 0; verdict "fixture AirClient (no collector) for the 0.13.9 -> 0.14.2 path" $?
"$V/bin/python" -m pip uninstall -q -y ops-collector >/dev/null 2>&1; /bin/rm -f "$H/.local/bin/ops-collector"
TCC=$H/.lcstub; print -r -- "Python.app" > "$TCC/tcc-allow"; : > "$TCC/tcc-prompts"; : > "$TCC/tcc-on"
LAW=$H/Library/LaunchAgents/net.secondbrain.ops-web.plist; HXE=$H/Applications/Ops\ Web.app/Contents/MacOS/ops-web-launch
startair; : > "$DECOYLOG"; : > "$LSLOG"
clicker & CLK=$!
lnfresh
BLK=$B139 run_block wc-old139 "${CL[@]}" "${LNENV[@]}" OPS_MIRROR_BUNDLE="$MBUN" OPS_ZIP="$SAND/${Z139:t}" OPS_TEST_HOST=airclient OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$P139"
wait $CLK
[[ $RC -eq 0 && $(last) == "ops-0.13.9: PASS on airclient"* && $(ver) == "0.11.0 0.11.2 - 0.13.9" && -d $H/Applications/Ops\ Web.app && $(/usr/bin/plutil -extract ProgramArguments.0 raw "$LAW") == "$HXE" ]]; verdict "AirClient: the shipped 0.13.9 block installs the helper and PASSes after the Allow (David's state)" $?
CAPP=$(tree_fp "$H/Applications/Ops Web.app"); CLAUNCH=$(fsha "$HXE")
: > "$LSLOG"; : > "$TCC/tcc-prompts"; lnfresh
run_block wc-up1310 "${CL[@]}" "${LNENV[@]}" OPS_MIRROR_BUNDLE="$MBUN" OPS_ZIP="$RZ" OPS_TEST_HOST=airclient OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$P"
[[ $RC -eq 0 && $(last) == "$(passline airclient 8091)" && $(ver) == "0.11.2 0.11.4 - 0.14.2" && $OUT == *"install ops_web-0.14.2"* && $OUT != *"APPROVE OPS 0.14.2 LOCAL NETWORK"* ]] && [[ $(hostcode 8091 evil.example) == 421 && $(hostcode 8091 localhost:8091) == 200 ]]; verdict "AirClient 0.13.9 -> 0.14.2: PASS with one approval; ops-web 0.14.2 (started through the helper) refuses a foreign Host (421)" $?
[[ $OUT == *"already in ~/Applications and identical to the one in the zip, kept"* && $(tree_fp "$H/Applications/Ops Web.app") == $CAPP && $CAPP == $(tree_fp "$R134/app/Ops Web.app") && $(fsha "$HXE") == $CLAUNCH && $(/usr/bin/plutil -extract ProgramArguments.0 raw "$LAW") == "$HXE" && $(/usr/bin/plutil -extract AssociatedBundleIdentifiers.0 raw "$LAW") == net.secondbrain.ops-web-helper && ! -s $TCC/tcc-prompts && ! -s $DECOYLOG ]]; verdict "AirClient: the 0.13.9 helper is kept byte-identical (same as the 0.14.2 zip's), still starts ops-web, macOS is not asked again" $?
lnfresh
run_block wc-undo1310 OPS_UNDO=1 OPS_TEST_HOST=airclient OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$U"; sleep 1
[[ $RC -eq 0 && $(last) == "ops-0.14.2: UNDO PASS"* && $(ver) == "0.11.0 0.11.2 - 0.13.9" && $(tree_fp "$H/Applications/Ops Web.app") == $CAPP && $(/usr/bin/plutil -extract ProgramArguments.0 raw "$LAW") == "$HXE" ]]; verdict "AirClient undo of 0.14.2: back on 0.13.9, the helper kept and still the LaunchAgent's program" $?
lnfresh
BLK=$B139 run_block wc-undo139 OPS_UNDO=1 OPS_TEST_HOST=airclient OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="APPROVE OPS 0.13.9 UNDO"; sleep 1
[[ $RC -eq 0 && $(last) == "ops-0.13.9: UNDO PASS"* && ! -e $H/Applications/Ops\ Web.app ]]; verdict "AirClient: the 0.13.9 undo still works afterwards (its helper unregistered and removed)" $?
stopair; lcdown; /bin/rm -f "$TCC/tcc-on"
[[ ! -e $HUBH/Applications/Ops\ Web.app ]]; verdict "AirHub still never gets Ops Web.app" $?

# 15. The shipped 0.13.10 first, then straight to 0.14.2 (skipping 0.13.11). ops-web 0.13.10 -> 0.14.2, ops-core 0.11.0 -> 0.11.1, ops-collector 0.13.6 -> 0.13.7 where installed; ops-agent 0.11.2, Ops.app 0.12.0, ops-tui 0.1.16 and Ops Web.app stay as they are.
print -r -- "== the shipped 0.13.10 first, then 0.14.2 (ops-web, ops-agent and ops-collector move), undo back to 0.13.10 =="
cp "$Z1310" "$Z1310.sha256" "$SAND/"; Z1310SHA=$(/usr/bin/awk '{print $1}' "$Z1310.sha256"); P1310="APPROVE OPS 0.13.10 ${Z1310SHA[1,8]}"
OLD1310="0.11.0 0.11.2 0.13.6 0.13.10"; NEW1311="0.11.2 0.11.4 0.13.8 0.14.2"
hostcode() { /usr/bin/curl -s -o /dev/null -m 3 -w '%{http_code}' -H "Host: $2" "http://127.0.0.1:$1/healthz" }
nohost() { printf 'GET /healthz HTTP/1.0\r\n\r\n' | /usr/bin/nc 127.0.0.1 $1 2>/dev/null | /usr/bin/head -1 | /usr/bin/awk '{print $2}' }
! answers 8090 && ! answers 8091; verdict "ports 8090 and 8091 are free before the 0.13.10 -> 0.14.2 runs" $?

# 15a. AirHub
mkhome k1310 airhub 0.12.3 1; verdict "fixture AirHub for the 0.13.10 -> 0.14.2 path" $?
mkdir -p "$H/.local/share/sshush" "$H/.ssh"; print -r -- 'state_dir = "~/.local/share/ops-centre/state"' > "$H/.config/ops-centre/collector.toml"
print -r -- none > "$H/.lcstub/net.secondbrain.ops-collector.pid"
CACHEDIR=$H/.local/share/ops-centre/state CACHEHM=$H/.config/ops-centre/hostmap.json; mkcache "$CACHEDIR" "$CACHEHM"
BLK=$B1310 run_block v-old1310 OPS_ZIP="$SAND/${Z1310:t}" OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TEST_SSHUSH="$FAKESSH" OPS_TYPED="$P1310"
[[ $RC -eq 0 && $(last) == "ops-0.13.10: PASS on airhub"* && $(ver) == "$OLD1310" && -d $V.before-s30.10 ]]; verdict "AirHub: the shipped 0.13.10 block installs 0.13.10 here (David's state, with its before-s30.10 backups)" $?
[[ $(hostcode 8090 evil.example) == 421 && $(/usr/bin/curl -s -m 3 http://127.0.0.1:8090/healthz) == *'"version": "0.13.10"'* && $(<"$H/.config/ops-centre/ops-app.json") == '{"url": "http://127.0.0.1:8090/"}' ]]; verdict "AirHub on 0.13.10: its ops-web 0.13.10 answers (Host allowlist on); its ops-app.json names 8090" $?
lv=$H/.config/ops-centre/ops-web-live.json; LA=$H/Library/LaunchAgents/net.secondbrain.ops-web.plist
B5LV=$(fsha "$lv"); B5LA=$(fsha "$LA"); B5TOML=$(fsha "$H/.config/ops-centre/collector.toml"); B5APP=$(tree_fp "$H/Applications/Ops.app")
B5BK=$(tree_fp "$V.before-s30.10"); B5OBK=$(tree_fp "$H/.local/share/ops-centre/Ops.app.before-s30.10")
: > "$H/.lcstub/calls"
run_block v-up1311 OPS_ZIP="$RZ" OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$SW156" OPS_TEST_SSHUSH="$FAKESSH" OPS_TYPED="$P"
[[ $RC -eq 0 && $(last) == "$(passline airhub 8090)" && $(ver) == "$NEW1311" && $(appv) == 0.12.2 ]] && "$V/bin/python" -m pip check >/dev/null 2>&1; verdict "AirHub 0.13.10 -> 0.14.2 (swap 1.56M, info only): PASS; ops-web 0.14.2, ops-agent 0.11.4, ops-collector 0.13.7, Ops.app 0.12.2, pip check clean" $?
[[ $OUT == *"install ops_web-0.14.2"* && $OUT == *"install ops_collector-0.13.8"* && $OUT == *"install ops_agent-0.11.4"* && $OUT == *"install ops_core-0.11.2"* && $OUT != *"install huddy_theme"* && $OUT != *"install ops_tui"* && $OUT == *"ops-web Host allowlist: 127.0.0.1 / localhost / [::1] only; a foreign Host header gets 421 (checked)"* ]]; verdict "AirHub 0.13.10 -> 0.14.2: ops-agent, ops-collector and ops-web are installed (core, huddy-theme, ops-tui are not); the Host allowlist still proved" $?
[[ $(<"$H/.config/ops-centre/ops-app.json") == '{"url": "http://127.0.0.1:8090/"}' && $OUT == *"Ops.app reads 127.0.0.1:8090 (this Mac's ops-web; ops-app.json checked)"* ]]; verdict "AirHub 0.14.2: Ops.app's port file names 8090 (this Mac's ops-web)" $?
"$V/bin/python" "$SAND/tbroute.py" collector "$SAND" > "$SAND/tb-airhub-1311.txt" 2>&1; verdict "AirHub 0.14.2 (installed packages): a no_thunderbolt pair tries Thunderbolt first, Wi-Fi second; the bridge step uses each Mac's own reported bridge address" $?
[[ $(hostcode 8090 127.0.0.1:8090) == 200 && $(hostcode 8090 localhost:8090) == 200 && $(hostcode 8090 localhost) == 200 && $(hostcode 8090 127.0.0.1) == 200 && $(hostcode 8090 '[::1]:8090') == 200 && $(hostcode 8090 LOCALHOST:8090) == 200 ]]; verdict "AirHub 0.14.2: ops-web answers Host 127.0.0.1 / localhost / [::1], with or without :8090 (200)" $?
[[ $(hostcode 8090 evil.example) == 421 && $(hostcode 8090 evil.example:8090) == 421 && $(hostcode 8090 localhost:8091) == 421 && $(hostcode 8090 0.0.0.0:8090) == 421 && $(hostcode 8090 airhub.local:8090) == 421 && $(nohost 8090) == 421 ]]; verdict "AirHub 0.14.2: a foreign name, a LAN name, another port, 0.0.0.0 or no Host header at all gets 421 Misdirected Request" $?
[[ $(/usr/bin/curl -s -m 3 -H 'Host: evil.example' http://127.0.0.1:8090/) == '{"error":"misdirected"'* && $(/usr/bin/curl -s -m 3 -H 'Host: evil.example' http://127.0.0.1:8090/api/state) != *'"hosts"'* ]]; verdict "AirHub 0.14.2: the 421 body is a short JSON error; no page or fleet data goes to a foreign Host" $?
[[ -d $V.before-s33.2 && -d $H/.local/share/ops-centre/Ops.app.before-s33.2 && $(tree_fp "$V.before-s30.10") == $B5BK && $(tree_fp "$H/.local/share/ops-centre/Ops.app.before-s30.10") == $B5OBK ]]; verdict "AirHub 0.13.10 -> 0.14.2: new before-s33.2 backups; the 0.13.10 backups (before-s30.10) untouched" $?
[[ ! -e "$H/Applications/Ops Web.app" && $OUT != *"step: Local Network"* ]] && answers 8090 && ! answers 8091; verdict "AirHub 0.13.10 -> 0.14.2: no Ops Web.app, no Local Network step; ops-web 0.14.2 answers on 8090" $?
CSS1311=$(/usr/bin/curl -s -m 5 http://127.0.0.1:8090/static/ops.css); JS1311=$(/usr/bin/curl -s -m 5 http://127.0.0.1:8090/static/ops.js); [[ $CSS1311 == *"/* ops-web 0.14.1 */"* && $CSS1311 == *".keys .kx th, .keys .kx td, .keys .kx td:first-child { white-space: normal;"* && $CSS1311 == *"0.13.10: the Computer actions panel never covers card content"* && $JS1311 == *"var PEEK = 120;"* && $JS1311 == *"classList.toggle('pin', pin)"* ]] && "$V/bin/python" -c 'from ops_web.view import TEMP_NOTE, KEY_HINT; from ops_core.backend import ModelSettings as M; assert "root" in TEMP_NOTE and "To fix" in KEY_HINT and M().swap_guard_mb == 300.0'; verdict "AirHub 0.14.2: the page serves the 0.14.2 stylesheet and script (keys table fits, no 23 px peek), keeps the 0.13.10 panel pinning, and the 300 MB swap guard is ops-core's default" $?
"$V/bin/python" "$SAND/tmcheck.py" two > "$SAND/tm-two-1311b.txt" 2>&1; verdict "AirHub 0.14.2: ops-collector 0.13.7 keeps the Time Machine reading (latestbackup -d <mount point> for each mounted disk, the newest wins)" $?
run_block v-rerun1311 OPS_ZIP="$RZ" OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TEST_SSHUSH="$FAKESSH"
[[ $RC -eq 0 && $OUT == *"already 0.14.2 here, nothing to install"* && $(last) == "$(passline airhub 8090)" ]]; verdict "AirHub rerun of 0.14.2: no phrase, nothing reinstalled, PASS" $?
run_block v-undo1311 OPS_UNDO=1 OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$U"; sleep 1
[[ $RC -eq 0 && $(last) == "ops-0.14.2: UNDO PASS (back to ops-agent 0.11.2 and Ops.app 0.12.0 on airhub)" && $(ver) == "$OLD1310" && $(tree_fp "$H/Applications/Ops.app") == $B5APP && $(fsha "$H/.config/ops-centre/collector.toml") == $B5TOML && $(fsha "$lv") == $B5LV && $(fsha "$LA") == $B5LA ]]; verdict "AirHub undo of 0.14.2: back to 0.13.10 exactly (packages, Ops.app, collector.toml, live config, LaunchAgent byte-identical)" $?
[[ ! -e $V.before-s33.2 && ! -e $H/.local/share/ops-centre/Ops.app.before-s33.2 && $(tree_fp "$V.before-s30.10") == $B5BK ]] && "$V/bin/python" -m pip check >/dev/null 2>&1; verdict "AirHub undo of 0.14.2: backups consumed, the 0.13.10 backups untouched, pip check clean" $?
for i in 1 2 3 4 5 6 7 8; do answers 8090 && break; sleep 1; done; answers 8090 && [[ $(/usr/bin/curl -s -m 3 http://127.0.0.1:8090/healthz) == *'"version": "0.13.10"'* && $(<"$H/.config/ops-centre/ops-app.json") == '{"url": "http://127.0.0.1:8090/"}' ]]; verdict "AirHub after the undo: ops-web 0.13.10 answers on 8090 again and 0.13.10's ops-app.json is back" $?
BLK=$B1310 run_block v-undo1310 OPS_UNDO=1 OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="APPROVE OPS 0.13.10 UNDO"; sleep 1
[[ $RC -eq 0 && $(last) == "ops-0.13.10: UNDO PASS (back to ops-agent 0.10.4 and Ops.app 0.11.2 on airhub)" && $(ver) == "0.10.3 0.10.4 0.12.2 0.12.3" ]]; verdict "AirHub: the 0.13.10 undo still works after 0.14.2 was undone (back to 0.12.3)" $?
lcdown

# 15b. AlphaPro (has the ops-collector package, does not run it)
CACHEDIR=$HUBH/.local/share/ops-centre/state CACHEHM=$HUBH/.config/ops-centre/hostmap.json
mkhome m1310 alphapro 0.12.3 0; verdict "fixture AlphaPro (ops-collector package present, not running) for the 0.13.10 -> 0.14.2 path" $?
startair; : > "$DECOYLOG"
BLK=$B1310 run_block va-old1310 "${CL[@]}" OPS_MIRROR_BUNDLE="$MBUN" OPS_ZIP="$SAND/${Z1310:t}" OPS_TEST_HOST=alphapro OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$P1310"
[[ $RC -eq 0 && $(last) == "ops-0.13.10: PASS on alphapro"* && $(ver) == "$OLD1310" ]]; verdict "AlphaPro: the shipped 0.13.10 block installs 0.13.10 here" $?
lv=$H/.config/ops-centre/ops-web-live.json; LA=$H/Library/LaunchAgents/net.secondbrain.ops-web.plist
A5LV=$(fsha "$lv"); A5LA=$(fsha "$LA"); A5APP=$(tree_fp "$H/Applications/Ops.app")
run_block va-up1311 "${CL[@]}" OPS_MIRROR_BUNDLE="$MBUN" OPS_ZIP="$RZ" OPS_TEST_HOST=alphapro OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$P"
[[ $RC -eq 0 && $(last) == "$(passline alphapro 8091)" && $(ver) == "$NEW1311" && $OUT == *"install ops_web-0.14.2"* && $OUT == *"install ops_collector-0.13.8"* && $OUT == *"install ops_agent-0.11.4"* && $(<"$H/.config/ops-centre/ops-app.json") == '{"url": "http://127.0.0.1:8091/"}' && ! -e "$H/Applications/Ops Web.app" ]] && answers 8091 && [[ $(hostcode 8091 evil.example) == 421 && $(hostcode 8091 localhost:8091) == 200 && $(hostcode 8091 127.0.0.1:8090) == 421 ]]; verdict "AlphaPro 0.13.10 -> 0.14.2: PASS; ops-web 0.14.2 on 8091 refuses a foreign Host or the wrong port (421); no Ops Web.app" $?
[[ ! -s $DECOYLOG ]]; verdict "AlphaPro 0.14.2: its own 127.0.0.1:8090 was never asked (the data still comes from AirHub over ssh)" $?
run_block va-undo1311 OPS_UNDO=1 OPS_TEST_HOST=alphapro OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$U"; sleep 1
[[ $RC -eq 0 && $(last) == "ops-0.14.2: UNDO PASS (back to ops-agent 0.11.2 and Ops.app 0.12.0 on alphapro)" && $(ver) == "$OLD1310" && $(fsha "$lv") == $A5LV && $(fsha "$LA") == $A5LA && $(tree_fp "$H/Applications/Ops.app") == $A5APP ]]; verdict "AlphaPro undo of 0.14.2: back to 0.13.10 exactly" $?
stopair; lcdown

# 15c. AirClient (no ops-collector) running ops-web through the helper
mkhome n1310 airclient 0.12.3 0; verdict "fixture AirClient (no collector) for the 0.13.10 -> 0.14.2 path" $?
"$V/bin/python" -m pip uninstall -q -y ops-collector >/dev/null 2>&1; /bin/rm -f "$H/.local/bin/ops-collector"
TCC=$H/.lcstub; print -r -- "Python.app" > "$TCC/tcc-allow"; : > "$TCC/tcc-prompts"; : > "$TCC/tcc-on"
LAW=$H/Library/LaunchAgents/net.secondbrain.ops-web.plist; HXE=$H/Applications/Ops\ Web.app/Contents/MacOS/ops-web-launch
startair; : > "$DECOYLOG"; : > "$LSLOG"
clicker & CLK=$!
lnfresh
BLK=$B1310 run_block vc-old1310 "${CL[@]}" "${LNENV[@]}" OPS_MIRROR_BUNDLE="$MBUN" OPS_ZIP="$SAND/${Z1310:t}" OPS_TEST_HOST=airclient OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$P1310"
wait $CLK
[[ $RC -eq 0 && $(last) == "ops-0.13.10: PASS on airclient"* && $(ver) == "0.11.0 0.11.2 - 0.13.10" && -d $H/Applications/Ops\ Web.app && $(/usr/bin/plutil -extract ProgramArguments.0 raw "$LAW") == "$HXE" ]]; verdict "AirClient: the shipped 0.13.10 block installs the helper and PASSes after the Allow (David's state)" $?
CAPP=$(tree_fp "$H/Applications/Ops Web.app"); CLAUNCH=$(fsha "$HXE")
: > "$LSLOG"; : > "$TCC/tcc-prompts"; lnfresh
run_block vc-up1311 "${CL[@]}" "${LNENV[@]}" OPS_MIRROR_BUNDLE="$MBUN" OPS_ZIP="$RZ" OPS_TEST_HOST=airclient OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$P"
[[ $RC -eq 0 && $(last) == "$(passline airclient 8091)" && $(ver) == "0.11.2 0.11.4 - 0.14.2" && $OUT == *"install ops_web-0.14.2"* && $OUT != *"APPROVE OPS 0.14.2 LOCAL NETWORK"* ]] && [[ $(hostcode 8091 evil.example) == 421 && $(hostcode 8091 localhost:8091) == 200 ]]; verdict "AirClient 0.13.10 -> 0.14.2: PASS with one approval; ops-web 0.14.2 (started through the helper) refuses a foreign Host (421)" $?
[[ $OUT == *"already in ~/Applications and identical to the one in the zip, kept"* && $(tree_fp "$H/Applications/Ops Web.app") == $CAPP && $CAPP == $(tree_fp "$R134/app/Ops Web.app") && $(fsha "$HXE") == $CLAUNCH && $(/usr/bin/plutil -extract ProgramArguments.0 raw "$LAW") == "$HXE" && $(/usr/bin/plutil -extract AssociatedBundleIdentifiers.0 raw "$LAW") == net.secondbrain.ops-web-helper && ! -s $TCC/tcc-prompts && ! -s $DECOYLOG ]]; verdict "AirClient: the 0.13.10 helper is kept byte-identical (same as the 0.14.2 zip's), still starts ops-web, macOS is not asked again" $?
lnfresh
run_block vc-undo1311 OPS_UNDO=1 OPS_TEST_HOST=airclient OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$U"; sleep 1
[[ $RC -eq 0 && $(last) == "ops-0.14.2: UNDO PASS"* && $(ver) == "0.11.0 0.11.2 - 0.13.10" && $(tree_fp "$H/Applications/Ops Web.app") == $CAPP && $(/usr/bin/plutil -extract ProgramArguments.0 raw "$LAW") == "$HXE" ]]; verdict "AirClient undo of 0.14.2: back on 0.13.10, the helper kept and still the LaunchAgent's program" $?
lnfresh
BLK=$B1310 run_block vc-undo1310 OPS_UNDO=1 OPS_TEST_HOST=airclient OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="APPROVE OPS 0.13.10 UNDO"; sleep 1
[[ $RC -eq 0 && $(last) == "ops-0.13.10: UNDO PASS"* && ! -e $H/Applications/Ops\ Web.app ]]; verdict "AirClient: the 0.13.10 undo still works afterwards (its helper unregistered and removed)" $?
stopair; lcdown; /bin/rm -f "$TCC/tcc-on"
[[ ! -e $HUBH/Applications/Ops\ Web.app ]]; verdict "AirHub still never gets Ops Web.app" $?

# 16. David's real path to 0.14.2: every Mac is on the shipped 0.13.11. ops-web 0.13.11 -> 0.14.2, ops-core 0.11.1 -> 0.11.2, ops-collector 0.13.7 -> 0.13.8 where installed, Ops.app 0.12.0 -> 0.12.1; ops-agent 0.11.4, ops-tui 0.1.16 and Ops Web.app stay as they are.
print -r -- "== the shipped 0.13.11 first, then 0.14.2 (ops-web, ops-core, ops-agent, ops-collector and Ops.app move), undo back to 0.13.11 =="
cp "$Z1311" "$Z1311.sha256" "$SAND/"; Z1311SHA=$(/usr/bin/awk '{print $1}' "$Z1311.sha256"); P1311="APPROVE OPS 0.13.11 ${Z1311SHA[1,8]}"
OLD1311="0.11.1 0.11.3 0.13.7 0.13.11"; NEW140="0.11.2 0.11.4 0.13.8 0.14.2"
hostcode() { /usr/bin/curl -s -o /dev/null -m 3 -w '%{http_code}' -H "Host: $2" "http://127.0.0.1:$1/healthz" }
nohost() { printf 'GET /healthz HTTP/1.0\r\n\r\n' | /usr/bin/nc 127.0.0.1 $1 2>/dev/null | /usr/bin/head -1 | /usr/bin/awk '{print $2}' }
! answers 8090 && ! answers 8091; verdict "ports 8090 and 8091 are free before the 0.13.11 -> 0.14.2 runs" $?

# 16a. AirHub
mkhome k1311 airhub 0.12.3 1; verdict "fixture AirHub for the 0.13.11 -> 0.14.2 path" $?
mkdir -p "$H/.local/share/sshush" "$H/.ssh"; print -r -- 'state_dir = "~/.local/share/ops-centre/state"' > "$H/.config/ops-centre/collector.toml"
print -r -- none > "$H/.lcstub/net.secondbrain.ops-collector.pid"
CACHEDIR=$H/.local/share/ops-centre/state CACHEHM=$H/.config/ops-centre/hostmap.json; mkcache "$CACHEDIR" "$CACHEHM"
BLK=$B1311 run_block u-old1311 OPS_ZIP="$SAND/${Z1311:t}" OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TEST_SSHUSH="$FAKESSH" OPS_TYPED="$P1311"
[[ $RC -eq 0 && $(last) == "ops-0.13.11: PASS on airhub"* && $(ver) == "$OLD1311" && -d $V.before-s30.11 ]]; verdict "AirHub: the shipped 0.13.11 block installs 0.13.11 here (David's state, with its before-s30.11 backups)" $?
[[ $(hostcode 8090 evil.example) == 421 && $(/usr/bin/curl -s -m 3 http://127.0.0.1:8090/healthz) == *'"version": "0.13.11"'* && $(<"$H/.config/ops-centre/ops-app.json") == '{"url": "http://127.0.0.1:8090/"}' ]]; verdict "AirHub on 0.13.11: its ops-web 0.13.11 answers (Host allowlist on); its ops-app.json names 8090" $?
lv=$H/.config/ops-centre/ops-web-live.json; LA=$H/Library/LaunchAgents/net.secondbrain.ops-web.plist
B5LV=$(fsha "$lv"); B5LA=$(fsha "$LA"); B5TOML=$(fsha "$H/.config/ops-centre/collector.toml"); B5APP=$(tree_fp "$H/Applications/Ops.app")
B5BK=$(tree_fp "$V.before-s30.11"); B5OBK=$(tree_fp "$H/.local/share/ops-centre/Ops.app.before-s30.11")
: > "$H/.lcstub/calls"
run_block u-up140 OPS_ZIP="$RZ" OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$SW156" OPS_TEST_SSHUSH="$FAKESSH" OPS_TYPED="$P"
[[ $RC -eq 0 && $(last) == "$(passline airhub 8090)" && $(ver) == "$NEW140" && $(appv) == 0.12.2 ]] && "$V/bin/python" -m pip check >/dev/null 2>&1; verdict "AirHub 0.13.11 -> 0.14.2 (swap 1.56M, info only): PASS; ops-web 0.14.2, ops-core 0.11.2, ops-collector 0.13.8, Ops.app 0.12.2, ops-agent 0.11.4, pip check clean" $?
[[ $OUT == *"install ops_web-0.14.2"* && $OUT == *"install ops_collector-0.13.8"* && $OUT == *"install ops_agent-0.11.4"* && $OUT == *"install ops_core-0.11.2"* && $OUT != *"install huddy_theme"* && $OUT != *"install ops_tui"* && $OUT == *"ops-web Host allowlist: 127.0.0.1 / localhost / [::1] only; a foreign Host header gets 421 (checked)"* ]]; verdict "AirHub 0.13.11 -> 0.14.2: ops-agent, ops-collector and ops-web are installed (core, huddy-theme, ops-tui are not); the Host allowlist still proved" $?
[[ $(<"$H/.config/ops-centre/ops-app.json") == '{"url": "http://127.0.0.1:8090/"}' && $OUT == *"Ops.app reads 127.0.0.1:8090 (this Mac's ops-web; ops-app.json checked)"* ]]; verdict "AirHub 0.14.2: Ops.app's port file names 8090 (this Mac's ops-web)" $?
"$V/bin/python" "$SAND/tbroute.py" collector "$SAND" > "$SAND/tb-airhub-140.txt" 2>&1; verdict "AirHub 0.14.2 (installed packages): a no_thunderbolt pair tries Thunderbolt first, Wi-Fi second; the bridge step uses each Mac's own reported bridge address" $?
[[ $(hostcode 8090 127.0.0.1:8090) == 200 && $(hostcode 8090 localhost:8090) == 200 && $(hostcode 8090 localhost) == 200 && $(hostcode 8090 127.0.0.1) == 200 && $(hostcode 8090 '[::1]:8090') == 200 && $(hostcode 8090 LOCALHOST:8090) == 200 ]]; verdict "AirHub 0.14.2: ops-web answers Host 127.0.0.1 / localhost / [::1], with or without :8090 (200)" $?
[[ $(hostcode 8090 evil.example) == 421 && $(hostcode 8090 evil.example:8090) == 421 && $(hostcode 8090 localhost:8091) == 421 && $(hostcode 8090 0.0.0.0:8090) == 421 && $(hostcode 8090 airhub.local:8090) == 421 && $(nohost 8090) == 421 ]]; verdict "AirHub 0.14.2: a foreign name, a LAN name, another port, 0.0.0.0 or no Host header at all gets 421 Misdirected Request" $?
[[ $(/usr/bin/curl -s -m 3 -H 'Host: evil.example' http://127.0.0.1:8090/) == '{"error":"misdirected"'* && $(/usr/bin/curl -s -m 3 -H 'Host: evil.example' http://127.0.0.1:8090/api/state) != *'"hosts"'* ]]; verdict "AirHub 0.14.2: the 421 body is a short JSON error; no page or fleet data goes to a foreign Host" $?
[[ -d $V.before-s33.2 && -d $H/.local/share/ops-centre/Ops.app.before-s33.2 && $(tree_fp "$V.before-s30.11") == $B5BK && $(tree_fp "$H/.local/share/ops-centre/Ops.app.before-s30.11") == $B5OBK ]]; verdict "AirHub 0.13.11 -> 0.14.2: new before-s33.2 backups; the 0.13.11 backups (before-s30.11) untouched" $?
[[ ! -e "$H/Applications/Ops Web.app" && $OUT != *"step: Local Network"* ]] && answers 8090 && ! answers 8091; verdict "AirHub 0.13.11 -> 0.14.2: no Ops Web.app, no Local Network step; ops-web 0.14.2 answers on 8090" $?
CSS140=$(/usr/bin/curl -s -m 5 http://127.0.0.1:8090/static/ops.css); JS140=$(/usr/bin/curl -s -m 5 http://127.0.0.1:8090/static/ops.js); [[ $CSS140 == *"/* ops-web 0.14.1 */"* && $CSS140 == *".keys .kx th, .keys .kx td, .keys .kx td:first-child { white-space: normal;"* && $CSS140 == *"0.13.10: the Computer actions panel never covers card content"* && $JS140 == *"classList.toggle('pin', pin)"* && $JS140 == *"github-dark"* ]] && "$V/bin/python" -c 'from ops_web.view import BOT_KEY_HINT; from ops_core.swaplimits import WARN_MB, STOP_MB, MODEL_GUARD_MB, fmt_mb; assert "ops-read installer" in BOT_KEY_HINT and "Not SSHush Install on host" in BOT_KEY_HINT and (WARN_MB, STOP_MB, MODEL_GUARD_MB) == (1024.0, 4096.0, 300.0) and fmt_mb(1105.9) == "1.08 GB"'; verdict "AirHub 0.14.2: the page serves the 0.14.2 stylesheet and script (old GitHub Dark links open Slate), keeps the 0.13.10 panel pinning; the BotMachine key hint names the ops-read installer; one swap threshold source (amber 1 GB, red 4 GB, model load guard 300 MB)" $?
[[ $OUT == *"step: BotMachine host key for the collector (AirHub)"* && $OUT == *"botmachine: host key SHA256:NSSnL1xOOJ1eUHxhMaVSJ5vOxU468zCk7hWJuebQdmU pinned for the collector (HostKeyAlias ops-botmachine)"* && $(/usr/bin/awk '{print $1, $2}' "$H/.config/ops-centre/collector-known_hosts") == "ops-botmachine ssh-ed25519" && -f $H/.local/share/ops-centre/config.before-s33.2/hostpin/collector-known_hosts.created && $OUT == *"collector check: "* ]]; verdict "AirHub 0.13.11 -> 0.14.2: BotMachine's host key (checked against its fingerprint by a real ssh-keyscan of this Mac's sshd) is pinned for the collector, with an undo record; the collector check of BotMachine runs and is reported" $?
"$V/bin/python" "$SAND/tmcheck.py" two > "$SAND/tm-two-140b.txt" 2>&1; verdict "AirHub 0.14.2: ops-collector 0.13.8 keeps the Time Machine reading (latestbackup -d <mount point> for each mounted disk, the newest wins)" $?
run_block u-rerun140 OPS_ZIP="$RZ" OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TEST_SSHUSH="$FAKESSH"
[[ $RC -eq 0 && $OUT == *"already 0.14.2 here, nothing to install"* && $(last) == "$(passline airhub 8090)" ]]; verdict "AirHub rerun of 0.14.2: no phrase, nothing reinstalled, PASS" $?
run_block u-undo140 OPS_UNDO=1 OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$U"; sleep 1
[[ $RC -eq 0 && $(last) == "ops-0.14.2: UNDO PASS (back to ops-agent 0.11.3 and Ops.app 0.12.0 on airhub)" && $(ver) == "$OLD1311" && $(tree_fp "$H/Applications/Ops.app") == $B5APP && $(fsha "$H/.config/ops-centre/collector.toml") == $B5TOML && $(fsha "$lv") == $B5LV && $(fsha "$LA") == $B5LA ]]; verdict "AirHub undo of 0.14.2: back to 0.13.11 exactly (packages, Ops.app, collector.toml, live config, LaunchAgent byte-identical)" $?
[[ ! -e $V.before-s33.2 && ! -e $H/.local/share/ops-centre/Ops.app.before-s33.2 && $(tree_fp "$V.before-s30.11") == $B5BK ]] && "$V/bin/python" -m pip check >/dev/null 2>&1; verdict "AirHub undo of 0.14.2: backups consumed, the 0.13.11 backups untouched, pip check clean" $?
for i in 1 2 3 4 5 6 7 8; do answers 8090 && break; sleep 1; done; answers 8090 && [[ $(/usr/bin/curl -s -m 3 http://127.0.0.1:8090/healthz) == *'"version": "0.13.11"'* && $(<"$H/.config/ops-centre/ops-app.json") == '{"url": "http://127.0.0.1:8090/"}' ]]; verdict "AirHub after the undo: ops-web 0.13.11 answers on 8090 again and 0.13.11's ops-app.json is back" $?
BLK=$B1311 run_block u-undo1311 OPS_UNDO=1 OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="APPROVE OPS 0.13.11 UNDO"; sleep 1
[[ $RC -eq 0 && $(last) == "ops-0.13.11: UNDO PASS (back to ops-agent 0.10.4 and Ops.app 0.11.2 on airhub)" && $(ver) == "0.10.3 0.10.4 0.12.2 0.12.3" ]]; verdict "AirHub: the 0.13.11 undo still works after 0.14.2 was undone (back to 0.12.3)" $?
lcdown

# 16b. AlphaPro (has the ops-collector package, does not run it)
CACHEDIR=$HUBH/.local/share/ops-centre/state CACHEHM=$HUBH/.config/ops-centre/hostmap.json
mkhome m1311 alphapro 0.12.3 0; verdict "fixture AlphaPro (ops-collector package present, not running) for the 0.13.11 -> 0.14.2 path" $?
startair; : > "$DECOYLOG"
BLK=$B1311 run_block ua-old1311 "${CL[@]}" OPS_MIRROR_BUNDLE="$MBUN" OPS_ZIP="$SAND/${Z1311:t}" OPS_TEST_HOST=alphapro OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$P1311"
[[ $RC -eq 0 && $(last) == "ops-0.13.11: PASS on alphapro"* && $(ver) == "$OLD1311" ]]; verdict "AlphaPro: the shipped 0.13.11 block installs 0.13.11 here" $?
lv=$H/.config/ops-centre/ops-web-live.json; LA=$H/Library/LaunchAgents/net.secondbrain.ops-web.plist
A5LV=$(fsha "$lv"); A5LA=$(fsha "$LA"); A5APP=$(tree_fp "$H/Applications/Ops.app")
run_block ua-up140 "${CL[@]}" OPS_MIRROR_BUNDLE="$MBUN" OPS_ZIP="$RZ" OPS_TEST_HOST=alphapro OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$P"
[[ $RC -eq 0 && $(last) == "$(passline alphapro 8091)" && $(ver) == "$NEW140" && $OUT == *"install ops_web-0.14.2"* && $OUT == *"install ops_collector-0.13.8"* && $OUT == *"install ops_agent-0.11.4"* && $(<"$H/.config/ops-centre/ops-app.json") == '{"url": "http://127.0.0.1:8091/"}' && ! -e "$H/Applications/Ops Web.app" ]] && answers 8091 && [[ $(hostcode 8091 evil.example) == 421 && $(hostcode 8091 localhost:8091) == 200 && $(hostcode 8091 127.0.0.1:8090) == 421 ]]; verdict "AlphaPro 0.13.11 -> 0.14.2: PASS; ops-web 0.14.2 on 8091 refuses a foreign Host or the wrong port (421); no Ops Web.app" $?
[[ ! -s $DECOYLOG ]]; verdict "AlphaPro 0.14.2: its own 127.0.0.1:8090 was never asked (the data still comes from AirHub over ssh)" $?
run_block ua-undo140 OPS_UNDO=1 OPS_TEST_HOST=alphapro OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$U"; sleep 1
[[ $RC -eq 0 && $(last) == "ops-0.14.2: UNDO PASS (back to ops-agent 0.11.3 and Ops.app 0.12.0 on alphapro)" && $(ver) == "$OLD1311" && $(fsha "$lv") == $A5LV && $(fsha "$LA") == $A5LA && $(tree_fp "$H/Applications/Ops.app") == $A5APP ]]; verdict "AlphaPro undo of 0.14.2: back to 0.13.11 exactly" $?
stopair; lcdown

# 16c. AirClient (no ops-collector) running ops-web through the helper
mkhome n1311 airclient 0.12.3 0; verdict "fixture AirClient (no collector) for the 0.13.11 -> 0.14.2 path" $?
"$V/bin/python" -m pip uninstall -q -y ops-collector >/dev/null 2>&1; /bin/rm -f "$H/.local/bin/ops-collector"
TCC=$H/.lcstub; print -r -- "Python.app" > "$TCC/tcc-allow"; : > "$TCC/tcc-prompts"; : > "$TCC/tcc-on"
LAW=$H/Library/LaunchAgents/net.secondbrain.ops-web.plist; HXE=$H/Applications/Ops\ Web.app/Contents/MacOS/ops-web-launch
startair; : > "$DECOYLOG"; : > "$LSLOG"
clicker & CLK=$!
lnfresh
BLK=$B1311 run_block uc-old1311 "${CL[@]}" "${LNENV[@]}" OPS_MIRROR_BUNDLE="$MBUN" OPS_ZIP="$SAND/${Z1311:t}" OPS_TEST_HOST=airclient OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$P1311"
wait $CLK
[[ $RC -eq 0 && $(last) == "ops-0.13.11: PASS on airclient"* && $(ver) == "0.11.1 0.11.3 - 0.13.11" && -d $H/Applications/Ops\ Web.app && $(/usr/bin/plutil -extract ProgramArguments.0 raw "$LAW") == "$HXE" ]]; verdict "AirClient: the shipped 0.13.11 block installs the helper and PASSes after the Allow (David's state)" $?
CAPP=$(tree_fp "$H/Applications/Ops Web.app"); CLAUNCH=$(fsha "$HXE")
: > "$LSLOG"; : > "$TCC/tcc-prompts"; lnfresh
run_block uc-up140 "${CL[@]}" "${LNENV[@]}" OPS_MIRROR_BUNDLE="$MBUN" OPS_ZIP="$RZ" OPS_TEST_HOST=airclient OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$P"
[[ $RC -eq 0 && $(last) == "$(passline airclient 8091)" && $(ver) == "0.11.2 0.11.4 - 0.14.2" && $OUT == *"install ops_web-0.14.2"* && $OUT != *"APPROVE OPS 0.14.2 LOCAL NETWORK"* ]] && [[ $(hostcode 8091 evil.example) == 421 && $(hostcode 8091 localhost:8091) == 200 ]]; verdict "AirClient 0.13.11 -> 0.14.2: PASS with one approval; ops-web 0.14.2 (started through the helper) refuses a foreign Host (421)" $?
[[ $OUT == *"already in ~/Applications and identical to the one in the zip, kept"* && $(tree_fp "$H/Applications/Ops Web.app") == $CAPP && $CAPP == $(tree_fp "$R134/app/Ops Web.app") && $(fsha "$HXE") == $CLAUNCH && $(/usr/bin/plutil -extract ProgramArguments.0 raw "$LAW") == "$HXE" && $(/usr/bin/plutil -extract AssociatedBundleIdentifiers.0 raw "$LAW") == net.secondbrain.ops-web-helper && ! -s $TCC/tcc-prompts && ! -s $DECOYLOG ]]; verdict "AirClient: the 0.13.11 helper is kept byte-identical (same as the 0.14.2 zip's), still starts ops-web, macOS is not asked again" $?
lnfresh
run_block uc-undo140 OPS_UNDO=1 OPS_TEST_HOST=airclient OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$U"; sleep 1
[[ $RC -eq 0 && $(last) == "ops-0.14.2: UNDO PASS"* && $(ver) == "0.11.1 0.11.3 - 0.13.11" && $(tree_fp "$H/Applications/Ops Web.app") == $CAPP && $(/usr/bin/plutil -extract ProgramArguments.0 raw "$LAW") == "$HXE" ]]; verdict "AirClient undo of 0.14.2: back on 0.13.11, the helper kept and still the LaunchAgent's program" $?
lnfresh
BLK=$B1311 run_block uc-undo1311 OPS_UNDO=1 OPS_TEST_HOST=airclient OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="APPROVE OPS 0.13.11 UNDO"; sleep 1
[[ $RC -eq 0 && $(last) == "ops-0.13.11: UNDO PASS"* && ! -e $H/Applications/Ops\ Web.app ]]; verdict "AirClient: the 0.13.11 undo still works afterwards (its helper unregistered and removed)" $?
stopair; lcdown; /bin/rm -f "$TCC/tcc-on"
[[ ! -e $HUBH/Applications/Ops\ Web.app ]]; verdict "AirHub still never gets Ops Web.app" $?

# 17. The shipped 0.14.0 first, then straight to 0.14.2 (skipping 0.14.2). ops-web 0.14.0 -> 0.14.2, ops-agent 0.11.3 -> 0.11.4, Ops.app 0.12.1 -> 0.12.2; ops-core 0.11.2, ops-collector 0.13.8, ops-tui 0.1.16 and Ops Web.app stay as they are.
print -r -- "== the shipped 0.14.0 first, then 0.14.2 (ops-web, ops-agent and Ops.app move), undo back to 0.14.0 =="
cp "$Z140" "$Z140.sha256" "$SAND/"; Z140SHA=$(/usr/bin/awk '{print $1}' "$Z140.sha256"); P140="APPROVE OPS 0.14.0 ${Z140SHA[1,8]}"
OLD140="0.11.2 0.11.3 0.13.8 0.14.0"; NEW141="0.11.2 0.11.4 0.13.8 0.14.2"
hostcode() { /usr/bin/curl -s -o /dev/null -m 3 -w '%{http_code}' -H "Host: $2" "http://127.0.0.1:$1/healthz" }
nohost() { printf 'GET /healthz HTTP/1.0\r\n\r\n' | /usr/bin/nc 127.0.0.1 $1 2>/dev/null | /usr/bin/head -1 | /usr/bin/awk '{print $2}' }
! answers 8090 && ! answers 8091; verdict "ports 8090 and 8091 are free before the 0.14.0 -> 0.14.2 runs" $?

# 17a. AirHub
mkhome k140 airhub 0.12.3 1; verdict "fixture AirHub for the 0.14.0 -> 0.14.2 path" $?
mkdir -p "$H/.local/share/sshush" "$H/.ssh"; print -r -- 'state_dir = "~/.local/share/ops-centre/state"' > "$H/.config/ops-centre/collector.toml"
print -r -- none > "$H/.lcstub/net.secondbrain.ops-collector.pid"
CACHEDIR=$H/.local/share/ops-centre/state CACHEHM=$H/.config/ops-centre/hostmap.json; mkcache "$CACHEDIR" "$CACHEHM"
BLK=$B140 run_block w-old140 OPS_ZIP="$SAND/${Z140:t}" OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TEST_SSHUSH="$FAKESSH" OPS_TYPED="$P140"
[[ $RC -eq 0 && $(last) == "ops-0.14.0: PASS on airhub"* && $(ver) == "$OLD140" && -d $V.before-s31.0 ]]; verdict "AirHub: the shipped 0.14.0 block installs 0.14.0 here (David's state, with its before-s31.0 backups)" $?
[[ $(hostcode 8090 evil.example) == 421 && $(/usr/bin/curl -s -m 3 http://127.0.0.1:8090/healthz) == *'"version": "0.14.0"'* && $(<"$H/.config/ops-centre/ops-app.json") == '{"url": "http://127.0.0.1:8090/"}' ]]; verdict "AirHub on 0.14.0: its ops-web 0.14.0 answers (Host allowlist on); its ops-app.json names 8090" $?
lv=$H/.config/ops-centre/ops-web-live.json; LA=$H/Library/LaunchAgents/net.secondbrain.ops-web.plist
B5LV=$(fsha "$lv"); B5LA=$(fsha "$LA"); B5TOML=$(fsha "$H/.config/ops-centre/collector.toml"); B5APP=$(tree_fp "$H/Applications/Ops.app")
B5BK=$(tree_fp "$V.before-s31.0"); B5OBK=$(tree_fp "$H/.local/share/ops-centre/Ops.app.before-s31.0")
: > "$H/.lcstub/calls"
run_block w-up141 OPS_ZIP="$RZ" OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$SW156" OPS_TEST_SSHUSH="$FAKESSH" OPS_TYPED="$P"
[[ $RC -eq 0 && $(last) == "$(passline airhub 8090)" && $(ver) == "$NEW141" && $(appv) == 0.12.2 ]] && "$V/bin/python" -m pip check >/dev/null 2>&1; verdict "AirHub 0.14.0 -> 0.14.2 (swap 1.56M, info only): PASS; ops-web 0.14.2, ops-agent 0.11.4, Ops.app 0.12.2 (ops-core 0.11.2 and ops-collector 0.13.8 kept), pip check clean" $?
[[ $OUT == *"install ops_web-0.14.2"* && $OUT != *"install ops_collector"* && $OUT == *"install ops_agent-0.11.4"* && $OUT != *"install ops_core"* && $OUT != *"install huddy_theme"* && $OUT != *"install ops_tui"* && $OUT == *"ops-web Host allowlist: 127.0.0.1 / localhost / [::1] only; a foreign Host header gets 421 (checked)"* ]]; verdict "AirHub 0.14.0 -> 0.14.2: ops-agent and ops-web are installed (core, collector, huddy-theme, ops-tui are not); the Host allowlist still proved" $?
[[ $(<"$H/.config/ops-centre/ops-app.json") == '{"url": "http://127.0.0.1:8090/"}' && $OUT == *"Ops.app reads 127.0.0.1:8090 (this Mac's ops-web; ops-app.json checked)"* ]]; verdict "AirHub 0.14.2: Ops.app's port file names 8090 (this Mac's ops-web)" $?
"$V/bin/python" "$SAND/tbroute.py" collector "$SAND" > "$SAND/tb-airhub-141.txt" 2>&1; verdict "AirHub 0.14.2 (installed packages): a no_thunderbolt pair tries Thunderbolt first, Wi-Fi second; the bridge step uses each Mac's own reported bridge address" $?
[[ $(hostcode 8090 127.0.0.1:8090) == 200 && $(hostcode 8090 localhost:8090) == 200 && $(hostcode 8090 localhost) == 200 && $(hostcode 8090 127.0.0.1) == 200 && $(hostcode 8090 '[::1]:8090') == 200 && $(hostcode 8090 LOCALHOST:8090) == 200 ]]; verdict "AirHub 0.14.2: ops-web answers Host 127.0.0.1 / localhost / [::1], with or without :8090 (200)" $?
[[ $(hostcode 8090 evil.example) == 421 && $(hostcode 8090 evil.example:8090) == 421 && $(hostcode 8090 localhost:8091) == 421 && $(hostcode 8090 0.0.0.0:8090) == 421 && $(hostcode 8090 airhub.local:8090) == 421 && $(nohost 8090) == 421 ]]; verdict "AirHub 0.14.2: a foreign name, a LAN name, another port, 0.0.0.0 or no Host header at all gets 421 Misdirected Request" $?
[[ $(/usr/bin/curl -s -m 3 -H 'Host: evil.example' http://127.0.0.1:8090/) == '{"error":"misdirected"'* && $(/usr/bin/curl -s -m 3 -H 'Host: evil.example' http://127.0.0.1:8090/api/state) != *'"hosts"'* ]]; verdict "AirHub 0.14.2: the 421 body is a short JSON error; no page or fleet data goes to a foreign Host" $?
[[ -d $V.before-s33.2 && -d $H/.local/share/ops-centre/Ops.app.before-s33.2 && $(tree_fp "$V.before-s31.0") == $B5BK && $(tree_fp "$H/.local/share/ops-centre/Ops.app.before-s31.0") == $B5OBK ]]; verdict "AirHub 0.14.0 -> 0.14.2: new before-s33.2 backups; the 0.14.0 backups (before-s31.0) untouched" $?
[[ ! -e "$H/Applications/Ops Web.app" && $OUT != *"step: Local Network"* ]] && answers 8090 && ! answers 8091; verdict "AirHub 0.14.0 -> 0.14.2: no Ops Web.app, no Local Network step; ops-web 0.14.2 answers on 8090" $?
CSS141=$(/usr/bin/curl -s -m 5 http://127.0.0.1:8090/static/ops.css); JS141=$(/usr/bin/curl -s -m 5 http://127.0.0.1:8090/static/ops.js); [[ $CSS141 == *"/* ops-web 0.14.1 */"* && $CSS141 == *".keys .kx th, .keys .kx td, .keys .kx td:first-child { white-space: normal;"* && $CSS141 == *"0.13.10: the Computer actions panel never covers card content"* && $JS141 == *"classList.toggle('pin', pin)"* && $JS141 == *"github-dark"* ]] && "$V/bin/python" -c 'from ops_web.view import BOT_KEY_HINT; from ops_core.swaplimits import WARN_MB, STOP_MB, MODEL_GUARD_MB, fmt_mb; assert "ops-read installer" in BOT_KEY_HINT and "Not SSHush Install on host" in BOT_KEY_HINT and (WARN_MB, STOP_MB, MODEL_GUARD_MB) == (1024.0, 4096.0, 300.0) and fmt_mb(1105.9) == "1.08 GB"'; verdict "AirHub 0.14.2: the page serves the 0.14.2 stylesheet and script (old GitHub Dark links open Slate), keeps the 0.13.10 panel pinning; the BotMachine key hint names the ops-read installer; one swap threshold source (amber 1 GB, red 4 GB, model load guard 300 MB)" $?
"$V/bin/python" -c 'from ops_agent.probes import bridge_link_from as f; up = "bridge0: flags=8863<UP,RUNNING> mtu 1500\n\tmember: en1 flags=3<LEARNING,DISCOVER>\nen1: flags=8963<UP> mtu 1500\n\tstatus: active\n"; out = up.replace("status: active", "status: inactive"); assert f(out, "", lambda a: True) == "down" and f(up, "", lambda a: True) == "up" and f(None, None) == "unknown" and f("", "") == "down"' && [[ $JS141 == *"opsTheme"* && $(/usr/bin/curl -s -m 5 http://127.0.0.1:8090/static/boot.js) == *"opsTheme"* ]]; verdict "AirHub 0.14.2: ops-agent 0.11.4 says down when bridge0 outlives the cable (member port inactive), up when a port is active; the page script reads one theme source (opsTheme)" $?
[[ $OUT == *"step: BotMachine host key for the collector (AirHub)"* && $OUT == *"botmachine: host key SHA256:NSSnL1xOOJ1eUHxhMaVSJ5vOxU468zCk7hWJuebQdmU already pinned for the collector"* && $(/usr/bin/awk '{print $1, $2}' "$H/.config/ops-centre/collector-known_hosts") == "ops-botmachine ssh-ed25519" && $OUT == *"collector check: "* ]]; verdict "AirHub 0.14.0 -> 0.14.2: BotMachine's host key pinned by 0.14.0 is found and kept (nothing written); the collector check of BotMachine runs and is reported" $?
"$V/bin/python" "$SAND/tmcheck.py" two > "$SAND/tm-two-141b.txt" 2>&1; verdict "AirHub 0.14.2: ops-collector 0.13.8 keeps the Time Machine reading (latestbackup -d <mount point> for each mounted disk, the newest wins)" $?
run_block w-rerun141 OPS_ZIP="$RZ" OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TEST_SSHUSH="$FAKESSH"
[[ $RC -eq 0 && $OUT == *"already 0.14.2 here, nothing to install"* && $(last) == "$(passline airhub 8090)" ]]; verdict "AirHub rerun of 0.14.2: no phrase, nothing reinstalled, PASS" $?
run_block w-undo141 OPS_UNDO=1 OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$U"; sleep 1
[[ $RC -eq 0 && $(last) == "ops-0.14.2: UNDO PASS (back to ops-agent 0.11.3 and Ops.app 0.12.1 on airhub)" && $(ver) == "$OLD140" && $(tree_fp "$H/Applications/Ops.app") == $B5APP && $(fsha "$H/.config/ops-centre/collector.toml") == $B5TOML && $(fsha "$lv") == $B5LV && $(fsha "$LA") == $B5LA ]]; verdict "AirHub undo of 0.14.2: back to 0.14.0 exactly (packages, Ops.app, collector.toml, live config, LaunchAgent byte-identical)" $?
[[ ! -e $V.before-s33.2 && ! -e $H/.local/share/ops-centre/Ops.app.before-s33.2 && $(tree_fp "$V.before-s31.0") == $B5BK ]] && "$V/bin/python" -m pip check >/dev/null 2>&1; verdict "AirHub undo of 0.14.2: backups consumed, the 0.14.0 backups untouched, pip check clean" $?
for i in 1 2 3 4 5 6 7 8; do answers 8090 && break; sleep 1; done; answers 8090 && [[ $(/usr/bin/curl -s -m 3 http://127.0.0.1:8090/healthz) == *'"version": "0.14.0"'* && $(<"$H/.config/ops-centre/ops-app.json") == '{"url": "http://127.0.0.1:8090/"}' ]]; verdict "AirHub after the undo: ops-web 0.14.0 answers on 8090 again and 0.14.0's ops-app.json is back" $?
BLK=$B140 run_block w-undo140 OPS_UNDO=1 OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="APPROVE OPS 0.14.0 UNDO"; sleep 1
[[ $RC -eq 0 && $(last) == "ops-0.14.0: UNDO PASS (back to ops-agent 0.10.4 and Ops.app 0.11.2 on airhub)" && $(ver) == "0.10.3 0.10.4 0.12.2 0.12.3" ]]; verdict "AirHub: the 0.14.0 undo still works after 0.14.2 was undone (back to 0.12.3)" $?
lcdown

# 17b. AlphaPro (has the ops-collector package, does not run it)
CACHEDIR=$HUBH/.local/share/ops-centre/state CACHEHM=$HUBH/.config/ops-centre/hostmap.json
mkhome m140 alphapro 0.12.3 0; verdict "fixture AlphaPro (ops-collector package present, not running) for the 0.14.0 -> 0.14.2 path" $?
startair; : > "$DECOYLOG"
BLK=$B140 run_block wa-old140 "${CL[@]}" OPS_MIRROR_BUNDLE="$MBUN" OPS_ZIP="$SAND/${Z140:t}" OPS_TEST_HOST=alphapro OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$P140"
[[ $RC -eq 0 && $(last) == "ops-0.14.0: PASS on alphapro"* && $(ver) == "$OLD140" ]]; verdict "AlphaPro: the shipped 0.14.0 block installs 0.14.0 here" $?
lv=$H/.config/ops-centre/ops-web-live.json; LA=$H/Library/LaunchAgents/net.secondbrain.ops-web.plist
A5LV=$(fsha "$lv"); A5LA=$(fsha "$LA"); A5APP=$(tree_fp "$H/Applications/Ops.app")
run_block wa-up141 "${CL[@]}" OPS_MIRROR_BUNDLE="$MBUN" OPS_ZIP="$RZ" OPS_TEST_HOST=alphapro OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$P"
[[ $RC -eq 0 && $(last) == "$(passline alphapro 8091)" && $(ver) == "$NEW141" && $OUT == *"install ops_web-0.14.2"* && $OUT != *"install ops_collector"* && $OUT == *"install ops_agent-0.11.4"* && $(<"$H/.config/ops-centre/ops-app.json") == '{"url": "http://127.0.0.1:8091/"}' && ! -e "$H/Applications/Ops Web.app" ]] && answers 8091 && [[ $(hostcode 8091 evil.example) == 421 && $(hostcode 8091 localhost:8091) == 200 && $(hostcode 8091 127.0.0.1:8090) == 421 ]]; verdict "AlphaPro 0.14.0 -> 0.14.2: PASS; ops-web 0.14.2 on 8091 refuses a foreign Host or the wrong port (421); no Ops Web.app" $?
[[ ! -s $DECOYLOG ]]; verdict "AlphaPro 0.14.2: its own 127.0.0.1:8090 was never asked (the data still comes from AirHub over ssh)" $?
run_block wa-undo141 OPS_UNDO=1 OPS_TEST_HOST=alphapro OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$U"; sleep 1
[[ $RC -eq 0 && $(last) == "ops-0.14.2: UNDO PASS (back to ops-agent 0.11.3 and Ops.app 0.12.1 on alphapro)" && $(ver) == "$OLD140" && $(fsha "$lv") == $A5LV && $(fsha "$LA") == $A5LA && $(tree_fp "$H/Applications/Ops.app") == $A5APP ]]; verdict "AlphaPro undo of 0.14.2: back to 0.14.0 exactly" $?
stopair; lcdown

# 17c. AirClient (no ops-collector) running ops-web through the helper
mkhome n140 airclient 0.12.3 0; verdict "fixture AirClient (no collector) for the 0.14.0 -> 0.14.2 path" $?
"$V/bin/python" -m pip uninstall -q -y ops-collector >/dev/null 2>&1; /bin/rm -f "$H/.local/bin/ops-collector"
TCC=$H/.lcstub; print -r -- "Python.app" > "$TCC/tcc-allow"; : > "$TCC/tcc-prompts"; : > "$TCC/tcc-on"
LAW=$H/Library/LaunchAgents/net.secondbrain.ops-web.plist; HXE=$H/Applications/Ops\ Web.app/Contents/MacOS/ops-web-launch
startair; : > "$DECOYLOG"; : > "$LSLOG"
clicker & CLK=$!
lnfresh
BLK=$B140 run_block wc-old140 "${CL[@]}" "${LNENV[@]}" OPS_MIRROR_BUNDLE="$MBUN" OPS_ZIP="$SAND/${Z140:t}" OPS_TEST_HOST=airclient OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$P140"
wait $CLK
[[ $RC -eq 0 && $(last) == "ops-0.14.0: PASS on airclient"* && $(ver) == "0.11.2 0.11.3 - 0.14.0" && -d $H/Applications/Ops\ Web.app && $(/usr/bin/plutil -extract ProgramArguments.0 raw "$LAW") == "$HXE" ]]; verdict "AirClient: the shipped 0.14.0 block installs the helper and PASSes after the Allow (David's state)" $?
CAPP=$(tree_fp "$H/Applications/Ops Web.app"); CLAUNCH=$(fsha "$HXE")
: > "$LSLOG"; : > "$TCC/tcc-prompts"; lnfresh
run_block wc-up141 "${CL[@]}" "${LNENV[@]}" OPS_MIRROR_BUNDLE="$MBUN" OPS_ZIP="$RZ" OPS_TEST_HOST=airclient OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$P"
[[ $RC -eq 0 && $(last) == "$(passline airclient 8091)" && $(ver) == "0.11.2 0.11.4 - 0.14.2" && $OUT == *"install ops_web-0.14.2"* && $OUT != *"APPROVE OPS 0.14.2 LOCAL NETWORK"* ]] && [[ $(hostcode 8091 evil.example) == 421 && $(hostcode 8091 localhost:8091) == 200 ]]; verdict "AirClient 0.14.0 -> 0.14.2: PASS with one approval; ops-web 0.14.2 (started through the helper) refuses a foreign Host (421)" $?
[[ $OUT == *"already in ~/Applications and identical to the one in the zip, kept"* && $(tree_fp "$H/Applications/Ops Web.app") == $CAPP && $CAPP == $(tree_fp "$R134/app/Ops Web.app") && $(fsha "$HXE") == $CLAUNCH && $(/usr/bin/plutil -extract ProgramArguments.0 raw "$LAW") == "$HXE" && $(/usr/bin/plutil -extract AssociatedBundleIdentifiers.0 raw "$LAW") == net.secondbrain.ops-web-helper && ! -s $TCC/tcc-prompts && ! -s $DECOYLOG ]]; verdict "AirClient: the 0.14.0 helper is kept byte-identical (same as the 0.14.2 zip's), still starts ops-web, macOS is not asked again" $?
lnfresh
run_block wc-undo141 OPS_UNDO=1 OPS_TEST_HOST=airclient OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$U"; sleep 1
[[ $RC -eq 0 && $(last) == "ops-0.14.2: UNDO PASS"* && $(ver) == "0.11.2 0.11.3 - 0.14.0" && $(tree_fp "$H/Applications/Ops Web.app") == $CAPP && $(/usr/bin/plutil -extract ProgramArguments.0 raw "$LAW") == "$HXE" ]]; verdict "AirClient undo of 0.14.2: back on 0.14.0, the helper kept and still the LaunchAgent's program" $?
lnfresh
BLK=$B140 run_block wc-undo140 OPS_UNDO=1 OPS_TEST_HOST=airclient OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="APPROVE OPS 0.14.0 UNDO"; sleep 1
[[ $RC -eq 0 && $(last) == "ops-0.14.0: UNDO PASS"* && ! -e $H/Applications/Ops\ Web.app ]]; verdict "AirClient: the 0.14.0 undo still works afterwards (its helper unregistered and removed)" $?
stopair; lcdown; /bin/rm -f "$TCC/tcc-on"
[[ ! -e $HUBH/Applications/Ops\ Web.app ]]; verdict "AirHub still never gets Ops Web.app" $?

# 18. David's real path to 0.14.2: every Mac is on the shipped 0.14.1. Only ops-web moves (0.14.1 -> 0.14.2); ops-agent 0.11.4, Ops.app 0.12.2, ops-core 0.11.2, ops-collector 0.13.8, ops-tui 0.1.16 and Ops Web.app stay as they are.
print -r -- "== the shipped 0.14.1 first, then 0.14.2 (only ops-web moves), undo back to 0.14.1 =="
cp "$Z141" "$Z141.sha256" "$SAND/"; Z141SHA=$(/usr/bin/awk '{print $1}' "$Z141.sha256"); P141="APPROVE OPS 0.14.1 ${Z141SHA[1,8]}"
OLD141="0.11.2 0.11.4 0.13.8 0.14.1"; NEW142="0.11.2 0.11.4 0.13.8 0.14.2"
hostcode() { /usr/bin/curl -s -o /dev/null -m 3 -w '%{http_code}' -H "Host: $2" "http://127.0.0.1:$1/healthz" }
nohost() { printf 'GET /healthz HTTP/1.0\r\n\r\n' | /usr/bin/nc 127.0.0.1 $1 2>/dev/null | /usr/bin/head -1 | /usr/bin/awk '{print $2}' }
! answers 8090 && ! answers 8091; verdict "ports 8090 and 8091 are free before the 0.14.1 -> 0.14.2 runs" $?

# 18a. AirHub
mkhome k141 airhub 0.12.3 1; verdict "fixture AirHub for the 0.14.1 -> 0.14.2 path" $?
mkdir -p "$H/.local/share/sshush" "$H/.ssh"; print -r -- 'state_dir = "~/.local/share/ops-centre/state"' > "$H/.config/ops-centre/collector.toml"
print -r -- none > "$H/.lcstub/net.secondbrain.ops-collector.pid"
CACHEDIR=$H/.local/share/ops-centre/state CACHEHM=$H/.config/ops-centre/hostmap.json; mkcache "$CACHEDIR" "$CACHEHM"
BLK=$B141 run_block x-old141 OPS_ZIP="$SAND/${Z141:t}" OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TEST_SSHUSH="$FAKESSH" OPS_TYPED="$P141"
[[ $RC -eq 0 && $(last) == "ops-0.14.1: PASS on airhub"* && $(ver) == "$OLD141" && -d $V.before-s32.1 ]]; verdict "AirHub: the shipped 0.14.1 block installs 0.14.1 here (David's state, with its before-s32.1 backups)" $?
[[ $(hostcode 8090 evil.example) == 421 && $(/usr/bin/curl -s -m 3 http://127.0.0.1:8090/healthz) == *'"version": "0.14.1"'* && $(<"$H/.config/ops-centre/ops-app.json") == '{"url": "http://127.0.0.1:8090/"}' ]]; verdict "AirHub on 0.14.1: its ops-web 0.14.1 answers (Host allowlist on); its ops-app.json names 8090" $?
lv=$H/.config/ops-centre/ops-web-live.json; LA=$H/Library/LaunchAgents/net.secondbrain.ops-web.plist
B5LV=$(fsha "$lv"); B5LA=$(fsha "$LA"); B5TOML=$(fsha "$H/.config/ops-centre/collector.toml"); B5APP=$(tree_fp "$H/Applications/Ops.app")
B5BK=$(tree_fp "$V.before-s32.1"); B5OBK=$(tree_fp "$H/.local/share/ops-centre/Ops.app.before-s32.1")
: > "$H/.lcstub/calls"
run_block x-up142 OPS_ZIP="$RZ" OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$SW156" OPS_TEST_SSHUSH="$FAKESSH" OPS_TYPED="$P"
[[ $RC -eq 0 && $(last) == "$(passline airhub 8090)" && $(ver) == "$NEW142" && $(appv) == 0.12.2 ]] && "$V/bin/python" -m pip check >/dev/null 2>&1; verdict "AirHub 0.14.1 -> 0.14.2 (swap 1.56M, info only): PASS; ops-web 0.14.2 (ops-agent 0.11.4, Ops.app 0.12.2, ops-core 0.11.2 and ops-collector 0.13.8 kept), pip check clean" $?
[[ $OUT == *"install ops_web-0.14.2"* && $OUT != *"install ops_collector"* && $OUT != *"install ops_agent"* && $OUT != *"install ops_core"* && $OUT != *"install huddy_theme"* && $OUT != *"install ops_tui"* && $OUT == *"ops-web Host allowlist: 127.0.0.1 / localhost / [::1] only; a foreign Host header gets 421 (checked)"* ]]; verdict "AirHub 0.14.1 -> 0.14.2: ops-agent and ops-web are installed (core, collector, huddy-theme, ops-tui are not); the Host allowlist still proved" $?
[[ $(<"$H/.config/ops-centre/ops-app.json") == '{"url": "http://127.0.0.1:8090/"}' && $OUT == *"Ops.app reads 127.0.0.1:8090 (this Mac's ops-web; ops-app.json checked)"* ]]; verdict "AirHub 0.14.2: Ops.app's port file names 8090 (this Mac's ops-web)" $?
"$V/bin/python" "$SAND/tbroute.py" collector "$SAND" > "$SAND/tb-airhub-142.txt" 2>&1; verdict "AirHub 0.14.2 (installed packages): a no_thunderbolt pair tries Thunderbolt first, Wi-Fi second; the bridge step uses each Mac's own reported bridge address" $?
[[ $(hostcode 8090 127.0.0.1:8090) == 200 && $(hostcode 8090 localhost:8090) == 200 && $(hostcode 8090 localhost) == 200 && $(hostcode 8090 127.0.0.1) == 200 && $(hostcode 8090 '[::1]:8090') == 200 && $(hostcode 8090 LOCALHOST:8090) == 200 ]]; verdict "AirHub 0.14.2: ops-web answers Host 127.0.0.1 / localhost / [::1], with or without :8090 (200)" $?
[[ $(hostcode 8090 evil.example) == 421 && $(hostcode 8090 evil.example:8090) == 421 && $(hostcode 8090 localhost:8091) == 421 && $(hostcode 8090 0.0.0.0:8090) == 421 && $(hostcode 8090 airhub.local:8090) == 421 && $(nohost 8090) == 421 ]]; verdict "AirHub 0.14.2: a foreign name, a LAN name, another port, 0.0.0.0 or no Host header at all gets 421 Misdirected Request" $?
[[ $(/usr/bin/curl -s -m 3 -H 'Host: evil.example' http://127.0.0.1:8090/) == '{"error":"misdirected"'* && $(/usr/bin/curl -s -m 3 -H 'Host: evil.example' http://127.0.0.1:8090/api/state) != *'"hosts"'* ]]; verdict "AirHub 0.14.2: the 421 body is a short JSON error; no page or fleet data goes to a foreign Host" $?
[[ -d $V.before-s33.2 && -d $H/.local/share/ops-centre/Ops.app.before-s33.2 && $(tree_fp "$V.before-s32.1") == $B5BK && $(tree_fp "$H/.local/share/ops-centre/Ops.app.before-s32.1") == $B5OBK ]]; verdict "AirHub 0.14.1 -> 0.14.2: new before-s33.2 backups; the 0.14.1 backups (before-s32.1) untouched" $?
[[ ! -e "$H/Applications/Ops Web.app" && $OUT != *"step: Local Network"* ]] && answers 8090 && ! answers 8091; verdict "AirHub 0.14.1 -> 0.14.2: no Ops Web.app, no Local Network step; ops-web 0.14.2 answers on 8090" $?
CSS142=$(/usr/bin/curl -s -m 5 http://127.0.0.1:8090/static/ops.css); JS142=$(/usr/bin/curl -s -m 5 http://127.0.0.1:8090/static/ops.js); [[ $CSS142 == *"/* ops-web 0.14.1 */"* && $CSS142 == *".keys .kx th, .keys .kx td, .keys .kx td:first-child { white-space: normal;"* && $CSS142 == *"0.13.10: the Computer actions panel never covers card content"* && $JS142 == *"classList.toggle('pin', pin)"* && $JS142 == *"github-dark"* ]] && "$V/bin/python" -c 'from ops_web.view import BOT_KEY_HINT; from ops_core.swaplimits import WARN_MB, STOP_MB, MODEL_GUARD_MB, fmt_mb; assert "ops-read installer" in BOT_KEY_HINT and "Not SSHush Install on host" in BOT_KEY_HINT and (WARN_MB, STOP_MB, MODEL_GUARD_MB) == (1024.0, 4096.0, 300.0) and fmt_mb(1105.9) == "1.08 GB"'; verdict "AirHub 0.14.2: the page serves the 0.14.2 stylesheet and script (old GitHub Dark links open Slate), keeps the 0.13.10 panel pinning; the BotMachine key hint names the ops-read installer; one swap threshold source (amber 1 GB, red 4 GB, model load guard 300 MB)" $?
"$V/bin/python" -c 'from ops_web import mirror, state; assert mirror.KEEP_FETCHES == 3 and state.HOLD_S == 90.0' && [[ $(/usr/bin/curl -s -m 5 http://127.0.0.1:8090/) == *'<script src="/static/ops.js" defer blocking="render"></script></head>'* ]]; verdict "AirHub 0.14.2 (item 16): the first paint waits for ops.js (nothing moves after it); the mirror keeps a missing cache file for 3 fetches; the cache reader keeps a Mac's last complete entry for 90 s" $?
"$V/bin/python" -c 'from ops_agent.probes import bridge_link_from as f; up = "bridge0: flags=8863<UP,RUNNING> mtu 1500\n\tmember: en1 flags=3<LEARNING,DISCOVER>\nen1: flags=8963<UP> mtu 1500\n\tstatus: active\n"; out = up.replace("status: active", "status: inactive"); assert f(out, "", lambda a: True) == "down" and f(up, "", lambda a: True) == "up" and f(None, None) == "unknown" and f("", "") == "down"' && [[ $JS142 == *"opsTheme"* && $(/usr/bin/curl -s -m 5 http://127.0.0.1:8090/static/boot.js) == *"opsTheme"* ]]; verdict "AirHub 0.14.2: ops-agent 0.11.4 says down when bridge0 outlives the cable (member port inactive), up when a port is active; the page script reads one theme source (opsTheme)" $?
[[ $OUT == *"step: BotMachine host key for the collector (AirHub)"* && $OUT == *"botmachine: host key SHA256:NSSnL1xOOJ1eUHxhMaVSJ5vOxU468zCk7hWJuebQdmU already pinned for the collector"* && $(/usr/bin/awk '{print $1, $2}' "$H/.config/ops-centre/collector-known_hosts") == "ops-botmachine ssh-ed25519" && $OUT == *"collector check: "* ]]; verdict "AirHub 0.14.1 -> 0.14.2: BotMachine's host key pinned by 0.14.1 is found and kept (nothing written); the collector check of BotMachine runs and is reported" $?
"$V/bin/python" "$SAND/tmcheck.py" two > "$SAND/tm-two-142b.txt" 2>&1; verdict "AirHub 0.14.2: ops-collector 0.13.8 keeps the Time Machine reading (latestbackup -d <mount point> for each mounted disk, the newest wins)" $?
run_block x-rerun142 OPS_ZIP="$RZ" OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TEST_SSHUSH="$FAKESSH"
[[ $RC -eq 0 && $OUT == *"already 0.14.2 here, nothing to install"* && $(last) == "$(passline airhub 8090)" ]]; verdict "AirHub rerun of 0.14.2: no phrase, nothing reinstalled, PASS" $?
run_block x-undo142 OPS_UNDO=1 OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$U"; sleep 1
[[ $RC -eq 0 && $(last) == "ops-0.14.2: UNDO PASS (back to ops-agent 0.11.4 and Ops.app 0.12.2 on airhub)" && $(ver) == "$OLD141" && $(tree_fp "$H/Applications/Ops.app") == $B5APP && $(fsha "$H/.config/ops-centre/collector.toml") == $B5TOML && $(fsha "$lv") == $B5LV && $(fsha "$LA") == $B5LA ]]; verdict "AirHub undo of 0.14.2: back to 0.14.1 exactly (packages, Ops.app, collector.toml, live config, LaunchAgent byte-identical)" $?
[[ ! -e $V.before-s33.2 && ! -e $H/.local/share/ops-centre/Ops.app.before-s33.2 && $(tree_fp "$V.before-s32.1") == $B5BK ]] && "$V/bin/python" -m pip check >/dev/null 2>&1; verdict "AirHub undo of 0.14.2: backups consumed, the 0.14.1 backups untouched, pip check clean" $?
for i in 1 2 3 4 5 6 7 8; do answers 8090 && break; sleep 1; done; answers 8090 && [[ $(/usr/bin/curl -s -m 3 http://127.0.0.1:8090/healthz) == *'"version": "0.14.1"'* && $(<"$H/.config/ops-centre/ops-app.json") == '{"url": "http://127.0.0.1:8090/"}' ]]; verdict "AirHub after the undo: ops-web 0.14.1 answers on 8090 again and 0.14.1's ops-app.json is back" $?
BLK=$B141 run_block x-undo141 OPS_UNDO=1 OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="APPROVE OPS 0.14.1 UNDO"; sleep 1
[[ $RC -eq 0 && $(last) == "ops-0.14.1: UNDO PASS (back to ops-agent 0.10.4 and Ops.app 0.11.2 on airhub)" && $(ver) == "0.10.3 0.10.4 0.12.2 0.12.3" ]]; verdict "AirHub: the 0.14.1 undo still works after 0.14.2 was undone (back to 0.12.3)" $?
lcdown

# 18b. AlphaPro (has the ops-collector package, does not run it)
CACHEDIR=$HUBH/.local/share/ops-centre/state CACHEHM=$HUBH/.config/ops-centre/hostmap.json
mkhome m141 alphapro 0.12.3 0; verdict "fixture AlphaPro (ops-collector package present, not running) for the 0.14.1 -> 0.14.2 path" $?
startair; : > "$DECOYLOG"
BLK=$B141 run_block xa-old141 "${CL[@]}" OPS_MIRROR_BUNDLE="$MBUN" OPS_ZIP="$SAND/${Z141:t}" OPS_TEST_HOST=alphapro OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$P141"
[[ $RC -eq 0 && $(last) == "ops-0.14.1: PASS on alphapro"* && $(ver) == "$OLD141" ]]; verdict "AlphaPro: the shipped 0.14.1 block installs 0.14.1 here" $?
lv=$H/.config/ops-centre/ops-web-live.json; LA=$H/Library/LaunchAgents/net.secondbrain.ops-web.plist
A5LV=$(fsha "$lv"); A5LA=$(fsha "$LA"); A5APP=$(tree_fp "$H/Applications/Ops.app")
run_block xa-up142 "${CL[@]}" OPS_MIRROR_BUNDLE="$MBUN" OPS_ZIP="$RZ" OPS_TEST_HOST=alphapro OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$P"
[[ $RC -eq 0 && $(last) == "$(passline alphapro 8091)" && $(ver) == "$NEW142" && $OUT == *"install ops_web-0.14.2"* && $OUT != *"install ops_collector"* && $OUT != *"install ops_agent"* && $(<"$H/.config/ops-centre/ops-app.json") == '{"url": "http://127.0.0.1:8091/"}' && ! -e "$H/Applications/Ops Web.app" ]] && answers 8091 && [[ $(hostcode 8091 evil.example) == 421 && $(hostcode 8091 localhost:8091) == 200 && $(hostcode 8091 127.0.0.1:8090) == 421 ]]; verdict "AlphaPro 0.14.1 -> 0.14.2: PASS; ops-web 0.14.2 on 8091 refuses a foreign Host or the wrong port (421); no Ops Web.app" $?
[[ ! -s $DECOYLOG ]]; verdict "AlphaPro 0.14.2: its own 127.0.0.1:8090 was never asked (the data still comes from AirHub over ssh)" $?
run_block xa-undo142 OPS_UNDO=1 OPS_TEST_HOST=alphapro OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$U"; sleep 1
[[ $RC -eq 0 && $(last) == "ops-0.14.2: UNDO PASS (back to ops-agent 0.11.4 and Ops.app 0.12.2 on alphapro)" && $(ver) == "$OLD141" && $(fsha "$lv") == $A5LV && $(fsha "$LA") == $A5LA && $(tree_fp "$H/Applications/Ops.app") == $A5APP ]]; verdict "AlphaPro undo of 0.14.2: back to 0.14.1 exactly" $?
stopair; lcdown

# 18c. AirClient (no ops-collector) running ops-web through the helper
mkhome n141 airclient 0.12.3 0; verdict "fixture AirClient (no collector) for the 0.14.1 -> 0.14.2 path" $?
"$V/bin/python" -m pip uninstall -q -y ops-collector >/dev/null 2>&1; /bin/rm -f "$H/.local/bin/ops-collector"
TCC=$H/.lcstub; print -r -- "Python.app" > "$TCC/tcc-allow"; : > "$TCC/tcc-prompts"; : > "$TCC/tcc-on"
LAW=$H/Library/LaunchAgents/net.secondbrain.ops-web.plist; HXE=$H/Applications/Ops\ Web.app/Contents/MacOS/ops-web-launch
startair; : > "$DECOYLOG"; : > "$LSLOG"
clicker & CLK=$!
lnfresh
BLK=$B141 run_block xc-old141 "${CL[@]}" "${LNENV[@]}" OPS_MIRROR_BUNDLE="$MBUN" OPS_ZIP="$SAND/${Z141:t}" OPS_TEST_HOST=airclient OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$P141"
wait $CLK
[[ $RC -eq 0 && $(last) == "ops-0.14.1: PASS on airclient"* && $(ver) == "0.11.2 0.11.4 - 0.14.1" && -d $H/Applications/Ops\ Web.app && $(/usr/bin/plutil -extract ProgramArguments.0 raw "$LAW") == "$HXE" ]]; verdict "AirClient: the shipped 0.14.1 block installs the helper and PASSes after the Allow (David's state)" $?
CAPP=$(tree_fp "$H/Applications/Ops Web.app"); CLAUNCH=$(fsha "$HXE")
: > "$LSLOG"; : > "$TCC/tcc-prompts"; lnfresh
run_block xc-up142 "${CL[@]}" "${LNENV[@]}" OPS_MIRROR_BUNDLE="$MBUN" OPS_ZIP="$RZ" OPS_TEST_HOST=airclient OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$P"
[[ $RC -eq 0 && $(last) == "$(passline airclient 8091)" && $(ver) == "0.11.2 0.11.4 - 0.14.2" && $OUT == *"install ops_web-0.14.2"* && $OUT != *"APPROVE OPS 0.14.2 LOCAL NETWORK"* ]] && [[ $(hostcode 8091 evil.example) == 421 && $(hostcode 8091 localhost:8091) == 200 ]]; verdict "AirClient 0.14.1 -> 0.14.2: PASS with one approval; ops-web 0.14.2 (started through the helper) refuses a foreign Host (421)" $?
[[ $OUT == *"already in ~/Applications and identical to the one in the zip, kept"* && $(tree_fp "$H/Applications/Ops Web.app") == $CAPP && $CAPP == $(tree_fp "$R134/app/Ops Web.app") && $(fsha "$HXE") == $CLAUNCH && $(/usr/bin/plutil -extract ProgramArguments.0 raw "$LAW") == "$HXE" && $(/usr/bin/plutil -extract AssociatedBundleIdentifiers.0 raw "$LAW") == net.secondbrain.ops-web-helper && ! -s $TCC/tcc-prompts && ! -s $DECOYLOG ]]; verdict "AirClient: the 0.14.1 helper is kept byte-identical (same as the 0.14.2 zip's), still starts ops-web, macOS is not asked again" $?
lnfresh
run_block xc-undo142 OPS_UNDO=1 OPS_TEST_HOST=airclient OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$U"; sleep 1
[[ $RC -eq 0 && $(last) == "ops-0.14.2: UNDO PASS"* && $(ver) == "0.11.2 0.11.4 - 0.14.1" && $(tree_fp "$H/Applications/Ops Web.app") == $CAPP && $(/usr/bin/plutil -extract ProgramArguments.0 raw "$LAW") == "$HXE" ]]; verdict "AirClient undo of 0.14.2: back on 0.14.1, the helper kept and still the LaunchAgent's program" $?
lnfresh
BLK=$B141 run_block xc-undo141 OPS_UNDO=1 OPS_TEST_HOST=airclient OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="APPROVE OPS 0.14.1 UNDO"; sleep 1
[[ $RC -eq 0 && $(last) == "ops-0.14.1: UNDO PASS"* && ! -e $H/Applications/Ops\ Web.app ]]; verdict "AirClient: the 0.14.1 undo still works afterwards (its helper unregistered and removed)" $?
stopair; lcdown; /bin/rm -f "$TCC/tcc-on"
[[ ! -e $HUBH/Applications/Ops\ Web.app ]]; verdict "AirHub still never gets Ops Web.app" $?

print -r -- "== wrapper (scp replaced by a local copy; everything else as pasted) =="
H=$HUBH V=$HUBV
mkdir -p "$SAND/bm"; cp "$B" "$SAND/bm/"
/usr/bin/sed "s#/usr/bin/scp -q \"\$H:/Users/Shared/GrokProjects/ops-centre/s33-fixes-0.14.2/paste-blocks/\$N\"#/bin/cp \"$SAND/bm/\$N\"#" "$WR" > "$SAND/wrap-local.zsh"
! /usr/bin/grep -q 'scp' "$SAND/wrap-local.zsh" && (( $(/usr/bin/diff "$WR" "$SAND/wrap-local.zsh" | /usr/bin/grep -c '^[<>]') == 2 )); verdict "wrapper copy for the test: only the scp line differs" $?
wrun() { mkcache "$HUBH/.local/share/ops-centre/state" "$HUBH/.config/ops-centre/hostmap.json"; OUT=$(cd "$SAND" && /usr/bin/env -i HOME="$H" USER="$USER" PATH=/usr/bin:/bin:/usr/sbin:/sbin TMPDIR="${TMPDIR:-/tmp}" OPS_OLLAMA_URL="$DEAD" OPS_WEB_URL="$DEAD" OPS_ZIP="$RZ" OPS_TEST_BM_HOST=127.0.0.1 OPS_TEST_HOST=airhub OPS_TEST_LAUNCHCTL="$LC" OPS_TEST_LSREGISTER="$LSR" OPS_TEST_SSHUSH="$FAKESSH" "$@" /bin/zsh -f "$SAND/wrap-local.zsh" < /dev/null 2>&1); RC=$?; print -r -- "--- wrapper (rc=$RC)" >> "$OUTS"; print -r -- "$OUT" >> "$OUTS"; }
wrun OPS_TEST_SWAPUSAGE="$SW156"
[[ $RC -eq 0 && $OUT == *"used = 1.56M"* && $OUT == *"does not stop on swap"* && $OUT == *"the ops-web LaunchAgent was not loaded: loaded it again"* && $(last) == "$(passline airhub 8090)" ]] && answers 8090
verdict "wrapper: swap 1.56M info only, sha256 OK, runs the block; a stopped LaunchAgent is loaded again; PASS last line" $?
(( $(print -r -- "$OUT" | /usr/bin/grep -c '^step: pre-check') == 1 && $(print -r -- "$OUT" | /usr/bin/grep -c '^swap: ') == 1 )) && [[ $OUT != *'//ops-s332'* && $OUT == *"step: fetch block-ops-0.14.2.zsh"* ]]; verdict "wrapper + block: the pre-check prints once (the block's) and no path has a doubled slash" $?
wrun OPS_TEST_SWAPUSAGE="$NOSWAP"
[[ $RC -eq 0 && $(last) == "$(passline airhub 8090)" ]]; verdict "wrapper: rerun PASS" $?
print -r -- "# altered" >> "$SAND/bm/${B:t}"
wrun OPS_TEST_SWAPUSAGE="$NOSWAP"
[[ $RC -ne 0 && $(last) == "STOP: block-ops-0.14.2.zsh does not match its sha256. Nothing changed." && $OUT != *"this Mac:"* ]]; verdict "wrapper: altered block is refused before it runs" $?
lcdown

print -r -- "== hygiene =="
! /usr/bin/sed 's/127\.0\.0\.1//g' "$OUTS" | /usr/bin/grep -qE '(^|[^0-9.])([0-9]{1,3}\.){3}[0-9]{1,3}([^0-9.]|$)'; verdict "no address other than loopback in any block output" $?
! /usr/bin/grep -qE 'ssh-ed25519 AAAA|PRIVATE KEY|key=|169[.]254' "$OUTS"; verdict "no key text in any block output" $?
realmap > "$SAND/map-after"; /usr/bin/cmp -s "$SAND/map-before" "$SAND/map-after"; verdict "real launchd disabled map byte-identical (no label added)" $?
reallist > "$SAND/list-after"; /usr/bin/cmp -s "$SAND/list-before" "$SAND/list-after"; verdict "real launchd: no net.secondbrain job added or removed" $?
! answers 8090 && ! answers 8091; verdict "no test ops-web left running" $?
stopsshd; ! /usr/bin/nc -z 127.0.0.1 $SSHP 2>/dev/null; verdict "the test sshd is stopped" $?
(( $(stages) == stages_before )); verdict "every run removed its \${TMPDIR:-/tmp} staging folder" $?
[[ $(tree_fp "$HOME/Applications/Ops.app") == $REALAPP ]]; verdict "BotMachine's own ~/Applications/Ops.app untouched" $?
[[ $(tree_fp "$HOME/Applications/Ops Web.app") == $REALHELPER ]]; verdict "BotMachine's own ~/Applications has no Ops Web.app added" $?
if [[ ${OPS_TB_KEEP:-0} == 1 ]]; then print -r -- "kept $SAND"; else rm -rf "$SAND"; fi
print -r -- "test-blocks-s33-0.14.2: $pass passed, $fail failed"
(( fail == 0 ))
