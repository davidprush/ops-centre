#!/bin/zsh
# Harness for the Ops Centre S16.1 0.7.0 paste blocks. Runs on BotMachine only and never contacts another host:
# every live run uses a throwaway HOME under ${TMPDIR:-/tmp}, OPS_ZIP pointing at the release zip (so no block copies
# anything), OPS_MAC_CHECK=0 (BotMachine is none of the three Macs; the default Mac check is tested too), a fake
# `sshush` for the ops-act blocks, and the real-names loopback fixture (scratch sshd on 127.0.0.1 only) for the fleet
# drill. Live LaunchAgent bootstrap/bootout/disable is proven by the ops-agent test suite with scratch labels; here the
# launchd blocks run as dry runs and the kill/uninstall blocks act on scratch .s161test-xxxx labels only.
# Usage: test-blocks.zsh <python with ops-core installed> <ops-centre-s16.1-0.7.0.zip>
set -u
PY=${1:a} ZIP=${2:a}
here=${0:A:h}
pass=0 fail=0
N=ops-centre-s16.1-0.7.0
SAND=$(mktemp -d "${TMPDIR:-/tmp}/ops-s161-blocks.XXXXXX")
mkdir -p "$SAND/empty"
SFX=.s161test-$(LC_ALL=C /usr/bin/tr -dc 'a-z0-9' < /dev/urandom | /usr/bin/head -c 6)
MACS=(airhub alphapro airclient)

ok()  { print -r -- "PASS  $1"; (( pass++ )) }
bad() { print -r -- "FAIL  $1"; (( fail++ )) }
verdict() { if (( $2 == 0 )); then ok "$1"; else bad "$1"; fi }   # verdict <name> <status>

static_checks() {
  local b=$1 f=$2 body pre act
  /bin/zsh -n "$f"; verdict "$b: zsh syntax" $?
  body=("${(@f)$(/usr/bin/grep -v '^#' "$f")}")
  [[ ${body[1]} == '( set -e -o pipefail' && ${body[-1]} == ')' ]]; verdict "$b: wrapped in ( set -e -o pipefail ... )" $?
  [[ ${body[2]// /} == 'cd~' ]]; verdict "$b: first command is cd ~" $?
  pre=$(/usr/bin/grep -n 'vm.swapusage' "$f" | head -1 | cut -d: -f1)
  act=$(/usr/bin/grep -nE 'mktemp|scp |pip install|-m venv|launchctl|launchd |rm -|ditto|ln -s|cat >' "$f" | head -1 | cut -d: -f1)
  /usr/bin/grep -q 'bridge0' "$f" && /usr/bin/grep -q '/api/version' "$f" && (( pre < act ))
  verdict "$b: pre-check (Thunderbolt Bridge, Ollama /api/version, swap) comes before any staging, install or removal" $?
  /usr/bin/grep -q 'OPS_SWAP_STOP_MB:-1024' "$f" && /usr/bin/grep -q 'OPS_SWAP_WARN_MB:-512' "$f"
  verdict "$b: swap 512 MB warns, 1024 MB stops" $?
  /usr/bin/grep -q 'STOP: this block is for ' "$f"; verdict "$b: refuses to run on the wrong Mac" $?
  /usr/bin/grep -qF '${TMPDIR:-/tmp}' "$f"; verdict "$b: stages in \${TMPDIR:-/tmp}" $?
  ! /usr/bin/grep -q '/Volumes/W[o]rk' "$f"; verdict "$b: no Work-SSD path" $?
  ! /usr/bin/grep -qi 'deskt[o]p' "$f"; verdict "$b: no Desktop path" $?
  ! /usr/bin/grep -nE '(^|[^-.A-Za-z0-9_/"])(/usr/bin/)?(ssh|scp|rsync|sftp) ' "$f" | /usr/bin/grep -vE '/usr/bin/scp -q "botmachine:'
  verdict "$b: no ssh/rsync/sftp; scp only from the host name botmachine (install blocks, when no zip is given)" $?
  ! /usr/bin/grep -nE 'authorized_keys' "$f"; verdict "$b: never touches authorized_keys (ops-act lines go through sshush)" $?
  ! /usr/bin/grep -nE '/bin/launchctl' "$f" | /usr/bin/grep -vE '/bin/launchctl list \|'
  verdict "$b: launchctl only through 'ops-agent launchd' (Ops Centre labels only)" $?
  ! /usr/bin/grep -nE '0\.0\.0\.0|sudo |kill -9|killall|pkill' "$f"; verdict "$b: no 0.0.0.0 bind, no sudo, no kill" $?
  "$PY" -c 'import sys, ops_core; t = open(sys.argv[1], encoding="utf-8").read(); f = ops_core.scan(t); p = ops_core.private_addresses([t]); print("   scan:", f.summary(), "| private addresses:", len(p)); sys.exit(1 if f or p or ".local\"" in t or ("airhub" + ".local") in t else 0)' "$f"
  verdict "$b: no secrets, no private addresses, no .local names in the block text" $?
}

run_block() {  # run_block <label> <file> <home> [env assignments...]; sets OUT and RC
  local label=$1 f=$2 home=$3; shift 3
  mkdir -p "$home"
  OUT=$(/usr/bin/env HOME="$home" PIP_DISABLE_PIP_VERSION_CHECK=1 OPS_UNDOCKED_OK=1 "$@" /bin/zsh "$f" 2>&1 < /dev/null); RC=$?
  print -r -- "$OUT" > "$SAND/$label.log"
}
nothing_installed() { [[ ! -e "$1/.local/share/ops-centre/venv-s161" && ! -e "$1/.local/bin/ops-agent" && ! -e "$1/Applications/Ops.app" && ! -e "$1/Library/LaunchAgents" ]] }
first_line_precheck() { [[ ${${(f)OUT}[1]} == "== pre-check"* ]] }
staging() { print -r -- ${#${(f)"$(/bin/ls -d "${TMPDIR:-/tmp}"/ops-s161-block.* 2>/dev/null)"}} }
stages_before=$(/bin/ls -d "${TMPDIR:-/tmp}"/ops-s161-block.* 2>/dev/null | wc -l | tr -d ' ')

print -r -- "== release zip =="
[[ -f $ZIP && -f $ZIP.sha256 ]] && (cd "${ZIP:h}" && /usr/bin/shasum -a 256 -c "${ZIP:t}.sha256" >/dev/null)
verdict "release zip matches its .sha256" $?
X=$SAND/unzipped
mkdir -p "$X" && /usr/bin/ditto -x -k "$ZIP" "$X"
R=$X/$N
[[ -d $R ]]; verdict "zip unpacks to $N/" $?
(cd "$R" && /usr/bin/shasum -a 256 -c MANIFEST.sha256 >/dev/null); verdict "MANIFEST.sha256 verifies every file" $?
for w in ops_core-0.7.0 ops_agent-0.7.0 ops_collector-0.7.0 ops_web-0.7.0 ops_tui-0.1.6 huddy_theme-0.1.0; do
  [[ -f $R/dist/$w-py3-none-any.whl ]] || bad "dist/ has $w wheel"
done
(cd "$R/dist" && /usr/bin/shasum -a 256 -c ./*.sha256 >/dev/null); verdict "dist/ has the six wheels; every dist .sha256 verifies" $?
/usr/bin/codesign --verify --deep --strict "$R/app/Ops.app" 2>/dev/null; verdict "app/Ops.app ad-hoc signature verifies after unzip" $?
blocks=( $here/block-*.zsh(N:t:r) )
(( ${#blocks} == 22 )) && [[ -f $R/paste-blocks/PASTE-BLOCKS.md && -f $R/paste-blocks/CHECKLIST.md && -f $R/paste-blocks/test-blocks.zsh ]]
verdict "22 blocks (7 per Mac + fleet drill), PASTE-BLOCKS.md, CHECKLIST.md, test-blocks.zsh present" $?
[[ -z $(/usr/bin/find "$R" \( -name tests -o -name evidence -o -name .git -o -name __pycache__ -o -name .mypy_cache -o -name .ruff_cache \) -print) ]]
verdict "no tests/, evidence/, .git/ or caches in the zip" $?
! /usr/bin/grep -rIl '/Volumes/W[o]rk' "$R" >/dev/null; verdict "zero Work-SSD paths in the zip" $?
! /usr/bin/grep -rIil --exclude=test-blocks.zsh 'deskt[o]p' "$R/paste-blocks" >/dev/null; verdict "zero Desktop paths in the paste blocks" $?
"$PY" - "$R" <<'PYEOF'
import pathlib, sys, ops_core
root = pathlib.Path(sys.argv[1])
bad = []
for p in root.rglob("*"):
    if p.is_file() and p.suffix in {".py", ".md", ".zsh", ".toml", ".json", ".css", ".js", ".swift", ".plist", ".txt", ".sha256", ".in", ".sh"}:
        t = p.read_text(encoding="utf-8", errors="replace")
        if ops_core.private_addresses([t]):
            bad.append(str(p.relative_to(root)))
print("   files with private addresses:", bad or "none")
sys.exit(1 if bad else 0)
PYEOF
verdict "no private addresses in any text file of the zip" $?

for b in $blocks; do
  print -r -- "== ${b#block-} (static) =="
  static_checks ${b#block-} "$here/$b.zsh"
done

print -r -- "== install blocks: stops before anything is installed =="
f=$here/block-airhub-install.zsh
run_block wrong-mac "$f" "$SAND/h-stop1" OPS_ZIP="$ZIP"
[[ $RC -eq 2 && $OUT == *"STOP: this block is for AirHub but this Mac is"* ]] && first_line_precheck && nothing_installed "$SAND/h-stop1"
verdict "airhub-install: on another Mac (BotMachine) it stops after the pre-check, nothing installed" $?
if ! /sbin/ifconfig bridge0 2>/dev/null | /usr/bin/grep -q 'status: active'; then
  run_block undocked "$f" "$SAND/h-stop1" OPS_ZIP="$ZIP" OPS_MAC_CHECK=0 OPS_UNDOCKED_OK=0
  [[ $RC -eq 2 && $OUT == *"STOP: this Mac is not docked."* ]] && nothing_installed "$SAND/h-stop1"
  verdict "airhub-install: undocked (no active Thunderbolt Bridge on BotMachine) stops unless OPS_UNDOCKED_OK=1" $?
  run_block undocked-kill "$here/block-airhub-kill.zsh" "$SAND/h-stop1" OPS_MAC_CHECK=0 OPS_UNDOCKED_OK=0
  [[ $OUT != *"STOP: this Mac is not docked."* ]]; verdict "airhub-kill: the kill switch never waits for docking" $?
fi
run_block swap-stop "$f" "$SAND/h-stop1" OPS_ZIP="$ZIP" OPS_SWAP_STOP_MB=0
[[ $RC -eq 2 && $OUT == *"STOP: swap in use is"* ]] && nothing_installed "$SAND/h-stop1"
verdict "airhub-install: swap at the stop threshold stops before anything is installed" $?
run_block missing-zip "$f" "$SAND/h-stop2" OPS_ZIP="$SAND/empty/none.zip" OPS_MAC_CHECK=0
[[ $RC -ne 0 && $OUT == *"STOP: missing release zip"* ]] && first_line_precheck && nothing_installed "$SAND/h-stop2"
verdict "airhub-install: a missing zip stops before anything is installed" $?
run_block missing-python "$f" "$SAND/h-stop3" OPS_PYTHONS="$SAND/no-such-python3" OPS_ZIP="$ZIP" OPS_MAC_CHECK=0
[[ $RC -ne 0 && $OUT == *"brew install python@3.13"* && $OUT == *"uv python install"* ]] && nothing_installed "$SAND/h-stop3"
verdict "airhub-install: no Python 3.11-3.13 stops with the brew/uv hint" $?
mkdir -p "$SAND/tamper" && /bin/cp "$ZIP" "$SAND/tamper/$N.zip" && /bin/cp "$ZIP.sha256" "$SAND/tamper/$N.zip.sha256" \
  && print -rn -- "x" >> "$SAND/tamper/$N.zip"
run_block tampered "$f" "$SAND/h-stop4" OPS_ZIP="$SAND/tamper/$N.zip" OPS_MAC_CHECK=0
[[ $RC -ne 0 && $OUT == *"does not match its .sha256"* ]] && nothing_installed "$SAND/h-stop4"
verdict "airhub-install: a zip that fails its sha256 stops before anything is installed" $?
run_block dry "$f" "$SAND/h-stop5" OPS_ZIP="$ZIP" OPS_MAC_CHECK=0 OPS_DRY_RUN=1
[[ $RC -eq 0 && $OUT == *"MANIFEST.sha256: all files OK"* && $OUT == *"DRY-RUN: would install ops-agent + ops-collector + ops-web 0.7.0"* ]] \
  && nothing_installed "$SAND/h-stop5"
verdict "airhub-install: OPS_DRY_RUN=1 checks the zip and installs nothing" $?
mkdir -p "$SAND/h-stop6/.config/ops-centre" && print -r -- 'host = "alphapro"' > "$SAND/h-stop6/.config/ops-centre/agent.toml"
run_block wrong-host "$f" "$SAND/h-stop6" OPS_ZIP="$ZIP" OPS_MAC_CHECK=0
[[ $RC -ne 0 && $OUT == *"STOP: ~/.config/ops-centre/agent.toml says host = alphapro, not airhub"* ]] && nothing_installed "$SAND/h-stop6"
verdict "airhub-install: an existing agent.toml for another host stops the install" $?

print -r -- "== install blocks: live in throwaway HOMEs =="
mkdir -p "$SAND/h-airclient/.local/bin" "$SAND/prev"
print -r -- $'#!/bin/sh\necho 0.6.0' > "$SAND/prev/ops-agent" && chmod 755 "$SAND/prev/ops-agent"
ln -s "$SAND/prev/ops-agent" "$SAND/h-airclient/.local/bin/ops-agent"
for m in $MACS; do
  H=$SAND/h-$m
  run_block install-$m "$here/block-$m-install.zsh" "$H" OPS_ZIP="$ZIP" OPS_MAC_CHECK=0
  [[ $RC -eq 0 && $OUT == *"Ops.app: signature valid (ad-hoc)"* && $OUT == *"ops-core 0.7.0 | ops-agent 0.7.0"* \
     && $OUT == *"~/.local/bin/ops-agent resolves in a clean zsh: ops-agent 0.7.0"* && $OUT == *"agent.toml: written (host = $m)"* ]] \
     && [[ $(/usr/bin/readlink "$H/.local/bin/ops-agent") == $H/.local/share/ops-centre/venv-s161/bin/ops-agent ]] \
     && /usr/bin/env -i HOME="$H" PATH=/usr/bin:/bin:/usr/sbin:/sbin /bin/zsh -f -c '"$HOME/.local/bin/ops-agent" --version' | /usr/bin/grep -qx 0.7.0 \
     && [[ -f $H/.config/ops-centre/roles/ops-collector.toml && -x $H/.ops-relocate/bin/opsvc ]] \
     && /usr/bin/codesign --verify --deep --strict "$H/Applications/Ops.app" 2>/dev/null \
     && [[ $(/usr/bin/defaults read "$H/Applications/Ops.app/Contents/Info" CFBundleShortVersionString) == 0.7.0 ]] \
     && [[ ! -e $H/Library/LaunchAgents ]] && first_line_precheck
  verdict "$m-install: ops-agent 0.7.0 at ~/.local/bin/ops-agent runs under the forced-command PATH; role + opsvc; Ops.app 0.7.0; nothing loaded" $?
done
[[ -x $SAND/h-airhub/.local/bin/ops-web && -x $SAND/h-airhub/.local/bin/ops-collector && -f $SAND/h-airhub/.ops-relocate/services/ops-collector.env ]] \
  && [[ -x $SAND/h-alphapro/.local/bin/ops-collector && ! -e $SAND/h-alphapro/.local/bin/ops-web ]] \
  && [[ ! -e $SAND/h-airclient/.local/bin/ops-collector && ! -e $SAND/h-airclient/.local/bin/ops-web ]]
verdict "packages per Mac: AirHub core+agent+collector+web; AlphaPro core+agent+collector (not loaded); AirClient core+agent only" $?
[[ $(/bin/cat "$SAND/h-airclient/.local/share/ops-centre/s161-previous-agent" 2>/dev/null) == $SAND/prev/ops-agent ]]
verdict "airclient-install: remembers the previous ~/.local/bin/ops-agent link for rollback" $?
run_block reinstall-airhub "$here/block-airhub-install.zsh" "$SAND/h-airhub" OPS_ZIP="$ZIP" OPS_MAC_CHECK=0
[[ $RC -eq 0 && $OUT == *"agent.toml: kept (host = airhub)"* && $OUT == *"resolves in a clean zsh: ops-agent 0.7.0"* ]]
verdict "airhub-install: pasting again (upgrade path) succeeds and keeps agent.toml" $?

print -r -- "== launchd blocks (dry run) =="
for m in $MACS; do
  run_block launchd-$m "$here/block-$m-launchd.zsh" "$SAND/h-$m" OPS_MAC_CHECK=0
  lines=(${(f)"$(print -r -- "$OUT" | /usr/bin/grep '^would run: ')"})
  others=$(print -rl -- $lines | /usr/bin/grep -vcE 'gui/[0-9]+(/| .*/)net\.secondbrain\.ops-(agent|collector)(\.plist)?$')
  want=agent; [[ $m == airhub ]] && want=both
  [[ $RC -eq 0 && $OUT == *"Dry run only. To write and load them, paste this block again with:  OPS_LOAD=1"* \
     && $OUT == *"--- net.secondbrain.ops-agent.plist (dry run, not written) ---"* && $OUT == *"<string>run</string>"* \
     && ${#lines} -ge 2 && $others -eq 0 && ! -e $SAND/h-$m/Library/LaunchAgents ]] \
     && { [[ $want == both ]] && [[ $OUT == *"--- net.secondbrain.ops-collector.plist (dry run, not written) ---"* && $OUT == *"<string>--real-fleet</string>"* ]] \
          || [[ $want == agent && $OUT != *"ops-collector.plist"* ]] }
  verdict "$m-launchd: dry run prints the plist(s) and only Ops Centre launchctl lines; writes and loads nothing" $?
done

print -r -- "== host map blocks =="
fill() {  # documentation-range values only (RFC 5737 / example.test)
  /usr/bin/sed -i '' -e 's/<AIRHUB_WIFI_NAME>/airhub-wifi.example.test/; s/<AIRHUB_TB_ADDRESS>/192.0.2.10/' \
    -e 's/<ALPHAPRO_WIFI_NAME>/alphapro-wifi.example.test/; s/<ALPHAPRO_TB_ADDRESS>/192.0.2.11/' \
    -e 's/<AIRCLIENT_WIFI_NAME>/198.51.100.12/' "$1/.config/ops-centre/hostmap.json"
  if [[ -f $1/.config/ops-centre/real-fleet.toml ]]; then
    /usr/bin/sed -i '' -e "s|<PATH_TO_THE_OPS_ACT_PRIVATE_KEY_FILE>|$SAND/k-act|; s|<PATH_TO_THE_OPS_READ_PRIVATE_KEY_FILE>|$SAND/k-read|" \
      -e "s|<[A-Z]*_USER>|someone|g; s|<[A-Z]*_HOME>|$SAND/fake-home|g; s|<ALPHAPRO_TB_ADDRESS>|192.0.2.11|" \
      -e 's/<ALPHAPRO_WIFI_NAME>/alphapro-wifi.example.test/; s/<AIRCLIENT_WIFI_NAME>/198.51.100.12/' "$1/.config/ops-centre/real-fleet.toml"
  fi
}
for m in $MACS; do
  H=$SAND/h-$m
  run_block hostmap1-$m "$here/block-$m-hostmap.zsh" "$H" OPS_MAC_CHECK=0
  [[ $RC -eq 2 && $OUT == *"STOP: fill the <PLACEHOLDERS>"* && $(/usr/bin/stat -f %Lp "$H/.config/ops-centre/hostmap.json") == 600 ]]
  verdict "$m-hostmap: first paste writes the 0600 template(s) and stops until the placeholders are filled" $?
  fill "$H"
  run_block hostmap2-$m "$here/block-$m-hostmap.zsh" "$H" OPS_MAC_CHECK=0
  [[ $RC -eq 0 && $OUT == *"hostmap.json: valid ops-hostmap/1, 5 machines, 5 endpoints (values not printed)"* \
     && $OUT != *192.0.2.* && $OUT != *198.51.100.* && $OUT != *example.test* ]]
  verdict "$m-hostmap: filled map validates (5 machines) and no address is printed" $?
done
[[ -f $SAND/h-airhub/.config/ops-centre/fleet-act/fleet.json && $(/usr/bin/stat -f %Lp "$SAND/h-airhub/.config/ops-centre/fleet-act") == 700 ]] \
  && "$PY" -c 'import json,sys; f=json.load(open(sys.argv[1])); h=f["hosts"]; sys.exit(0 if f["transport"]=="ops-act" and f["this"]=="airhub" and [e["via"] for e in h["alphapro"]["endpoints"]]==["thunderbolt","wifi"] and [e["via"] for e in h["airclient"]["endpoints"]]==["wifi"] and ["airclient","airhub"] in f["no_thunderbolt"] and "botmachine" not in h else 1)' "$SAND/h-airhub/.config/ops-centre/fleet-act/fleet.json"
verdict "airhub-hostmap: builds the 0700 act fleet (ops-act; AlphaPro Thunderbolt then Wi-Fi; AirClient Wi-Fi only; no BotMachine)" $?
run_block hostmap3-airhub "$here/block-airhub-hostmap.zsh" "$SAND/h-airhub" OPS_MAC_CHECK=0
[[ $RC -eq 0 && $OUT == *"fleet-act already exists (kept)"* ]]; verdict "airhub-hostmap: safe to paste again (keeps the fleet folder)" $?

print -r -- "== ops-act blocks (fake sshush, run as AirHub) =="
FAKE=$SAND/fake-sshush
cat > "$FAKE" <<'FAKEEOF'
#!/bin/zsh
# fake `sshush mesh ops-act --to M --command act [--confirm P] --json` (sshush-ops-act/1); state in $FAKE_STATE/<mac>
set -u
to="" confirm=""
while (( $# )); do case $1 in --to) to=$2; shift 2 ;; --confirm) confirm=$2; shift 2 ;; *) shift ;; esac; done
new="restrict,command=\"/Users/someone/.local/bin/ops-agent act\""
bare='restrict,command="ops-agent act"'
phrase="APPROVE OPS-ACT $to 0123456789abcdef"
present=true; [[ -f $FAKE_STATE/no-agent ]] && present=false
if [[ -f $FAKE_STATE/$to ]]; then
  print -r -- "{\"schema\": \"sshush-ops-act/1\", \"target\": \"$to\", \"current\": \"${new//\"/\\\"}\", \"new\": \"${new//\"/\\\"}\", \"status\": \"done\", \"noop\": true, \"agent_present\": $present}"
elif [[ -n $confirm && $confirm == $phrase ]]; then
  : > "$FAKE_STATE/$to"
  print -r -- "{\"schema\": \"sshush-ops-act/1\", \"target\": \"$to\", \"current\": \"${bare//\"/\\\"}\", \"new\": \"${new//\"/\\\"}\", \"status\": \"done\", \"change_id\": \"chg_s161fake\", \"agent_present\": $present}"
else
  print -r -- "{\"schema\": \"sshush-ops-act/1\", \"target\": \"$to\", \"current\": \"${bare//\"/\\\"}\", \"new\": \"${new//\"/\\\"}\", \"status\": \"preview\", \"phrase\": \"$phrase\", \"agent_present\": $present}"
fi
FAKEEOF
chmod 755 "$FAKE"; mkdir -p "$SAND/fake-state"
H=$SAND/h-airhub
run_block opsact-airhub "$here/block-airhub-opsact.zsh" "$H" OPS_MAC_CHECK=0
[[ $RC -eq 0 && $OUT == *"resolves in a clean zsh: ops-agent 0.7.0"* && $OUT == *"needs no ops-act line"* ]]
verdict "airhub-opsact: checks the forced-command path; AirHub needs no ops-act line" $?
touch "$SAND/fake-state/no-agent"
run_block opsact-noagent "$here/block-alphapro-opsact.zsh" "$H" OPS_MAC_CHECK=0 OPS_SSHUSH="$FAKE" FAKE_STATE="$SAND/fake-state"
[[ $RC -eq 4 && $OUT == *"STOP: ops-agent is not at ~/.local/bin/ops-agent on alphapro yet"* && ! -e $SAND/fake-state/alphapro ]]
verdict "alphapro-opsact: agent_present false stops before any approval (exit 4)" $?
rm -f "$SAND/fake-state/no-agent"
run_block opsact-wrong "$here/block-alphapro-opsact.zsh" "$H" OPS_MAC_CHECK=0 OPS_SSHUSH="$FAKE" FAKE_STATE="$SAND/fake-state" OPS_TYPED="APPROVE OPS-ACT alphapro ffffffffffffffff"
[[ $RC -eq 3 && $OUT == *"APPROVE (migration of the 1.1.1 bare-name line)"* && $OUT == *"refused: the typed phrase does not match. Nothing changed."* && ! -e $SAND/fake-state/alphapro ]]
verdict "alphapro-opsact: 1.1.1 bare-name migration needs the phrase; a wrong phrase changes nothing (exit 3)" $?
for m in alphapro airclient; do
  run_block opsact-$m "$here/block-$m-opsact.zsh" "$H" OPS_MAC_CHECK=0 OPS_SSHUSH="$FAKE" FAKE_STATE="$SAND/fake-state" OPS_TYPED="APPROVE OPS-ACT $m 0123456789abcdef"
  [[ $RC -eq 0 && $OUT == *"OK: $m ops-act now runs /Users/someone/.local/bin/ops-agent act. Undo: sshush undo apply chg_s161fake"* ]]
  verdict "$m-opsact: the exact phrase applies the absolute ~/.local/bin/ops-agent act line and prints the undo" $?
  run_block opsact-again-$m "$here/block-$m-opsact.zsh" "$H" OPS_MAC_CHECK=0 OPS_SSHUSH="$FAKE" FAKE_STATE="$SAND/fake-state"
  [[ $RC -eq 0 && $OUT == *"(no-op, nothing to approve)"* && $OUT == *"Done. Nothing to approve (no-op)."* ]]
  verdict "$m-opsact: pasting again is a no-op with nothing to approve" $?
done

print -r -- "== smoke blocks =="
for m in $MACS; do
  run_block smoke-$m "$here/block-$m-smoke.zsh" "$SAND/h-$m" OPS_MAC_CHECK=0
  [[ $RC -eq 0 && $OUT == *"smoke: PASS"* && $OUT == *"sample: $m |"* && $OUT == *"offline local view: OK"* && $OUT == *"app(s) checked"* && $OUT == *"net.secondbrain.ops-agent: not loaded"* ]]
  verdict "$m-smoke: forced-command path, one sample, offline local view, LaunchAgent status" $?
done
[[ $OUT != *Traceback* ]]; verdict "smoke: no tracebacks" $?

print -r -- "== fleet collector drill (real-names loopback fixture: scratch sshd on 127.0.0.1 only) =="
FX=$SAND/fx
APY=$SAND/h-airhub/.local/share/ops-centre/venv-s161/bin/python
fx_sshd() { /bin/ps -axo command | /usr/bin/grep -c "[s]shd -f $FX/" }
run_typed() {  # run_typed <label> <file> <home> <exact|wrong> [env...]: answers each "Type exactly to approve:" prompt
  local label=$1 f=$2 home=$3 mode=$4 line; shift 4
  OUT=""
  coproc /usr/bin/env HOME="$home" OPS_MAC_CHECK=0 OPS_UNDOCKED_OK=1 "$@" /bin/zsh "$f" 2>&1
  while IFS= read -r -p line; do
    OUT+="$line"$'\n'
    if [[ $line == *"Type exactly to approve:  "* ]]; then
      if [[ $mode == exact ]]; then print -p -- "${line#*Type exactly to approve:  }"; else print -p -- "APPROVE NOTHING"; fi
    fi
  done
  wait $! 2>/dev/null; RC=$?
  print -r -- "$OUT" > "$SAND/$label.log"
}
"$APY" -c 'import sys; from ops_agent.relocactfix import start_act_fleet; start_act_fleet(sys.argv[1])' "$FX" > "$SAND/fx-start.log" 2>&1
verdict "fixture: three real-named loopback Macs (Thunderbolt + Wi-Fi scratch sshd each), collector up on airhub" $?
run_block drill-nofleet "$here/block-fleet-drill.zsh" "$SAND/h-alphapro" OPS_MAC_CHECK=0 OPS_FLEET="$SAND/empty"
[[ $RC -ne 0 && $OUT == *"STOP: no act fleet"* ]]; verdict "fleet-drill: no act fleet stops before any plan" $?
run_typed drill-wrong "$here/block-fleet-drill.zsh" "$SAND/h-airhub" wrong OPS_FLEET="$FX/fleet"
[[ $RC -eq 3 && $OUT == *"refused: approval phrase does not match; nothing moved."* ]] \
  && "$APY" -c 'import json,sys; sys.exit(0 if json.load(open(sys.argv[1]))["placements"]["ops-collector"]=="airhub" else 1)' "$FX/fleet/fleet.json"
verdict "fleet-drill: a wrong typed phrase is refused (exit 3) and the collector stays on AirHub" $?
run_typed drill "$here/block-fleet-drill.zsh" "$SAND/h-airhub" exact OPS_FLEET="$FX/fleet"
n_phr=$(print -r -- "$OUT" | /usr/bin/grep -cE 'Type exactly to approve:  APPROVE MOVE (BACK )?ops-collector (alphapro|airhub) [0-9a-f]{8}$')
[[ $RC -eq 0 && $OUT == *"forward airhub -> alphapro: moved"* && $OUT == *"move back alphapro -> airhub: moved-back"* \
   && $OUT == *"fleet-drill: PASS (collector back on AirHub)"* && $n_phr -eq 2 ]] \
  && "$APY" -c 'import json,sys; sys.exit(0 if json.load(open(sys.argv[1]))["placements"]["ops-collector"]=="airhub" else 1)' "$FX/fleet/fleet.json"
verdict "fleet-drill: AirHub -> AlphaPro -> back over ops-act, two separate typed approvals, collector back on AirHub" $?
print -r -- "   $(print -r -- "$OUT" | /usr/bin/grep -E '^(forward|move back)' | /usr/bin/paste -sd '|' -)"
"$APY" -c 'import sys; from ops_agent.relocactfix import stop_act_fleet; print("   fixture stopped:", stop_act_fleet(sys.argv[1]))' "$FX"
(( $(fx_sshd) == 0 )); verdict "fixture: every scratch sshd stopped" $?

print -r -- "== kill switch and uninstall (scratch $SFX labels only) =="
dis() { /bin/launchctl print-disabled "gui/$(id -u)" 2>/dev/null | /usr/bin/grep -F '"' | /usr/bin/sed 's/^[[:space:]]*//' | LC_ALL=C sort }
loaded_ops() { /bin/launchctl list | /usr/bin/awk '{print $3}' | /usr/bin/grep -c '^net\.secondbrain\.ops-' }
dis > "$SAND/dis-before"; ops_before=$(loaded_ops)
for m in $MACS; do
  run_block kill-$m "$here/block-$m-kill.zsh" "$SAND/h-$m" OPS_MAC_CHECK=0 OPS_LABEL_SUFFIX="$SFX"
  [[ $RC -eq 0 && $OUT == *"net.secondbrain.ops-agent$SFX: kill ok"* && $OUT == *"Only the Ops Centre label(s) were booted out and disabled"* ]] \
    && [[ $(print -r -- "$OUT" | /usr/bin/grep -cE ': kill ' ) -eq $([[ $m == airhub ]] && echo 2 || echo 1) ]]
  verdict "$m-kill: boots out and disables only the Ops Centre label(s)" $?
done
dis > "$SAND/dis-after"
changed=$(LC_ALL=C comm -3 "$SAND/dis-before" "$SAND/dis-after" | /usr/bin/grep -vcF "$SFX")
(( changed == 0 && $(loaded_ops) == ops_before ))
verdict "kill: only the scratch $SFX labels changed in launchd's disabled list; the loaded net.secondbrain.ops-* jobs are unchanged ($ops_before)" $?
for m in $MACS; do
  H=$SAND/h-$m
  run_block uninstall-$m "$here/block-$m-uninstall.zsh" "$H" OPS_MAC_CHECK=0 OPS_LABEL_SUFFIX="$SFX"
  [[ $RC -eq 0 && ! -e $H/.local/share/ops-centre/venv-s161 && ! -e $H/Applications/Ops.app && -f $H/.config/ops-centre/agent.toml \
     && -f $H/.config/ops-centre/hostmap.json && ! -e $H/.local/bin/ops-web && ! -e $H/.local/bin/ops-collector ]]
  verdict "$m-uninstall: venv-s161, links and Ops.app gone; settings kept" $?
done
[[ $(/usr/bin/readlink "$SAND/h-airclient/.local/bin/ops-agent") == $SAND/prev/ops-agent && ! -e $SAND/h-airhub/.local/bin/ops-agent ]]
verdict "uninstall: AirClient's previous ops-agent link is restored (rollback); AirHub's link is removed" $?
run_block uninstall-again "$here/block-airhub-uninstall.zsh" "$SAND/h-airhub" OPS_MAC_CHECK=0 OPS_LABEL_SUFFIX="$SFX"
[[ $RC -eq 0 ]]; verdict "uninstall: safe to paste twice" $?
! /bin/launchctl print "gui/$(id -u)/net.secondbrain.ops-agent$SFX" >/dev/null 2>&1; verdict "no scratch label left loaded" $?

(( $(/bin/ls -d "${TMPDIR:-/tmp}"/ops-s161-block.* 2>/dev/null | wc -l | tr -d ' ') == stages_before ))
verdict "every run removed its \${TMPDIR:-/tmp} staging folder" $?
if [[ ${OPS_TB_KEEP:-0} == 1 ]]; then print -r -- "kept $SAND"; else rm -rf "$SAND"; fi
print -r -- "test-blocks: $pass passed, $fail failed"
(( fail == 0 ))
