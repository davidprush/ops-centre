# Ops Centre S24 0.11.0 - fleet collector drill. Paste on AirHub (the engine Mac).
# Moves ops-collector AirHub -> AlphaPro over ops-act (Thunderbolt first, Wi-Fi fallback) with a typed
# `APPROVE MOVE ops-collector alphapro <sha8>`, then back with its own typed `APPROVE MOVE BACK ops-collector
# airhub <sha8>`. Pre-move backup, 7-day freeze, journals. Needs every per-Mac block (install, launchd, hostmap,
# opsact for alphapro) done first. A wrong phrase changes nothing.
( set -e -o pipefail
  cd ~
  print -r -- "== pre-check: $(hostname -s) $(TZ=America/New_York date '+%Y-%m-%d %H:%M ET') =="
  if /sbin/ifconfig bridge0 2>/dev/null | /usr/bin/grep -q 'status: active'; then
    print -r -- "Thunderbolt Bridge: active (docked)"
  else
    print -r -- "Thunderbolt Bridge: not active (not docked)"
    if [[ 1 == 1 && ${OPS_UNDOCKED_OK:-0} != 1 ]]; then
      print -r -- "STOP: this Mac is not docked. Dock it (Thunderbolt Bridge active), or paste again with OPS_UNDOCKED_OK=1 to go over Wi-Fi. Nothing changed."
      exit 2
    fi
  fi
  OLLAMA=${OPS_OLLAMA_URL:-http://127.0.0.1:11434}
  if /usr/bin/curl -fsS -m 2 "$OLLAMA/api/version" >/dev/null 2>&1; then
    print -r -- "Ollama: answering on ${OLLAMA#http://}"
  else
    print -r -- "Ollama: not answering (fine for this step)"
  fi
  SWAP_MB=$(/usr/sbin/sysctl -n vm.swapusage | /usr/bin/awk '{v = $6; sub("M", "", v); printf "%d", v}')
  print -r -- "swap: $(/usr/sbin/sysctl -n vm.swapusage)"
  if (( SWAP_MB >= ${OPS_SWAP_STOP_MB:-1024} )); then
    print -r -- "STOP: swap in use is ${SWAP_MB} MB (1024 MB or more). Close something heavy, then paste again. Nothing changed."
    exit 2
  elif (( SWAP_MB >= ${OPS_SWAP_WARN_MB:-512} )); then
    print -r -- "WARNING: swap in use is ${SWAP_MB} MB (512 MB or more); continuing."
  fi
  MAC=airhub
  if [[ ${OPS_MAC_CHECK:-1} == 1 ]]; then
    here=${(L)$(/usr/sbin/scutil --get LocalHostName 2>/dev/null || hostname -s)}
    if [[ $here != ${MAC}* ]]; then
      print -r -- "STOP: this block is for AirHub but this Mac is '$here'. Nothing changed."
      exit 2
    fi
  fi
  VENV=$HOME/.local/share/ops-centre/venv-s24
  AGENT=$HOME/.local/bin/ops-agent
  WORK=$(mktemp -d "${TMPDIR:-/tmp}/ops-s24-ops-block.XXXXXX")
  trap '/bin/rm -rf "$WORK"' EXIT
  [[ -x $AGENT ]] || { print -r -- "STOP: ~/.local/bin/ops-agent is missing; paste block-airhub-install.zsh first."; exit 1; }
  F=${OPS_FLEET:-$HOME/.config/ops-centre/fleet-act}
  [[ -f $F/fleet.json ]] || { print -r -- "STOP: no act fleet at ~/.config/ops-centre/fleet-act; paste block-airhub-hostmap.zsh first."; exit 1; }
  ask() {  # ask <phrase>: prints it, reads the typed answer (OPS_DRILL_YES=1 types it for you)
    print -r -- "Type exactly to approve:  $1"
    if [[ ${OPS_DRILL_YES:-0} == 1 ]]; then typed=$1; else read -r typed; fi
  }
  print -r -- "== plan: ops-collector airhub -> alphapro =="
  "$AGENT" relocate plan --fleet "$F" --real-fleet --role ops-collector --target alphapro > "$WORK/plan.json"
  pj() { "$VENV/bin/python" -c 'import json,sys; p=json.load(open(sys.argv[1])); print(p[sys.argv[2]] if sys.argv[2] != "sha8" else p["sha256"][:8])' "$WORK/plan.json" "$1"; }
  sha=$(pj sha8); phrase=$(pj approval_phrase); ok=$(pj ok)
  if [[ $ok != True ]]; then
    "$VENV/bin/python" -c 'import json,sys; [print("check failed:", c["id"], c.get("detail", "")) for c in json.load(open(sys.argv[1]))["checks"] if not c["ok"]]' "$WORK/plan.json"
    print -r -- "STOP: the plan has failing checks; nothing moved."
    exit 1
  fi
  ask "$phrase"
  rc=0; "$AGENT" relocate run --fleet "$F" --real-fleet --plan "$sha" --approve "$typed" > "$WORK/forward.json" || rc=$?
  if (( rc == 3 )); then print -r -- "refused: approval phrase does not match; nothing moved."; exit 3; fi
  "$VENV/bin/python" -c 'import json,sys; r=json.load(open(sys.argv[1])); print("forward airhub -> alphapro:", r["status"], "| downtime", r.get("downtime_s"), "s | frozen until", r.get("frozen_until"))' "$WORK/forward.json"
  (( rc == 0 )) || { print -r -- "The move did not finish (see the status above; the engine rolled back or left the source running)."; exit 1; }
  print -r -- "== move back alphapro -> airhub (its own typed approval) =="
  # asking without a phrase is refused (and journaled as such); the refusal names the exact phrase to type
  mb=$("$AGENT" relocate move-back --fleet "$F" --real-fleet --role ops-collector 2>&1 || true)
  phrase2=${mb##*type exactly }
  phrase2=${phrase2%%$'\n'*}
  [[ $phrase2 == "APPROVE MOVE BACK ops-collector airhub "* ]] || { print -r -- "STOP: $mb"; exit 1; }
  ask "$phrase2"
  rc=0; "$AGENT" relocate move-back --fleet "$F" --real-fleet --role ops-collector --approve "$typed" > "$WORK/back.json" || rc=$?
  if (( rc == 3 )); then print -r -- "refused: the move-back phrase does not match; the collector stays on AlphaPro (frozen copy kept on AirHub)."; exit 3; fi
  "$VENV/bin/python" -c 'import json,sys; r=json.load(open(sys.argv[1])); print("move back alphapro -> airhub:", r["status"])' "$WORK/back.json"
  (( rc == 0 ))
  print -r -- "fleet-drill: PASS (collector back on AirHub)"
)
