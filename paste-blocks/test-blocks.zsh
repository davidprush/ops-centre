#!/bin/zsh
# Harness for the Ops Centre S24 0.11.0 paste blocks. Runs on BotMachine only and never contacts another host:
# every live run uses a throwaway HOME under ${TMPDIR:-/tmp}, OPS_ZIP pointing at the release zip (so no block copies
# anything), OPS_MAC_CHECK=0 (BotMachine is none of the three Macs; the default Mac check is tested too), a fake
# `sshush` for the ops-act blocks, and the real-names loopback fixture (scratch sshd on 127.0.0.1 only) for the fleet
# drill. Live LaunchAgent bootstrap/bootout/disable is proven by the ops-agent test suite with scratch labels; here the
# launchd blocks run as dry runs and the kill/uninstall blocks act on scratch .s161test-xxxx labels only (the scratch-label form ops-agent accepts). The Deploy
# blocks run with the offline stub brew/defaults/killall (OPS_BREW/OPS_DEFAULTS/OPS_KILLALL) in the throwaway HOME,
# never the real Homebrew or preferences. S24: every block's Ollama pre-check and every model probe point at a dead
# throwaway loopback port (OPS_OLLAMA_URL and a seeded shared.json), never the live Ollama or LM Studio ports; the
# Research blocks use a stub Ollama + webhook on throwaway ports, a decoy vault, a stub brain CLI and a scratch drop box;
# the kill/uninstall blocks use a stand-in launchctl (OPS_LAUNCHCTL) that records enable/disable in the sandbox, so
# launchd's disabled map never grows (checked before and after). Optional third argument: the 0.10.0 zip, for the
# upgrade test.
# Usage: test-blocks.zsh <python with ops-core installed> <ops-centre-s24-0.11.0.zip> [ops-centre-s19-0.10.0.zip]
set -u
# S26 0.12.3: `test-blocks.zsh --s26 <python 3.13> <s26-0.12.3.zip> <s25-0.12.2.zip> <s25-0.12.1.zip> <s24-0.11.0.zip>` runs the 0.12.3
# universal block + wrapper harness (test-blocks-s26-0.12.3.zsh) instead. The 0.12.1 collector harness stays in the 0.12.1 tree.
if [[ ${1:-} == --s26 ]]; then shift; exec /bin/zsh "${0:A:h}/test-blocks-s26-0.12.3.zsh" "$@"; fi
PY=${1:a} ZIP=${2:a} OLDZIP=${3:+${3:a}}
here=${0:A:h}
pass=0 fail=0
N=ops-centre-s24-0.11.0
SAND=$(mktemp -d "${TMPDIR:-/tmp}/ops-s24-ops-blocks.XXXXXX")
mkdir -p "$SAND/empty"
SFX=.s161test-  # the scratch-label form ops-agent launchd accepts (tests only; unchanged since 0.7.0)
SFX=$SFX$(LC_ALL=C /usr/bin/tr -dc 'a-z0-9' < /dev/urandom | /usr/bin/head -c 6)
MACS=(airhub alphapro airclient)
DEAD="http://127.0.0.1:$("$PY" -c 'import socket; s = socket.socket(); s.bind(("127.0.0.1", 0)); print(s.getsockname()[1])')"
LCS=$SAND/lcshim/launchctl  # stand-in launchctl: disabled-map verbs recorded here, the rest is the real launchctl
mkdir -p "${LCS:h}"
cat > "$LCS" <<'LCSEOF'
#!/bin/zsh
st="${0:h}/disabled.txt"
case "$1" in
  enable) print -r -- "${2#*/*/} enabled" >> "$st" ;;
  disable) print -r -- "${2#*/*/} disabled" >> "$st" ;;
  print-disabled) [[ -f "$st" ]] && while read -r lb v; do print -r -- "\"$lb\" => $v"; done < "$st" ;;
  *) exec /bin/launchctl "$@" ;;
esac
LCSEOF
chmod 755 "$LCS"
realmap() { /bin/launchctl print-disabled "gui/$(id -u)" 2>/dev/null | /usr/bin/grep -F '"' | /usr/bin/sed 's/^[[:space:]]*//' | LC_ALL=C sort }
realmap > "$SAND/map-before"
map_before=$(/usr/bin/wc -l < "$SAND/map-before" | /usr/bin/tr -d ' ')
print -r -- "launchd disabled map before: $map_before entries"
"$PY" -c 'import json, sys; from ops_core.shared import defaults; d = defaults(); d["models"]["ollama_url"] = d["models"]["lmstudio_url"] = sys.argv[2]; open(sys.argv[1], "w").write(json.dumps(d))' "$SAND/shared.json" "$DEAD"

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
  ! /usr/bin/grep -nE '0\.0\.0\.0|sudo |kill -9|(^|[^-])killall|pkill' "$f"; verdict "$b: no 0.0.0.0 bind, no sudo, no kill (Deploy restarts only via ops-agent's allowlist)" $?
  "$PY" -c 'import sys, ops_core; t = open(sys.argv[1], encoding="utf-8").read(); f = ops_core.scan(t); p = ops_core.private_addresses([t]); print("   scan:", f.summary(), "| private addresses:", len(p)); sys.exit(1 if f or p or ".local\"" in t or ("airhub" + ".local") in t else 0)' "$f"
  verdict "$b: no secrets, no private addresses, no .local names in the block text" $?
}

run_block() {  # run_block <label> <file> <home> [env assignments...]; sets OUT and RC
  local label=$1 f=$2 home=$3; shift 3
  mkdir -p "$home/.config/ops-centre"
  [[ -f $home/.config/ops-centre/shared.json ]] || /bin/cp "$SAND/shared.json" "$home/.config/ops-centre/shared.json"
  OUT=$(/usr/bin/env HOME="$home" PIP_DISABLE_PIP_VERSION_CHECK=1 OPS_UNDOCKED_OK=1 OPS_OLLAMA_URL="$DEAD" "$@" /bin/zsh "$f" 2>&1 < /dev/null); RC=$?
  print -r -- "$OUT" > "$SAND/$label.log"
}
nothing_installed() { [[ ! -e "$1/.local/share/ops-centre/venv-s24" && ! -e "$1/.local/bin/ops-agent" && ! -e "$1/Applications/Ops.app" && ! -e "$1/Library/LaunchAgents" ]] }
first_line_precheck() { [[ ${${(f)OUT}[1]} == "== pre-check"* ]] }
staging() { print -r -- ${#${(f)"$(/bin/ls -d "${TMPDIR:-/tmp}"/ops-s24-ops-block.* 2>/dev/null)"}} }
stages_before=$(print -rl -- "${TMPDIR:-/tmp}"/ops-s24-ops-block.*(N) | /usr/bin/grep -c .)

print -r -- "== release zip =="
[[ -f $ZIP && -f $ZIP.sha256 ]] && (cd "${ZIP:h}" && /usr/bin/shasum -a 256 -c "${ZIP:t}.sha256" >/dev/null)
verdict "release zip matches its .sha256" $?
X=$SAND/unzipped
mkdir -p "$X" && /usr/bin/ditto -x -k "$ZIP" "$X"
R=$X/$N
[[ -d $R ]]; verdict "zip unpacks to $N/" $?
(cd "$R" && /usr/bin/shasum -a 256 -c MANIFEST.sha256 >/dev/null); verdict "MANIFEST.sha256 verifies every file" $?
for w in ops_core-0.10.0 ops_agent-0.10.0 ops_collector-0.10.0 ops_web-0.11.0 ops_tui-0.1.10 huddy_theme-0.2.0; do
  [[ -f $R/dist/$w-py3-none-any.whl ]] || bad "dist/ has $w wheel"
done
(cd "$R/dist" && /usr/bin/shasum -a 256 -c ./*.sha256 >/dev/null); verdict "dist/ has the six wheels; every dist .sha256 verifies" $?
/usr/bin/codesign --verify --deep --strict "$R/app/Ops.app" 2>/dev/null; verdict "app/Ops.app ad-hoc signature verifies after unzip" $?
blocks=( $here/block-*.zsh(N:t:r) )
(( ${#blocks} == 29 )) && [[ -f $R/paste-blocks/PASTE-BLOCKS.md && -f $R/paste-blocks/CHECKLIST.md && -f $R/paste-blocks/test-blocks.zsh ]]
verdict "29 blocks (9 per Mac + fleet drill + BotMachine GrokExchange), PASTE-BLOCKS.md, CHECKLIST.md, test-blocks.zsh present" $?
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
  run_block undocked-kill "$here/block-airhub-kill.zsh" "$SAND/h-stop1" OPS_MAC_CHECK=0 OPS_UNDOCKED_OK=0 OPS_LAUNCHCTL="$LCS"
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
[[ $RC -eq 0 && $OUT == *"MANIFEST.sha256: all files OK"* && $OUT == *"DRY-RUN: would install ops-agent + ops-collector + ops-web (Ops Centre 0.11.0)"* ]] \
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
  [[ $RC -eq 0 && $OUT == *"Ops.app: signature valid (ad-hoc)"* && $OUT == *"ops-core 0.10.0 | ops-agent 0.10.0"* \
     && $OUT == *"~/.local/bin/ops-agent resolves in a clean zsh: ops-agent 0.10.0"* && $OUT == *"agent.toml: written (host = $m)"* ]] \
     && [[ $(/usr/bin/readlink "$H/.local/bin/ops-agent") == $H/.local/share/ops-centre/venv-s24/bin/ops-agent ]] \
     && /usr/bin/env -i HOME="$H" PATH=/usr/bin:/bin:/usr/sbin:/sbin /bin/zsh -f -c '"$HOME/.local/bin/ops-agent" --version' | /usr/bin/grep -qx 0.10.0 \
     && [[ -f $H/.config/ops-centre/roles/ops-collector.toml && -x $H/.ops-relocate/bin/opsvc ]] \
     && /usr/bin/codesign --verify --deep --strict "$H/Applications/Ops.app" 2>/dev/null \
     && [[ $(/usr/bin/defaults read "$H/Applications/Ops.app/Contents/Info" CFBundleShortVersionString) == 0.11.0 ]] \
     && [[ ! -e $H/Library/LaunchAgents ]] && first_line_precheck
  verdict "$m-install: ops-agent 0.10.0 at ~/.local/bin/ops-agent runs under the forced-command PATH; role + opsvc; Ops.app 0.11.0; nothing loaded" $?
done
[[ -x $SAND/h-airhub/.local/bin/ops-web && -x $SAND/h-airhub/.local/bin/ops-collector && -f $SAND/h-airhub/.ops-relocate/services/ops-collector.env ]] \
  && [[ -x $SAND/h-alphapro/.local/bin/ops-collector && ! -e $SAND/h-alphapro/.local/bin/ops-web ]] \
  && [[ ! -e $SAND/h-airclient/.local/bin/ops-collector && ! -e $SAND/h-airclient/.local/bin/ops-web ]]
verdict "packages per Mac: AirHub core+agent+collector+web; AlphaPro core+agent+collector (not loaded); AirClient core+agent only" $?
[[ $(/bin/cat "$SAND/h-airclient/.local/share/ops-centre/s24-previous-agent" 2>/dev/null) == $SAND/prev/ops-agent ]]
verdict "airclient-install: remembers the previous ~/.local/bin/ops-agent link for rollback" $?
run_block reinstall-airhub "$here/block-airhub-install.zsh" "$SAND/h-airhub" OPS_ZIP="$ZIP" OPS_MAC_CHECK=0
[[ $RC -eq 0 && $OUT == *"agent.toml: kept (host = airhub)"* && $OUT == *"resolves in a clean zsh: ops-agent 0.10.0"* && ! -e $SAND/h-airhub/.local/share/ops-centre/s24-previous-agent ]]
verdict "airhub-install: pasting again (rerun) succeeds, keeps agent.toml and never records its own link as the rollback" $?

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
  print -r -- "{\"schema\": \"sshush-ops-act/1\", \"target\": \"$to\", \"current\": \"${bare//\"/\\\"}\", \"new\": \"${new//\"/\\\"}\", \"status\": \"done\", \"change_id\": \"chg_s24fake\", \"agent_present\": $present}"
else
  print -r -- "{\"schema\": \"sshush-ops-act/1\", \"target\": \"$to\", \"current\": \"${bare//\"/\\\"}\", \"new\": \"${new//\"/\\\"}\", \"status\": \"preview\", \"phrase\": \"$phrase\", \"agent_present\": $present}"
fi
FAKEEOF
chmod 755 "$FAKE"; mkdir -p "$SAND/fake-state"
H=$SAND/h-airhub
run_block opsact-airhub "$here/block-airhub-opsact.zsh" "$H" OPS_MAC_CHECK=0
[[ $RC -eq 0 && $OUT == *"resolves in a clean zsh: ops-agent 0.10.0"* && $OUT == *"needs no ops-act line"* ]]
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
  [[ $RC -eq 0 && $OUT == *"OK: $m ops-act now runs /Users/someone/.local/bin/ops-agent act. Undo: sshush undo apply chg_s24fake"* ]]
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

print -r -- "== research blocks (stub Ollama + webhook on throwaway loopback ports, decoy vault, stub brain; never the live ones) =="
RX=$SAND/rx
APY=$SAND/h-airhub/.local/share/ops-centre/venv-s24/bin/python
mkdir -p "$RX/vault/.obsidian" "$RX/bin" "$RX/exchange" "$RX/attach"
print -r -- '{}' > "$RX/vault/.obsidian/app.json"
cat > "$RX/bin/brain" <<'BRAINEOF'
#!/bin/zsh
# stub Second Brain CLI (decoy Wikipedia hits): brain --json wiki search <q> -k N
print -r -- "$@" >> "${0:h}/brain-calls.txt"
if [[ $1 == --json && $2 == wiki && $3 == search ]]; then
  print -r -- '[{"wid": 13255, "title": "Heat pump", "url": "https://en.wikipedia.org/wiki/Heat_pump", "snip": "A heat pump moves heat."}]'
  exit 0
fi
exit 2
BRAINEOF
chmod 755 "$RX/bin/brain"
print -r -- '{"items": [{"id": "n1", "title": "Heat pump rebates expand", "summary": "New heat pump rebates.", "url": "https://example.org/news/heat", "published": "2026-11-28"}]}' > "$RX/feeds.json"
print -r -- 'decoy attachment' > "$RX/attach/brief.md"
status_fixture() {  # status_fixture <usage %> <cap state>
  local at=$(TZ=UTC /bin/date -v-2M '+%Y-%m-%dT%H:%M:%SZ')
  print -r -- "{\"schema\": \"grokbot-status/1\", \"weekly_usage_pct\": $1, \"cap_state\": \"$2\", \"reset_et\": \"2026-12-05T05:52:00Z\", \"written_at\": \"$at\", \"stage\": \"S24\"}" > "$RX/exchange/grokbot-status.json"
}
cat > "$RX/stubs.py" <<'STUBEOF'
import json, sys, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
out = sys.argv[1]
live = (11434, 1234, 8090)

def server(kind):
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass
        def _json(self, obj):
            b = json.dumps(obj).encode()
            self.send_response(200); self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
        def do_GET(self):
            with open(f"{out}/{kind}-hits.txt", "a") as fh:
                fh.write(f"GET {self.path}\n")
            if kind == "ollama" and self.path == "/api/tags":
                self._json({"models": [{"name": "stub:0.5b", "size": 500_000_000}]})
            elif kind == "ollama" and self.path == "/api/ps":
                self._json({"models": []})
            elif kind == "ollama" and self.path == "/api/version":
                self._json({"version": "0.0.0-stub"})
            else:
                self.send_error(404)
        def do_POST(self):
            n = int(self.headers.get("Content-Length") or 0)
            body = self.rfile.read(n)
            with open(f"{out}/{kind}-hits.txt", "a") as fh:
                fh.write(f"POST {self.path} keep_alive={json.loads(body or b'null').get('keep_alive') if kind == 'ollama' else '-'}\n")
            self._json({"response": "Heat pumps move heat rather than make it [1].", "done": True} if kind == "ollama" else {"ok": True})
    s = ThreadingHTTPServer(("127.0.0.1", 0), H)
    assert s.server_address[1] not in live
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s.server_address[1]

ports = {k: server(k) for k in ("ollama", "hook")}
with open(f"{out}/ports.json", "w") as fh:
    json.dump(ports, fh)
threading.Event().wait()  # until the harness kills this PID
STUBEOF
"$APY" "$RX/stubs.py" "$RX" < /dev/null > "$RX/stubs.log" 2>&1 &
STUB_PID=$!
for i in {1..50}; do [[ -s $RX/ports.json ]] && break; /bin/sleep 0.1; done
OLL="http://127.0.0.1:$("$APY" -c 'import json,sys; print(json.load(open(sys.argv[1]))["ollama"])' "$RX/ports.json")"
HOOK="http://127.0.0.1:$("$APY" -c 'import json,sys; print(json.load(open(sys.argv[1]))["hook"])' "$RX/ports.json")/hooks/research"
[[ -n $OLL && $OLL != *:11434 && $OLL != *:1234 ]]; verdict "research: stub Ollama and webhook on throwaway loopback ports (never 11434, 1234 or 8090)" $?
H=$SAND/h-airhub
f=$here/block-airhub-research.zsh
RL=(OPS_MAC_CHECK=0 OPS_RESEARCH_KIND=local OPS_OLLAMA_URL="$OLL" OPS_LMSTUDIO_URL="$DEAD" OPS_MODEL=stub:0.5b
    OPS_BRAIN="$RX/bin/brain" OPS_FEEDS="$RX/feeds.json" SB_VAULT="$RX/vault" OPS_QUESTION="How does a heat pump work?")
notes() { /bin/ls "$RX/vault/Research" 2>/dev/null | /usr/bin/wc -l | /usr/bin/tr -d ' ' }
rphrase() { print -r -- "$OUT" | /usr/bin/sed -n "s/^To go ahead, paste again with OPS_TYPED='\(.*\)'\$/\1/p" | /usr/bin/tail -1 }
run_block research-noq "$f" "$H" OPS_MAC_CHECK=0 OPS_RESEARCH_KIND=local
[[ $RC -eq 2 && $OUT == *"STOP: set OPS_QUESTION="* ]]; verdict "airhub-research: no question stops before anything" $?
run_block research-kind "$f" "$H" OPS_MAC_CHECK=0 OPS_RESEARCH_KIND=everything OPS_QUESTION=q
[[ $RC -eq 2 && $OUT == *"STOP: OPS_RESEARCH_KIND must be local or online"* ]]; verdict "airhub-research: an unknown kind stops" $?
run_block research-local-dry "$f" "$H" "${RL[@]}"
P=$(rphrase)
[[ $RC -eq 0 && $P == "CONFIRM LOCAL RESEARCH "* && $OUT == *"Ollama: up (1 models)"* && $OUT != *"LM Studio"* && $OUT == *"Preview only; nothing was written."* ]] \
  && (( $(notes) == 0 )) && ! /usr/bin/grep -q '^POST' "$RX/ollama-hits.txt" 2>/dev/null \
  && [[ $(/usr/bin/stat -f %Lp "$H/.config/ops-centre/research/plans/local.json") == 600 ]]
verdict "airhub-research: local preview prints the CONFIRM phrase, LM Studio absent stays silent, no model call, no note, plan 0600" $?
run_block research-local-wrong "$f" "$H" "${RL[@]}" OPS_TYPED="CONFIRM LOCAL RESEARCH 00000000"
[[ $RC -eq 3 && $OUT == *"Refused: nothing was written."* ]] && (( $(notes) == 0 )) && ! /usr/bin/grep -q '^POST' "$RX/ollama-hits.txt" 2>/dev/null
verdict "airhub-research: a wrong phrase does nothing (exit 3, no model call, no note)" $?
run_block research-local "$f" "$H" "${RL[@]}" OPS_TYPED="$P"
note=( $RX/vault/Research/*.md(N) )
[[ $RC -eq 0 && $OUT == *"Done: Research/"* ]] && (( ${#note} == 1 )) \
  && /usr/bin/grep -q 'en.wikipedia.org/wiki/Heat_pump' "$note[1]" && /usr/bin/grep -q 'example.org/news/heat' "$note[1]" \
  && /usr/bin/grep -q '^POST /api/generate keep_alive=0$' "$RX/ollama-hits.txt" && [[ ! ${note[1]:t} =~ ^[0-9] ]] \
  && [[ $(/usr/bin/stat -f %Lp "$H/.config/ops-centre/research/journal") == 700 ]]
verdict "airhub-research: the exact phrase writes one cited note (Wikipedia via brain + NuzeHub feed) in the vault; model called with keep_alive 0; journal 0700" $?
print -r -- "   note: Research/${note[1]:t} | model calls: $(/usr/bin/grep -c '^POST' "$RX/ollama-hits.txt")"

RO=(OPS_MAC_CHECK=0 OPS_RESEARCH_KIND=online OPS_EXCHANGE_ROOT="$RX/exchange" OPS_KEYCHAIN_SERVICE=ops-s24-test-no-such-item
    OPS_RESEARCH_WEBHOOK="$HOOK" OPS_ATTACH="$RX/attach/brief.md" OPS_QUESTION="What changed in heat pump rebates?")
reqs() { /bin/ls "$RX/exchange/to-bots/research" 2>/dev/null | /usr/bin/grep -c '\.json$' }
status_fixture 44 OK
run_block research-cap "$f" "$H" "${RO[@]}"
[[ $RC -eq 3 && $OUT == *"REFUSED"* && $OUT == *"Refused: nothing was written."* ]] && (( $(reqs) == 0 ))
verdict "airhub-research: online at 44% weekly usage is cap-refused before anything is written" $?
status_fixture 30 "no new stages"
run_block research-cap2 "$f" "$H" "${RO[@]}"
[[ $RC -eq 3 ]] && (( $(reqs) == 0 )); verdict "airhub-research: online with cap 'no new stages' is refused" $?
status_fixture 30 OK
run_block research-online-dry "$f" "$H" "${RO[@]}"
P=$(rphrase)
[[ $RC -eq 0 && $P == "APPROVE ONLINE RESEARCH "* && $OUT == *"Preview only; nothing was written."* ]] && (( $(reqs) == 0 ))
verdict "airhub-research: online preview prints the APPROVE phrase; nothing written" $?
run_block research-online-wrong "$f" "$H" "${RO[@]}" OPS_TYPED="APPROVE ONLINE RESEARCH 00000000"
[[ $RC -eq 3 ]] && (( $(reqs) == 0 )); verdict "airhub-research: online wrong phrase writes nothing (exit 3)" $?
run_block research-online "$f" "$H" "${RO[@]}" OPS_TYPED="$P"
rq=( $RX/exchange/to-bots/research/*.json(N) )
[[ $RC -eq 0 && $OUT == *"wake: skipped: no webhook key in the Keychain (the request file is written)"* && $OUT == *"from-bots/research/"* ]] \
  && (( ${#rq} == 1 )) && [[ ! ${rq[1]:t} =~ ^[0-9] ]] && ! /usr/bin/grep -q '^POST' "$RX/hook-hits.txt" 2>/dev/null \
  && "$APY" -c 'import json,sys; d=json.load(open(sys.argv[1])); t=json.dumps(d); sys.exit(0 if "heat pump rebates" in t and "brief.md" in t and "decoy attachment" not in t else 1)' "$rq[1]"
verdict "airhub-research: the exact phrase writes one request (question + file names only, name not date-led); no Keychain key: wake skipped, webhook not called" $?
print -r -- "   request: to-bots/research/${rq[1]:t}"
! /usr/bin/grep -rIl 'Traceback' "$SAND"/research-*.log >/dev/null; verdict "research: no tracebacks" $?
kill "$STUB_PID" 2>/dev/null; wait "$STUB_PID" 2>/dev/null
! /bin/ps -p "$STUB_PID" >/dev/null 2>&1; verdict "research: stub servers stopped (own PID only)" $?

print -r -- "== deploy blocks (offline stub brew/defaults/killall in the throwaway HOME; never the real ones) =="
DFX=$SAND/dfx
APY=$SAND/h-airhub/.local/share/ops-centre/venv-s24/bin/python
H=$SAND/h-airhub
"$APY" -c 'import sys; from ops_agent.deployfix import make_deploy_fleet; make_deploy_fleet(sys.argv[1])' "$DFX" > /dev/null
/usr/bin/ditto "$DFX/homes/fake-airhub" "$H"
ST=(OPS_MAC_CHECK=0 OPS_BREW="$DFX/bin/brew" OPS_DEFAULTS="$DFX/bin/defaults" OPS_KILLALL="$DFX/bin/killall")
sum() { /usr/bin/shasum -a 256 "$@" | /usr/bin/cut -c1-64 | /usr/bin/paste -sd ' ' - }
phrase_of() { print -r -- "$OUT" | /usr/bin/sed -n 's/^  phrase: //p' | /usr/bin/tail -1 }
ids_of() { "$APY" -c 'import json,sys; print(",".join(i["id"] for i in json.load(open(sys.argv[1]))["items"]))' "$H/.config/ops-centre/deploy/plans/$1.json" }
th_sum() { "$APY" -c 'import hashlib,sys,pathlib; from ops_core.deploy import theme_targets; h=pathlib.Path(sys.argv[1]); print(hashlib.sha256(b"".join((h/r).read_bytes() if (h/r).exists() else b"<absent>" for _,_,r in theme_targets("Obsidian"))).hexdigest())' "$H" }
CEL=$H/.stub-brew/cellar.json PREF=$H/Library/Preferences/ops-stub-defaults.json
f=$here/block-airhub-deploy.zsh
run_block deploy-kind "$f" "$H" "${ST[@]}" OPS_DEPLOY_KIND=everything
[[ $RC -eq 2 && $OUT == *"STOP: OPS_DEPLOY_KIND must be"* ]]; verdict "airhub-deploy: an unknown kind stops before anything" $?
c0=$(sum "$CEL")
run_block deploy-dry "$f" "$H" "${ST[@]}"
P=$(phrase_of)
[[ $RC -eq 0 && $OUT == *"== inventory (read-only) =="* && $OUT == *"Dry run only; nothing changed."* && $P == "APPROVE BREW INSTALL airhub "* ]] \
  && [[ $(sum "$CEL") == $c0 && -f $H/.config/ops-centre/deploy/profiles/Brewfile.core && -f $H/.config/ops-centre/deploy/profiles/settings-core.toml ]] \
  && [[ $(/usr/bin/stat -f %Lp "$H/.config/ops-centre/deploy/plans/brew-install.json") == 600 && $(/usr/bin/stat -f %Lp "$H/.config/ops-centre/deploy") == 700 ]]
verdict "airhub-deploy: first paste = inventory + dry-run plan + phrase; example profiles written; plan saved 0600; cellar unchanged" $?
run_block deploy-wrong "$f" "$H" "${ST[@]}" OPS_TYPED="APPROVE NOTHING"
[[ $RC -eq 3 && $OUT == *"refused"* && $(sum "$CEL") == $c0 ]]; verdict "airhub-deploy: a wrong typed phrase is refused (exit 3); nothing installed" $?
run_block deploy-apply "$f" "$H" "${ST[@]}" OPS_TYPED="$P"
[[ $RC -eq 0 && $OUT == *"dry run matches the saved plan"* && $OUT == *"  | "* && $OUT == *"Done. To undo it"* ]] \
  && "$APY" -c 'import json,sys; c=json.load(open(sys.argv[1])); p=json.load(open(sys.argv[2])); have=set(c["formulae"])|set(c["casks"]); want={i["id"].split(":")[-1] for i in p["items"]}; sys.exit(0 if want and want <= have else 1)' "$CEL" "$H/.config/ops-centre/deploy/plans/brew-install.json"
verdict "airhub-deploy: the exact phrase runs brew bundle install live (stub) and every planned item is installed" $?
run_block deploy-rerun "$f" "$H" "${ST[@]}"
[[ $RC -eq 0 && $OUT == *"Nothing to do: this Mac already matches (brew-install)."* ]]; verdict "airhub-deploy: rerun is a no-op (nothing to do)" $?
c1=$(sum "$CEL")
run_block deploy-cleanup "$f" "$H" "${ST[@]}" OPS_DEPLOY_KIND=brew-cleanup
[[ $RC -eq 0 && ( $(phrase_of) == "APPROVE BREW CLEANUP airhub "* || $OUT == *"Nothing to do"* ) && $OUT != *"APPROVE BREW INSTALL"* && $(sum "$CEL") == $c1 ]]
verdict "airhub-deploy: cleanup is its own plan with its own phrase (dry run removes nothing)" $?
p0=$(sum "$PREF")
run_block deploy-set-dry "$f" "$H" "${ST[@]}" OPS_DEPLOY_KIND=settings
P=$(phrase_of); A=$(ids_of settings)
[[ $RC -eq 0 && $P == "APPROVE SETTINGS airhub "* && $OUT == *"OPS_ACK="* && -n $A && $(sum "$PREF") == $p0 ]]
verdict "airhub-deploy: settings dry run lists each item and asks for one ack per item; nothing written" $?
run_block deploy-set-noack "$f" "$H" "${ST[@]}" OPS_DEPLOY_KIND=settings OPS_TYPED="$P" OPS_ACK="${A%%,*}"
[[ $RC -eq 3 && $OUT == *"acknowledge every item first"* && $(sum "$PREF") == $p0 ]] || [[ $A != *,* ]]
verdict "airhub-deploy: settings with the phrase but not every item acknowledged is refused; nothing written" $?
run_block deploy-set-apply "$f" "$H" "${ST[@]}" OPS_DEPLOY_KIND=settings OPS_TYPED="$P" OPS_ACK="$A"
[[ $RC -eq 0 && $(sum "$PREF") != $p0 ]]; verdict "airhub-deploy: settings apply with the phrase and every ack writes the values" $?
run_block deploy-set-undo-dry "$f" "$H" "${ST[@]}" OPS_DEPLOY_KIND=settings OPS_DEPLOY_UNDO=1
P=$(phrase_of); A=$(ids_of undo-settings)
[[ $RC -eq 0 && $P == "APPROVE UNDO airhub "* && -n $A ]]; verdict "airhub-deploy: Undo dry run has its own phrase" $?
run_block deploy-set-undo "$f" "$H" "${ST[@]}" OPS_DEPLOY_KIND=settings OPS_DEPLOY_UNDO=1 OPS_TYPED="$P" OPS_ACK="$A"
[[ $RC -eq 0 && $OUT == *"Undo applied"* && $(sum "$PREF") == $p0 ]] \
  || { [[ $RC -eq 0 ]] && "$APY" -c 'import json,sys; n=lambda p: {k: v for k, v in json.load(open(p)).items() if v}; sys.exit(0 if n(sys.argv[1]) == n(sys.argv[2]) else 1)' "$PREF" "$DFX/homes/fake-airhub/Library/Preferences/ops-stub-defaults.json" }
verdict "airhub-deploy: settings Undo (acked) restores every value" $?
run_block deploy-set-dry2 "$f" "$H" "${ST[@]}" OPS_DEPLOY_KIND=settings
P=$(phrase_of); A=$(ids_of settings)
/usr/bin/env HOME="$H" "$DFX/bin/defaults" write com.apple.dock tilesize -int 99
p1=$(sum "$PREF")
run_block deploy-set-stale "$f" "$H" "${ST[@]}" OPS_DEPLOY_KIND=settings OPS_TYPED="$P" OPS_ACK="$A"
[[ $RC -ne 0 && $OUT == *"this Mac changed since your dry run"* && $(sum "$PREF") == $p1 ]]
verdict "airhub-deploy: a Mac that changed after the dry run stops the apply; nothing written" $?
t0=$(th_sum)
run_block deploy-th-dry "$f" "$H" "${ST[@]}" OPS_DEPLOY_KIND=themes
P=$(phrase_of)
[[ $RC -eq 0 && $P == "APPROVE THEMES airhub "* && $(th_sum) == $t0 ]]; verdict "airhub-deploy: themes hash-diff dry run writes nothing" $?
run_block deploy-th-apply "$f" "$H" "${ST[@]}" OPS_DEPLOY_KIND=themes OPS_TYPED="$P"
run_block deploy-th-again "$f" "$H" "${ST[@]}" OPS_DEPLOY_KIND=themes
[[ $OUT == *"Nothing to do: this Mac already matches (themes)."* ]]; verdict "airhub-deploy: Bring to current makes every theme file current (rerun: nothing to do)" $?
run_block deploy-th-undo-dry "$f" "$H" "${ST[@]}" OPS_DEPLOY_KIND=themes OPS_DEPLOY_UNDO=1
P=$(phrase_of)
run_block deploy-th-undo "$f" "$H" "${ST[@]}" OPS_DEPLOY_KIND=themes OPS_DEPLOY_UNDO=1 OPS_TYPED="$P"
[[ $RC -eq 0 && $(th_sum) == $t0 ]]; verdict "airhub-deploy: themes Undo restores the previous bytes" $?
[[ ! -e $H/.stub-killall.log || $(/usr/bin/wc -l < "$H/.stub-killall.log") -ge 0 ]] && ! /usr/bin/grep -rIl 'Traceback' "$SAND"/deploy-*.log >/dev/null
verdict "deploy: no tracebacks in any deploy run" $?

print -r -- "== fleet collector drill (real-names loopback fixture: scratch sshd on 127.0.0.1 only) =="
FX=$SAND/fx
APY=$SAND/h-airhub/.local/share/ops-centre/venv-s24/bin/python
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

if [[ -n $OLDZIP ]]; then
  print -r -- "== upgrade from the 0.10.0 zip (S19 install block, then the 0.11.0 one; uninstall rolls back to 0.10.0) =="
  OX=$SAND/old && mkdir -p "$OX" && /usr/bin/ditto -x -k "$OLDZIP" "$OX"
  OB=$OX/ops-centre-s19-0.10.0/paste-blocks
  # the 0.10.0 block's Ollama pre-check defaults to 127.0.0.1:11434; a scratch copy points that default at the dead port
  /usr/bin/sed "s|http://127.0.0.1:11434|$DEAD|g" "$OB/block-airclient-install.zsh" > "$SAND/old-airclient-install.zsh"
  H=$SAND/h-upgrade
  run_block upgrade-old "$SAND/old-airclient-install.zsh" "$H" OPS_ZIP="$OLDZIP" OPS_MAC_CHECK=0
  [[ $RC -eq 0 && $(/usr/bin/readlink "$H/.local/bin/ops-agent") == $H/.local/share/ops-centre/venv-s19/bin/ops-agent ]]
  verdict "upgrade: the 0.10.0 airclient install block (from the S19 zip) installs 0.10.0 first" $?
  run_block upgrade-new "$here/block-airclient-install.zsh" "$H" OPS_ZIP="$ZIP" OPS_MAC_CHECK=0
  [[ $RC -eq 0 && $OUT == *"agent.toml: kept (host = airclient)"* && $OUT == *"resolves in a clean zsh: ops-agent 0.10.0"* ]] \
    && [[ $(/usr/bin/readlink "$H/.local/bin/ops-agent") == $H/.local/share/ops-centre/venv-s24/bin/ops-agent ]] \
    && [[ $(/bin/cat "$H/.local/share/ops-centre/s24-previous-agent") == $H/.local/share/ops-centre/venv-s19/bin/ops-agent ]] \
    && [[ $(/usr/bin/defaults read "$H/Applications/Ops.app/Contents/Info" CFBundleShortVersionString) == 0.11.0 ]]
  verdict "upgrade: 0.11.0 over 0.10.0 keeps agent.toml, repoints ~/.local/bin/ops-agent to venv-s24 (0.11.0) and remembers the 0.10.0 link" $?
  run_block upgrade-rerun "$here/block-airclient-install.zsh" "$H" OPS_ZIP="$ZIP" OPS_MAC_CHECK=0
  [[ $RC -eq 0 && $(/bin/cat "$H/.local/share/ops-centre/s24-previous-agent") == $H/.local/share/ops-centre/venv-s19/bin/ops-agent ]]
  verdict "upgrade: pasting 0.11.0 again keeps the 0.10.0 rollback link (never records itself)" $?
  run_block upgrade-back "$here/block-airclient-uninstall.zsh" "$H" OPS_MAC_CHECK=0 OPS_LABEL_SUFFIX="$SFX" OPS_LAUNCHCTL="$LCS"
  [[ $RC -eq 0 && ! -e $H/.local/share/ops-centre/venv-s24 ]] \
    && /usr/bin/env -i HOME="$H" PATH=/usr/bin:/bin:/usr/sbin:/sbin /bin/zsh -f -c '"$HOME/.local/bin/ops-agent" --version' | /usr/bin/grep -qx 0.10.0
  verdict "upgrade: the 0.11.0 uninstall block rolls ~/.local/bin/ops-agent back to the 0.10.0 install" $?
fi

print -r -- "== BotMachine GrokExchange block (scratch root, throwaway HOME) =="
GB=$here/block-botmachine-grokexchange.zsh
GXR=$SAND/gx/GrokExchange
run_block gx-0 "$GB" "$SAND/h-gx0" OPS_EXCHANGE_ROOT="$GXR"
here_name=${(L)$(/usr/sbin/scutil --get LocalHostName 2>/dev/null || hostname -s)}
if [[ $here_name == botmachine* ]]; then
  [[ $RC -eq 0 && -d $GXR ]]; verdict "grokexchange: the default Mac check passes on BotMachine itself" $?
  /bin/rm -rf "$SAND/gx" "$SAND/h-gx0"
fi
mkdir -p "$SAND/gx"
run_block gx-1 "$GB" "$SAND/h-gx" OPS_EXCHANGE_ROOT="$GXR"
C=$SAND/h-gx/.config/ops-centre/grokbot.json
[[ $RC -eq 0 && $OUT == *"made: /"* && $OUT == *"wake key: skipped"* && $OUT == *"status file: not written yet"* ]] && first_line_precheck \
  && [[ $(/usr/bin/stat -f %Lp "$GXR") == 700 && $(/usr/bin/stat -f %Lp "$GXR/to-bots") == 750 && $(/usr/bin/stat -f %Lp "$GXR/from-bots/research") == 750 ]] \
  && [[ -d $GXR/to-bots/research && $(/usr/bin/stat -f %Lp "$C") == 600 ]] \
  && "$PY" -c 'import json,sys; sys.exit(0 if json.load(open(sys.argv[1])) == {"exchange_root": sys.argv[2]} else 1)' "$C" "$GXR"
verdict "grokexchange: drop box made (root 0700, folders 0750, research/ in both), 0600 window config, wake key skipped" $?
print -r -- '{"exchange_root": "kept-by-test"}' > "$C"
run_block gx-2 "$GB" "$SAND/h-gx" OPS_EXCHANGE_ROOT="$GXR"
[[ $RC -eq 0 && $OUT == *"kept: /"* && $OUT == *"Grok Bot window config: kept"* && $(/bin/cat "$C") == *kept-by-test* \
   && $(/usr/bin/stat -f %Lp "$GXR") == 700 ]]
verdict "grokexchange: pasting again keeps the folders and an existing config" $?
! print -r -- "$OUT" | /usr/bin/grep -qE 'whk_|Bearer '; verdict "grokexchange: no key text in its output" $?

print -r -- "== kill switch and uninstall (scratch $SFX labels, stand-in launchctl for enable/disable) =="
loaded_ops() { /bin/launchctl list | /usr/bin/awk '{print $3}' | /usr/bin/grep -c '^net\.secondbrain\.ops-' }
realmap > "$SAND/dis-before"; ops_before=$(loaded_ops)
for m in $MACS; do
  run_block kill-$m "$here/block-$m-kill.zsh" "$SAND/h-$m" OPS_MAC_CHECK=0 OPS_LABEL_SUFFIX="$SFX" OPS_LAUNCHCTL="$LCS"
  [[ $RC -eq 0 && $OUT == *"net.secondbrain.ops-agent$SFX: kill ok"* && $OUT == *"Only the Ops Centre label(s) were booted out and disabled"* ]] \
    && [[ $(print -r -- "$OUT" | /usr/bin/grep -cE ': kill ' ) -eq $([[ $m == airhub ]] && echo 2 || echo 1) ]]
  verdict "$m-kill: boots out and disables only the Ops Centre label(s)" $?
done
realmap > "$SAND/dis-after"
n_dis=$(/usr/bin/grep -c "$SFX disabled\$" "${LCS:h}/disabled.txt" 2>/dev/null)
/usr/bin/cmp -s "$SAND/dis-before" "$SAND/dis-after" && (( n_dis == 4 && $(loaded_ops) == ops_before ))
verdict "kill: the stand-in recorded 4 scratch disables ($n_dis); launchd's real disabled map is byte-identical; loaded net.secondbrain.ops-* jobs unchanged ($ops_before)" $?
for m in $MACS; do
  H=$SAND/h-$m
  run_block uninstall-$m "$here/block-$m-uninstall.zsh" "$H" OPS_MAC_CHECK=0 OPS_LABEL_SUFFIX="$SFX" OPS_LAUNCHCTL="$LCS"
  [[ $RC -eq 0 && ! -e $H/.local/share/ops-centre/venv-s24 && ! -e $H/Applications/Ops.app && -f $H/.config/ops-centre/agent.toml \
     && -f $H/.config/ops-centre/hostmap.json && ! -e $H/.local/bin/ops-web && ! -e $H/.local/bin/ops-collector ]]
  verdict "$m-uninstall: venv-s24, links and Ops.app gone; settings kept" $?
done
[[ $(/usr/bin/readlink "$SAND/h-airclient/.local/bin/ops-agent") == $SAND/prev/ops-agent && ! -e $SAND/h-airhub/.local/bin/ops-agent && ! -L $SAND/h-airhub/.local/bin/ops-agent ]]
verdict "uninstall: AirClient's previous ops-agent link is restored (rollback); AirHub's link is removed (no dangling link)" $?
run_block uninstall-again "$here/block-airhub-uninstall.zsh" "$SAND/h-airhub" OPS_MAC_CHECK=0 OPS_LABEL_SUFFIX="$SFX" OPS_LAUNCHCTL="$LCS"
[[ $RC -eq 0 ]]; verdict "uninstall: safe to paste twice" $?
! /bin/launchctl print "gui/$(id -u)/net.secondbrain.ops-agent$SFX" >/dev/null 2>&1; verdict "no scratch label left loaded" $?

realmap > "$SAND/map-after"
map_after=$(/usr/bin/wc -l < "$SAND/map-after" | /usr/bin/tr -d ' ')
/usr/bin/cmp -s "$SAND/map-before" "$SAND/map-after"
verdict "launchd disabled map: $map_before entries before, $map_after after, byte-identical (nothing added)" $?
(( $(print -rl -- "${TMPDIR:-/tmp}"/ops-s24-ops-block.*(N) | /usr/bin/grep -c .) == stages_before ))
verdict "every run removed its \${TMPDIR:-/tmp} staging folder" $?
if [[ ${OPS_TB_KEEP:-0} == 1 ]]; then print -r -- "kept $SAND"; else rm -rf "$SAND"; fi
print -r -- "test-blocks: $pass passed, $fail failed"
(( fail == 0 ))
