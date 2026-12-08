#!/bin/zsh
# Harness for the Ops Centre 0.14.3 universal block (block-ops-0.14.3.zsh), its wrapper and its rollback wrapper.
# BotMachine only; never contacts another host; never calls the real launchctl (a stub that really starts the
# LaunchAgents' ProgramArguments, so ops-web and the local collector run for real in throwaway HOMEs under TMPDIR).
# Fixtures start from the shipped 0.14.2 wheels and Ops.app: AlphaPro (collector package, mirror config whose AirHub
# name does not resolve: the field failure), AirClient (no collector package), AirHub (collector LaunchAgent, local only).
# Usage: test-blocks-s35-0.14.3.zsh <python 3.13> <s35-0.14.3.zip> <s33-0.14.2.zip>
set -u
PY=${1:a} ZIP=${2:a} Z142=${3:a}
here=${0:A:h}
B=$here/block-ops-0.14.3.zsh
WR=$here/wrapper-ops-0.14.3.zsh
RB=$here/rollback-ops-0.14.3.zsh
pass=0 fail=0
ok()  { print -r -- "PASS  $1"; (( pass++ )) }
bad() { print -r -- "FAIL  $1"; (( fail++ )) }
verdict() { if (( $2 == 0 )); then ok "$1"; else bad "$1"; [[ -n ${OUT:-} ]] && print -r -- "$OUT" | tail -14 | cut -c1-240 | /usr/bin/sed "s#$HOME#~#g"; fi }
SAND=$(mktemp -d "${TMPDIR:-/tmp}/ops-s35-blocks.XXXXXX")
answers() { /usr/bin/curl -fsS -m 2 "http://127.0.0.1:$1/healthz" >/dev/null 2>&1 }
if answers 8090 || answers 8091; then print -r -- "FAIL  something already answers on 127.0.0.1:8090 or 8091 on BotMachine; stop it first"; exit 1; fi
reallist() { /bin/launchctl list 2>/dev/null | /usr/bin/awk '{print $3}' | /usr/bin/grep -F net.secondbrain | LC_ALL=C sort }
reallist > "$SAND/list-before"
tree_fp() { [[ -e $1 ]] || { print -r -- absent; return }; (cd "$1" && /usr/bin/find . -type f -print0 | LC_ALL=C sort -z | /usr/bin/xargs -0 /usr/bin/shasum -a 256 | /usr/bin/shasum -a 256 | /usr/bin/cut -c1-64) }
fsha() { [[ -f $1 ]] && /usr/bin/shasum -a 256 "$1" | /usr/bin/cut -c1-64 || print -r -- absent }
NOSWAP="total = 1024.00M  used = 0.00M  free = 1024.00M  (encrypted)"

print -r -- "== static checks =="
/bin/zsh -n "$B"; verdict "block: zsh syntax" $?
/bin/zsh -n "$WR"; verdict "wrapper: zsh syntax" $?
/bin/zsh -n "$RB"; verdict "rollback wrapper: zsh syntax" $?
for f in "$B" "$WR" "$RB"; do
  body=("${(@f)$(<"$f")}")
  [[ ${body[1]} == '( set -e -o pipefail' && ${body[2]// /} == 'cd~' && ${body[-1]} == ')' ]]; verdict "${f:t}: opens with ( set -e -o pipefail, then cd ~; closes with )" $?
  ! /usr/bin/grep -q '!' "$f"; verdict "${f:t}: no ! character anywhere (zsh history expansion)" $?
  ! /usr/bin/grep -qE '^[[:space:]]*#' "$f"; verdict "${f:t}: no line starts with #" $?
  ! /usr/bin/grep -qE 'Desktop|/Volumes/Work|\.local"' "$f"; verdict "${f:t}: no ~/Desktop, no /Volumes/Work, no literal .local\"" $?
  ! /usr/bin/grep -qE '169[.]254|192[.]168|10[.]0[.]|BEGIN OPENSSH' "$f"; verdict "${f:t}: no house address, no key material" $?
done
pre=$(/usr/bin/grep -n 'vm.swapusage' "$B" | head -1 | cut -d: -f1)
act=$(/usr/bin/grep -nE 'mktemp|scp |pip install|ditto|/bin/mv|/bin/rm' "$B" | head -1 | cut -d: -f1)
/usr/bin/grep -q 'bridge0' "$B" && /usr/bin/grep -q '/api/version' "$B" && (( pre < act )); verdict "block: pre-check (docked, Ollama, swap) before any staging, fetch or change" $?
! /usr/bin/grep -qF "STOP: swap" "$B" "$WR" "$RB" && /usr/bin/grep -qF "does not stop on swap" "$B"; verdict "block: swap is reported as info only (does not stop)" $?
/usr/bin/grep -q 'airhub\*) MAC=airhub' "$B" && /usr/bin/grep -q 'alphapro\*) MAC=alphapro' "$B" && /usr/bin/grep -q 'airclient\*) MAC=airclient' "$B"; verdict "block: one universal block, detects AirHub / AlphaPro / AirClient" $?
/usr/bin/grep -qx '  BMH=david@botmachine' "$B" && /usr/bin/grep -qx '  BMH=$BMH.local' "$B"; verdict "block: fetches from david@botmachine.local (built in two steps)" $?
got=$(/usr/bin/shasum -a 256 "$B" | /usr/bin/cut -c1-64)
for f in "$WR" "$RB"; do
  want=$(/usr/bin/awk -F= '/^  WANT=/ {print $2}' "$f")
  [[ $want == $got ]] && /usr/bin/grep -qx '  H=david@botmachine' "$f" && /usr/bin/grep -qx '  H=$H.local' "$f" && /usr/bin/grep -qx '  TD=${TD%/}' "$f" && /usr/bin/grep -q 'mktemp -d "$TD/ops-s353-wrap' "$f"
  verdict "${f:t}: fetches from david@botmachine.local into \${TMPDIR:-/tmp}, pinned to the block's sha256 ($got[1,12])" $?
done
/usr/bin/grep -q '^  /bin/zsh -f "$D/$N"$' "$WR"; verdict "wrapper: runs the block with /bin/zsh -f" $?
/usr/bin/grep -q '^  /usr/bin/env OPS_UNDO=1 /bin/zsh -f "$D/$N"$' "$RB"; verdict "rollback wrapper: runs the block with OPS_UNDO=1 and /bin/zsh -f" $?
/usr/bin/grep -qx '  TD=${TMPDIR:-/tmp}' "$B" && /usr/bin/grep -q 'mktemp -d "$TD/ops-s353-block' "$B"; verdict "block: staging only in \${TMPDIR:-/tmp}" $?
(( $(/usr/bin/grep -c '/bin/launchctl' "$B") == 1 )) && /usr/bin/grep -q 'LCTL=${OPS_TEST_LAUNCHCTL:-/bin/launchctl}' "$B"; verdict "block: every launchctl call goes through \$LCTL" $?
/usr/bin/grep -q 'APPROVE OPS 0.14.3 ${zsha\[1,8\]}' "$B" && /usr/bin/grep -q 'APPROVE OPS 0.14.3 UNDO' "$B"; verdict "block: typed approval for the change and for the rollback" $?
! /usr/bin/grep -qE '0\.0\.0\.0|authorized_keys|ssh-keygen|mirror_ssh=' "$B"; verdict "block: no wildcard bind, never touches authorized_keys or makes a key" $?
/usr/bin/grep -q 'live.pop("mirror_ssh", None)' "$B"; verdict "block: drops mirror_ssh from ops-web-live.json" $?

print -r -- "== fixtures =="
unz() { local d=$SAND/z-${1:t:r}; [[ -d $d ]] || { mkdir -p "$d"; /usr/bin/ditto -x -k "$1" "$d"; }; print -r -- $d/*(/[1]) }
R=$(unz $ZIP); R142=$(unz $Z142)
[[ -f $R/dist/ops_web-0.14.3-py3-none-any.whl && -f $R/dist/ops_collector-0.13.9-py3-none-any.whl && ! -e $R/dist/ops_web-0.14.2-py3-none-any.whl && ! -e $R/dist/ops_collector-0.13.8-py3-none-any.whl ]]; verdict "zip: ops-web 0.14.3 and ops-collector 0.13.9 replace 0.14.2 / 0.13.8 in dist" $?
same=0; for f in "$R142"/dist/*(.); do b=${f:t}; case $b in ops_web-*|ops_collector-*) ;; *) /usr/bin/cmp -s "$f" "$R/dist/$b" || same=1 ;; esac; done
(( same == 0 )); verdict "zip: every other dist file is byte-identical to the shipped 0.14.2 zip" $?
[[ $(tree_fp "$R/app/Ops.app") == $(tree_fp "$R142/app/Ops.app") && $(tree_fp "$R/app/Ops Web.app") == $(tree_fp "$R142/app/Ops Web.app") ]]; verdict "zip: Ops.app 0.12.2 and Ops Web.app byte-identical to 0.14.2 (no look change, no new macOS prompt)" $?
(cd "$R" && /usr/bin/shasum -a 256 -c MANIFEST.sha256 >/dev/null 2>&1); verdict "zip: MANIFEST.sha256 checks" $?

LC=$SAND/bin/launchctl; mkdir -p "$SAND/bin"
cat > "$LC" <<STUB
#!/bin/zsh -f
S=\$HOME/.lcstub; /bin/mkdir -p "\$S"
print -r -- "\$*" >> "\$S/calls"
startit() {
  local l=\$1 pl=\$2
  args=("\${(@f)\$(/usr/bin/plutil -extract ProgramArguments json -o - "\$pl" | $PY -c 'import json,sys; print(chr(10).join(json.load(sys.stdin)))')}")
  [[ -x \${args[1]} ]] || exit 5
  /usr/bin/env XPC_SERVICE_NAME=\$l "\${args[@]}" >> "\$S/\$l.log" 2>&1 < /dev/null &
  print -r -- \$! > "\$S/\$l.pid"; print -r -- "\$pl" > "\$S/\$l.plist"
}
case \$1 in
  print) [[ -f \$S/\${2##*/}.pid ]] ;;
  enable|disable) exit 0 ;;
  kickstart)
    l=\${3##*/}; [[ -f \$S/\$l.pid ]] || exit 3
    p=\$(<"\$S/\$l.pid"); if [[ \$p == <-> ]]; then kill \$p 2>/dev/null; sleep 1; fi
    if [[ -f \$S/\$l.plist ]]; then startit \$l "\$(<"\$S/\$l.plist")"; fi ;;
  bootstrap) l=\${3:t:r}; [[ -f \$S/\$l.pid ]] && exit 37; startit \$l "\$3" ;;
  bootout) l=\${2##*/}; [[ -f \$S/\$l.pid ]] || exit 3; p=\$(<"\$S/\$l.pid"); [[ \$p == <-> ]] && kill \$p 2>/dev/null; /bin/rm -f "\$S/\$l.pid" "\$S/\$l.plist" ;;
  *) exit 0 ;;
esac
STUB
chmod +x "$LC"
W142=$R142/dist
mkhome() {  # mkhome <name> <mac> <collector 1|0>; sets H V; a 0.14.2 install as the 0.14.2 block leaves it
  H=$SAND/$1/h; V=$H/.local/share/ops-centre/venv-s24
  mkdir -p "$H/.local/share/ops-centre" "$H/.local/bin" "$H/.config/ops-centre" "$H/Applications" "$H/Downloads" "$H/.lcstub" "$H/Library/LaunchAgents" "$H/Library/Logs/ops-centre"
  local rc=0 w=($W142/huddy_theme-0.2.1-py3-none-any.whl $W142/ops_core-0.11.2-py3-none-any.whl $W142/ops_agent-0.11.4-py3-none-any.whl $W142/ops_web-0.14.2-py3-none-any.whl)
  [[ $3 == 1 ]] && w+=($W142/ops_collector-0.13.8-py3-none-any.whl)
  "$PY" -m venv "$V" || rc=1
  "$V/bin/python" -m pip install -q --disable-pip-version-check $w > "$SAND/$1.pip.log" 2>&1 || rc=1
  for e in ops-agent ops-collector ops-web; do [[ -x $V/bin/$e ]] && ln -sfn "$V/bin/$e" "$H/.local/bin/$e"; done
  print -r -- "host = \"$2\"" > "$H/.config/ops-centre/agent.toml"
  /usr/bin/ditto "$R142/app/Ops.app" "$H/Applications/Ops.app" || rc=1
  print -r -- '{"url": "http://127.0.0.1:'$4'/"}' > "$H/.config/ops-centre/ops-app.json"
  "$V/bin/ops-agent" relocate demo-fleet --fleet "$H/.local/share/ops-centre/actions-fleet" >/dev/null 2>&1 || rc=1
  return $rc
}
web_up() {  # web_up <port>: write and start the ops-web LaunchAgent the way 0.14.2 does
  (HOME=$H; "$V/bin/ops-web" plist --live-config "$H/.config/ops-centre/ops-web-live.json" --exe "$V/bin/ops-web" --port "$1" > "$SAND/web.plist" && "$V/bin/ops-agent" launchd write --which web --from "$SAND/web.plist" --plist-dir "$H/Library/LaunchAgents" >/dev/null && HOME=$H "$V/bin/ops-agent" launchd load --which web --plist-dir "$H/Library/LaunchAgents" --launchctl "$LC" >/dev/null)
  local n; for n in {1..30}; do answers $1 && return 0; sleep 1; done; return 1
}
mirror_cfg() {  # the 0.14.2 config on AlphaPro / AirClient: mirror of AirHub over ssh; the AirHub name does not resolve
  local md="$H/Library/Application Support/ops-centre/mirror"
  mkdir -p "$md" "$H/.config/ops-centre/mirror-ssh" "$H/.config/ops-centre/deploy/profiles"
  : > "$H/.config/ops-centre/deploy/profiles/Brewfile.core"
  : > "$H/.config/ops-centre/mirror-ssh/id_ed25519"; : > "$H/.config/ops-centre/mirror-ssh/known_hosts"; chmod 600 "$H"/.config/ops-centre/mirror-ssh/*
  print -r -- '{"schema": "ops-deploy-live/1", "this_mac": "'$1'"}' > "$H/.config/ops-centre/deploy-live.json"
  print -r -- '{"schema": "ops-web-live/1", "deploy_fleet": "~/.config/ops-centre/deploy-live.json", "models_agent": "~/.local/share/ops-centre/venv-s24/bin/ops-agent", "launch_agent": "~/.local/share/ops-centre/venv-s24/bin/ops-agent", "state_dir": "~/Library/Application Support/ops-centre/mirror", "hostmap": "~/Library/Application Support/ops-centre/mirror/hostmap.json", "mirror_ssh": {"user": "david", "identity": "~/.config/ops-centre/mirror-ssh/id_ed25519", "known_hosts": "~/.config/ops-centre/mirror-ssh/known_hosts", "lan": "airhub.invalid", "alias": "ops-mirror-airhub"}, "actions_fleet": "~/.local/share/ops-centre/actions-fleet", "actions_real_fleet": true}' > "$H/.config/ops-centre/ops-web-live.json"
  chmod 600 "$H/.config/ops-centre/ops-web-live.json"
}
ver() { "$V/bin/python" -c 'from importlib.metadata import version
out = []
for n in ("ops-web", "ops-collector"):
    try:
        out.append(version(n))
    except Exception:
        out.append("-")
print(" ".join(out))' }
lcdown() { local f p; for f in "$H"/.lcstub/*.pid(N); do p=$(<$f); [[ $p == <-> ]] && kill $p 2>/dev/null; rm -f $f; done; sleep 1 }
cp "$ZIP" "$ZIP.sha256" "$SAND/"; RZ=$SAND/${ZIP:t}
OUTS=$SAND/all-output.txt; : > "$OUTS"
run_block() {  # run_block <label> <host> [env...]; sets OUT, RC
  local label=$1 hn=$2; shift 2
  OUT=$(cd "$SAND" && /usr/bin/env -i HOME="$H" USER="$USER" LOGNAME="$USER" PATH=/usr/bin:/bin:/usr/sbin:/sbin TMPDIR="${TMPDIR:-/tmp}" \
        OPS_OLLAMA_URL=http://127.0.0.1:9 OPS_TEST_LAUNCHCTL="$LC" OPS_TEST_HOST="$hn" OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_ZIP="$RZ" "$@" /bin/zsh -f "$B" < /dev/null 2>&1); RC=$?
  print -r -- "--- $label (rc=$RC)" >> "$OUTS"; print -r -- "$OUT" >> "$OUTS"
}
last() { local -a l; l=("${(@f)OUT}"); print -r -- "${l[-1]}" }
ZSHA=$(/usr/bin/awk '{print $1}' "$ZIP.sha256"); P="APPROVE OPS 0.14.3 ${ZSHA[1,8]}"; U="APPROVE OPS 0.14.3 UNDO"
state_of() { /usr/bin/curl -fsS -m 3 "http://127.0.0.1:$1/api/state" 2>/dev/null }

print -r -- "== wrong Mac =="
mkhome bm alphapro 1 8091; verdict "fixture: a 0.14.2 home" $?
run_block wrong botmachine OPS_TYPED="$P"
(( RC == 2 )) && [[ $OUT == *"this Mac is 'botmachine'. Nothing changed."* ]] && [[ $(ver) == "0.14.2 0.13.8" ]]; verdict "BotMachine (or any other Mac): STOP before anything changes" $?

print -r -- "== AlphaPro: 0.14.2 mirror, AirHub name unresolved (the field failure) =="
mkhome ap alphapro 1 8091; verdict "fixture AlphaPro: 0.14.2 packages (collector 0.13.8 package, no collector LaunchAgent), Ops.app 0.12.2" $?
mirror_cfg alphapro; web_up 8091; verdict "fixture AlphaPro: ops-web 0.14.2 answers on 8091 with the 0.14.2 mirror config" $?
sleep 3; before=$(state_of 8091)
[[ $before == *'"status":"offline"'* || $before == *'"status":"stale"'* ]]; verdict "before: 0.14.2 page is not live when the AirHub name does not resolve (reproduces the banner)" $?
LIVE0=$(fsha "$H/.config/ops-centre/ops-web-live.json"); VFP0=$(tree_fp "$V"); APP0=$(tree_fp "$H/Applications/Ops.app")
run_block ap-wrongphrase alphapro OPS_TYPED="APPROVE OPS 0.14.3 00000000"
(( RC == 1 )) && [[ $(last) == "STOP: the phrase did not match. Nothing changed." && $(tree_fp "$V") == $VFP0 && $(fsha "$H/.config/ops-centre/ops-web-live.json") == $LIVE0 && ! -e $H/.local/share/ops-centre/venv-s24.before-s35.3 ]]; verdict "AlphaPro: a wrong phrase changes nothing" $?
/bin/cp "$RZ.sha256" "$SAND/good.sha"; print -r -- "0000000000000000000000000000000000000000000000000000000000000000  ${RZ:t}" > "$RZ.sha256"
run_block ap-badsha alphapro OPS_TYPED="$P"
/bin/cp "$SAND/good.sha" "$RZ.sha256"
(( RC == 1 )) && [[ $OUT == *"does not match its .sha256. Nothing changed."* && $(tree_fp "$V") == $VFP0 ]]; verdict "AlphaPro: a zip that does not match its sha256 stops, nothing changed" $?
run_block ap-install alphapro OPS_TYPED="$P"
(( RC == 0 )) && [[ $(last) == "ops-0.14.3: PASS on alphapro (ops-web 0.14.3 on 127.0.0.1:8091, ops-collector 0.13.9 local, page live, Ops.app 0.12.2)" ]]; verdict "AlphaPro: install PASS line" $?
[[ $OUT == *"swap: $NOSWAP (info only"* ]]; verdict "AlphaPro: swap reported as info only" $?
[[ $(ver) == "0.14.3 0.13.9" && $(tree_fp "$H/Applications/Ops.app") == $APP0 ]]; verdict "AlphaPro: ops-web 0.14.3, ops-collector 0.13.9; Ops.app untouched" $?
LCA=$H/Library/LaunchAgents/net.secondbrain.ops-collector.plist
[[ -f $LCA ]] && /usr/bin/plutil -lint "$LCA" >/dev/null && /usr/bin/grep -q 'collector-local.toml' "$LCA" && /usr/bin/grep -q -- '--real-fleet' "$LCA" && [[ -f $H/.lcstub/net.secondbrain.ops-collector.pid ]]; verdict "AlphaPro: collector LaunchAgent written (plutil OK, --config collector-local.toml run --real-fleet) and loaded" $?
! /usr/bin/grep -q mirror_ssh "$H/.config/ops-centre/ops-web-live.json" && /usr/bin/grep -q '"state_dir": "'"$H"'/Library/Application Support/ops-centre"' "$H/.config/ops-centre/ops-web-live.json" && /usr/bin/grep -q '"actions_fleet"' "$H/.config/ops-centre/ops-web-live.json"; verdict "AlphaPro: ops-web-live.json reads the local cache, mirror_ssh gone, other keys kept" $?
/usr/bin/grep -qx 'this = "alphapro"' "$H/.config/ops-centre/real-fleet-local.toml" && ! /usr/bin/grep -q read_identity "$H/.config/ops-centre/real-fleet-local.toml" && [[ ! -e $H/.config/ops-centre/real-fleet.toml ]]; verdict "AlphaPro: real-fleet-local.toml names this Mac, no read key; real-fleet.toml untouched" $?
FJ="$H/Library/Application Support/ops-centre/fleet.json"
/usr/bin/grep -q '"this_mac":"alphapro"' "$FJ" && "$PY" -c 'import json,sys; d=json.load(open(sys.argv[1])); s={h["id"]: h["state"] for h in d["hosts"]}; r={h["id"]: h.get("reason") for h in d["hosts"]}; assert s["alphapro"] in ("ok", "undocked"), s; assert all(r[k] == "not polled yet" for k in s if k != "alphapro"), r' "$FJ"; verdict "AlphaPro: the local collector read only this Mac (own card ok, others not polled yet)" $?
st=$(state_of 8091); page=$(/usr/bin/curl -fsS -m 5 http://127.0.0.1:8091/ 2>/dev/null)
[[ $st == *'"status":"live"'* && $st == *'"banner":null'* && ${(L)page} == *"operations centre"* && $page != *"Collector stale"* && ${(L)page} != *mirror* ]]; verdict "AlphaPro: page live, no banner, no mirror wording, with AirHub unresolvable" $?
run_block ap-again alphapro OPS_TYPED="$P"
(( RC == 0 )) && [[ $OUT == *"step: already 0.14.3 here, nothing to install"* && $(last) == *"PASS on alphapro"* ]]; verdict "AlphaPro: pasting again is a safe re-apply (already 0.14.3)" $?
print -r -- "== AlphaPro: local collector stopped -> the banner shows =="
HOME=$H "$LC" bootout "gui/$(id -u)/net.secondbrain.ops-collector" >/dev/null 2>&1
"$PY" - "$FJ" <<'PYOLD'
import json, sys
from datetime import UTC, datetime, timedelta
p = sys.argv[1]
d = json.load(open(p))
old = (datetime.now(UTC) - timedelta(minutes=10)).strftime("%Y-%m-%dT%H:%M:%SZ")
d["updated_at"] = old
for h in d["hosts"]:
    if h["id"] == "alphapro":
        h["last_seen"] = old
json.dump(d, open(p, "w"), separators=(",", ":"), sort_keys=True)
PYOLD
sleep 2; st=$(state_of 8091); page=$(/usr/bin/curl -fsS -m 5 http://127.0.0.1:8091/ 2>/dev/null)
[[ $st == *'"status":"stale"'* && $page == *"Collector stale"* && $page == *"collector has not updated its cache"* && ${(L)page} != *mirror* && $page != *AirHub\'s* ]]; verdict "AlphaPro: collector stopped and its cache 10 min old: 'Collector stale' banner, no mirror wording" $?
print -r -- "== AlphaPro: rollback to 0.14.2 =="
OUT=$(cd "$SAND" && /usr/bin/env -i HOME="$H" USER="$USER" PATH=/usr/bin:/bin:/usr/sbin:/sbin TMPDIR="${TMPDIR:-/tmp}" OPS_OLLAMA_URL=http://127.0.0.1:9 OPS_TEST_LAUNCHCTL="$LC" OPS_TEST_HOST=alphapro OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_UNDO=1 OPS_TYPED="$U" /bin/zsh -f "$B" < /dev/null 2>&1); RC=$?
print -r -- "--- ap-undo (rc=$RC)" >> "$OUTS"; print -r -- "$OUT" >> "$OUTS"
(( RC == 0 )) && [[ $(last) == "ops-0.14.3: UNDO PASS (back to ops-web 0.14.2, ops-collector 0.13.8 on alphapro)" ]]; verdict "AlphaPro: rollback UNDO PASS" $?
[[ $(ver) == "0.14.2 0.13.8" && $(fsha "$H/.config/ops-centre/ops-web-live.json") == $LIVE0 && ! -e $LCA && ! -e $H/.config/ops-centre/collector-local.toml && ! -e $H/.config/ops-centre/real-fleet-local.toml && ! -e $H/.config/ops-centre/hostmap.json && ! -e $H/.local/share/ops-centre/venv-s24.before-s35.3 && ! -e $H/.local/share/ops-centre/config.before-s35.3 ]]; verdict "AlphaPro: rollback puts 0.14.2 back byte for byte (packages, ops-web-live.json) and removes what 0.14.3 added" $?
for n in {1..20}; do /usr/bin/curl -fsS -m 2 http://127.0.0.1:8091/healthz 2>/dev/null | /usr/bin/grep -q '"version": "0.14.2"' && break; sleep 1; done
/usr/bin/curl -fsS -m 2 http://127.0.0.1:8091/healthz 2>/dev/null | /usr/bin/grep -q '"version": "0.14.2"'; verdict "AlphaPro: after rollback ops-web 0.14.2 answers again on 8091" $?
OUT=$(cd "$SAND" && /usr/bin/env -i HOME="$H" USER="$USER" PATH=/usr/bin:/bin:/usr/sbin:/sbin TMPDIR="${TMPDIR:-/tmp}" OPS_TEST_LAUNCHCTL="$LC" OPS_TEST_HOST=alphapro OPS_TEST_SWAPUSAGE="$NOSWAP" OPS_UNDO=1 OPS_TYPED="$U" /bin/zsh -f "$B" < /dev/null 2>&1); RC=$?
(( RC == 1 )) && [[ $(last) == *"there is no venv-s24.before-s35.3 backup"* ]]; verdict "AlphaPro: a second rollback says there is nothing to undo" $?
lcdown

print -r -- "== AirClient: no collector package =="
mkhome ac airclient 0 8091; verdict "fixture AirClient: 0.14.2 packages without ops-collector" $?
mirror_cfg airclient; web_up 8091; verdict "fixture AirClient: ops-web 0.14.2 answers on 8091" $?
run_block ac-install airclient OPS_TYPED="$P"
(( RC == 0 )) && [[ $(last) == *"PASS on airclient"* && $(ver) == "0.14.3 0.13.9" ]]; verdict "AirClient: install PASS (ops-collector 0.13.9 installed new)" $?
/usr/bin/grep -q '"this_mac":"airclient"' "$H/Library/Application Support/ops-centre/fleet.json" && [[ $(state_of 8091) == *'"status":"live"'* ]]; verdict "AirClient: page live from its own collector" $?
lcdown

print -r -- "== AirHub: collector LaunchAgent, no peers reachable =="
mkhome hub airhub 1 8090; verdict "fixture AirHub: 0.14.2 packages, collector 0.13.8" $?
SDH="$H/Library/Application Support/ops-centre"; mkdir -p "$SDH"
print -rl -- 'schema = "ops-real-fleet/1"' 'this = "airhub"' > "$H/.config/ops-centre/real-fleet.toml"
print -rl -- "state_dir = \"$SDH\"" "agent = \"$V/bin/ops-agent\"" "loopback_only = false" > "$H/.config/ops-centre/collector.toml"
"$PY" -c 'import json, sys
ms = [{"name": n, "display_name": n, "model": None, "lan_address": None, "local_name": None, "thunderbolt_address": None, "link": "unknown", "ssh_alias": None, "status": "active"} for n in ("airhub", "alphapro", "airclient")]
print(json.dumps({"schema": "ops-hostmap/1", "machines": ms}))' > "$H/.config/ops-centre/hostmap.json"
(HOME=$H; "$V/bin/ops-collector" plist --real-fleet > "$SAND/hubcol.plist" && "$V/bin/ops-agent" launchd write --which collector --from "$SAND/hubcol.plist" --plist-dir "$H/Library/LaunchAgents" >/dev/null) && print -r -- none > "$H/.lcstub/net.secondbrain.ops-collector.pid" && print -r -- "$H/Library/LaunchAgents/net.secondbrain.ops-collector.plist" > "$H/.lcstub/net.secondbrain.ops-collector.plist"; verdict "fixture AirHub: collector LaunchAgent written and marked loaded (0.13.8 not started: it would ssh; kickstart starts the installed one)" $?
print -r -- "{\"schema\": \"ops-web-live/1\", \"state_dir\": \"$SDH\", \"actions_fleet\": \"~/.local/share/ops-centre/actions-fleet\", \"actions_real_fleet\": true}" > "$H/.config/ops-centre/ops-web-live.json"
web_up 8090; verdict "fixture AirHub: ops-web 0.14.2 answers on 8090" $?
HUBTOML=$(fsha "$H/.config/ops-centre/collector.toml")
run_block hub-install airhub OPS_TYPED="$P"
(( RC == 0 )) && [[ $(last) == *"PASS on airhub"* && $(ver) == "0.14.3 0.13.9" ]]; verdict "AirHub: install PASS" $?
[[ $(fsha "$H/.config/ops-centre/collector.toml") == $HUBTOML && ! -e $H/.config/ops-centre/collector-local.toml ]] && /usr/bin/grep -q 'kickstart -k gui/.*/net.secondbrain.ops-collector' "$H/.lcstub/calls"; verdict "AirHub: collector.toml untouched, no local-only files, collector restarted on 0.13.9" $?
/usr/bin/grep -q '"this_mac":"airhub"' "$SDH/fleet.json" && /usr/bin/grep -q '"collector":"0.13.9"' "$SDH/fleet.json"; verdict "AirHub: the restarted collector is 0.13.9 and names this Mac" $?
lcdown

reallist > "$SAND/list-after"
/usr/bin/cmp -s "$SAND/list-before" "$SAND/list-after"; verdict "BotMachine's real launchd list is unchanged (the stub was used throughout)" $?
left=$(print -rl -- "${TMPDIR:-/tmp}"/ops-s353-block.*(N) | /usr/bin/grep -c . || true)
(( left == 0 )); verdict "no ops-s353-block staging folder is left in TMPDIR" $?
! answers 8090 && ! answers 8091; verdict "every ops-web the harness started is stopped" $?
print -r -- "outputs: $OUTS"
print -r -- "test-blocks-s35-0.14.3: $pass passed, $fail failed"
(( fail == 0 ))
