#!/bin/zsh
# Harness for the Ops Centre S25 0.12.1 engine-Mac block (block-airhub-collector-ssh-0.12.1.zsh) and its fetch wrapper
# (wrapper-airhub-collector-ssh-0.12.1.zsh). BotMachine only; never contacts another host. Throwaway HOMEs under
# ${TMPDIR:-/tmp} are set up as the engine Mac on 0.12.0 (with the venv-s24.before-s25 backup the 0.12.0 block left),
# on 0.11.0 and on 0.10.0, each after F1 and S1 (collector-ssh_config with the S1 loopback map, collector-known_hosts, the
# self ops-read line, collector.toml with the F1 ssh_config line, real-fleet.toml). The fleet is the S25 loopback fake
# fleet (scratch sshd on 127.0.0.1, ports from 18991 after a free check, throwaway keys). A stand-in launchctl
# (OPS_LAUNCHCTL) runs one `ops-collector run --once --real-fleet` in that HOME on kickstart, so the real launchd is never
# touched. Swap is stubbed (OPS_TEST_SWAPUSAGE) except in the live swap-stop check.
# Usage: test-blocks-s25.zsh <python 3.13> <s25-0.12.1.zip> <s25-0.12.0.zip> <s24-0.11.0.zip> <s19-0.10.0.zip>
set -u
PY=${1:a} ZIP=${2:a} Z12=${3:a} Z11=${4:a} Z10=${5:a}
here=${0:A:h}
B=$here/block-airhub-collector-ssh-0.12.1.zsh
WR=$here/wrapper-airhub-collector-ssh-0.12.1.zsh
pass=0 fail=0
ok()  { print -r -- "PASS  $1"; (( pass++ )) }
bad() { print -r -- "FAIL  $1"; (( fail++ )) }
verdict() { if (( $2 == 0 )); then ok "$1"; else bad "$1"; fi }
SAND=$(mktemp -d "${TMPDIR:-/tmp}/ops-s25-blocks.XXXXXX")
stages() { print -rl -- "${TMPDIR:-/tmp}"/ops-s25-block.*(N) "${TMPDIR:-/tmp}"/ops-s25-wrap.*(N) | /usr/bin/grep -c . }
stages_before=$(stages)
realmap() { /bin/launchctl print-disabled "gui/$(id -u)" 2>/dev/null | /usr/bin/grep -F '"' | /usr/bin/sed 's/^[[:space:]]*//' | LC_ALL=C sort }
realmap > "$SAND/map-before"
CM=/tmp/ops-centre-$(id -u)
cm_before=$(print -rl -- $CM/*(N=) | LC_ALL=C sort)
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
! /usr/bin/grep -qE '^[[:space:]]*#' "$B" && ! /usr/bin/grep -qi 'airhub' "$B"; verdict "block: no comment / section header and no Mac name inside" $?
pre=$(/usr/bin/grep -n 'vm.swapusage' "$B" | head -1 | cut -d: -f1)
act=$(/usr/bin/grep -nE 'mktemp|scp |pip install|ditto|kickstart|/bin/mv|/bin/rm' "$B" | head -1 | cut -d: -f1)
/usr/bin/grep -q 'bridge0' "$B" && /usr/bin/grep -q '/api/version' "$B" && (( pre < act )); verdict "block: pre-check (docked, Ollama, swap) before any staging or change" $?
/usr/bin/grep -qF "exit (s + 0 > 0) ? 0 : 1" "$B"; verdict "block: swap above 0.00M stops" $?
/usr/bin/grep -q 'APPROVE OPS-COLLECTOR 0.12.1 ' "$B" && /usr/bin/grep -q 'APPROVE OPS-COLLECTOR UNDO 0.12.1' "$B"; verdict "block: typed approval for the change and for the undo" $?
/usr/bin/grep -qx '  BMH=david@botmachine' "$B" && /usr/bin/grep -qx '  BMH=$BMH.local' "$B" && /usr/bin/grep -q '"$BMH:/Users/Shared/GrokProjects/ops-centre/releases/$N.zip"' "$B"
verdict "block: fallback scp host is david@botmachine.local (built in two steps)" $?
want=$(/usr/bin/awk -F= '/^  WANT=/ {print $2}' "$WR"); got=$(/usr/bin/shasum -a 256 "$B" | /usr/bin/cut -c1-64)
[[ $want == $got ]] && /usr/bin/grep -qx '  H=david@botmachine' "$WR" && /usr/bin/grep -qx '  H=$H.local' "$WR" && /usr/bin/grep -q 'mktemp -d "${TMPDIR:-/tmp}/ops-s25-wrap' "$WR"
verdict "wrapper: fetches from david@botmachine.local into \${TMPDIR:-/tmp}, pinned to the block's sha256" $?
/usr/bin/grep -q 'mktemp -d "${TMPDIR:-/tmp}/ops-s25-block' "$B"; verdict "block: staging only in \${TMPDIR:-/tmp}" $?
/usr/bin/grep -q 'launchctl kickstart -k of $LABEL failed' "$B" && /usr/bin/grep -q 'restore_venv' "$B"; verdict "block: a failed launchctl or install step stops and says how to restore" $?

print -r -- "== fake fleet =="
AV=$SAND/agentvenv
"$PY" -m venv "$AV"; X=$SAND/new; mkdir -p "$X"; /usr/bin/ditto -x -k "$ZIP" "$X"
ND=$(print -r -- $X/*/dist)
"$AV/bin/python" -m pip install -q --disable-pip-version-check "$ND"/ops_core-0.10.2-py3-none-any.whl "$ND"/ops_agent-0.10.2-py3-none-any.whl > "$SAND/pip-agent.log" 2>&1
verdict "agent venv for the fake members (ops-agent 0.10.2)" $?
F=$SAND/fleet
"$PY" - "$here/../source/tools" "$F" "$AV/bin/ops-agent" > "$SAND/fleet.json" 2>"$SAND/fleet.err" <<'PYEOF'
import json, sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import s25fleet
f = s25fleet.start(Path(sys.argv[2]), sys.argv[3])
s25fleet.route(f, {f.ports["good"]: "alphapro"})
print(json.dumps({"root": str(f.root), "ports": f.ports, "me": f.me, "keys": {k: str(v) for k, v in f.keys.items()}}))
PYEOF
verdict "fake fleet started (ports $("$PY" -c 'import json,sys; print(",".join(str(v) for v in json.load(open(sys.argv[1]))["ports"].values()))' "$SAND/fleet.json" 2>/dev/null))" $?
jf() { "$PY" -c "import json,sys; d=json.load(open(sys.argv[1])); print($1)" "$SAND/fleet.json" }
GOOD=$(jf 'd["ports"]["good"]'); ME=$(jf 'd["me"]'); GEN=$(jf 'd["keys"]["general"]')
AUTH=$F/sshd/good/authorized; cp "$AUTH" "$SAND/authorized.orig"

wheels() {  # wheels <start> <dir>
  case $1 in
    0.10.0) print -rl -- $2/ops_core-0.10.0-*.whl $2/ops_agent-0.10.0-*.whl $2/ops_collector-0.10.0-*.whl $2/huddy_theme-0.1.0-*.whl $2/ops_web-0.10.0-*.whl ;;
    0.11.0) print -rl -- $2/ops_core-0.10.0-*.whl $2/ops_agent-0.10.0-*.whl $2/ops_collector-0.10.0-*.whl $2/huddy_theme-0.2.0-*.whl $2/ops_web-0.11.0-*.whl ;;
    0.12.0) print -rl -- $2/ops_core-0.10.1-*.whl $2/ops_agent-0.10.1-*.whl $2/ops_collector-0.12.0-*.whl $2/ops_web-0.12.0-*.whl ;;
  esac
}
unz() { local d=$SAND/z-${1:t:r}; [[ -d $d ]] || { mkdir -p "$d"; /usr/bin/ditto -x -k "$1" "$d"; }; print -r -- $d/*/dist }
mkhome() {  # mkhome <name> <start>; sets H V LCS
  H=$SAND/$1/h; V=$H/.local/share/ops-centre/venv-s24
  mkdir -p "$H/.local/share/ops-centre" "$H/.local/bin" "$H/.config/ops-centre" "$H/.ssh" "$H/Downloads"; chmod 700 "$H/.ssh"
  local rc=0
  "$PY" -m venv "$V" || rc=1
  if [[ $2 == 0.12.0 ]]; then
    "$V/bin/python" -m pip install -q --disable-pip-version-check $(wheels 0.11.0 $(unz $Z11)) > "$SAND/$1/pip.log" 2>&1 || rc=1
    /usr/bin/ditto "$V" "$V.before-s25" || rc=1
    "$V/bin/python" -m pip install -q --disable-pip-version-check --no-deps --force-reinstall $(wheels 0.12.0 $(unz $Z12)) >> "$SAND/$1/pip.log" 2>&1 || rc=1
  elif [[ $2 == 0.11.0 ]]; then
    "$V/bin/python" -m pip install -q --disable-pip-version-check $(wheels 0.11.0 $(unz $Z11)) > "$SAND/$1/pip.log" 2>&1 || rc=1
  else
    "$V/bin/python" -m pip install -q --disable-pip-version-check $(wheels 0.10.0 $(unz $Z10)) > "$SAND/$1/pip.log" 2>&1 || rc=1
  fi
  for e in ops-agent ops-collector ops-web; do ln -sfn "$V/bin/$e" "$H/.local/bin/$e"; done
  print -r -- 'host = "airhub"' > "$H/.config/ops-centre/agent.toml"
  "$PY" - "$SAND/fleet.json" "$H" > "$SAND/$1/fixture.log" 2>&1 <<'PYEOF' || rc=1
import json, os, sys
from pathlib import Path
d = json.load(open(sys.argv[1])); H = Path(sys.argv[2]); C = H / ".config" / "ops-centre"
keys = {k: Path(v) for k, v in d["keys"].items()}; ports = d["ports"]; me = d["me"]
def blob(pub):
    t, b = pub.read_text().split()[:2]
    return t, b
t, b = blob(keys["host_a"].with_suffix(".pub"))
rid = keys["ops-read"]
common = ["  IdentitiesOnly yes", "  IdentityAgent none", f'  UserKnownHostsFile "{C / "collector-known_hosts"}"',
          "  StrictHostKeyChecking yes", "  CheckHostIP no", "  BatchMode yes", "  ForwardAgent no", "  ConnectTimeout 3"]
cfg = ["# begin ops-health-self loopback (S1)", "Host s25-airhub-tb s25-airhub-wifi airhub", "  HostName 127.0.0.1",
       "  HostKeyAlias airhub", "# end ops-health-self loopback", "",
       "# Written by the Ops health fix (collector only).",
       "Host s25-alpha-tb s25-alpha-wifi", f"  User {me}", f'  IdentityFile "{rid}"', *common, "",
       "Host s25-client-tb", f"  User {me}", f'  IdentityFile "{rid}"', *common, "",
       "Host *", f'  IdentityFile "{rid}"', *common, "",
       "Host s25-alpha-tb", "  HostName 127.0.0.1", f"  Port {ports['dead']}",
       "Host s25-alpha-wifi", "  HostName 127.0.0.1", f"  Port {ports['good']}",
       "Host s25-client-tb", "  HostName 127.0.0.1", f"  Port {ports['refuse']}", ""]
(C / "collector-ssh_config").write_text("\n".join(cfg))
(C / "collector-known_hosts").write_text("".join(f"{n} {t} {b}\n" for n in (
    "s25-alpha-tb", "s25-alpha-wifi", "s25-client-tb", "s25-airhub-tb", "s25-airhub-wifi", "airhub")))
(C / "real-fleet.toml").write_text("\n".join([
    'schema = "ops-real-fleet/1"', 'this = "airhub"', f'read_identity = "{rid}"', f'act_identity = "{keys["ops-act"]}"',
    'known_hosts = "~/.ssh/known_hosts"', 'no_thunderbolt = [["airclient", "airhub"]]', "",
    f'[hosts.airhub]\nuser = "{me}"\nhome = "{H}"\nthunderbolt = "s25-airhub-tb"\nwifi = "s25-airhub-wifi"\n',
    f'[hosts.alphapro]\nuser = "{me}"\nhome = "/Users/x"\nthunderbolt = "s25-alpha-tb"\nwifi = "s25-alpha-wifi"\n',
    f'[hosts.airclient]\nuser = "{me}"\nhome = "/Users/x"\nwifi = "s25-client-tb"\n']))
ms = [{"name": n, "display_name": dn, "model": None, "lan_address": None, "local_name": None, "thunderbolt_address": None,
       "link": "unknown", "ssh_alias": n, "status": st} for n, dn, st in (
    ("airhub", "AirHub", "active"), ("alphapro", "AlphaPro", "active"), ("airclient", "AirClient", "active"),
    ("botmachine", "BotMachine", "active"), ("mediaserver", "MediaServer", "observe-only"))]
(C / "hostmap.json").write_text(json.dumps({"schema": "ops-hostmap/1", "machines": ms}))
(C / "collector.toml").write_text('hostmap = "~/.config/ops-centre/hostmap.json"\n'
                                  'state_dir = "~/Library/Application Support/ops-centre/collector"\n'
                                  'loopback_only = false   # only takes effect with run --real-fleet (the LaunchAgent)\n'
                                  'notify = false\nconnect_timeout_s = 3\ncommand_timeout_s = 10\n'
                                  'ssh_config = "~/.config/ops-centre/collector-ssh_config"\n')
pub = " ".join(blob(rid.with_suffix(".pub")))
(H / ".ssh" / "authorized_keys").write_text(f'restrict,command="{H}/.local/bin/ops-agent read-only" {pub} sshush:airhub:ops-read\n')
for p in C.iterdir():
    os.chmod(p, 0o600)
PYEOF
  LCS=$SAND/$1/lc/launchctl; mkdir -p "${LCS:h}"
  cat > "$LCS" <<LCSEOF
#!/bin/zsh
print -r -- "\$*" >> "${LCS:h}/calls.txt"
case "\$1" in
  kickstart) HOME="$H" "$H/.local/bin/ops-collector" run --once --real-fleet > "${LCS:h}/run.log" 2>&1 ;;
  *) print -r -- "stand-in launchctl: \$1 not supported" >&2; exit 64 ;;
esac
LCSEOF
  chmod 755 "$LCS"
  return $rc
}
LCFAIL=$SAND/lc-fail; print -r -- '#!/bin/zsh
print -r -- "Could not kickstart service: 5: Input/output error" >&2
exit 5' > "$LCFAIL"; chmod 755 "$LCFAIL"
fp() { for f in "$H/.config/ops-centre/collector-ssh_config" "$H/.config/ops-centre/collector-known_hosts" "$H/.config/ops-centre/collector.toml" "$H/.config/ops-centre/real-fleet.toml" "$H/.ssh/authorized_keys"; do /usr/bin/shasum -a 256 "$f" | /usr/bin/cut -c1-64; done }
ver() { "$V/bin/python" -c 'from importlib.metadata import version as v; print(v("ops-collector"), v("ops-web"), v("ops-agent"), v("ops-core"), v("huddy-theme"))' }
bver() { local m=("$1"/lib/python3.*/site-packages/ops_collector-*.dist-info(N)); (( ${#m} == 1 )) && print -r -- ${${m[1]:t}#ops_collector-} | /usr/bin/sed 's/.dist-info$//' }
tree_fp() { (cd "$1" && /usr/bin/find . -type f -print0 | LC_ALL=C sort -z | /usr/bin/xargs -0 /usr/bin/shasum -a 256 | /usr/bin/shasum -a 256 | /usr/bin/cut -c1-64) }
cp "$ZIP" "$ZIP.sha256" "$SAND/" 2>/dev/null; RZ=$SAND/${ZIP:t}
OUTS=$SAND/all-output.txt; : > "$OUTS"
run_block() {  # run_block <label> [env...]; sets OUT, RC
  local label=$1; shift
  OUT=$(cd "$SAND" && /usr/bin/env -i HOME="$H" USER="$USER" LOGNAME="$USER" PATH=/usr/bin:/bin:/usr/sbin:/sbin TMPDIR="${TMPDIR:-/tmp}" \
        OPS_LAUNCHCTL="$LCS" OPS_OLLAMA_URL="$DEAD" OPS_SETTLE_S=0 "$@" /bin/zsh -f "$B" < /dev/null 2>&1); RC=$?
  print -r -- "--- $label (rc=$RC)" >> "$OUTS"; print -r -- "$OUT" >> "$OUTS"
}
last() { local -a l; l=("${(@f)OUT}"); print -r -- "${l[-1]}" }
ZSHA=$(/usr/bin/awk '{print $1}' "$ZIP.sha256"); P="APPROVE OPS-COLLECTOR 0.12.1 ${ZSHA[1,8]}"; U="APPROVE OPS-COLLECTOR UNDO 0.12.1"
PASSLINE="ops-collector-ssh: PASS (0.12.1 running; this Mac ok via local; every Mac shows an honest state; F1/S1 files untouched)"
STATE() { "$PY" - "$H/Library/Application Support/ops-centre/collector" "$@" <<'PYEOF'
import json, sys
by = {h["id"]: h for h in json.load(open(sys.argv[1] + "/fleet.json"))["hosts"]}
for want in sys.argv[2:]:
    host, state, ep = want.split(":")
    assert by[host]["state"] == state and (ep == "*" or by[host].get("endpoint") == ep), (host, by[host])
PYEOF
}
plant() {  # an 0.12.0-style master for alphapro's wifi route, general key, no forced command
  print -r -- "$(<"$GEN.pub") s25:general-unforced" >> "$AUTH"
  /usr/bin/env -u SSH_AUTH_SOCK HOME="$SAND" /usr/bin/ssh -F /dev/null -o IdentitiesOnly=yes -o IdentityAgent=none -i "$GEN" -o BatchMode=yes \
    -o UserKnownHostsFile="$SAND/plant_kh" -o StrictHostKeyChecking=no -o ControlMaster=yes -o ControlPath="$CM/cm-%C" \
    -o ControlPersist=300 -l "$ME" -p "$GOOD" -N -f 127.0.0.1 2>/dev/null
}
psock() { /usr/bin/ssh -G -F /dev/null -o ControlPath="$CM/cm-%C" -l "$ME" -p "$GOOD" 127.0.0.1 2>/dev/null | /usr/bin/awk '/^controlpath /{print $2}' }
alive() { /usr/bin/ssh -F /dev/null -o ControlPath="$1" -O check x >/dev/null 2>&1 }

print -r -- "== fixture: engine Mac on 0.12.0 (venv-s24.before-s25 from the 0.12.0 block), F1 + S1 =="
mkhome h12 0.12.0; verdict "fixture h12: venv-s24 = 0.12.0, venv-s24.before-s25 = 0.10.0, F1/S1 files" $?
[[ $(ver) == "0.12.0 0.12.0 0.10.1 0.10.1 0.2.0" && $(bver "$V.before-s25") == 0.10.0 ]]; verdict "fixture h12: versions as on the engine Mac today" $?
F1S1=$(fp); OLDB=$(tree_fp "$V.before-s25")

print -r -- "== stops (nothing changes) =="
run_block wrong-mac OPS_ZIP="$RZ" OPS_TEST_SWAPUSAGE="$NOSWAP"
[[ $RC -ne 0 && $(last) == "STOP: this block is for the engine Mac named in real-fleet.toml"* && $(ver) == "0.12.0 0.12.0 0.10.1 0.10.1 0.2.0" ]]; verdict "wrong Mac: STOP, nothing changed" $?
run_block swap-live OPS_ZIP="$RZ" OPS_MAC_CHECK=0
if [[ $(/usr/sbin/sysctl -n vm.swapusage | /usr/bin/awk '{print $6}') == 0.00M ]]; then
  ok "swap is 0.00M here: live swap stop not applicable"
else
  [[ $RC -eq 2 && $(last) == "STOP: swap in use is "*"(the limit for this step is 0.00M)"* ]]; verdict "swap above 0.00M (BotMachine's real swap): STOP" $?
fi
run_block swap-stub OPS_ZIP="$RZ" OPS_MAC_CHECK=0 OPS_TEST_SWAPUSAGE="total = 1024.00M  used = 0.25M  free = 1023.75M  (encrypted)"
[[ $RC -eq 2 && $(last) == "STOP: swap in use is 0.25M"* && ${${(f)OUT}[1]} == "step: pre-check"* && $OUT == *"docked: "* && $OUT == *"Ollama: "* ]]
verdict "swap 0.25M: STOP after the docked / Ollama report" $?
run_block missing-zip OPS_ZIP="$SAND/none.zip" OPS_MAC_CHECK=0 OPS_TEST_SWAPUSAGE="$NOSWAP"
[[ $RC -ne 0 && $(last) == "STOP: missing release zip"*"david@botmachine.local"* ]]; verdict "missing zip: STOP (names david@botmachine.local)" $?
mkdir -p "$SAND/tamper"; cp "$RZ" "$SAND/tamper/"; print -r -- "$(/usr/bin/awk '{print "0000000000000000000000000000000000000000000000000000000000000000  " $2}' "$ZIP.sha256")" > "$SAND/tamper/${ZIP:t}.sha256"
run_block tampered OPS_ZIP="$SAND/tamper/${ZIP:t}" OPS_MAC_CHECK=0 OPS_TEST_SWAPUSAGE="$NOSWAP"
[[ $RC -ne 0 && $(last) == "STOP: the release zip does not match its .sha256"* ]]; verdict "altered zip: STOP" $?
run_block wrong-phrase OPS_ZIP="$RZ" OPS_MAC_CHECK=0 OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="APPROVE OPS-COLLECTOR 0.12.1 00000000"
[[ $RC -ne 0 && $(last) == "STOP: the phrase did not match. Nothing changed." && ! -e $V.before-s25.1 && $(ver) == "0.12.0 0.12.0 0.10.1 0.10.1 0.2.0" ]]
verdict "wrong phrase: STOP, no backup, still 0.12.0" $?
run_block no-phrase OPS_ZIP="$RZ" OPS_MAC_CHECK=0 OPS_TEST_SWAPUSAGE="$NOSWAP"
[[ $RC -ne 0 && $(last) == "STOP: the phrase did not match. Nothing changed." && ! -e $V.before-s25.1 ]]; verdict "no phrase typed (stdin closed): STOP, nothing changed" $?
run_block undo-nothing OPS_UNDO=1 OPS_MAC_CHECK=0 OPS_TEST_SWAPUSAGE="$NOSWAP"
[[ $RC -ne 0 && $(last) == "STOP: there is no venv-s24.before-s25.1 backup"* ]]; verdict "undo before any 0.12.1 upgrade: STOP" $?
run_block lc-fail-before OPS_ZIP="$RZ" OPS_MAC_CHECK=0 OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$P" OPS_LAUNCHCTL="$LCFAIL"
[[ $RC -ne 0 && $(last) == "STOP: launchctl kickstart -k of net.secondbrain.ops-collector failed (exit 5). Undo: paste again with OPS_UNDO=1 (puts ops-collector 0.12.0 back from venv-s24.before-s25.1)." && $(ver) == "0.12.1 0.12.1 0.10.2 0.10.2 0.2.0" ]]
verdict "launchctl fails after the install: STOP, says what failed and how to restore" $?
run_block undo-after-lc-fail OPS_UNDO=1 OPS_MAC_CHECK=0 OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$U"
[[ $RC -eq 0 && $(last) == "ops-collector-ssh: UNDO PASS (back to ops-collector 0.12.0; F1/S1 files untouched; collector restarted)" && $(ver) == "0.12.0 0.12.0 0.10.1 0.10.1 0.2.0" ]]
verdict "the printed restore (OPS_UNDO=1) works: back to 0.12.0" $?
: > "$SAND/h12/lc/calls.txt"

print -r -- "== the engine Mac's bug: a stale 0.12.0 master opened without the forced command =="
plant; alive "$(psock)"; verdict "stale cm-* master planted for alphapro's wifi route" $?
"$LCS" kickstart -k x; STATE alphapro:no-forced-command:wifi; verdict "0.12.0 reuses it: alphapro no-forced-command (as seen on the engine Mac)" $?
plant; alive "$(psock)"; verdict "stale master planted again (the 0.12.0 run closed it at exit)" $?
: > "$SAND/h12/lc/calls.txt"

print -r -- "== upgrade from 0.12.0 =="
run_block upgrade12 OPS_ZIP="$RZ" OPS_MAC_CHECK=0 OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$P"
[[ $RC -eq 0 && $(last) == "$PASSLINE" ]]; verdict "upgrade from 0.12.0: expected last line" $?
[[ $(ver) == "0.12.1 0.12.1 0.10.2 0.10.2 0.2.0" && $(bver "$V.before-s25.1") == 0.12.0 && $(tree_fp "$V.before-s25") == $OLDB ]]
verdict "upgrade: 0.12.1 / 0.12.1 / 0.10.2 / 0.10.2; venv-s24.before-s25.1 keeps 0.12.0; venv-s24.before-s25 (0.10.0) untouched" $?
[[ $(fp) == "$F1S1" ]]; verdict "upgrade: F1/S1 files byte-identical" $?
STATE airhub:ok:local alphapro:ok:wifi airclient:key-refused:'*'; verdict "upgrade: airhub ok via local, alphapro ok via wifi, airclient key-refused (honest)" $?
[[ $OUT == *"stale ssh connections from an older collector closed at start: 1"* ]] && ! alive "$(psock)"; verdict "upgrade: the stale 0.12.0 master was closed at start (count shown, master gone)" $?
cp "$SAND/authorized.orig" "$AUTH"
L="$H/Library/Logs/ops-centre/collector.log"
[[ -f $L && $(/usr/bin/stat -f %Lp "$L") == 600 ]] && ! /usr/bin/grep -qE '([0-9]{1,3}\.){3}[0-9]{1,3}' "$L" && ! /usr/bin/grep -q 's25-alpha' "$L" && [[ $OUT == *"mode 600, no addresses"* ]]
verdict "collector.log: mode 600 (printed as 600), no addresses or endpoint names" $?
/usr/bin/grep -q '^kickstart -k gui/.*/net.secondbrain.ops-collector$' "$SAND/h12/lc/calls.txt" && (( $(/usr/bin/grep -vc '^kickstart' "$SAND/h12/lc/calls.txt") == 0 ))
verdict "only net.secondbrain.ops-collector was restarted (stand-in launchctl)" $?
! /usr/bin/grep -E '^  [a-z]+ .* +$' <<< "$OUT" >/dev/null; verdict "check table: no trailing blanks (cosmetic line fixed)" $?

print -r -- "== rerun =="
run_block rerun OPS_ZIP="$RZ" OPS_MAC_CHECK=0 OPS_TEST_SWAPUSAGE="$NOSWAP"
[[ $RC -eq 0 && $OUT == *"already 0.12.1, nothing to install"* && $(last) == "$PASSLINE" && $(fp) == "$F1S1" ]]; verdict "rerun: no phrase needed, nothing reinstalled, PASS" $?
run_block rerun-lc-fail OPS_ZIP="$RZ" OPS_MAC_CHECK=0 OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_LAUNCHCTL="$LCFAIL"
[[ $RC -ne 0 && $(last) == "STOP: launchctl kickstart -k of net.secondbrain.ops-collector failed (exit 5). Nothing was installed by this run. Send me this output." ]]
verdict "rerun, launchctl fails: STOP, no silent continue" $?

print -r -- "== undo to 0.12.0 =="
run_block undo-wrong OPS_UNDO=1 OPS_MAC_CHECK=0 OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="APPROVE OPS-COLLECTOR UNDO 0.12.0"
[[ $RC -ne 0 && $(ver) == "0.12.1 0.12.1 0.10.2 0.10.2 0.2.0" ]]; verdict "undo, wrong phrase: STOP, still 0.12.1" $?
run_block undo OPS_UNDO=1 OPS_MAC_CHECK=0 OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$U"
[[ $RC -eq 0 && $(last) == "ops-collector-ssh: UNDO PASS (back to ops-collector 0.12.0; F1/S1 files untouched; collector restarted)" ]]; verdict "undo: expected last line" $?
[[ $(ver) == "0.12.0 0.12.0 0.10.1 0.10.1 0.2.0" && ! -e $V.before-s25.1 && $(tree_fp "$V.before-s25") == $OLDB && $(fp) == "$F1S1" ]]
verdict "undo: 0.12.0 back, venv-s24.before-s25.1 consumed, venv-s24.before-s25 untouched (the 0.12.0 undo still works)" $?
run_block upgrade-again OPS_ZIP="$RZ" OPS_MAC_CHECK=0 OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$P"
[[ $RC -eq 0 && $(last) == "$PASSLINE" && $(ver) == "0.12.1 0.12.1 0.10.2 0.10.2 0.2.0" ]]; verdict "upgrade after undo: PASS again" $?

print -r -- "== upgrade from 0.11.0 and from 0.10.0, and their undo =="
for start in 0.11.0 0.10.0; do
  nm=h${start//./}; mkhome $nm $start; verdict "fixture $nm: engine Mac on $start, F1/S1" $?
  v0=$(ver); F1S1=$(fp)
  run_block up-$nm OPS_ZIP="$RZ" OPS_MAC_CHECK=0 OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$P"
  [[ $RC -eq 0 && $(last) == "$PASSLINE" && $(ver) == "0.12.1 0.12.1 0.10.2 0.10.2 0.2.0" && $(bver "$V.before-s25.1") == 0.10.0 && $(fp) == "$F1S1" ]]
  verdict "upgrade from $start: PASS, 0.12.1 installed, backup keeps $start packages, F1/S1 unchanged" $?
  STATE airhub:ok:local alphapro:ok:wifi; verdict "upgrade from $start: airhub ok via local, alphapro ok via wifi" $?
  run_block undo-$nm OPS_UNDO=1 OPS_MAC_CHECK=0 OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$U"
  [[ $RC -eq 0 && $(last) == "ops-collector-ssh: UNDO PASS (back to ops-collector 0.10.0; F1/S1 files untouched; collector restarted)" && $(ver) == "$v0" ]]
  verdict "undo from 0.12.1 to $start: UNDO PASS, $v0 back" $?
done

print -r -- "== wrapper (scp replaced by a local copy; everything else as pasted) =="
H=$SAND/h12/h; V=$H/.local/share/ops-centre/venv-s24; LCS=$SAND/h12/lc/launchctl
mkdir -p "$SAND/bm"; cp "$B" "$SAND/bm/"
/usr/bin/sed "s#/usr/bin/scp -q \"\$H:/Users/Shared/GrokProjects/ops-centre/s25-collector-ssh-0.12.1/paste-blocks/\$N\"#/bin/cp \"$SAND/bm/\$N\"#" "$WR" > "$SAND/wrap-local.zsh"
! /usr/bin/grep -q 'scp' "$SAND/wrap-local.zsh"; verdict "wrapper copy for the test: only the scp line differs" $?
OUT=$(cd "$SAND" && /usr/bin/env -i HOME="$H" USER="$USER" PATH=/usr/bin:/bin:/usr/sbin:/sbin TMPDIR="${TMPDIR:-/tmp}" OPS_LAUNCHCTL="$LCS" OPS_OLLAMA_URL="$DEAD" OPS_SETTLE_S=0 OPS_ZIP="$RZ" OPS_MAC_CHECK=0 OPS_TEST_SWAPUSAGE="$NOSWAP" /bin/zsh -f "$SAND/wrap-local.zsh" < /dev/null 2>&1); RC=$?
print -r -- "--- wrapper (rc=$RC)" >> "$OUTS"; print -r -- "$OUT" >> "$OUTS"
[[ $RC -eq 0 && $(last) == "$PASSLINE" ]]; verdict "wrapper: sha256 OK, runs the block, PASS last line" $?
print -r -- "# altered" >> "$SAND/bm/${B:t}"
OUT=$(cd "$SAND" && /usr/bin/env -i HOME="$H" USER="$USER" PATH=/usr/bin:/bin:/usr/sbin:/sbin TMPDIR="${TMPDIR:-/tmp}" OPS_LAUNCHCTL="$LCS" /bin/zsh -f "$SAND/wrap-local.zsh" < /dev/null 2>&1); RC=$?
print -r -- "--- wrapper-altered (rc=$RC)" >> "$OUTS"; print -r -- "$OUT" >> "$OUTS"
[[ $RC -ne 0 && $(last) == "STOP: block-airhub-collector-ssh-0.12.1.zsh does not match its sha256. Nothing changed." && $OUT != *"step: pre-check"* ]]; verdict "wrapper: altered block is refused before it runs" $?

print -r -- "== hygiene =="
! /usr/bin/grep -qE '(^|[^0-9.])([0-9]{1,3}\.){3}[0-9]{1,3}([^0-9.]|$)' "$OUTS"; verdict "no address in any block output" $?
! /usr/bin/grep -qE 's25-(alpha|client|airhub)-|ssh-ed25519 AAAA|PRIVATE KEY' "$OUTS"; verdict "no endpoint name or key text in any block output" $?
realmap > "$SAND/map-after"; /usr/bin/cmp -s "$SAND/map-before" "$SAND/map-after"; verdict "launchd disabled map byte-identical (no label added)" $?
(( $(stages) == stages_before )); verdict "every run removed its \${TMPDIR:-/tmp} staging folder" $?
for s in $CM/*(N=); do [[ $cm_before == *"$s"* ]] || /usr/bin/ssh -F /dev/null -o ControlPath="$s" -O exit x >/dev/null 2>&1; done
"$PY" - "$here/../source/tools" "$F" <<'PYEOF'
import sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import s25fleet
s25fleet.stop(s25fleet.S25Fleet(Path(sys.argv[2]), ""))
PYEOF
[[ ! -e $F ]]; verdict "fake fleet stopped and removed" $?
if [[ ${OPS_TB_KEEP:-0} == 1 ]]; then print -r -- "kept $SAND"; else rm -rf "$SAND"; fi
print -r -- "test-blocks-s25: $pass passed, $fail failed"
(( fail == 0 ))
