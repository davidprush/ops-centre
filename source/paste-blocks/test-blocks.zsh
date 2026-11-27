#!/bin/zsh
# Harness for the Ops Centre S3 paste blocks. Runs on BotMachine only and never contacts another host.
# Every block gets the structural checks. Only block-botmachine.zsh is run (in throwaway HOMEs under ${TMPDIR:-/tmp});
# the AirHub / AlphaPro / AirClient / MediaServer blocks and block-disable.zsh are structural only and never run.
# Usage: test-blocks.zsh <python with ops-core installed> <s3-0.1.2 dist folder>
set -u
PY=$1 DIST=$2
here=${0:A:h}
pass=0 fail=0
SAND=$(mktemp -d "${TMPDIR:-/tmp}/ops-s3-blocks.XXXXXX")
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
  act=$(/usr/bin/grep -nE 'mktemp|scp |pip install|-m venv|launchctl|rm -' "$f" | head -1 | cut -d: -f1)
  /usr/bin/grep -q 'bridge0' "$f" && /usr/bin/grep -q '/api/version' "$f" && (( pre < act ))
  verdict "$b: pre-check (Thunderbolt Bridge, Ollama /api/version, swap) comes before any staging, install or removal" $?
  /usr/bin/grep -qF '${TMPDIR:-/tmp}' "$f"; verdict "$b: stages in \${TMPDIR:-/tmp}" $?
  ! /usr/bin/grep -q '/Volumes/W[o]rk' "$f"; verdict "$b: no Work-SSD path" $?
  ! /usr/bin/grep -qi 'desktop' "$f"; verdict "$b: no Desktop path" $?
  ! /usr/bin/grep -nE '(^|[^-.A-Za-z0-9_/])(/usr/bin/)?(ssh|scp) ' "$f" | /usr/bin/grep -vE '/usr/bin/(ssh|scp) (-q )?"?botmachine'
  verdict "$b: ssh/scp only as /usr/bin/ssh or /usr/bin/scp to the host name botmachine" $?
  ! /usr/bin/grep -nE 'authorized_keys' "$f" | /usr/bin/grep -E '>>|>|cp |tee'
  verdict "$b: never writes authorized_keys (no keys installed)" $?
  ! /usr/bin/grep -nE 'launchctl (bootout|bootstrap|load|unload)' "$f" | /usr/bin/grep -vE 'net\.secondbrain\.(\$t|\$label|ops-agent|ops-collector)|\$label|\$t\.plist'
  verdict "$b: launchctl only for net.secondbrain.ops-agent / ops-collector" $?
  "$PY" -c 'import sys, ops_core; t = open(sys.argv[1], encoding="utf-8").read(); f = ops_core.scan(t); p = ops_core.private_addresses([t]); print("   scan:", f.summary(), "| private addresses:", len(p)); sys.exit(1 if f or p or ".local\"" in t or ("airhub" + ".local") in t else 0)' "$f"
  verdict "$b: no secrets, no private addresses, no .local names in the block text" $?
}

run_block() {  # run_block <label> <file> <home> [env assignments...]; sets OUT and RC
  local label=$1 f=$2 home=$3; shift 3
  mkdir -p "$home"
  OUT=$(/usr/bin/env HOME="$home" OPS_AGENT_CONFIG= "$@" /bin/zsh "$f" 2>&1); RC=$?
  print -r -- "$OUT" > "$SAND/$label.log"
}

nothing_installed() { [[ ! -e "$1/.local/share/ops-centre" && ! -e "$1/.local/bin/ops" && ! -e "$1/Library/LaunchAgents" ]] }
first_line_precheck() { [[ ${${(f)OUT}[1]} == "== pre-check"* ]] }
installed_ok() {
  [[ $RC -eq 0 ]] && [[ $OUT == *"huddy-theme 0.1.0"* && $OUT == *"ops-core 0.1.1"* && $OUT == *"ops-agent 0.1.2"* \
     && $OUT == *"ops-collector 0.1.0"* && $OUT == *"ops-tui 0.1.0"* && $OUT == *"default theme HUDdy"* \
     && $OUT == *"sample: ops-machine/1 botmachine temperature unknown"* && $OUT == *"act: refused"* \
     && $OUT == *"not loaded (paste again with OPS_LAUNCHAGENTS=1"* ]] \
     && [[ -x "$1/.local/bin/ops" && -x "$1/.local/bin/ops-agent" && -x "$1/.local/bin/ops-collector" ]] \
     && [[ ! -e "$1/Library/LaunchAgents" ]]
}

stages=( "${TMPDIR:-/tmp}"/ops-s3-install.*(N) ); stages_before=${#stages}

for b in botmachine airhub alphapro airclient mediaserver disable; do
  f=$here/block-$b.zsh
  print -r -- "== $b =="
  static_checks $b "$f"
done
/usr/bin/grep -q 'observe-only' "$here/block-mediaserver.zsh"; verdict "mediaserver: says observe-only" $?

print -r -- "== botmachine (live, throwaway HOMEs) =="
f=$here/block-botmachine.zsh
run_block missing-wheel "$f" "$SAND/home-1" OPS_DIST="$SAND/empty"
[[ $RC -ne 0 && $OUT == *"Missing wheel"* ]] && first_line_precheck && nothing_installed "$SAND/home-1"
verdict "botmachine: a missing wheel aborts before anything is installed (pre-check ran first)" $?
run_block missing-python "$f" "$SAND/home-2" OPS_PYTHONS="$SAND/no-such-python3" OPS_DIST="$DIST"
[[ $RC -ne 0 && $OUT == *"brew install python@3.13"* && $OUT == *"uv python install"* ]] && first_line_precheck \
  && nothing_installed "$SAND/home-2"
verdict "botmachine: missing Python 3.11+ aborts with a brew/uv hint before anything is installed" $?
run_block install "$f" "$SAND/home-3" OPS_DIST="$DIST"
installed_ok "$SAND/home-3" && first_line_precheck
verdict "botmachine: full run in a throwaway HOME reports huddy-theme 0.1.0 / ops-core 0.1.1 / agent 0.1.2 / collector, tui 0.1.0, HUDdy, act refused, no LaunchAgent loaded" $?
for label in net.secondbrain.ops-agent net.secondbrain.ops-collector; do
  ! /bin/launchctl print "gui/$(id -u)/$label" >/dev/null 2>&1; verdict "launchd has no $label loaded" $?
done

stages=( "${TMPDIR:-/tmp}"/ops-s3-install.*(N) ); stages_after=${#stages}
(( stages_after == stages_before )); verdict "every run removed its \${TMPDIR:-/tmp} staging folder" $?

rm -rf "$SAND"
print -r -- "test-blocks: $pass passed, $fail failed"
(( fail == 0 ))
