#!/bin/zsh
# Harness for the Ops Centre S16 paste blocks. Runs on BotMachine only and never contacts another host.
# Every block gets the structural checks. block-botmachine.zsh, block-disable.zsh and the three drill blocks
# (block-drill-collector.zsh, block-drill-replica.zsh, block-drill-rollback.zsh) are run live in throwaway HOMEs under
# ${TMPDIR:-/tmp} against the FINAL release zip (the drills only ever start scratch sshd on 127.0.0.1);
# block-airhub.zsh is structural only and never run. The four S15 action blocks (block-action-*.zsh) get the same
# structural checks; rename, Thunderbolt address and SSHush authkeys run only as OPS_DRY_RUN=1 or missing-input stops
# (they never call sudo or sshush here), add-computer installs live into a throwaway HOME from the final zip.
# Usage: test-blocks.zsh <python with ops-core installed> <ops-centre-s16-0.6.0.zip>
set -u
PY=$1 ZIP=$2
here=${0:A:h}
pass=0 fail=0
SAND=$(mktemp -d "${TMPDIR:-/tmp}/ops-s16-blocks.XXXXXX")
mkdir -p "$SAND/empty"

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
  act=$(/usr/bin/grep -nE 'mktemp|scp |pip install|-m venv|launchctl|rm -|ditto' "$f" | head -1 | cut -d: -f1)
  /usr/bin/grep -q 'bridge0' "$f" && /usr/bin/grep -q '/api/version' "$f" && (( pre < act ))
  verdict "$b: pre-check (Thunderbolt Bridge, Ollama /api/version, swap) comes before any staging, install or removal" $?
  /usr/bin/grep -qF '${TMPDIR:-/tmp}' "$f"; verdict "$b: stages in \${TMPDIR:-/tmp}" $?
  ! /usr/bin/grep -q '/Volumes/W[o]rk' "$f"; verdict "$b: no Work-SSD path" $?
  ! /usr/bin/grep -qi 'deskt[o]p' "$f"; verdict "$b: no Desktop path" $?
  ! /usr/bin/grep -nE '(^|[^-.A-Za-z0-9_/])(/usr/bin/)?(ssh|scp) ' "$f" | /usr/bin/grep -vE '/usr/bin/(ssh|scp) (-q )?"?botmachine'
  verdict "$b: ssh/scp only as /usr/bin/ssh or /usr/bin/scp to the host name botmachine" $?
  ! /usr/bin/grep -nE 'authorized_keys' "$f"
  verdict "$b: never touches authorized_keys" $?
  ! /usr/bin/grep -nE 'launchctl (bootout|bootstrap|load|unload)' "$f" | /usr/bin/grep -vE 'net\.secondbrain\.ops-web|\$label'
  verdict "$b: launchctl only for net.secondbrain.ops-web" $?
  if [[ $b == action-rename || $b == action-tb-ip ]]; then
    ! /usr/bin/grep -nE '0\.0\.0\.0' "$f" && ! /usr/bin/grep -nE 'sudo ' "$f" | /usr/bin/grep -vE 'sudo /usr/sbin/(scutil|networksetup) '
    verdict "$b: no 0.0.0.0 bind; sudo only for /usr/sbin/scutil or /usr/sbin/networksetup (macOS asks for the password)" $?
  else
    ! /usr/bin/grep -nE '0\.0\.0\.0|sudo ' "$f"; verdict "$b: no 0.0.0.0 bind, no sudo" $?
  fi
  "$PY" -c 'import sys, ops_core; t = open(sys.argv[1], encoding="utf-8").read(); f = ops_core.scan(t); p = ops_core.private_addresses([t]); print("   scan:", f.summary(), "| private addresses:", len(p)); sys.exit(1 if f or p or ".local\"" in t or ("airhub" + ".local") in t else 0)' "$f"
  verdict "$b: no secrets, no private addresses, no .local names in the block text" $?
}

run_block() {  # run_block <label> <file> <home> [env assignments...]; sets OUT and RC
  local label=$1 f=$2 home=$3; shift 3
  mkdir -p "$home"
  OUT=$(/usr/bin/env HOME="$home" "$@" /bin/zsh "$f" 2>&1); RC=$?
  print -r -- "$OUT" > "$SAND/$label.log"
}

nothing_installed() { [[ ! -e "$1/.local/share/ops-centre" && ! -e "$1/.local/bin/ops-web" && ! -e "$1/Applications/Ops.app" && ! -e "$1/Library/LaunchAgents" ]] }
first_line_precheck() { [[ ${${(f)OUT}[1]} == "== pre-check"* ]] }
installed_ok() {
  [[ $RC -eq 0 ]] && [[ $OUT == *"MANIFEST.sha256: all files OK"* && $OUT == *"Ops.app: signature valid (ad-hoc)"* \
     && $OUT == *"ops-web 0.6.0"* && $OUT == *"huddy-theme 0.1.0 | ops-core 0.6.0"* \
     && $OUT == *"selftest: 16 passed, 0 failed"* && $OUT == *"not loaded (paste again with OPS_LAUNCHAGENTS=1"* ]] \
     && [[ -x "$1/.local/bin/ops-web" && -d "$1/Applications/Ops.app" ]] \
     && /usr/bin/codesign --verify --deep --strict "$1/Applications/Ops.app" 2>/dev/null \
     && [[ $(/usr/bin/defaults read "$1/Applications/Ops.app/Contents/Info" CFBundleShortVersionString) == 0.6.0 ]] \
     && [[ ! -e "$1/Library/LaunchAgents" ]]
}

stages=( "${TMPDIR:-/tmp}"/ops-s16-install.*(N) "${TMPDIR:-/tmp}"/ops-s16-disable.*(N) "${TMPDIR:-/tmp}"/ops-s16-drillstage.*(N) "${TMPDIR:-/tmp}"/ops-s16-drill.*(N) "${TMPDIR:-/tmp}"/ops-s16-action.*(N) "${TMPDIR:-/tmp}"/ops-s16-addagent.*(N) ); stages_before=${#stages}

print -r -- "== release zip =="
[[ -f $ZIP && -f $ZIP.sha256 ]] && (cd "${ZIP:h}" && /usr/bin/shasum -a 256 -c "${ZIP:t}.sha256" >/dev/null)
verdict "release zip matches its .sha256" $?
X=$SAND/unzipped
mkdir -p "$X" && /usr/bin/ditto -x -k "$ZIP" "$X"
R=$X/ops-centre-s16-0.6.0
[[ -d $R ]]; verdict "zip unpacks to ops-centre-s16-0.6.0/" $?
(cd "$R" && /usr/bin/shasum -a 256 -c MANIFEST.sha256 >/dev/null); verdict "MANIFEST.sha256 verifies every file" $?
n=$(/usr/bin/find "$R/dist" -name '*.whl' | wc -l | tr -d ' '); m=$(/usr/bin/find "$R/dist" -name '*.tar.gz' | wc -l | tr -d ' ')
(( n == 6 && m == 6 )); verdict "dist/ has 6 wheels and 6 sdists (huddy-theme, ops-core, ops-agent, ops-collector, ops-tui, ops-web)" $?
(cd "$R/dist" && /usr/bin/shasum -a 256 -c ./*.sha256 >/dev/null); verdict "every dist .sha256 verifies" $?
/usr/bin/codesign --verify --deep --strict "$R/app/Ops.app" 2>/dev/null; verdict "app/Ops.app ad-hoc signature verifies after unzip" $?
[[ -f $R/paste-blocks/PASTE-BLOCKS.md && -f $R/paste-blocks/test-blocks.zsh && -f $R/CHANGES.md && -f $R/README.md \
   && -f $R/paste-blocks/block-drill-collector.zsh && -f $R/paste-blocks/block-drill-replica.zsh \
   && -f $R/paste-blocks/block-drill-rollback.zsh ]]
verdict "PASTE-BLOCKS.md, test-blocks.zsh, the three drill blocks, CHANGES.md, README.md present" $?
[[ -f $R/paste-blocks/block-action-rename.zsh && -f $R/paste-blocks/block-action-tb-ip.zsh \
   && -f $R/paste-blocks/block-action-add-computer.zsh && -f $R/paste-blocks/block-action-remove-authkeys.zsh ]]
verdict "the four S15 action blocks (rename, Thunderbolt address, add computer, SSHush authkeys) present" $?
[[ -z $(/usr/bin/find "$R" \( -name tests -o -name evidence -o -name .git -o -name __pycache__ -o -name .mypy_cache -o -name .ruff_cache \) -print) ]]
verdict "no tests/, evidence/, .git/ or caches in the zip" $?
! /usr/bin/grep -rIl '/Volumes/W[o]rk' "$R" >/dev/null; verdict "zero Work-SSD paths in the zip" $?
! /usr/bin/grep -rIil --exclude=test-blocks.zsh 'deskt[o]p' "$R/paste-blocks" >/dev/null; verdict "zero Desktop paths in the paste blocks" $?
"$PY" - "$R" <<'PYEOF'
import pathlib, sys, ops_core
root = pathlib.Path(sys.argv[1])
bad = []
for p in root.rglob("*"):
    if p.is_file() and p.suffix in {".py", ".md", ".zsh", ".toml", ".json", ".css", ".js", ".swift", ".plist", ".txt", ".sha256", ".in"}:
        t = p.read_text(encoding="utf-8", errors="replace")
        if ops_core.private_addresses([t]):
            bad.append(str(p.relative_to(root)))
print("   files with private addresses:", bad or "none")
sys.exit(1 if bad else 0)
PYEOF
verdict "no private addresses in any text file of the zip" $?

for b in botmachine airhub disable drill-collector drill-replica drill-rollback action-rename action-tb-ip action-add-computer action-remove-authkeys; do
  f=$here/block-$b.zsh
  print -r -- "== $b =="
  static_checks $b "$f"
done

print -r -- "== botmachine (live, throwaway HOMEs, final zip) =="
f=$here/block-botmachine.zsh
run_block missing-zip "$f" "$SAND/home-1" OPS_ZIP="$SAND/empty/none.zip"
[[ $RC -ne 0 && $OUT == *"Missing release zip"* ]] && first_line_precheck && nothing_installed "$SAND/home-1"
verdict "botmachine: a missing zip aborts before anything is installed (pre-check ran first)" $?
run_block missing-python "$f" "$SAND/home-2" OPS_PYTHONS="$SAND/no-such-python3" OPS_ZIP="$ZIP"
[[ $RC -ne 0 && $OUT == *"brew install python@3.13"* && $OUT == *"uv python install"* ]] && first_line_precheck \
  && nothing_installed "$SAND/home-2"
verdict "botmachine: missing Python 3.11+ aborts with a brew/uv hint before anything is installed" $?
mkdir -p "$SAND/tamper" && /bin/cp "$ZIP" "$SAND/tamper/ops-centre-s16-0.6.0.zip" && /bin/cp "$ZIP.sha256" "$SAND/tamper/ops-centre-s16-0.6.0.zip.sha256" \
  && print -rn -- "x" >> "$SAND/tamper/ops-centre-s16-0.6.0.zip"
run_block tampered "$f" "$SAND/home-3" OPS_ZIP="$SAND/tamper/ops-centre-s16-0.6.0.zip"
[[ $RC -ne 0 && $OUT == *"does not match its .sha256"* ]] && first_line_precheck && nothing_installed "$SAND/home-3"
verdict "botmachine: a zip that fails its sha256 aborts before anything is installed" $?
run_block install "$f" "$SAND/home-4" OPS_ZIP="$ZIP"
installed_ok "$SAND/home-4" && first_line_precheck
verdict "botmachine: full run reports MANIFEST ok, Ops.app signed, ops-web 0.6.0, huddy-theme 0.1.0 | ops-core 0.6.0, selftest 16/0, no LaunchAgent" $?
run_block reinstall "$f" "$SAND/home-4" OPS_ZIP="$ZIP"
installed_ok "$SAND/home-4"; verdict "botmachine: pasting again over an existing install succeeds" $?
print -r -- "== drill blocks (live, throwaway HOMEs, final zip, scratch sshd on 127.0.0.1 only) =="
drill_sshd() { /bin/ps -axo command | /usr/bin/grep -c '[o]ps-s16-drill\.' }
no_drill_left() { [[ $(drill_sshd) -eq 0 ]] && nothing_installed "$1" && [[ ! -e "$1/.ops-relocate" ]] }
run_typed() {  # run_typed <label> <file> <home> <answer|exact>: types the printed phrase (exact) or a wrong one
  local label=$1 f=$2 home=$3 mode=$4 line
  mkdir -p "$home"
  OUT=""
  coproc /usr/bin/env HOME="$home" OPS_ZIP="$ZIP" /bin/zsh "$f" 2>&1
  while IFS= read -r -p line; do
    OUT+="$line"$'\n'
    if [[ $line == *"Type exactly to approve:  "* ]]; then
      if [[ $mode == exact ]]; then print -p -- "${line#*Type exactly to approve:  }"; else print -p -- "APPROVE NOTHING"; fi
    fi
  done
  wait $! 2>/dev/null; RC=$?
  print -r -- "$OUT" > "$SAND/$label.log"
}
f=$here/block-drill-collector.zsh
run_block drill-missing-zip "$f" "$SAND/home-d1" OPS_ZIP="$SAND/empty/none.zip"
[[ $RC -ne 0 && $OUT == *"Missing release zip"* ]] && first_line_precheck && no_drill_left "$SAND/home-d1"
verdict "drill-collector: a missing zip aborts before anything is staged or started (pre-check ran first)" $?
run_block drill-missing-python "$f" "$SAND/home-d2" OPS_PYTHONS="$SAND/no-such-python3" OPS_ZIP="$ZIP"
[[ $RC -ne 0 && $OUT == *"brew install python@3.13"* ]] && first_line_precheck && no_drill_left "$SAND/home-d2"
verdict "drill-collector: missing Python 3.11+ aborts with a brew/uv hint before anything runs" $?
run_block drill-missing-tool "$f" "$SAND/home-d2" OPS_DRILL_TOOLS="$SAND/no-such-sshd" OPS_ZIP="$ZIP"
[[ $RC -ne 0 && $OUT == *"Missing $SAND/no-such-sshd"* ]] && no_drill_left "$SAND/home-d2"
verdict "drill-collector: a missing sshd / rsync aborts before anything runs" $?
run_block drill-tampered "$f" "$SAND/home-d3" OPS_ZIP="$SAND/tamper/ops-centre-s16-0.6.0.zip"
[[ $RC -ne 0 && $OUT == *"does not match its .sha256"* ]] && no_drill_left "$SAND/home-d3"
verdict "drill-collector: a zip that fails its sha256 aborts before the drill starts" $?
run_typed drill-wrong-phrase "$f" "$SAND/home-d4" wrong
[[ $RC -eq 3 && $OUT == *"refused: approval phrase does not match"* ]] && no_drill_left "$SAND/home-d4"
verdict "drill-collector: a wrong typed phrase is refused (exit 3), the scratch fleet and venv are removed" $?
run_typed drill-collector "$f" "$SAND/home-d5" exact
[[ $RC -eq 0 && $OUT == *"drill-collector: PASS"* && $OUT == *"forward fake-airhub -> fake-alphapro: moved, downtime "* \
   && $OUT == *"checksum True"* && $OUT == *"matches plan True"* \
   && $OUT == *"move back fake-alphapro -> fake-airhub: moved-back"* && $OUT == *"journal: mode 600"* \
   && $OUT == *"secret fragments 0"* && $OUT == *"ops-agent 0.6.0"* ]] && first_line_precheck && no_drill_left "$SAND/home-d5"
verdict "drill-collector: typed approval, round trip moved + moved-back, backup matches plan, journal 0600 scrubbed, all removed" $?
print -r -- "   $(print -r -- "$OUT" | /usr/bin/grep -E 'downtime' | /usr/bin/tr -s ' ' | /usr/bin/paste -sd '|' -)"
run_typed drill-replica "$here/block-drill-replica.zsh" "$SAND/home-d6" exact
[[ $RC -eq 0 && $OUT == *"drill-replica: PASS"* && $OUT == *"add on fake-alphapro: replica-added, checksum True"* \
   && $OUT == *"remove: replica-removed (set aside, not deleted), primary untouched True"* \
   && $(print -r -- "$OUT" | /usr/bin/grep -c 'Type exactly to approve:  APPROVE ') -eq 2 ]] \
   && first_line_precheck && no_drill_left "$SAND/home-d6"
verdict "drill-replica: two typed approvals, add (checksum, secrets excluded) + remove, primary untouched, all removed" $?
run_typed drill-rollback "$here/block-drill-rollback.zsh" "$SAND/home-d7" exact
[[ $RC -eq 0 && $OUT == *"drill-rollback: PASS"* && $OUT == *"injected failure at step 5: rolled-back, source up"* \
   && $OUT == *"link drop at step 5 (target sshd stopped): needs-attention, source up"* && $OUT == *"sshd back True"* ]] \
   && first_line_precheck && no_drill_left "$SAND/home-d7"
verdict "drill-rollback: injected failure rolls back, real sshd drop needs attention with the source protected, all removed" $?
run_block drill-yes "$f" "$SAND/home-d8" OPS_ZIP="$ZIP" OPS_DRILL_YES=1
[[ $RC -eq 0 && $OUT == *"drill-collector: PASS"* ]] && no_drill_left "$SAND/home-d8"
verdict "drill-collector: OPS_DRILL_YES=1 accepts the printed phrase and passes" $?
print -r -- "== S15 action blocks (dry-run and stops; add-computer live in throwaway HOMEs) =="
for b in rename tb-ip remove-authkeys; do
  run_block action-$b-missing "$here/block-action-$b.zsh" "$SAND/home-a-$b"
  [[ $RC -eq 2 && $OUT == *"STOP: set OPS_"* && $OUT == *"Nothing changed."* ]] && first_line_precheck
  verdict "action-$b: missing input stops (exit 2) after the pre-check, nothing changed" $?
done
run_block action-rename-bad "$here/block-action-rename.zsh" "$SAND/home-a-r2" OPS_NEW_NAME='x; touch pwned'
[[ $RC -eq 2 && $OUT == *"STOP: set OPS_NEW_NAME"* && ! -e "$SAND/home-a-r2/pwned" ]]
verdict "action-rename: an unsafe name is refused before anything runs" $?
run_block action-rename-dry "$here/block-action-rename.zsh" "$SAND/home-a-r3" OPS_NEW_NAME=Studio-2 OPS_DRY_RUN=1
[[ $RC -eq 0 && $OUT == *"DRY-RUN: sudo /usr/sbin/scutil --set ComputerName Studio-2 && sudo /usr/sbin/scutil --set LocalHostName studio-2 && sudo /usr/sbin/scutil --set HostName studio-2.local"* ]] && first_line_precheck
verdict "action-rename: OPS_DRY_RUN=1 prints the exact scutil line (ComputerName, LocalHostName, HostName) and changes nothing" $?
run_block action-tb-bad "$here/block-action-tb-ip.zsh" "$SAND/home-a-t2" OPS_TB_ADDRESS=1.2.3
[[ $RC -eq 2 && $OUT == *"STOP: set OPS_TB_ADDRESS"* ]]
verdict "action-tb-ip: a malformed address is refused before anything runs" $?
run_block action-tb-dry "$here/block-action-tb-ip.zsh" "$SAND/home-a-t3" OPS_TB_ADDRESS=192.0.2.10 OPS_DRY_RUN=1
[[ ( $RC -eq 0 && $OUT == *'DRY-RUN: sudo /usr/sbin/networksetup -setmanual "Thunderbolt Bridge" <OPS_TB_ADDRESS> <OPS_TB_MASK>'* ) \
   || ( $RC -eq 2 && $OUT == *"STOP: this Mac has no 'Thunderbolt Bridge' network service"* ) ]] && first_line_precheck \
   && [[ $OUT != *192.0.2.10* ]]
verdict "action-tb-ip: OPS_DRY_RUN=1 prints the networksetup line without echoing the address, changes nothing" $?
run_block action-auth-dry "$here/block-action-remove-authkeys.zsh" "$SAND/home-a-k2" OPS_MACHINE=fake-airclient OPS_DRY_RUN=1
[[ $RC -eq 0 && $OUT == *"DRY-RUN: sshush authkeys remove fake-airclient --approve"* ]] && first_line_precheck
verdict "action-remove-authkeys: OPS_DRY_RUN=1 prints the SSHush authkeys approval line, changes nothing" $?
f=$here/block-action-add-computer.zsh
run_block action-add-missing-zip "$f" "$SAND/home-a-a1" OPS_ZIP="$SAND/empty/none.zip"
[[ $RC -ne 0 && $OUT == *"STOP: missing release zip"* && ! -e "$SAND/home-a-a1/.local/share/ops-centre" ]] && first_line_precheck
verdict "action-add-computer: a missing zip stops before anything is installed" $?
run_block action-add-missing-python "$f" "$SAND/home-a-a2" OPS_PYTHONS="$SAND/no-such-python3" OPS_ZIP="$ZIP"
[[ $RC -ne 0 && $OUT == *"brew install python@3.13"* && ! -e "$SAND/home-a-a2/.local/share/ops-centre" ]]
verdict "action-add-computer: no Python 3.11-3.13 stops with the install hint" $?
run_block action-add-tampered "$f" "$SAND/home-a-a3" OPS_ZIP="$SAND/tamper/ops-centre-s16-0.6.0.zip"
[[ $RC -ne 0 && $OUT == *"does not match its .sha256"* && ! -e "$SAND/home-a-a3/.local/share/ops-centre" ]]
verdict "action-add-computer: an altered zip stops before anything is installed" $?
run_block action-add-dry "$f" "$SAND/home-a-a4" OPS_ZIP="$ZIP" OPS_DRY_RUN=1
[[ $RC -eq 0 && $OUT == *"MANIFEST.sha256: all files OK"* && $OUT == *"DRY-RUN: would install ops_core-0.6.0 + ops_agent-0.6.0"* \
   && ! -e "$SAND/home-a-a4/.local/share/ops-centre" ]] && first_line_precheck
verdict "action-add-computer: OPS_DRY_RUN=1 verifies the zip and installs nothing" $?
run_block action-add "$f" "$SAND/home-a-a5" OPS_ZIP="$ZIP"
[[ $RC -eq 0 && $OUT == *"ops-core 0.6.0 | ops-agent 0.6.0"* && $OUT == *"observe-only until its first good sample"* \
   && -x "$SAND/home-a-a5/.local/share/ops-centre/venv-s16-agent/bin/ops-agent" ]] && first_line_precheck
verdict "action-add-computer: installs ops-agent 0.6.0 + ops-core 0.6.0 into venv-s16-agent in a throwaway HOME" $?
rm -rf "$SAND/home-a-a5"
print -r -- "== disable (live, same throwaway HOME) =="
run_block disable "$here/block-disable.zsh" "$SAND/home-4"
[[ $RC -eq 0 && ! -e "$SAND/home-4/.local/share/ops-centre/venv-s16" && ! -e "$SAND/home-4/.local/bin/ops-web" \
   && ! -e "$SAND/home-4/Applications/Ops.app" ]] && first_line_precheck
verdict "disable: removes venv-s16, the ops-web link and Ops.app" $?
run_block disable-again "$here/block-disable.zsh" "$SAND/home-4"
[[ $RC -eq 0 ]]; verdict "disable: safe to paste twice" $?
! /bin/launchctl print "gui/$(id -u)/net.secondbrain.ops-web" >/dev/null 2>&1; verdict "launchd has no net.secondbrain.ops-web loaded" $?

stages=( "${TMPDIR:-/tmp}"/ops-s16-install.*(N) "${TMPDIR:-/tmp}"/ops-s16-disable.*(N) "${TMPDIR:-/tmp}"/ops-s16-drillstage.*(N) "${TMPDIR:-/tmp}"/ops-s16-drill.*(N) "${TMPDIR:-/tmp}"/ops-s16-action.*(N) "${TMPDIR:-/tmp}"/ops-s16-addagent.*(N) ); stages_after=${#stages}
(( stages_after == stages_before )); verdict "every run removed its \${TMPDIR:-/tmp} staging folder" $?

rm -rf "$SAND"
print -r -- "test-blocks: $pass passed, $fail failed"
(( fail == 0 ))
