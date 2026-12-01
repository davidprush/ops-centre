#!/bin/zsh
# Harness for the Ops Centre S25 0.12.0 AirHub block (block-airhub-collector-ssh-0.12.0.zsh). BotMachine only; never
# contacts another host. A throwaway HOME under ${TMPDIR:-/tmp} is set up as an AirHub on 0.11.0 after F1 and S1
# (venv-s24 with ops-collector 0.10.0 / ops-web 0.11.0 from the S24 zip, collector-ssh_config with the S1 loopback map,
# collector-known_hosts, the self ops-read line, collector.toml with the F1 ssh_config line, real-fleet.toml), the fleet is
# the S25 loopback fake fleet (scratch sshd on 127.0.0.1, ports from 18991 after a free check, throwaway keys), and a
# stand-in launchctl (OPS_LAUNCHCTL) runs one `ops-collector run --once --real-fleet` in that HOME on kickstart, so the real
# launchd is never touched. Swap is stubbed (OPS_TEST_SWAPUSAGE) except in the live swap-stop check.
# Usage: test-blocks-s25.zsh <python 3.13> <ops-centre-s25-0.12.0.zip> <ops-centre-s24-0.11.0.zip>
set -u
PY=${1:a} ZIP=${2:a} OLDZIP=${3:a}
here=${0:A:h}
B=$here/block-airhub-collector-ssh-0.12.0.zsh
pass=0 fail=0
ok()  { print -r -- "PASS  $1"; (( pass++ )) }
bad() { print -r -- "FAIL  $1"; (( fail++ )) }
verdict() { if (( $2 == 0 )); then ok "$1"; else bad "$1"; fi }
SAND=$(mktemp -d "${TMPDIR:-/tmp}/ops-s25-blocks.XXXXXX")
stages() { print -rl -- "${TMPDIR:-/tmp}"/ops-s25-block.*(N) | /usr/bin/grep -c . }
stages_before=$(stages)
realmap() { /bin/launchctl print-disabled "gui/$(id -u)" 2>/dev/null | /usr/bin/grep -F '"' | /usr/bin/sed 's/^[[:space:]]*//' | LC_ALL=C sort }
realmap > "$SAND/map-before"
NOSWAP="total = 1024.00M  used = 0.00M  free = 1024.00M  (encrypted)"
DEAD="http://127.0.0.1:9"

print -r -- "== static checks =="
/bin/zsh -n "$B"; verdict "zsh syntax" $?
body=("${(@f)$(/usr/bin/grep -v '^#' "$B")}")
[[ ${body[1]} == '( set -e -o pipefail' && ${body[-1]} == ')' ]]; verdict "wrapped in ( set -e -o pipefail ... )" $?
[[ ${body[2]// /} == 'cd~' ]]; verdict "first command is cd ~" $?
pre=$(/usr/bin/grep -n 'vm.swapusage' "$B" | head -1 | cut -d: -f1)
act=$(/usr/bin/grep -nE 'mktemp|scp |pip install|ditto|launchctl|/bin/mv|/bin/rm' "$B" | head -1 | cut -d: -f1)
/usr/bin/grep -q 'bridge0' "$B" && /usr/bin/grep -q '/api/version' "$B" && (( pre < act ))
verdict "pre-check (docked, Ollama, swap) comes before any staging or change" $?
/usr/bin/grep -q 'exit !(s + 0 > 0)' "$B"; verdict "swap above 0.00M stops" $?
! /usr/bin/grep -qE 'Desktop|/Volumes/Work|\.local"' "$B"; verdict "no ~/Desktop, no /Volumes/Work, no literal .local\"" $?
/usr/bin/grep -q 'mktemp -d "${TMPDIR:-/tmp}/ops-s25-block' "$B"; verdict "staging only in \${TMPDIR:-/tmp}" $?
/usr/bin/grep -q 'APPROVE OPS-COLLECTOR 0.12.0' "$B" && /usr/bin/grep -q 'APPROVE OPS-COLLECTOR UNDO 0.12.0' "$B"
verdict "typed approval for the change and for the undo" $?

print -r -- "== fixture: AirHub on 0.11.0 after F1 + S1, loopback fake fleet =="
H=$SAND/h
mkdir -p "$H/.local/share/ops-centre" "$H/.local/bin" "$H/.config/ops-centre" "$H/.ssh" "$H/Downloads"
chmod 700 "$H/.ssh"
X=$SAND/old; mkdir -p "$X"; /usr/bin/ditto -x -k "$OLDZIP" "$X"
OD=$X/ops-centre-s24-0.11.0/dist
V=$H/.local/share/ops-centre/venv-s24
"$PY" -m venv "$V" && "$V/bin/python" -m pip install -q --disable-pip-version-check "$OD/ops_core-0.10.0-py3-none-any.whl" \
  "$OD/ops_agent-0.10.0-py3-none-any.whl" "$OD/ops_collector-0.10.0-py3-none-any.whl" "$OD/huddy_theme-0.2.0-py3-none-any.whl" \
  "$OD/ops_web-0.11.0-py3-none-any.whl" > "$SAND/pip-old.log" 2>&1
verdict "fixture venv-s24 with ops-collector 0.10.0 / ops-web 0.11.0 (from the S24 zip)" $?
for e in ops-agent ops-collector ops-web; do ln -sfn "$V/bin/$e" "$H/.local/bin/$e"; done
print -r -- 'host = "airhub"' > "$H/.config/ops-centre/agent.toml"
F=$SAND/fleet
"$PY" - "$here/../source/tools" "$F" "$V/bin/ops-agent" "$H" > "$SAND/fixture.log" 2>&1 <<'PYEOF'
import json, os, sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import s25fleet
f = s25fleet.start(Path(sys.argv[2]), sys.argv[3])
s25fleet.route(f, {f.ports["good"]: "alphapro"})
H = Path(sys.argv[4]); C = H / ".config" / "ops-centre"
t, b = s25fleet.blob(f.keys["host_a"].with_suffix(".pub"))
rid = f.keys["ops-read"]
common = ["  IdentitiesOnly yes", "  IdentityAgent none", f'  UserKnownHostsFile "{C / "collector-known_hosts"}"',
          "  StrictHostKeyChecking yes", "  CheckHostIP no", "  BatchMode yes", "  ForwardAgent no", "  ConnectTimeout 3"]
cfg = ["# begin ops-health-self loopback (S1)", "Host s25-airhub-tb s25-airhub-wifi airhub", "  HostName 127.0.0.1",
       "  HostKeyAlias airhub", "# end ops-health-self loopback", "",
       "# Written by the Ops health fix (collector only).",
       "Host s25-alpha-tb s25-alpha-wifi", f"  User {f.me}", f'  IdentityFile "{rid}"', *common, "",
       "Host s25-client-tb", f"  User {f.me}", f'  IdentityFile "{rid}"', *common, "",
       "Host *", f'  IdentityFile "{rid}"', *common, "",
       "Host s25-alpha-tb", "  HostName 127.0.0.1", f"  Port {f.ports['dead']}",
       "Host s25-alpha-wifi", "  HostName 127.0.0.1", f"  Port {f.ports['good']}",
       "Host s25-client-tb", "  HostName 127.0.0.1", f"  Port {f.ports['refuse']}", ""]
(C / "collector-ssh_config").write_text("\n".join(cfg))
(C / "collector-known_hosts").write_text("".join(f"{n} {t} {b}\n" for n in (
    "s25-alpha-tb", "s25-alpha-wifi", "s25-client-tb", "s25-airhub-tb", "s25-airhub-wifi", "airhub")))
(C / "real-fleet.toml").write_text("\n".join([
    'schema = "ops-real-fleet/1"', 'this = "airhub"', f'read_identity = "{rid}"', f'act_identity = "{f.keys["ops-act"]}"',
    'known_hosts = "~/.ssh/known_hosts"', 'no_thunderbolt = [["airclient", "airhub"]]', "",
    f'[hosts.airhub]\nuser = "{f.me}"\nhome = "{H}"\nthunderbolt = "s25-airhub-tb"\nwifi = "s25-airhub-wifi"\n',
    f'[hosts.alphapro]\nuser = "{f.me}"\nhome = "/Users/x"\nthunderbolt = "s25-alpha-tb"\nwifi = "s25-alpha-wifi"\n',
    f'[hosts.airclient]\nuser = "{f.me}"\nhome = "/Users/x"\nwifi = "s25-client-tb"\n']))
ms = [{"name": n, "display_name": d, "model": None, "lan_address": None, "local_name": None, "thunderbolt_address": None,
       "link": "unknown", "ssh_alias": n, "status": st} for n, d, st in (
    ("airhub", "AirHub", "active"), ("alphapro", "AlphaPro", "active"), ("airclient", "AirClient", "active"),
    ("botmachine", "BotMachine", "active"), ("mediaserver", "MediaServer", "observe-only"))]
(C / "hostmap.json").write_text(json.dumps({"schema": "ops-hostmap/1", "machines": ms}))
(C / "collector.toml").write_text('hostmap = "~/.config/ops-centre/hostmap.json"\n'
                                  'state_dir = "~/Library/Application Support/ops-centre/collector"\n'
                                  'loopback_only = false   # only takes effect with run --real-fleet (the LaunchAgent)\n'
                                  'notify = false\nconnect_timeout_s = 3\ncommand_timeout_s = 10\n'
                                  'ssh_config = "~/.config/ops-centre/collector-ssh_config"\n')
pub = " ".join(s25fleet.blob(rid.with_suffix(".pub")))
(H / ".ssh" / "authorized_keys").write_text(f'restrict,command="{H}/.local/bin/ops-agent read-only" {pub} sshush:airhub:ops-read\n')
for p in C.iterdir():
    os.chmod(p, 0o600)
print(json.dumps({"root": str(f.root), "ports": f.ports}))
PYEOF
verdict "fixture: fake fleet started (ports $(/usr/bin/tail -1 "$SAND/fixture.log" | "$PY" -c 'import json,sys; print(",".join(str(v) for v in json.loads(sys.stdin.read())["ports"].values()))' 2>/dev/null)), F1/S1 files written" $?
LCS=$SAND/lc/launchctl; mkdir -p "${LCS:h}"
cat > "$LCS" <<LCSEOF
#!/bin/zsh
print -r -- "\$*" >> "${LCS:h}/calls.txt"
case "\$1" in
  kickstart) HOME="$H" "$H/.local/bin/ops-collector" run --once --real-fleet > "${LCS:h}/run.log" 2>&1 ;;
  *) print -r -- "stand-in launchctl: \$1 not supported" >&2; exit 64 ;;
esac
LCSEOF
chmod 755 "$LCS"
fp() { for f in "$H/.config/ops-centre/collector-ssh_config" "$H/.config/ops-centre/collector-known_hosts" "$H/.config/ops-centre/collector.toml" "$H/.config/ops-centre/real-fleet.toml" "$H/.ssh/authorized_keys"; do /usr/bin/shasum -a 256 "$f" | /usr/bin/cut -c1-64; done }
F1S1=$(fp)
cp "$ZIP" "$ZIP.sha256" "$SAND/" 2>/dev/null; RZ=$SAND/${ZIP:t}
ver() { "$V/bin/python" -c 'from importlib.metadata import version as v; print(v("ops-collector"), v("ops-web"), v("ops-agent"), v("ops-core"))' }
OUTS=$SAND/all-output.txt; : > "$OUTS"
run_block() {  # run_block <label> [env...]; sets OUT, RC
  local label=$1; shift
  OUT=$(cd "$SAND" && /usr/bin/env -i HOME="$H" USER="$USER" LOGNAME="$USER" PATH=/usr/bin:/bin:/usr/sbin:/sbin TMPDIR="${TMPDIR:-/tmp}" \
        OPS_LAUNCHCTL="$LCS" OPS_OLLAMA_URL="$DEAD" OPS_SETTLE_S=0 "$@" /bin/zsh -f "$B" < /dev/null 2>&1); RC=$?
  print -r -- "--- $label (rc=$RC)" >> "$OUTS"; print -r -- "$OUT" >> "$OUTS"
}
last() { print -r -- "${${(f)OUT}[-1]}" }
ZSHA=$(/usr/bin/awk '{print $1}' "$ZIP.sha256"); P="APPROVE OPS-COLLECTOR 0.12.0 ${ZSHA[1,8]}"

print -r -- "== stops (nothing changes) =="
run_block wrong-mac OPS_ZIP="$RZ" OPS_TEST_SWAPUSAGE="$NOSWAP"
[[ $RC -ne 0 && $(last) == "STOP: this block is for AirHub"* && $(ver) == "0.10.0 0.11.0 0.10.0 0.10.0" ]]; verdict "wrong Mac: STOP, nothing changed" $?
run_block swap-live OPS_ZIP="$RZ" OPS_MAC_CHECK=0
if [[ $(/usr/sbin/sysctl -n vm.swapusage | /usr/bin/awk '{print $6}') != 0.00M ]]; then
  [[ $RC -eq 2 && $(last) == "STOP: swap in use is "*"(the limit for this step is 0.00M)"* ]]; verdict "swap above 0.00M (BotMachine's real swap): STOP" $?
else
  ok "swap is 0.00M here: live swap stop not applicable"
fi
run_block swap-stub OPS_ZIP="$RZ" OPS_MAC_CHECK=0 OPS_TEST_SWAPUSAGE="total = 1024.00M  used = 0.25M  free = 1023.75M  (encrypted)"
[[ $RC -eq 2 && $(last) == "STOP: swap in use is 0.25M"* && ${${(f)OUT}[1]} == "== pre-check"* && $OUT == *"docked: "* && $OUT == *"Ollama: "* ]]
verdict "swap 0.25M: STOP after the docked / Ollama report" $?
run_block missing-zip OPS_ZIP="$SAND/none.zip" OPS_MAC_CHECK=0 OPS_TEST_SWAPUSAGE="$NOSWAP"
[[ $RC -ne 0 && $(last) == "STOP: missing release zip"* ]]; verdict "missing zip: STOP" $?
mkdir -p "$SAND/tamper"; cp "$RZ" "$SAND/tamper/"; print -r -- "$(/usr/bin/awk '{print "0000000000000000000000000000000000000000000000000000000000000000  " $2}' "$ZIP.sha256")" > "$SAND/tamper/${ZIP:t}.sha256"
run_block tampered OPS_ZIP="$SAND/tamper/${ZIP:t}" OPS_MAC_CHECK=0 OPS_TEST_SWAPUSAGE="$NOSWAP"
[[ $RC -ne 0 && $(last) == "STOP: the release zip does not match its .sha256"* ]]; verdict "altered zip: STOP" $?
run_block wrong-phrase OPS_ZIP="$RZ" OPS_MAC_CHECK=0 OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="APPROVE OPS-COLLECTOR 0.12.0 00000000"
[[ $RC -ne 0 && $(last) == "STOP: the phrase did not match. Nothing changed." && ! -e $V.before-s25 && $(ver) == "0.10.0 0.11.0 0.10.0 0.10.0" ]]
verdict "wrong phrase: STOP, no backup, still 0.10.0" $?
run_block undo-nothing OPS_UNDO=1 OPS_MAC_CHECK=0 OPS_TEST_SWAPUSAGE="$NOSWAP"
[[ $RC -ne 0 && $(last) == "STOP: there is no venv-s24.before-s25 backup"* ]]; verdict "undo before any upgrade: STOP" $?

print -r -- "== upgrade from 0.10.0 / 0.11.0 =="
run_block upgrade OPS_ZIP="$RZ" OPS_MAC_CHECK=0 OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$P"
[[ $RC -eq 0 && $(last) == "ops-collector-ssh: PASS (0.12.0 running; airhub ok via local; every Mac shows an honest state; F1/S1 files untouched)" ]]
verdict "upgrade: expected last line" $?
# the copy's scripts point at venv-s24/bin/python (absolute shebangs), so read its version from its metadata
old_meta=("$V.before-s25"/lib/python3.*/site-packages/ops_collector-0.10.0.dist-info(N))
[[ $(ver) == "0.12.0 0.12.0 0.10.1 0.10.1" && -d $V.before-s25 && ${#old_meta} -eq 1 ]]
verdict "upgrade: 0.12.0 / 0.12.0 / 0.10.1 / 0.10.1 installed; venv-s24.before-s25 keeps 0.10.0" $?
[[ $(fp) == "$F1S1" ]]; verdict "upgrade: F1/S1 files (collector-ssh_config with the loopback map, collector-known_hosts, self line) byte-identical" $?
ST="$H/Library/Application Support/ops-centre/collector"
"$PY" - "$ST" <<'PYEOF'
import json, sys
by = {h["id"]: h for h in json.load(open(sys.argv[1] + "/fleet.json"))["hosts"]}
assert by["airhub"]["state"] == "ok" and by["airhub"]["endpoint"] == "local", by["airhub"]
assert by["alphapro"]["state"] == "ok" and by["alphapro"]["endpoint"] == "wifi", by["alphapro"]
assert by["airclient"]["state"] == "key-refused", by["airclient"]
PYEOF
verdict "upgrade: airhub ok via local, alphapro ok via wifi (F1 names and keys honoured), airclient key-refused (honest)" $?
L="$H/Library/Logs/ops-centre/collector.log"
[[ -f $L && $(/usr/bin/stat -f %Lp "$L") == 600 ]] && ! /usr/bin/grep -qE '([0-9]{1,3}\.){3}[0-9]{1,3}' "$L" && ! /usr/bin/grep -q 's25-alpha' "$L"
verdict "collector.log: written, mode 600, no addresses or endpoint names" $?
/usr/bin/grep -q '^kickstart -k gui/.*/net.secondbrain.ops-collector$' "$SAND/lc/calls.txt" && (( $(/usr/bin/grep -vc '^kickstart' "$SAND/lc/calls.txt") == 0 ))
verdict "only net.secondbrain.ops-collector was restarted (stand-in launchctl)" $?

print -r -- "== rerun =="
run_block rerun OPS_ZIP="$RZ" OPS_MAC_CHECK=0 OPS_TEST_SWAPUSAGE="$NOSWAP"
[[ $RC -eq 0 && $OUT == *"already 0.12.0: nothing to install"* && $(last) == "ops-collector-ssh: PASS"* && $(fp) == "$F1S1" ]]
verdict "rerun: no phrase needed, nothing reinstalled, PASS, F1/S1 unchanged" $?

print -r -- "== undo =="
run_block undo-wrong OPS_UNDO=1 OPS_MAC_CHECK=0 OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="APPROVE OPS-COLLECTOR UNDO 0.11.0"
[[ $RC -ne 0 && $(ver) == "0.12.0 0.12.0 0.10.1 0.10.1" ]]; verdict "undo, wrong phrase: STOP, still 0.12.0" $?
run_block undo OPS_UNDO=1 OPS_MAC_CHECK=0 OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="APPROVE OPS-COLLECTOR UNDO 0.12.0"
[[ $RC -eq 0 && $(last) == "ops-collector-ssh: UNDO PASS (back to ops-collector 0.10.0; F1/S1 files untouched; collector restarted)" ]]
verdict "undo: expected last line" $?
[[ $(ver) == "0.10.0 0.11.0 0.10.0 0.10.0" && ! -e $V.before-s25 && $(fp) == "$F1S1" ]]; verdict "undo: 0.10.0 / 0.11.0 back, backup consumed, F1/S1 unchanged" $?
run_block upgrade-again OPS_ZIP="$RZ" OPS_MAC_CHECK=0 OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_TYPED="$P"
[[ $RC -eq 0 && $(last) == "ops-collector-ssh: PASS"* && $(ver) == "0.12.0 0.12.0 0.10.1 0.10.1" ]]; verdict "upgrade after undo: PASS again" $?

print -r -- "== hygiene =="
! /usr/bin/grep -qE '(^|[^0-9.])([0-9]{1,3}\.){3}[0-9]{1,3}([^0-9.]|$)' "$OUTS"; verdict "no address in any block output" $?
! /usr/bin/grep -qE 's25-(alpha|client|airhub)-|ssh-ed25519 AAAA|PRIVATE KEY' "$OUTS"; verdict "no endpoint name or key text in any block output" $?
realmap > "$SAND/map-after"; /usr/bin/cmp -s "$SAND/map-before" "$SAND/map-after"; verdict "launchd disabled map byte-identical (no label added)" $?
(( $(stages) == stages_before )); verdict "every run removed its \${TMPDIR:-/tmp} staging folder" $?
"$PY" - "$here/../source/tools" "$F" <<'PYEOF'
import sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import s25fleet
f = s25fleet.S25Fleet(Path(sys.argv[2]), "")
s25fleet.stop(f)
PYEOF
[[ ! -e $F ]]; verdict "fake fleet stopped and removed" $?
if [[ ${OPS_TB_KEEP:-0} == 1 ]]; then print -r -- "kept $SAND"; else rm -rf "$SAND"; fi
print -r -- "test-blocks-s25: $pass passed, $fail failed"
(( fail == 0 ))
