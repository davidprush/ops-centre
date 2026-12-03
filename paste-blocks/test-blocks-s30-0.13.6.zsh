#!/bin/zsh
# Harness for the Ops Centre 0.13.6 universal block (block-ops-0.13.6.zsh, S26-S30) and its fetch wrapper
# (wrapper-ops-0.13.6.zsh). Install and update blocks report swap as info only and never stop on it (David, t80u).
# BotMachine only; never contacts another host; never calls the real launchctl. Throwaway HOMEs under ${TMPDIR:-/tmp}:
# AirHub on 0.12.3 (the released state), AirHub on 0.12.1, AirHub on 0.11.0 (collector too old: STOP), AlphaPro and AirClient
# on 0.12.3 packages (no ops-web yet). launchctl is a stub (OPS_TEST_LAUNCHCTL) that really starts the ops-web LaunchAgent's
# ProgramArguments, so the block's healthz check talks to a real ops-web 0.13.6 on 127.0.0.1:8090 / 8091.
# Usage: test-blocks-s30-0.13.6.zsh <python 3.13> <s30-0.13.6.zip> <s26-0.12.3.zip> <s25-0.12.1.zip> <s24-0.11.0.zip> <s27-0.13.0.zip> <block-ops-0.13.0.zsh> <dev-venv python> <s28-0.13.1.zip> <block-ops-0.13.1.zsh> <s29-0.13.2.zip> <block-ops-0.13.2.zsh> <s30-0.13.3.zip> <block-ops-0.13.3.zsh> <s30-0.13.4.zip> <block-ops-0.13.4.zsh> <s30-0.13.5.zip> <block-ops-0.13.5.zsh>
set -u
PY=${1:a} ZIP=${2:a} Z123=${3:a} Z121=${4:a} Z11=${5:a} Z130=${6:a} OLDB=${7:a} DEVPY=${8:a} Z131=${9:a} B131=${10:a} Z132=${11:a} B132=${12:a} Z133=${13:a} B133=${14:a} Z134=${15:a} B134=${16:a} Z135=${17:a} B135=${18:a}
here=${0:A:h}
B=$here/block-ops-0.13.6.zsh
WR=$here/wrapper-ops-0.13.6.zsh
pass=0 fail=0
ok()  { print -r -- "PASS  $1"; (( pass++ )) }
bad() { print -r -- "FAIL  $1"; (( fail++ )) }
verdict() { if (( $2 == 0 )); then ok "$1"; else bad "$1"; [[ -n ${OUT:-} ]] && print -r -- "$OUT" | tail -14 | cut -c1-240 | /usr/bin/sed "s#$HOME#~#g"; fi }
SAND=$(mktemp -d "${TMPDIR:-/tmp}/ops-s30d-blocks.XXXXXX")
stages() { print -rl -- "${TMPDIR:-/tmp}"/ops-s306-block.*(N) "${TMPDIR:-/tmp}"/ops-s306-wrap.*(N) "${TMPDIR:-/tmp}"/ops-s304-block.*(N) "${TMPDIR:-/tmp}"/ops-s305-block.*(N) | /usr/bin/grep -c . }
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
for f in "$B" "$WR"; do
  pre=$(/usr/bin/grep -n 'vm.swapusage' "$f" | head -1 | cut -d: -f1)
  act=$(/usr/bin/grep -nE 'mktemp|scp |pip install|ditto|/bin/mv|/bin/rm' "$f" | head -1 | cut -d: -f1)
  /usr/bin/grep -q 'bridge0' "$f" && /usr/bin/grep -q '/api/version' "$f" && (( pre < act )); verdict "${f:t}: pre-check (docked, Ollama, swap) before any staging, fetch or change" $?
done
! /usr/bin/grep -qF "STOP: swap in use" "$B" "$WR" && /usr/bin/grep -qF "does not stop on swap" "$B" && /usr/bin/grep -qF "does not stop on swap" "$WR"
verdict "block + wrapper: swap is reported as info only (does not stop)" $?
/usr/bin/grep -q 'APPROVE OPS 0.13.6 ${zsha\[1,8\]}' "$B" && /usr/bin/grep -q 'APPROVE OPS 0.13.6 UNDO' "$B"; verdict "block: typed approval for the change and for the undo" $?
/usr/bin/grep -q 'airhub\*) MAC=airhub' "$B" && /usr/bin/grep -q 'alphapro\*) MAC=alphapro' "$B" && /usr/bin/grep -q 'airclient\*) MAC=airclient' "$B"; verdict "block: one universal block, detects AirHub / AlphaPro / AirClient" $?
/usr/bin/grep -qx '  BMH=david@botmachine' "$B" && /usr/bin/grep -qx '  BMH=$BMH.local' "$B"; verdict "block: fallback scp host is david@botmachine.local (built in two steps)" $?
want=$(/usr/bin/awk -F= '/^  WANT=/ {print $2}' "$WR"); got=$(/usr/bin/shasum -a 256 "$B" | /usr/bin/cut -c1-64)
[[ $want == $got ]] && /usr/bin/grep -qx '  H=david@botmachine' "$WR" && /usr/bin/grep -qx '  H=$H.local' "$WR" && /usr/bin/grep -q 'mktemp -d "${TMPDIR:-/tmp}/ops-s306-wrap' "$WR" && /usr/bin/grep -q '/bin/zsh -f "$D/$N"' "$WR"
verdict "wrapper: fetches from david@botmachine.local into \${TMPDIR:-/tmp}, pinned to the block's sha256, runs it with /bin/zsh -f" $?
/usr/bin/grep -q 'mktemp -d "${TMPDIR:-/tmp}/ops-s306-block' "$B"; verdict "block: staging only in \${TMPDIR:-/tmp}" $?
/usr/bin/grep -q 'restore_all' "$B" && /usr/bin/grep -q 'Ops.app is open. Quit it' "$B"; verdict "block: failed install restores; refuses while Ops.app is open" $?
(( $(/usr/bin/grep -c '/bin/launchctl' "$B") == 1 )) && /usr/bin/grep -q 'LCTL=${OPS_TEST_LAUNCHCTL:-/bin/launchctl}' "$B"; verdict "block: every launchctl call goes through \$LCTL" $?
! /usr/bin/grep -qE '0\.0\.0\.0|--host "?\$|allow_live' "$B"; verdict "block: no wildcard bind, no host variable, never turns on live research" $?

! /usr/bin/grep -qE 'mirror_source|OPS_MIRROR_SOURCE|:8090' "$B"; verdict "block: no loopback mirror source and no port 8090 fetch (the 0.13.1 design error)" $?
/usr/bin/grep -q 'restrict,command=' "$B" && /usr/bin/grep -q 'ops-mirror-export' "$B" && /usr/bin/grep -q 'restore_extra' "$B"; verdict "block: one restrict,command line, restored by undo" $?
! /usr/bin/grep -qE '169[.]254|192[.]168|10[.]0[.]' "$B" "$WR"; verdict "block + wrapper: no house address" $?

/usr/bin/grep -q 'APPROVE OPS 0.13.6 LOCAL NETWORK' "$B" && /usr/bin/grep -q 'step: Local Network' "$B" && /usr/bin/grep -q 'Privacy & Security > Local Network' "$B" && /usr/bin/grep -q 'AssociatedBundleIdentifiers' "$B"; verdict "block: the Local Network step names the setting, has its own phrase, links the bundle id" $?
/usr/bin/grep -q 'helper-created' "$B" && /usr/bin/grep -q 'Ops Web.app: unregistered from Launch Services and removed' "$B"; verdict "block: undo removes the helper app it put in ~/Applications" $?
(( $(/usr/bin/grep -c 'LaunchServices.framework/Support/lsregister' "$B") == 1 )) && /usr/bin/grep -q 'LSR=${OPS_TEST_LSREGISTER:-' "$B" && /usr/bin/grep -q '"$LSR" -f "$HAPP"' "$B" && /usr/bin/grep -q '"$LSR" -u "$HAPP"' "$B"; verdict "block: Launch Services registration (-f after the install, -u before the removal) goes through \$LSR" $?
! /usr/bin/grep -qE '/usr/bin/tmutil|startbackup' "$B"; verdict "block: the block itself never calls tmutil" $?
/usr/bin/grep -q 'ops-collector is not 0.13.5 in venv-s24' "$B" && /usr/bin/grep -q 'latestbackup -d <mount point>' "$B"; verdict "block: the check step confirms ops-collector 0.13.5 where the collector package is present" $?
/usr/bin/grep -q 'huddy-theme 0.2.1 ops-web 0.13.6)' "$B" && /usr/bin/grep -q 'WANT+=(ops-tui 0.1.16)' "$B" && /usr/bin/grep -q 'WANT+=(ops-collector 0.13.5)' "$B"; verdict "block: ops-web 0.13.6 and ops-tui 0.1.16 move; ops-collector stays 0.13.5" $?
/usr/bin/grep -q "Host: evil.example" "$B" && /usr/bin/grep -q 'hc == 421' "$B"; verdict "block: the check step proves the Host allowlist (a foreign Host header must get 421, else STOP)" $?

print -r -- "== fixtures =="
unz() { local d=$SAND/z-${1:t:r}; [[ -d $d ]] || { mkdir -p "$d"; /usr/bin/ditto -x -k "$1" "$d"; }; print -r -- $d/*(/[1]) }
R123=$(unz $Z123); R121=$(unz $Z121); R11=$(unz $Z11); R133=$(unz $Z133); R134=$(unz $ZIP); R134S=$(unz $Z134); R135S=$(unz $Z135)
/usr/bin/cmp -s "$R133/app/Ops Web.app/Contents/MacOS/ops-web-launch" "$R134/app/Ops Web.app/Contents/MacOS/ops-web-launch" && [[ $(tree_fp "$R133/app/Ops Web.app") == $(tree_fp "$R134/app/Ops Web.app") ]]; verdict "Ops Web.app in this zip is byte-identical to the one in 0.13.3 (same identity for macOS, so no new prompt)" $?
cshow() { /usr/bin/codesign -dvvv "$1" 2>&1 | /usr/bin/grep -E '^(Identifier|CDHash|TeamIdentifier|Signature)=' }
/usr/bin/cmp -s "$R134S/app/Ops Web.app/Contents/MacOS/ops-web-launch" "$R134/app/Ops Web.app/Contents/MacOS/ops-web-launch" && [[ $(tree_fp "$R134S/app/Ops Web.app") == $(tree_fp "$R134/app/Ops Web.app") && $(/usr/bin/plutil -extract CFBundleIdentifier raw "$R134/app/Ops Web.app/Contents/Info.plist") == net.secondbrain.ops-web-helper && $(/usr/bin/plutil -extract CFBundleIdentifier raw "$R134S/app/Ops Web.app/Contents/Info.plist") == net.secondbrain.ops-web-helper && -n $(cshow "$R134/app/Ops Web.app") && $(cshow "$R134/app/Ops Web.app") == $(cshow "$R134S/app/Ops Web.app") ]] && /usr/bin/codesign --verify --strict "$R134/app/Ops Web.app" 2>/dev/null; verdict "Ops Web.app in this zip is byte-identical to the one in the shipped 0.13.4 zip (same bundle id net.secondbrain.ops-web-helper, same signature: Identifier and CDHash)" $?
/usr/bin/cmp -s "$R135S/app/Ops Web.app/Contents/MacOS/ops-web-launch" "$R134/app/Ops Web.app/Contents/MacOS/ops-web-launch" && [[ $(tree_fp "$R135S/app/Ops Web.app") == $(tree_fp "$R134/app/Ops Web.app") && $(/usr/bin/plutil -extract CFBundleIdentifier raw "$R134/app/Ops Web.app/Contents/Info.plist") == net.secondbrain.ops-web-helper && $(/usr/bin/plutil -extract CFBundleIdentifier raw "$R135S/app/Ops Web.app/Contents/Info.plist") == net.secondbrain.ops-web-helper && -n $(cshow "$R134/app/Ops Web.app") && $(cshow "$R134/app/Ops Web.app") == $(cshow "$R135S/app/Ops Web.app") ]] && /usr/bin/codesign --verify --strict "$R134/app/Ops Web.app" 2>/dev/null; verdict "Ops Web.app in this zip is byte-identical to the one in the shipped 0.13.5 zip (same bundle id net.secondbrain.ops-web-helper, same signature: Identifier and CDHash)" $?
distsame() { local f b; for f in "$R135S"/dist/*(.); do b=${f:t}; case $b in ops_web-*|ops_tui-*) ;; *) /usr/bin/cmp -s "$f" "$R134/dist/$b" || return 1 ;; esac; done; [[ -f $R134/dist/ops_web-0.13.6-py3-none-any.whl && -f $R134/dist/ops_tui-0.1.16-py3-none-any.whl && ! -e $R134/dist/ops_web-0.13.4-py3-none-any.whl && ! -e $R134/dist/ops_tui-0.1.15-py3-none-any.whl ]] }
distsame; verdict "zip: only ops-web 0.13.6 and ops-tui 0.1.16 are new in dist; every other file there is byte-identical to the shipped 0.13.5 zip's" $?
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
      print -rl -- "ops-web 0.13.6: starting (reading the live config)" "connect to 192.0.2.7 port 22 failed for airhub.local" "File /Users/someone/x.py line 3 Error secret=abcd1234" > "\$HOME/Library/Logs/ops-centre/ops-web.log"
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
        OPS_OLLAMA_URL="$DEAD" OPS_WEB_URL="$DEAD" OPS_TEST_LAUNCHCTL="$LC" OPS_TEST_LSREGISTER="$LSR" OPS_TEST_HOSTKEY_PUB="$HKPUB" "$@" /bin/zsh -f "${BLK:-$B}" < /dev/null 2>&1); RC=$?
  print -r -- "--- $label (rc=$RC)" >> "$OUTS"; print -r -- "$OUT" >> "$OUTS"
}
last() { local -a l; l=("${(@f)OUT}"); print -r -- "${l[-1]}" }
ZSHA=$(/usr/bin/awk '{print $1}' "$ZIP.sha256"); P="APPROVE OPS 0.13.6 ${ZSHA[1,8]}"; U="APPROVE OPS 0.13.6 UNDO"
NEW="0.11.0 0.11.1 0.13.5 0.13.6"
CL=(OPS_AIRHUB_HOST=127.0.0.1 OPS_AIRHUB_USER="$USER" OPS_TEST_MIRROR_PORT="$SSHP")
passline() { print -r -- "ops-0.13.6: PASS on $1 (ops-agent 0.11.1, ops-web 0.13.6 on 127.0.0.1:$2, page data live, Ops.app 0.11.3; next: the David test checklist)" }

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
[[ $OUT == *"install ops_core-0.11.0"* && $OUT == *"install ops_agent-0.11.1"* && $OUT == *"install ops_collector-0.13.5"* && $OUT == *"install ops_web-0.13.6"* && $OUT != *"install huddy_theme"* && $OUT == *"ops-web LaunchAgent (net.secondbrain.ops-web) on 127.0.0.1:8090 only"* && $OUT == *"Keys card: your SSHush state"* ]]
verdict "AirHub plan: core/agent 0.11.0, collector 0.13.5, web 0.13.6, huddy-theme already current, LaunchAgent on 127.0.0.1:8090, Keys card" $?
run_block missing-zip OPS_ZIP="$SAND/none.zip" OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP"
[[ $RC -ne 0 && $(last) == "STOP: missing release zip"*"david@botmachine.local"* ]]; verdict "missing zip: STOP (names david@botmachine.local)" $?
mkdir -p "$SAND/tamper"; cp "$RZ" "$SAND/tamper/"; print -r -- "0000000000000000000000000000000000000000000000000000000000000000  ${ZIP:t}" > "$SAND/tamper/${ZIP:t}.sha256"
run_block tampered OPS_ZIP="$SAND/tamper/${ZIP:t}" OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP"
[[ $RC -ne 0 && $(last) == "STOP: the release zip does not match its .sha256. Nothing changed." ]]; verdict "altered zip: STOP" $?
run_block wrong-phrase OPS_ZIP="$RZ" OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="APPROVE OPS 0.13.6 00000000"
[[ $RC -ne 0 && $(last) == "STOP: the phrase did not match. Nothing changed." && ! -e $V.before-s30.6 && $(ver) == "0.10.3 0.10.4 0.12.2 0.12.3" && $(tree_fp "$H/Applications/Ops.app") == $HUBAPP && $(fsha "$H/.config/ops-centre/collector.toml") == $HUBTOML ]]
verdict "wrong phrase: STOP, no backup, packages, Ops.app and collector.toml unchanged" $?
run_block undo-nothing OPS_UNDO=1 OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP"
[[ $RC -ne 0 && $(last) == "STOP: there is no venv-s24.before-s30.6 / Ops.app.before-s30.6 backup"* ]]; verdict "undo before any 0.13.6 upgrade: STOP" $?
mkdir -p "$V.before-s30.6"
run_block stale-backup OPS_ZIP="$RZ" OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$P"
[[ $RC -ne 0 && $(last) == "STOP: venv-s24.before-s30.6 or Ops.app.before-s30.6 already exists"* && $(ver) == "0.10.3 0.10.4 0.12.2 0.12.3" ]]; verdict "leftover backup folder: STOP, nothing changed" $?
rmdir "$V.before-s30.6"

print -r -- "== AirHub: upgrade from 0.12.3 =="
run_block hub-up OPS_ZIP="$RZ" OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$SW156" OPS_TEST_SSHUSH="$FAKESSH" OPS_TYPED="$P"
[[ $RC -eq 0 && $(last) == "$(passline airhub 8090)" ]]; verdict "AirHub upgrade (swap 1.56M, info only): expected last line" $?
[[ $(ver) == "$NEW" && $(appv) == 0.11.3 ]] && "$V/bin/python" -m pip check >/dev/null 2>&1; verdict "AirHub upgrade: ops-core/agent 0.11.0, collector 0.13.5, web 0.13.6, pip check clean" $?
[[ $OUT == *"ops-web: answering, 0.13.6 (deploy on, models on, keys on, launchers on)"* ]]; verdict "AirHub upgrade: the LaunchAgent's ops-web 0.13.6 answers healthz with deploy, models and keys on" $?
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
[[ $(tree_fp "$H/.local/share/ops-centre/Ops.app.before-s30.6") == $HUBAPP && -d $V.before-s30.6 && $(fsha "$H/.local/share/ops-centre/config.before-s30.6/collector.toml") == $HUBTOML ]]; verdict "AirHub upgrade: backups of venv-s24, Ops.app and collector.toml" $?
[[ $OUT == *"offline local view in Slate: OK"* && $OUT == *"ops-agent resolves in a clean zsh: ops-agent 0.11.1"* && $OUT == *"package author: David P. Rush (ops-agent metadata)"* ]]; verdict "AirHub upgrade: Slate local view, forced-command ops-agent, package author" $?
[[ $("$V/bin/python" -c 'from ops_agent.probes import volume_path; print(volume_path("NoSuchVolumeXyzzy", None))' 2>/dev/null) == None ]] && \
  "$V/bin/python" -c 'from ops_collector.tiles_extra import dirlume_installed, timemachine_status' >/dev/null 2>&1 && \
  [[ $("$V/bin/ops-agent" --version 2>/dev/null) == 0.11.1 ]]; verdict "AirHub upgrade: ops-agent 0.11.1 finds drives (Work, Models, an smb Work); ops-collector 0.13.5 has the Dirlume and Time Machine writers" $?
AP=$H/Applications/Ops.app; RS=$AP/Contents/Resources
[[ $(fsha "$RS/AppIcon.icns") == 8a047f127532530d4559051efcf1a4e0b97ab30166598daf043d30e0eb06cdf6 && $(fsha "$RS/Assets.car") == 4dfdde3b5d5a941ed05b65be47ca5176ac9eeaa1d84203754012b1b220c939ba && $(/usr/bin/plutil -extract CFBundleIconFile raw "$AP/Contents/Info.plist") == AppIcon && $(/usr/bin/plutil -extract CFBundleIconName raw "$AP/Contents/Info.plist") == AppIcon && $(/usr/bin/plutil -extract CFBundleShortVersionString raw "$AP/Contents/Info.plist") == 0.11.3 && $OUT == *"icon AppIcon in place"* ]] && /usr/bin/codesign --verify --deep --strict "$AP" 2>/dev/null && /usr/bin/assetutil -I "$RS/Assets.car" 2>/dev/null | /usr/bin/grep -q AppIcon; verdict "AirHub upgrade: Ops.app 0.11.3 carries the approved icon (icns and Assets.car sha256 as approved, both plist keys), signature valid, the icon resolves in the catalog" $?
AKF=$H/.ssh/authorized_keys
[[ -f $AKF && $(/usr/bin/grep -c . "$AKF") == 1 && $(<"$AKF") == 'restrict,command="/bin/sh '*'/.local/share/ops-centre/bin/ops-cache-export" ssh-ed25519 '*' ops-mirror-export' && $(stat -f %Lp "$AKF") == 600 && -s $H/.config/ops-centre/mirror-export/id_ed25519 && $(stat -f %Lp "$H/.config/ops-centre/mirror-export") == 700 && $OUT == *"authorized_keys: one line added"* && $OUT == *"mirror export: the forced command prints the collector cache: OK"* ]]; verdict "AirHub upgrade: one restrict,command line in authorized_keys, key pair 0700, the export prints the cache; ops-web still on 127.0.0.1 only" $?
/usr/bin/grep -q '<string>127.0.0.1</string>' "$LA" && ! /usr/bin/grep -q '0.0.0.0' "$LA" && [[ $(/usr/sbin/lsof -nP -iTCP -sTCP:LISTEN -a -p $(<"$H/.lcstub/net.secondbrain.ops-web.pid") 2>/dev/null | /usr/bin/awk 'NR>1 {print $9}' | /usr/bin/sort -u | /usr/bin/tr '\n' ' ') == '127.0.0.1:8090 ' ]]; verdict "AirHub upgrade: no new listener (ops-web listens on 127.0.0.1:8090 and nothing else)" $?
"$V/bin/ops-agent" models --json >/dev/null 2>&1 && /usr/bin/env -i HOME="$H" PATH=/usr/bin:/bin SSH_ORIGINAL_COMMAND="models --json" "$V/bin/ops-agent" read-only 2>/dev/null | "$PY" -c 'import json,sys; assert json.load(sys.stdin)["schema"]=="ops-models/1"'
verdict "AirHub: the ops-read forced command answers models --json (models feed)" $?

print -r -- "== AirHub: rerun, undo, upgrade again =="
run_block hub-rerun OPS_ZIP="$RZ" OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TEST_SSHUSH="$FAKESSH"
[[ $RC -eq 0 && $OUT == *"already 0.13.6 here, nothing to install"* && $(last) == "$(passline airhub 8090)" ]]; verdict "rerun: no phrase needed, nothing reinstalled, PASS" $?
run_block hub-undo-wrong OPS_UNDO=1 OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="APPROVE OPS 0.12.3 UNDO"
[[ $RC -ne 0 && $(ver) == "$NEW" ]] && answers 8090; verdict "undo, wrong phrase: STOP, still 0.13.6, ops-web still answering" $?
run_block hub-undo OPS_UNDO=1 OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$SW156" OPS_TYPED="$U"
sleep 1
[[ $RC -eq 0 && $(last) == "ops-0.13.6: UNDO PASS (back to ops-agent 0.10.4 and Ops.app 0.11.2 on airhub)" && $(ver) == "0.10.3 0.10.4 0.12.2 0.12.3" && $(tree_fp "$H/Applications/Ops.app") == $HUBAPP && ! -e $V.before-s30.6 && ! -e $H/.local/share/ops-centre/Ops.app.before-s30.6 ]]
verdict "undo (swap 1.56M, info only): 0.12.3 packages and Ops.app back byte-identical, backups consumed" $?
[[ ! -e $AKF && ! -e $H/.config/ops-centre/mirror-export && ! -e $H/.local/share/ops-centre/bin/ops-cache-export && ! -e $LA && ! -e $lv && ! -e $dl && ! -e $H/.local/share/ops-centre/actions-fleet && $(fsha "$H/.config/ops-centre/collector.toml") == $HUBTOML && ! -e $H/.local/share/ops-centre/config.before-s30.6 && ! -f $H/.lcstub/net.secondbrain.ops-web.pid ]] && ! answers 8090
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
[[ $RC -eq 0 && $(last) == "$(passline airhub 8090)" && $(ver) == "$NEW" && $(appv) == 0.11.3 && $OUT == *"Keys card: sshush not found, so it stays off"* && $OUT == *"keys off"* ]] && "$V/bin/python" -m pip check >/dev/null 2>&1
verdict "AirHub 0.12.1 -> 0.13.6: PASS, pip check clean; no sshush, so the Keys card stays off" $?
run_block hub121-undo OPS_UNDO=1 OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$U"
sleep 1
[[ $RC -eq 0 && $(ver) == "$v0" && $(tree_fp "$H/Applications/Ops.app") == $a0 ]] && ! answers 8090; verdict "AirHub 0.12.1: undo puts the 0.12.1 packages and Ops.app 0.11.0 back byte-identical, ops-web stopped" $?
lcdown

print -r -- "== AirHub on 0.11.0: collector too old =="
mkhome hubold airhub 0.11.0 1; verdict "fixture AirHub on 0.11.0" $?; CACHEDIR="" CACHEHM=""
v0=$(ver)
run_block hubold OPS_ZIP="$RZ" OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$P"
[[ $RC -ne 0 && $(last) == "STOP: AirHub runs ops-collector 0.10.0; 0.13.6 needs the 0.12.1 collector first"* && $(ver) == "$v0" ]]; verdict "AirHub with ops-collector 0.10.0: STOP, points to the 0.12.1 collector block" $?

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
  startair
  : > "$DECOYLOG"
  run_block $nm-up "${CL[@]}" OPS_MIRROR_BUNDLE="$HUBH/.config/ops-centre/mirror-export" OPS_ZIP="$RZ" OPS_TEST_HOST=$mac OPS_TEST_SWAPUSAGE="$SW156" OPS_TYPED="$P"
  [[ $RC -eq 0 && $(last) == "$(passline $mac 8091)" && $(ver) == "$NEW" && $(appv) == 0.11.3 && $OUT == *"deploy on, models on, keys off"* ]] && answers 8091
  verdict "$mac upgrade (swap 1.56M, info only): PASS, collector $col -> 0.13.5, ops-web 0.13.6 on 127.0.0.1:8091" $?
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
  [[ $RC -eq 0 && $(last) == "ops-0.13.6: UNDO PASS (back to ops-agent 0.10.4 and Ops.app 0.11.2 on $mac)" && $(ver) == "$v0" && $(tree_fp "$H/Applications/Ops.app") == $a0 && ! -e $H/Library/LaunchAgents/net.secondbrain.ops-web.plist ]] && ! answers 8091
  verdict "$mac undo: UNDO PASS, 0.12.3 packages and Ops.app back, LaunchAgent removed, ops-web stopped" $?
  if [[ $mac == airclient ]]; then
    stopsshd
    /bin/rm -rf "$H/Library/Application Support/ops-centre/mirror"; run_block client-nohub "${CL[@]}" OPS_MIRROR_BUNDLE="$HUBH/.config/ops-centre/mirror-export" OPS_ZIP="$RZ" OPS_TEST_HOST=$mac OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$P" OPS_TEST_WAITS=3 OPS_TEST_WAITS_DATA=4
    [[ $RC -ne 0 && $OUT == *"AirHub did not answer the mirror key"* && $OUT == *"shows the collector as offline or has no data"* && $OUT == *'"ok":false'* && $OUT != *"PASS on"* && $(last) == "STOP: ops-web 0.13.6 is installed and answering, but its page has no data (this is not a PASS)."* ]]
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

print -r -- "== AlphaPro: the failed 0.13.1 mirror (David's state), upgrade to 0.13.6, undo =="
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
[[ $RC -eq 0 && $(last) == "$(passline alphapro 8091)" && $(ver) == "$NEW" && $OUT == *"mirror path: "* ]]; verdict "failed 0.13.1 mirror -> 0.13.6: PASS, page data live over ssh" $?
"$PY" -c 'import json,sys; a=json.load(open(sys.argv[1])); assert "mirror_source" not in a and "mirror_ssh" in a' "$lv" && [[ ! -s $DECOYLOG ]]; verdict "failed 0.13.1 mirror -> 0.13.6: mirror_source gone, mirror_ssh in, AlphaPro's own 127.0.0.1:8090 never read (decoy saw 0 requests)" $?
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
[[ $RC -eq 0 && $(last) == "$(passline airhub 8090)" && $(ver) == "$NEW" && $OUT == *"page: / answers, data live, Computer actions panel on"* ]]; verdict "0.13.0 (hotfixed) -> 0.13.6: PASS with live page data and the Computer actions panel" $?
[[ $(/usr/bin/grep -c . "$H/.ssh/authorized_keys") == 2 && $(/usr/bin/head -1 "$H/.ssh/authorized_keys") == 'ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIEXISTINGKEYEXISTINGKEYEXISTINGKEYEXIST david@elsewhere' && $(/usr/bin/tail -1 "$H/.ssh/authorized_keys") == 'restrict,command='* ]]; verdict "0.13.0 -> 0.13.6: the existing authorized_keys line is kept, one restricted line added after it" $?
"$PY" -c 'import json,sys; a=json.load(open(sys.argv[1])); assert a["state_dir"]=="~/.local/share/ops-centre/state" and a["launch_agent"] and a["actions_real_fleet"] is True' "$lv" && [[ $(fsha "$H/.local/share/ops-centre/config.before-s30.6/ops-web-live.json") == $LIVE130 ]] && /usr/bin/curl -fsS -m 3 http://127.0.0.1:8090/healthz | /usr/bin/grep -q '"version": "0.13.6"'; verdict "0.13.0 -> 0.13.6: live config rewritten with state_dir and launchers, the hotfixed file is in the backup, ops-web 0.13.6 answers" $?
run_block undo130 OPS_UNDO=1 OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$U"; sleep 2
[[ $RC -eq 0 && $(last) == "ops-0.13.6: UNDO PASS (back to ops-agent 0.11.0 and Ops.app 0.11.2 on airhub)" && $(ver) == "0.11.0 0.11.0 0.13.0 0.13.0" && $(fsha "$lv") == $LIVE130 && $(fsha "$LA") == $LA130 && ! -e $H/.local/share/ops-centre/actions-fleet && $(fsha "$H/.ssh/authorized_keys") == $AK130 && $(stat -f %Lp "$H/.ssh/authorized_keys") == 644 && $(fsha "$H/.config/ops-centre/hostmap.json") == $HM130 && ! -e $H/.config/ops-centre/mirror-export ]] && /usr/bin/curl -fsS -m 3 http://127.0.0.1:8090/healthz | /usr/bin/grep -q '"version": "0.13.0"'; verdict "undo: back to the 0.13.0 state (authorized_keys, host map, hotfixed live config and LaunchAgent byte-identical, 0.13.0 answers again)" $?
lcdown

print -r -- "== AirHub: empty cache folder and dead ops-web are FAILs, not PASSes =="
mkhome hubneg airhub 0.12.3 1; verdict "fixture AirHub for the failure cases" $?
mkdir -p "$H/.local/share/ops-centre/empty"; print -r -- 'state_dir = "~/.local/share/ops-centre/empty"' > "$H/.config/ops-centre/collector.toml"
CACHEDIR="" CACHEHM=""
run_block neg-empty OPS_ZIP="$RZ" OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$P" OPS_TEST_WAITS=3 OPS_TEST_WAITS_DATA=4
[[ $RC -ne 0 && $OUT == *"shows the collector as offline or has no data after 4 s"* && $OUT == *'"state_dir": "~/.local/share/ops-centre/empty"'* && $OUT != *"PASS on"* && $(last) == "STOP: ops-web 0.13.6 is installed and answering, but its page has no data (this is not a PASS)."* ]]; verdict "empty collector cache (the 0.13.0 field bug): FAIL, names the state folder, no PASS line" $?
run_block neg-empty-undo OPS_UNDO=1 OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$U"; sleep 1
[[ $RC -eq 0 && $(ver) == "0.10.3 0.10.4 0.12.2 0.12.3" ]]; verdict "undo after the empty-cache FAIL works" $?
run_block neg-dead OPS_ZIP="$RZ" OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$P" OPS_TEST_DEADWEB=1 OPS_TEST_WAITS=3 OPS_TEST_WAITS_DATA=3
[[ $RC -ne 0 && $OUT == *"ops-web: NOT answering on 127.0.0.1:8090 after 3 s"* && $OUT == *"log tail (redacted):"* && $OUT == *"<ip>"* && $OUT == *"/Users/<user>"* && $OUT == *"<host>"* && $OUT == *"secret=<redacted>"* && $OUT != *"192.0.2.7"* && $OUT != *"abcd1234"* && $OUT != *"someone"* && $OUT != *"PASS on"* && $(last) == "STOP: ops-web 0.13.6 is installed but is not answering on 127.0.0.1:8090 (details above); this is not a PASS."* ]]; verdict "dead ops-web: FAIL after the wait, diagnostics and a redacted log tail, no PASS line" $?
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
# the 0.13.2 step above mirrored fine (Local Network was not blocking yet): stop that ops-web and drop its cache, so the 0.13.6 block meets what David had, a mirror that never worked
HOME=$H "$LC" bootout "gui/$(id -u)/net.secondbrain.ops-web" >/dev/null 2>&1; /bin/rm -rf "$H/Library/Application Support/ops-centre/mirror"; sleep 1

# 1. blocked, then the user clicks Allow for Ops Web while the block waits
: > "$LSLOG"
clicker & CLK=$!
lnfresh
run_block lnb-up "${CL[@]}" "${LNENV[@]}" OPS_MIRROR_BUNDLE="$MBUN" OPS_ZIP="$RZ" OPS_TEST_HOST=airclient OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$P"
wait $CLK
[[ $RC -eq 0 && $(last) == "$(passline airclient 8091)" && $(ver) == "0.11.0 0.11.1 - 0.13.6" ]]; verdict "AirClient 0.13.2 -> 0.13.6 with Local Network blocking: PASS after the Allow" $?
[[ $OUT == *"only if macOS Local Network blocks the background ops-web"* && $OUT == *"step: Local Network (the mirror is blocked from the background)"* && $OUT == *"this Terminal reaches AirHub with the same read-only key"* && $OUT == *"macOS Local Network privacy is blocking the background ops-web"* && $OUT == *"identity: the background program is "* && $OUT == *"identity: the LaunchAgent starts "* ]]; verdict "AirClient: the plan says what may happen; the step names the cause and the identities" $?
[[ $OUT == *"System Settings: Privacy & Security > Local Network > Ops Web: switch it on"* && $OUT == *"re-check any time:  /bin/cat ~/Library/Application\\ Support/ops-centre/mirror/mirror.json"* && $OUT == *"Ops Web.app: in ~/Applications, signature valid"* && $OUT == *"now started through Ops Web.app"* && $OUT == *"Local Network: allowed for Ops Web"* ]]; verdict "AirClient: prints the exact System Settings path and the re-check line, installs Ops Web.app, waits, then reports the Allow" $?
[[ $OUT != *"APPROVE OPS 0.13.6 LOCAL NETWORK"* ]]; verdict "AirClient: one approval covered the plan (no second phrase when the plan already named the step)" $?
LAW=$H/Library/LaunchAgents/net.secondbrain.ops-web.plist
[[ $(/usr/bin/plutil -extract ProgramArguments.0 raw "$LAW") == "$H/Applications/Ops Web.app/Contents/MacOS/ops-web-launch" && $(/usr/bin/plutil -extract AssociatedBundleIdentifiers.0 raw "$LAW") == net.secondbrain.ops-web-helper && $(/usr/bin/plutil -extract ProgramArguments.1 raw "$LAW") == "$V/bin/ops-web" ]] && /usr/bin/grep -q '<string>127.0.0.1</string>' "$LAW" && ! /usr/bin/grep -q '0.0.0.0' "$LAW" && /usr/bin/codesign --verify --deep --strict "$H/Applications/Ops Web.app" 2>/dev/null; verdict "AirClient: the LaunchAgent starts ops-web through the signed Ops Web.app (bundle id linked), still 127.0.0.1 only" $?
[[ -s $TCC/tcc-prompts && $(/usr/bin/grep -c 'Ops Web' "$TCC/tcc-prompts") -ge 1 && $(/usr/bin/grep -c 'Ops Web' "$TCC/tcc-allow") -ge 1 && $(<"$H/.local/share/ops-centre/config.before-s30.6/helper-created") == "" && ! -s $DECOYLOG ]] && /usr/bin/grep -q '"ok":true' "$H/Library/Application Support/ops-centre/mirror/mirror.json"; verdict "AirClient: the program asked as Ops Web (not as python), the mirror is ok, its own 8090 never asked" $?
mkdir -p "$SAND/sink"; print -r -- "$OUT" > "$SAND/sink/lnb-up.txt"
! /usr/bin/grep -qE 'ssh-ed25519 AAAA|PRIVATE KEY|169[.]254' "$SAND/sink/lnb-up.txt"; verdict "AirClient: the step prints no key text and no link-local address" $?
/usr/bin/grep -qxF -- "-f $H/Applications/Ops Web.app" "$LSLOG" && [[ $OUT == *"registered with Launch Services (lsregister -f)"* ]]; verdict "AirClient: Ops Web.app is registered with Launch Services after it is installed (lsregister -f)" $?

# 2. undo takes the helper app away and puts the 0.13.2 LaunchAgent back
: > "$LSLOG"
lnfresh
run_block lnb-undo OPS_UNDO=1 OPS_TEST_HOST=airclient OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$U"; sleep 1
[[ $RC -eq 0 && $(last) == "ops-0.13.6: UNDO PASS (back to ops-agent 0.11.0 and Ops.app 0.11.3 on airclient)" && $(ver) == "0.11.0 0.11.0 - 0.13.2" && ! -e $H/Applications/Ops\ Web.app && $OUT == *"Ops Web.app: unregistered from Launch Services and removed from ~/Applications"* ]] && [[ $(/usr/bin/plutil -extract ProgramArguments.0 raw "$LAW") == "$V/bin/ops-web" ]]; verdict "AirClient undo: Ops Web.app removed, the plain 0.13.2 LaunchAgent and packages are back" $?
[[ $(/usr/bin/grep -c . "$LSLOG") == 1 ]] && /usr/bin/grep -qxF -- "-u $H/Applications/Ops Web.app" "$LSLOG"; verdict "AirClient undo: Ops Web.app is unregistered from Launch Services (lsregister -u) before it is removed" $?
lcdown

# 3. blocked and nobody clicks: an actionable STOP, and the page says which switch
print -r -- "Python.app" > "$TCC/tcc-allow"; : > "$TCC/tcc-prompts"
lnfresh; lnclean
run_block lnb-nogo "${CL[@]}" OPS_TEST_WAITS=8 OPS_TEST_WAITS_DATA=4 OPS_TEST_WAITS_LN=6 OPS_TEST_LN_STEP=1 OPS_MIRROR_BUNDLE="$MBUN" OPS_ZIP="$RZ" OPS_TEST_HOST=airclient OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$P"
[[ $RC -ne 0 && $OUT != *"PASS on"* && $(last) == "STOP: the background ops-web is still blocked by macOS Local Network after 6 s. Open System Settings > Privacy & Security > Local Network, switch on Ops Web"*"paste the wrapper again"* && $OUT == *"identity: the background program is "* ]]; verdict "AirClient, nobody allows: STOP names the switch (Ops Web) and says to paste the wrapper again, never a PASS" $?
MJL="$H/Library/Application Support/ops-centre/mirror/mirror.json"
[[ $(/usr/bin/grep -o '"error":"[^"]*"' "$MJL") == '"error":"local-network-blocked"' && $(/usr/bin/grep -o '"ok":[a-z]*' "$MJL") == '"ok":false' && -s $TCC/tcc-prompts ]]; verdict "AirClient, blocked: mirror.json says local-network-blocked (the helper app made the request macOS would prompt for)" $?
BANNER=$(/usr/bin/curl -fsS -m 5 http://127.0.0.1:8091/api/state; /usr/bin/curl -fsS -m 5 http://127.0.0.1:8091/)
[[ $BANNER == *"Local Network is off for ops-web"* && $BANNER == *"Privacy & Security"* && $BANNER == *"Privacy &amp; Security &gt; Local Network"* ]]; verdict "AirClient, blocked: the page and /api/state show the Local Network instruction naming the setting" $?

# 4. the foreground probe fails too: not Local Network, and the block says so
stopsshd
lnfresh; lnclean
run_block lnb-nohub "${CL[@]}" OPS_TEST_WAITS=8 OPS_TEST_WAITS_DATA=4 OPS_TEST_WAITS_LN=6 OPS_TEST_LN_STEP=1 OPS_MIRROR_BUNDLE="$MBUN" OPS_ZIP="$RZ" OPS_TEST_HOST=airclient OPS_TEST_SWAPUSAGE="$NOSWAP"
[[ $OUT == *"already 0.13.6 here"* && $OUT == *"this Terminal cannot reach AirHub with the mirror key either, so this is not Local Network privacy"* && $OUT != *"page data live"* && $OUT != *"switch it on"* && $OUT != *"waiting for Allow"* ]]; verdict "AirClient, AirHub unreachable from Terminal too: says it is not Local Network, no Allow wait, no PASS" $?
startsshd

# 5. re-paste after the user switched it on: a safe re-apply that restarts the LaunchAgent and reports PASS
clicker & CLK=$!
lnfresh
run_block lnb-reapply "${CL[@]}" "${LNENV[@]}" OPS_MIRROR_BUNDLE="$MBUN" OPS_ZIP="$RZ" OPS_TEST_HOST=airclient OPS_TEST_SWAPUSAGE="$NOSWAP"
wait $CLK
[[ $RC -eq 0 && $OUT == *"already 0.13.6 here, nothing to install"* && $OUT == *"already runs through Ops Web.app; restarting it so macOS asks again"* && $OUT == *"Local Network: allowed for Ops Web"* && $(last) == "$(passline airclient 8091)" ]]; verdict "AirClient re-paste: no approval needed, restarts the agent, waits, PASS once Ops Web is allowed" $?
lnfresh
run_block lnb-again OPS_ZIP="$RZ" "${CL[@]}" OPS_TEST_HOST=airclient OPS_TEST_SWAPUSAGE="$NOSWAP"
[[ $RC -eq 0 && $OUT != *"step: Local Network"* && $(last) == "$(passline airclient 8091)" ]]; verdict "AirClient: once allowed, a third paste is a plain no-op PASS (no Local Network step)" $?
lnfresh
run_block lnb-undo2 OPS_UNDO=1 OPS_TEST_HOST=airclient OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$U"; sleep 1
[[ $RC -eq 0 && ! -e $H/Applications/Ops\ Web.app && $(ver) == "0.11.0 0.11.0 - 0.13.2" ]]; verdict "AirClient: undo again" $?
lcdown

# 6. a Mac that is not blocked (AlphaPro today): 0.13.6 changes nothing about how ops-web starts
/bin/rm -f "$TCC/tcc-on"; print -r -- "Python.app" > "$TCC/tcc-allow"; : > "$TCC/tcc-prompts"
run_block ok-up "${CL[@]}" OPS_MIRROR_BUNDLE="$MBUN" OPS_ZIP="$RZ" OPS_TEST_HOST=airclient OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$P"
[[ $RC -eq 0 && $(last) == "$(passline airclient 8091)" && $OUT != *"step: Local Network"* && ! -e $H/Applications/Ops\ Web.app && $(/usr/bin/plutil -extract ProgramArguments.0 raw "$LAW") == "$V/bin/ops-web" && ! -f $H/.local/share/ops-centre/config.before-s30.6/helper-created ]]; verdict "not blocked: PASS the old way (no Local Network step, no Ops Web.app, the LaunchAgent starts ops-web directly)" $?

# 7. the same Mac becomes blocked later; the re-paste asks for its own approval (the plan did not cover it)
lcdown; : > "$TCC/tcc-on"; : > "$TCC/tcc-prompts"
lnfresh; lnclean
run_block lnb-late-wrong "${CL[@]}" OPS_TEST_WAITS=8 OPS_TEST_WAITS_DATA=4 OPS_TEST_WAITS_LN=6 OPS_TEST_LN_STEP=1 OPS_ZIP="$RZ" OPS_TEST_HOST=airclient OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="nope"
[[ $RC -ne 0 && $OUT == *"To go ahead, type exactly:  APPROVE OPS 0.13.6 LOCAL NETWORK"* && $(last) == "STOP: the phrase did not match. Nothing changed." && ! -e $H/Applications/Ops\ Web.app && $(/usr/bin/plutil -extract ProgramArguments.0 raw "$LAW") == "$V/bin/ops-web" ]]; verdict "blocked later: a wrong phrase changes nothing (no helper app, the LaunchAgent unchanged)" $?
clicker & CLK=$!
lnfresh; lnclean
run_block lnb-late "${CL[@]}" "${LNENV[@]}" OPS_ZIP="$RZ" OPS_TEST_HOST=airclient OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="APPROVE OPS 0.13.6 LOCAL NETWORK"
wait $CLK
[[ $RC -eq 0 && $(last) == "$(passline airclient 8091)" && -d $H/Applications/Ops\ Web.app && $OUT == *"Local Network: allowed for Ops Web"* ]]; verdict "blocked later: its own approval phrase, then Ops Web.app, Allow, PASS" $?
lnfresh
run_block lnb-undo3 OPS_UNDO=1 OPS_TEST_HOST=airclient OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$U"; sleep 1
[[ $RC -eq 0 && ! -e $H/Applications/Ops\ Web.app && $(/usr/bin/plutil -extract ProgramArguments.0 raw "$LAW" 2>/dev/null || print -r -- none) != *"Ops Web"* ]]; verdict "blocked later: undo removes Ops Web.app" $?
# 8. David's real path: the shipped 0.13.3 first, then 0.13.6 (the helper is kept and registered, no new prompt), undo, a changed helper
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
[[ $RC -eq 0 && $(last) == "$(passline airclient 8091)" && $(ver) == "0.11.0 0.11.1 - 0.13.6" && $OUT != *"APPROVE OPS 0.13.6 LOCAL NETWORK"* ]]; verdict "AirClient 0.13.3 -> 0.13.6: PASS, one approval, the helper survives the upgrade" $?
[[ $OUT == *"already in ~/Applications and identical to the one in the zip, kept"* && $OUT == *"(through Ops Web.app, as before)"* && $(tree_fp "$H/Applications/Ops Web.app") == $APPFP && $APPFP == $(tree_fp "$R134/app/Ops Web.app") && $(/usr/bin/plutil -extract ProgramArguments.0 raw "$LAW") == "$HXE" && $(/usr/bin/plutil -extract AssociatedBundleIdentifiers.0 raw "$LAW") == net.secondbrain.ops-web-helper ]]; verdict "AirClient 0.13.3 -> 0.13.6: an identical Ops Web.app is kept (same identity, same cdhash) and the LaunchAgent still starts through it" $?
/usr/bin/grep -qxF -- "-f $H/Applications/Ops Web.app" "$LSLOG" && [[ ! -s $TCC/tcc-prompts ]]; verdict "AirClient 0.13.3 -> 0.13.6: the helper is registered with Launch Services and macOS is not asked again" $?
: > "$LSLOG"
lnfresh
run_block lnb-134-undo OPS_UNDO=1 OPS_TEST_HOST=airclient OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$U"; sleep 1
[[ $RC -eq 0 && $(ver) == "0.11.0 0.11.1 - 0.13.3" && $(tree_fp "$H/Applications/Ops Web.app") == $APPFP && ! -s $LSLOG && $(/usr/bin/plutil -extract ProgramArguments.0 raw "$LAW") == "$HXE" ]]; verdict "AirClient undo of 0.13.6: back on 0.13.3, the helper it did not create stays and is not unregistered" $?
print -r -- tamper > "$H/Applications/Ops Web.app/Contents/Resources/extra-file"
: > "$LSLOG"
lnfresh
run_block lnb-134-fix "${CL[@]}" "${LNENV[@]}" OPS_MIRROR_BUNDLE="$MBUN" OPS_ZIP="$RZ" OPS_TEST_HOST=airclient OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$P"
[[ $RC -eq 0 && $OUT == *"differs from the zip's"* && $(tree_fp "$H/Applications/Ops Web.app") == $APPFP && ! -e "$H/Applications/Ops Web.app/Contents/Resources/extra-file" && $(last) == "$(passline airclient 8091)" ]] && /usr/bin/grep -qxF -- "-f $H/Applications/Ops Web.app" "$LSLOG"; verdict "AirClient: a helper that differs from the zip's is replaced, then registered" $?
lnfresh
run_block lnb-134-undo2 OPS_UNDO=1 OPS_TEST_HOST=airclient OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$U"; sleep 1
BLK=$B133 run_block lnb-133-undo OPS_UNDO=1 OPS_TEST_HOST=airclient OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="APPROVE OPS 0.13.3 UNDO"; sleep 1
[[ $RC -eq 0 && $(ver) == "0.11.0 0.11.0 - 0.13.2" && ! -e $H/Applications/Ops\ Web.app ]]; verdict "AirClient: undo of 0.13.6, then undo of 0.13.3, put the 0.13.2 state back" $?
stopair
lcdown
/bin/rm -f "$TCC/tcc-on"
[[ ! -e $HUBH/Applications/Ops\ Web.app ]]; verdict "AirHub never gets Ops Web.app (it has no mirror)" $?

# 9. A Mac still on the shipped 0.13.4 skips 0.13.5: ops-collector 0.13.5 and ops-web 0.13.6 move together; Ops Web.app is kept byte-identical.
print -r -- "== the shipped 0.13.4 first, then 0.13.6 directly (collector 0.13.5 and ops-web 0.13.6 move), undo back to 0.13.4 =="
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
cp "$Z134" "$Z134.sha256" "$SAND/"; Z134SHA=$(/usr/bin/awk '{print $1}' "$Z134.sha256"); P134="APPROVE OPS 0.13.4 ${Z134SHA[1,8]}"
OLD134="0.11.0 0.11.1 0.13.4 0.13.4"; NEW135="0.11.0 0.11.1 0.13.5 0.13.6"
! answers 8090 && ! answers 8091; verdict "ports 8090 and 8091 are free before the 0.13.4 -> 0.13.6 runs" $?

# 9a. AirHub
mkhome h134 airhub 0.12.3 1; verdict "fixture AirHub for the 0.13.4 -> 0.13.6 path" $?
mkdir -p "$H/.local/share/sshush" "$H/.ssh"; print -r -- 'state_dir = "~/.local/share/ops-centre/state"' > "$H/.config/ops-centre/collector.toml"
print -r -- none > "$H/.lcstub/net.secondbrain.ops-collector.pid"
CACHEDIR=$H/.local/share/ops-centre/state CACHEHM=$H/.config/ops-centre/hostmap.json; mkcache "$CACHEDIR" "$CACHEHM"
BLK=$B134 run_block old134 OPS_ZIP="$SAND/${Z134:t}" OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TEST_SSHUSH="$FAKESSH" OPS_TYPED="$P134"
[[ $RC -eq 0 && $(last) == "ops-0.13.4: PASS on airhub"* && $(ver) == "$OLD134" && -d $V.before-s30.4 ]]; verdict "AirHub: the shipped 0.13.4 block installs 0.13.4 here (David's state, with its before-s30.4 backups)" $?
"$V/bin/python" "$SAND/tmcheck.py" old > "$SAND/tm-old.txt" 2>&1; verdict "AirHub on 0.13.4 (2 mounted): its collector asks latestbackup -d <destination ID> (the defect 0.13.5 fixes)" $?
lv=$H/.config/ops-centre/ops-web-live.json; LA=$H/Library/LaunchAgents/net.secondbrain.ops-web.plist
B4LV=$(fsha "$lv"); B4LA=$(fsha "$LA"); B4TOML=$(fsha "$H/.config/ops-centre/collector.toml"); B4APP=$(tree_fp "$H/Applications/Ops.app")
B4BK=$(tree_fp "$V.before-s30.4"); B4OBK=$(tree_fp "$H/.local/share/ops-centre/Ops.app.before-s30.4")
: > "$H/.lcstub/calls"
run_block up135 OPS_ZIP="$RZ" OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$SW156" OPS_TEST_SSHUSH="$FAKESSH" OPS_TYPED="$P"
[[ $RC -eq 0 && $(last) == "$(passline airhub 8090)" && $(ver) == "$NEW135" && $(appv) == 0.11.3 ]] && "$V/bin/python" -m pip check >/dev/null 2>&1; verdict "AirHub 0.13.4 -> 0.13.6 (swap 1.56M, info only): PASS; ops-collector 0.13.5, ops-web 0.13.6, Ops.app 0.11.3, pip check clean" $?
[[ $OUT == *"install ops_collector-0.13.5"* && $OUT == *"install ops_web-0.13.6"* && $OUT != *"install ops_core"* && $OUT != *"install ops_agent"* && $OUT != *"install huddy_theme"* && $OUT == *"ops-collector 0.13.5: installed (Time Machine: latestbackup -d <mount point>"* ]]; verdict "AirHub 0.13.4 -> 0.13.6: ops_collector-0.13.5 and ops_web-0.13.6 are installed (core, agent, huddy-theme are not); the check step confirms the collector" $?
/usr/bin/grep -q 'kickstart -k gui/.*/net.secondbrain.ops-collector' "$H/.lcstub/calls"; verdict "AirHub 0.13.4 -> 0.13.6: the collector is restarted, so the new Time Machine writer runs" $?
[[ -d $V.before-s30.6 && -d $H/.local/share/ops-centre/Ops.app.before-s30.6 && $(tree_fp "$V.before-s30.4") == $B4BK && $(tree_fp "$H/.local/share/ops-centre/Ops.app.before-s30.4") == $B4OBK ]]; verdict "AirHub 0.13.4 -> 0.13.6: new before-s30.6 backups; the 0.13.4 backups (before-s30.4) untouched" $?
[[ ! -e "$H/Applications/Ops Web.app" && $OUT != *"step: Local Network"* ]] && answers 8090 && ! answers 8091; verdict "AirHub 0.13.4 -> 0.13.6: no Ops Web.app, no Local Network step; ops-web 0.13.6 answers on 8090" $?
"$V/bin/python" "$SAND/tmcheck.py" one > "$SAND/tm-one.txt" 2>&1; verdict "AirHub 0.13.5 (installed wheel): 1 mounted + 1 unmounted: destinationinfo first, then latestbackup -d '/Volumes/TM A' only; the unmounted one and the IDs are never used" $?
"$V/bin/python" "$SAND/tmcheck.py" two > "$SAND/tm-two.txt" 2>&1; verdict "AirHub 0.13.5 (installed wheel): 2 mounted: latestbackup -d <mount point> for each, the newest wins" $?
run_block rerun135 OPS_ZIP="$RZ" OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TEST_SSHUSH="$FAKESSH"
[[ $RC -eq 0 && $OUT == *"already 0.13.6 here, nothing to install"* && $(last) == "$(passline airhub 8090)" ]]; verdict "AirHub rerun of 0.13.6: no phrase, nothing reinstalled, PASS" $?
run_block undo135 OPS_UNDO=1 OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$U"; sleep 1
[[ $RC -eq 0 && $(last) == "ops-0.13.6: UNDO PASS (back to ops-agent 0.11.1 and Ops.app 0.11.3 on airhub)" && $(ver) == "$OLD134" && $(tree_fp "$H/Applications/Ops.app") == $B4APP && $(fsha "$H/.config/ops-centre/collector.toml") == $B4TOML && $(fsha "$lv") == $B4LV && $(fsha "$LA") == $B4LA ]]; verdict "AirHub undo of 0.13.6: back to 0.13.4 exactly (packages, Ops.app, collector.toml, live config, LaunchAgent byte-identical)" $?
[[ ! -e $V.before-s30.6 && ! -e $H/.local/share/ops-centre/Ops.app.before-s30.6 && $(tree_fp "$V.before-s30.4") == $B4BK && $OUT == *"collector restarted on the restored packages"* ]] && "$V/bin/python" -m pip check >/dev/null 2>&1; verdict "AirHub undo of 0.13.6: backups consumed, the 0.13.4 backups untouched, collector restarted, pip check clean" $?
for i in 1 2 3 4 5 6 7 8; do answers 8090 && break; sleep 1; done; answers 8090; verdict "AirHub after the undo: ops-web 0.13.4 answers on 8090 again" $?
BLK=$B134 run_block undo134 OPS_UNDO=1 OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="APPROVE OPS 0.13.4 UNDO"; sleep 1
[[ $RC -eq 0 && $(last) == "ops-0.13.4: UNDO PASS (back to ops-agent 0.10.4 and Ops.app 0.11.2 on airhub)" && $(ver) == "0.10.3 0.10.4 0.12.2 0.12.3" ]]; verdict "AirHub: the 0.13.4 undo still works after 0.13.6 was undone (back to 0.12.3)" $?
lcdown

# 9b. AlphaPro (has the ops-collector package, does not run it)
CACHEDIR=$HUBH/.local/share/ops-centre/state CACHEHM=$HUBH/.config/ops-centre/hostmap.json
mkhome a134 alphapro 0.12.3 0; verdict "fixture AlphaPro (ops-collector package present, not running) for the 0.13.4 -> 0.13.6 path" $?
startair; : > "$DECOYLOG"
BLK=$B134 run_block a-old134 "${CL[@]}" OPS_MIRROR_BUNDLE="$MBUN" OPS_ZIP="$SAND/${Z134:t}" OPS_TEST_HOST=alphapro OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$P134"
[[ $RC -eq 0 && $(last) == "ops-0.13.4: PASS on alphapro"* && $(ver) == "$OLD134" ]]; verdict "AlphaPro: the shipped 0.13.4 block installs 0.13.4 here" $?
lv=$H/.config/ops-centre/ops-web-live.json; LA=$H/Library/LaunchAgents/net.secondbrain.ops-web.plist
A4LV=$(fsha "$lv"); A4LA=$(fsha "$LA"); A4APP=$(tree_fp "$H/Applications/Ops.app")
: > "$H/.lcstub/calls"
run_block a-up135 "${CL[@]}" OPS_MIRROR_BUNDLE="$MBUN" OPS_ZIP="$RZ" OPS_TEST_HOST=alphapro OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$P"
[[ $RC -eq 0 && $(last) == "$(passline alphapro 8091)" && $(ver) == "$NEW135" && $OUT == *"install ops_collector-0.13.5"* && $OUT == *"install ops_web-0.13.6"* && ! -e "$H/Applications/Ops Web.app" ]] && answers 8091; verdict "AlphaPro 0.13.4 -> 0.13.6: PASS; its unused ops-collector package and ops-web move; no Ops Web.app" $?
! /usr/bin/grep -q 'kickstart' "$H/.lcstub/calls" && [[ ! -s $DECOYLOG ]]; verdict "AlphaPro: no collector restart (AirHub only); its own 127.0.0.1:8090 never asked" $?
run_block a-undo135 OPS_UNDO=1 OPS_TEST_HOST=alphapro OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$U"; sleep 1
[[ $RC -eq 0 && $(last) == "ops-0.13.6: UNDO PASS (back to ops-agent 0.11.1 and Ops.app 0.11.3 on alphapro)" && $(ver) == "$OLD134" && $(fsha "$lv") == $A4LV && $(fsha "$LA") == $A4LA && $(tree_fp "$H/Applications/Ops.app") == $A4APP ]]; verdict "AlphaPro undo of 0.13.6: back to 0.13.4 exactly" $?
stopair; lcdown

# 9c. AirClient (no ops-collector) running ops-web through the 0.13.4 helper
mkhome c134 airclient 0.12.3 0; verdict "fixture AirClient (no collector) for the 0.13.4 -> 0.13.6 path" $?
"$V/bin/python" -m pip uninstall -q -y ops-collector >/dev/null 2>&1; /bin/rm -f "$H/.local/bin/ops-collector"
TCC=$H/.lcstub; print -r -- "Python.app" > "$TCC/tcc-allow"; : > "$TCC/tcc-prompts"; : > "$TCC/tcc-on"
LAW=$H/Library/LaunchAgents/net.secondbrain.ops-web.plist; HXE=$H/Applications/Ops\ Web.app/Contents/MacOS/ops-web-launch
startair; : > "$DECOYLOG"; : > "$LSLOG"
clicker & CLK=$!
lnfresh
BLK=$B134 run_block c-old134 "${CL[@]}" "${LNENV[@]}" OPS_MIRROR_BUNDLE="$MBUN" OPS_ZIP="$SAND/${Z134:t}" OPS_TEST_HOST=airclient OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$P134"
wait $CLK
[[ $RC -eq 0 && $(last) == "ops-0.13.4: PASS on airclient"* && $(ver) == "0.11.0 0.11.1 - 0.13.4" && -d $H/Applications/Ops\ Web.app && $(/usr/bin/plutil -extract ProgramArguments.0 raw "$LAW") == "$HXE" ]]; verdict "AirClient: the shipped 0.13.4 block installs the helper and PASSes after the Allow (David's state)" $?
CAPP=$(tree_fp "$H/Applications/Ops Web.app"); CLAUNCH=$(fsha "$HXE")
: > "$LSLOG"; : > "$TCC/tcc-prompts"; lnfresh
run_block c-up135 "${CL[@]}" "${LNENV[@]}" OPS_MIRROR_BUNDLE="$MBUN" OPS_ZIP="$RZ" OPS_TEST_HOST=airclient OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$P"
[[ $RC -eq 0 && $OUT == *"install ops_web-0.13.6"* && $OUT != *"APPROVE OPS 0.13.6 LOCAL NETWORK"* && $(last) == "$(passline airclient 8091)" && $(ver) == "0.11.0 0.11.1 - 0.13.6" && -d $V.before-s30.6 ]]; verdict "AirClient 0.13.4 (no collector) -> 0.13.6: ops-web moves with one approval, backups made, PASS" $?
[[ $(tree_fp "$H/Applications/Ops Web.app") == $CAPP && $CAPP == $(tree_fp "$R134/app/Ops Web.app") && $(fsha "$HXE") == $CLAUNCH && $(/usr/bin/plutil -extract ProgramArguments.0 raw "$LAW") == "$HXE" && $(/usr/bin/plutil -extract AssociatedBundleIdentifiers.0 raw "$LAW") == net.secondbrain.ops-web-helper && ! -s $TCC/tcc-prompts && ! -s $DECOYLOG ]]; verdict "AirClient: the 0.13.4 helper is kept byte-identical (same as the 0.13.6 zip's), still starts ops-web, macOS is not asked again" $?
lnfresh
run_block c-undo135 OPS_UNDO=1 OPS_TEST_HOST=airclient OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$U"; sleep 1
[[ $RC -eq 0 && $(last) == "ops-0.13.6: UNDO PASS"* && $(ver) == "0.11.0 0.11.1 - 0.13.4" && $(tree_fp "$H/Applications/Ops Web.app") == $CAPP ]]; verdict "AirClient undo of 0.13.6: back on 0.13.4, the helper it did not create is kept" $?
lnfresh
BLK=$B134 run_block c-undo134 OPS_UNDO=1 OPS_TEST_HOST=airclient OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="APPROVE OPS 0.13.4 UNDO"; sleep 1
[[ $RC -eq 0 && $(last) == "ops-0.13.4: UNDO PASS"* && ! -e $H/Applications/Ops\ Web.app ]]; verdict "AirClient: the 0.13.4 undo still works afterwards (its helper unregistered and removed)" $?
stopair; lcdown; /bin/rm -f "$TCC/tcc-on"
[[ ! -e $HUBH/Applications/Ops\ Web.app ]]; verdict "AirHub still never gets Ops Web.app" $?


# 10. David's real path to 0.13.6: every Mac is on the shipped 0.13.5. ops-web 0.13.6 (the Host allowlist) and ops-tui 0.1.16 move; the collector stays 0.13.5; Ops Web.app is kept byte-identical.
print -r -- "== the shipped 0.13.5 first, then 0.13.6 (ops-web moves, the collector stays 0.13.5), undo back to 0.13.5 =="
cp "$Z135" "$Z135.sha256" "$SAND/"; Z135SHA=$(/usr/bin/awk '{print $1}' "$Z135.sha256"); P135="APPROVE OPS 0.13.5 ${Z135SHA[1,8]}"
OLD135="0.11.0 0.11.1 0.13.5 0.13.4"; NEW136="0.11.0 0.11.1 0.13.5 0.13.6"
hostcode() { /usr/bin/curl -s -o /dev/null -m 3 -w '%{http_code}' -H "Host: $2" "http://127.0.0.1:$1/healthz" }
nohost() { printf 'GET /healthz HTTP/1.0\r\n\r\n' | /usr/bin/nc 127.0.0.1 $1 2>/dev/null | /usr/bin/head -1 | /usr/bin/awk '{print $2}' }
! answers 8090 && ! answers 8091; verdict "ports 8090 and 8091 are free before the 0.13.5 -> 0.13.6 runs" $?

# 10a. AirHub
mkhome h135 airhub 0.12.3 1; verdict "fixture AirHub for the 0.13.5 -> 0.13.6 path" $?
mkdir -p "$H/.local/share/sshush" "$H/.ssh"; print -r -- 'state_dir = "~/.local/share/ops-centre/state"' > "$H/.config/ops-centre/collector.toml"
print -r -- none > "$H/.lcstub/net.secondbrain.ops-collector.pid"
CACHEDIR=$H/.local/share/ops-centre/state CACHEHM=$H/.config/ops-centre/hostmap.json; mkcache "$CACHEDIR" "$CACHEHM"
BLK=$B135 run_block x-old135 OPS_ZIP="$SAND/${Z135:t}" OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TEST_SSHUSH="$FAKESSH" OPS_TYPED="$P135"
[[ $RC -eq 0 && $(last) == "ops-0.13.5: PASS on airhub"* && $(ver) == "$OLD135" && -d $V.before-s30.5 ]]; verdict "AirHub: the shipped 0.13.5 block installs 0.13.5 here (David's state, with its before-s30.5 backups)" $?
[[ $(hostcode 8090 evil.example) == 200 ]]; verdict "AirHub on 0.13.5: its ops-web 0.13.4 still answers a foreign Host header with 200 (the gap 0.13.6 closes)" $?
lv=$H/.config/ops-centre/ops-web-live.json; LA=$H/Library/LaunchAgents/net.secondbrain.ops-web.plist
B5LV=$(fsha "$lv"); B5LA=$(fsha "$LA"); B5TOML=$(fsha "$H/.config/ops-centre/collector.toml"); B5APP=$(tree_fp "$H/Applications/Ops.app")
B5BK=$(tree_fp "$V.before-s30.5"); B5OBK=$(tree_fp "$H/.local/share/ops-centre/Ops.app.before-s30.5")
: > "$H/.lcstub/calls"
run_block x-up136 OPS_ZIP="$RZ" OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$SW156" OPS_TEST_SSHUSH="$FAKESSH" OPS_TYPED="$P"
[[ $RC -eq 0 && $(last) == "$(passline airhub 8090)" && $(ver) == "$NEW136" && $(appv) == 0.11.3 ]] && "$V/bin/python" -m pip check >/dev/null 2>&1; verdict "AirHub 0.13.5 -> 0.13.6 (swap 1.56M, info only): PASS; ops-web 0.13.6, the collector stays 0.13.5, Ops.app 0.11.3, pip check clean" $?
[[ $OUT == *"install ops_web-0.13.6"* && $OUT != *"install ops_collector"* && $OUT != *"install ops_core"* && $OUT != *"install ops_agent"* && $OUT != *"install huddy_theme"* && $OUT == *"ops-web Host allowlist: 127.0.0.1 / localhost / [::1] only; a foreign Host header gets 421 (checked)"* ]]; verdict "AirHub 0.13.5 -> 0.13.6: only ops_web-0.13.6 is installed (ops-tui too where present); the check step proves the Host allowlist" $?
[[ $(hostcode 8090 127.0.0.1:8090) == 200 && $(hostcode 8090 localhost:8090) == 200 && $(hostcode 8090 localhost) == 200 && $(hostcode 8090 127.0.0.1) == 200 && $(hostcode 8090 '[::1]:8090') == 200 && $(hostcode 8090 LOCALHOST:8090) == 200 ]]; verdict "AirHub 0.13.6: ops-web answers Host 127.0.0.1 / localhost / [::1], with or without :8090 (200)" $?
[[ $(hostcode 8090 evil.example) == 421 && $(hostcode 8090 evil.example:8090) == 421 && $(hostcode 8090 localhost:8091) == 421 && $(hostcode 8090 0.0.0.0:8090) == 421 && $(hostcode 8090 airhub.local:8090) == 421 && $(nohost 8090) == 421 ]]; verdict "AirHub 0.13.6: a foreign name, a LAN name, another port, 0.0.0.0 or no Host header at all gets 421 Misdirected Request" $?
[[ $(/usr/bin/curl -s -m 3 -H 'Host: evil.example' http://127.0.0.1:8090/) == '{"error":"misdirected"'* && $(/usr/bin/curl -s -m 3 -H 'Host: evil.example' http://127.0.0.1:8090/api/state) != *'"hosts"'* ]]; verdict "AirHub 0.13.6: the 421 body is a short JSON error; no page or fleet data goes to a foreign Host" $?
[[ -d $V.before-s30.6 && -d $H/.local/share/ops-centre/Ops.app.before-s30.6 && $(tree_fp "$V.before-s30.5") == $B5BK && $(tree_fp "$H/.local/share/ops-centre/Ops.app.before-s30.5") == $B5OBK ]]; verdict "AirHub 0.13.5 -> 0.13.6: new before-s30.6 backups; the 0.13.5 backups (before-s30.5) untouched" $?
[[ ! -e "$H/Applications/Ops Web.app" && $OUT != *"step: Local Network"* ]] && answers 8090 && ! answers 8091; verdict "AirHub 0.13.5 -> 0.13.6: no Ops Web.app, no Local Network step; ops-web 0.13.6 answers on 8090" $?
"$V/bin/python" "$SAND/tmcheck.py" two > "$SAND/tm-two-136.txt" 2>&1; verdict "AirHub 0.13.6: the collector is still 0.13.5's (latestbackup -d <mount point> for each mounted disk, the newest wins)" $?
run_block x-rerun136 OPS_ZIP="$RZ" OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TEST_SSHUSH="$FAKESSH"
[[ $RC -eq 0 && $OUT == *"already 0.13.6 here, nothing to install"* && $(last) == "$(passline airhub 8090)" ]]; verdict "AirHub rerun of 0.13.6: no phrase, nothing reinstalled, PASS" $?
run_block x-undo136 OPS_UNDO=1 OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$U"; sleep 1
[[ $RC -eq 0 && $(last) == "ops-0.13.6: UNDO PASS (back to ops-agent 0.11.1 and Ops.app 0.11.3 on airhub)" && $(ver) == "$OLD135" && $(tree_fp "$H/Applications/Ops.app") == $B5APP && $(fsha "$H/.config/ops-centre/collector.toml") == $B5TOML && $(fsha "$lv") == $B5LV && $(fsha "$LA") == $B5LA ]]; verdict "AirHub undo of 0.13.6: back to 0.13.5 exactly (packages, Ops.app, collector.toml, live config, LaunchAgent byte-identical)" $?
[[ ! -e $V.before-s30.6 && ! -e $H/.local/share/ops-centre/Ops.app.before-s30.6 && $(tree_fp "$V.before-s30.5") == $B5BK ]] && "$V/bin/python" -m pip check >/dev/null 2>&1; verdict "AirHub undo of 0.13.6: backups consumed, the 0.13.5 backups untouched, pip check clean" $?
for i in 1 2 3 4 5 6 7 8; do answers 8090 && break; sleep 1; done; answers 8090 && [[ $(hostcode 8090 evil.example) == 200 ]]; verdict "AirHub after the undo: 0.13.5's ops-web 0.13.4 answers on 8090 again (its old Host behaviour, so the old packages really are back)" $?
BLK=$B135 run_block x-undo135 OPS_UNDO=1 OPS_TEST_HOST=airhub OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="APPROVE OPS 0.13.5 UNDO"; sleep 1
[[ $RC -eq 0 && $(last) == "ops-0.13.5: UNDO PASS (back to ops-agent 0.10.4 and Ops.app 0.11.2 on airhub)" && $(ver) == "0.10.3 0.10.4 0.12.2 0.12.3" ]]; verdict "AirHub: the 0.13.5 undo still works after 0.13.6 was undone (back to 0.12.3)" $?
lcdown

# 10b. AlphaPro (has the ops-collector package, does not run it)
CACHEDIR=$HUBH/.local/share/ops-centre/state CACHEHM=$HUBH/.config/ops-centre/hostmap.json
mkhome a135 alphapro 0.12.3 0; verdict "fixture AlphaPro (ops-collector package present, not running) for the 0.13.5 -> 0.13.6 path" $?
startair; : > "$DECOYLOG"
BLK=$B135 run_block xa-old135 "${CL[@]}" OPS_MIRROR_BUNDLE="$MBUN" OPS_ZIP="$SAND/${Z135:t}" OPS_TEST_HOST=alphapro OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$P135"
[[ $RC -eq 0 && $(last) == "ops-0.13.5: PASS on alphapro"* && $(ver) == "$OLD135" ]]; verdict "AlphaPro: the shipped 0.13.5 block installs 0.13.5 here" $?
lv=$H/.config/ops-centre/ops-web-live.json; LA=$H/Library/LaunchAgents/net.secondbrain.ops-web.plist
A5LV=$(fsha "$lv"); A5LA=$(fsha "$LA"); A5APP=$(tree_fp "$H/Applications/Ops.app")
run_block xa-up136 "${CL[@]}" OPS_MIRROR_BUNDLE="$MBUN" OPS_ZIP="$RZ" OPS_TEST_HOST=alphapro OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$P"
[[ $RC -eq 0 && $(last) == "$(passline alphapro 8091)" && $(ver) == "$NEW136" && $OUT == *"install ops_web-0.13.6"* && $OUT != *"install ops_collector"* && ! -e "$H/Applications/Ops Web.app" ]] && answers 8091 && [[ $(hostcode 8091 evil.example) == 421 && $(hostcode 8091 localhost:8091) == 200 && $(hostcode 8091 127.0.0.1:8090) == 421 ]]; verdict "AlphaPro 0.13.5 -> 0.13.6: PASS; ops-web 0.13.6 on 8091 refuses a foreign Host or the wrong port (421); no Ops Web.app" $?
[[ ! -s $DECOYLOG ]]; verdict "AlphaPro 0.13.6: its own 127.0.0.1:8090 was never asked (the data still comes from AirHub over ssh)" $?
run_block xa-undo136 OPS_UNDO=1 OPS_TEST_HOST=alphapro OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$U"; sleep 1
[[ $RC -eq 0 && $(last) == "ops-0.13.6: UNDO PASS (back to ops-agent 0.11.1 and Ops.app 0.11.3 on alphapro)" && $(ver) == "$OLD135" && $(fsha "$lv") == $A5LV && $(fsha "$LA") == $A5LA && $(tree_fp "$H/Applications/Ops.app") == $A5APP ]]; verdict "AlphaPro undo of 0.13.6: back to 0.13.5 exactly" $?
stopair; lcdown

# 10c. AirClient (no ops-collector) running ops-web through the 0.13.5 helper
mkhome c135 airclient 0.12.3 0; verdict "fixture AirClient (no collector) for the 0.13.5 -> 0.13.6 path" $?
"$V/bin/python" -m pip uninstall -q -y ops-collector >/dev/null 2>&1; /bin/rm -f "$H/.local/bin/ops-collector"
TCC=$H/.lcstub; print -r -- "Python.app" > "$TCC/tcc-allow"; : > "$TCC/tcc-prompts"; : > "$TCC/tcc-on"
LAW=$H/Library/LaunchAgents/net.secondbrain.ops-web.plist; HXE=$H/Applications/Ops\ Web.app/Contents/MacOS/ops-web-launch
startair; : > "$DECOYLOG"; : > "$LSLOG"
clicker & CLK=$!
lnfresh
BLK=$B135 run_block xc-old135 "${CL[@]}" "${LNENV[@]}" OPS_MIRROR_BUNDLE="$MBUN" OPS_ZIP="$SAND/${Z135:t}" OPS_TEST_HOST=airclient OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$P135"
wait $CLK
[[ $RC -eq 0 && $(last) == "ops-0.13.5: PASS on airclient"* && $(ver) == "0.11.0 0.11.1 - 0.13.4" && -d $H/Applications/Ops\ Web.app && $(/usr/bin/plutil -extract ProgramArguments.0 raw "$LAW") == "$HXE" ]]; verdict "AirClient: the shipped 0.13.5 block installs the helper and PASSes after the Allow (David's state)" $?
CAPP=$(tree_fp "$H/Applications/Ops Web.app"); CLAUNCH=$(fsha "$HXE")
: > "$LSLOG"; : > "$TCC/tcc-prompts"; lnfresh
run_block xc-up136 "${CL[@]}" "${LNENV[@]}" OPS_MIRROR_BUNDLE="$MBUN" OPS_ZIP="$RZ" OPS_TEST_HOST=airclient OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$P"
[[ $RC -eq 0 && $(last) == "$(passline airclient 8091)" && $(ver) == "0.11.0 0.11.1 - 0.13.6" && $OUT == *"install ops_web-0.13.6"* && $OUT != *"APPROVE OPS 0.13.6 LOCAL NETWORK"* ]] && [[ $(hostcode 8091 evil.example) == 421 && $(hostcode 8091 localhost:8091) == 200 ]]; verdict "AirClient 0.13.5 -> 0.13.6: PASS with one approval; ops-web 0.13.6 (started through the helper) refuses a foreign Host (421)" $?
[[ $OUT == *"already in ~/Applications and identical to the one in the zip, kept"* && $(tree_fp "$H/Applications/Ops Web.app") == $CAPP && $CAPP == $(tree_fp "$R134/app/Ops Web.app") && $(fsha "$HXE") == $CLAUNCH && $(/usr/bin/plutil -extract ProgramArguments.0 raw "$LAW") == "$HXE" && $(/usr/bin/plutil -extract AssociatedBundleIdentifiers.0 raw "$LAW") == net.secondbrain.ops-web-helper && ! -s $TCC/tcc-prompts && ! -s $DECOYLOG ]]; verdict "AirClient: the 0.13.5 helper is kept byte-identical (same as the 0.13.6 zip's), still starts ops-web, macOS is not asked again" $?
lnfresh
run_block xc-undo136 OPS_UNDO=1 OPS_TEST_HOST=airclient OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$U"; sleep 1
[[ $RC -eq 0 && $(last) == "ops-0.13.6: UNDO PASS"* && $(ver) == "0.11.0 0.11.1 - 0.13.4" && $(tree_fp "$H/Applications/Ops Web.app") == $CAPP && $(/usr/bin/plutil -extract ProgramArguments.0 raw "$LAW") == "$HXE" ]]; verdict "AirClient undo of 0.13.6: back on 0.13.5, the helper kept and still the LaunchAgent's program" $?
lnfresh
BLK=$B135 run_block xc-undo135 OPS_UNDO=1 OPS_TEST_HOST=airclient OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="APPROVE OPS 0.13.5 UNDO"; sleep 1
[[ $RC -eq 0 && $(last) == "ops-0.13.5: UNDO PASS"* && ! -e $H/Applications/Ops\ Web.app ]]; verdict "AirClient: the 0.13.5 undo still works afterwards (its helper unregistered and removed)" $?
stopair; lcdown; /bin/rm -f "$TCC/tcc-on"
[[ ! -e $HUBH/Applications/Ops\ Web.app ]]; verdict "AirHub still never gets Ops Web.app" $?

print -r -- "== wrapper (scp replaced by a local copy; everything else as pasted) =="
H=$HUBH V=$HUBV
mkdir -p "$SAND/bm"; cp "$B" "$SAND/bm/"
/usr/bin/sed "s#/usr/bin/scp -q \"\$H:/Users/Shared/GrokProjects/ops-centre/s30d-fixes-0.13.6/paste-blocks/\$N\"#/bin/cp \"$SAND/bm/\$N\"#" "$WR" > "$SAND/wrap-local.zsh"
! /usr/bin/grep -q 'scp' "$SAND/wrap-local.zsh" && (( $(/usr/bin/diff "$WR" "$SAND/wrap-local.zsh" | /usr/bin/grep -c '^[<>]') == 2 )); verdict "wrapper copy for the test: only the scp line differs" $?
wrun() { mkcache "$HUBH/.local/share/ops-centre/state" "$HUBH/.config/ops-centre/hostmap.json"; OUT=$(cd "$SAND" && /usr/bin/env -i HOME="$H" USER="$USER" PATH=/usr/bin:/bin:/usr/sbin:/sbin TMPDIR="${TMPDIR:-/tmp}" OPS_OLLAMA_URL="$DEAD" OPS_WEB_URL="$DEAD" OPS_ZIP="$RZ" OPS_TEST_HOST=airhub OPS_TEST_LAUNCHCTL="$LC" OPS_TEST_LSREGISTER="$LSR" OPS_TEST_SSHUSH="$FAKESSH" "$@" /bin/zsh -f "$SAND/wrap-local.zsh" < /dev/null 2>&1); RC=$?; print -r -- "--- wrapper (rc=$RC)" >> "$OUTS"; print -r -- "$OUT" >> "$OUTS"; }
wrun OPS_TEST_SWAPUSAGE="$SW156"
[[ $RC -eq 0 && $OUT == *"used = 1.56M"* && $OUT == *"does not stop on swap"* && $OUT == *"the ops-web LaunchAgent was not loaded: loaded it again"* && $(last) == "$(passline airhub 8090)" ]] && answers 8090
verdict "wrapper: swap 1.56M info only, sha256 OK, runs the block; a stopped LaunchAgent is loaded again; PASS last line" $?
wrun OPS_TEST_SWAPUSAGE="$NOSWAP"
[[ $RC -eq 0 && $(last) == "$(passline airhub 8090)" ]]; verdict "wrapper: rerun PASS" $?
print -r -- "# altered" >> "$SAND/bm/${B:t}"
wrun OPS_TEST_SWAPUSAGE="$NOSWAP"
[[ $RC -ne 0 && $(last) == "STOP: block-ops-0.13.6.zsh does not match its sha256. Nothing changed." && $OUT != *"this Mac:"* ]]; verdict "wrapper: altered block is refused before it runs" $?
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
print -r -- "test-blocks-s30-0.13.6: $pass passed, $fail failed"
(( fail == 0 ))
