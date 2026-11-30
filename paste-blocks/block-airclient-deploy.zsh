# Ops Centre S24 0.11.0 - AirClient: deploy. Paste on AirClient.
# Deploy on this Mac (you run it yourself): dry run first, always. OPS_DEPLOY_KIND = brew-make | brew-install (default)
# | brew-cleanup | settings | themes; OPS_PROFILE picks a profile from ~/.config/ops-centre/deploy/profiles (examples
# are written there on the first paste). The first paste prints the inventory and the dry-run plan and changes nothing;
# OPS_TYPED='<phrase>' (settings: plus OPS_ACK=<every item id>) applies exactly that saved plan, live, with an undo
# record. OPS_DEPLOY_UNDO=1 dry-runs the Undo, then applies it with its own phrase. Cleanup is always its own plan.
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
  MAC=airclient
  if [[ ${OPS_MAC_CHECK:-1} == 1 ]]; then
    here=${(L)$(/usr/sbin/scutil --get LocalHostName 2>/dev/null || hostname -s)}
    if [[ $here != ${MAC}* ]]; then
      print -r -- "STOP: this block is for AirClient but this Mac is '$here'. Nothing changed."
      exit 2
    fi
  fi
  VENV=$HOME/.local/share/ops-centre/venv-s24
  AGENT=$HOME/.local/bin/ops-agent
  WORK=$(mktemp -d "${TMPDIR:-/tmp}/ops-s24-ops-block.XXXXXX")
  trap '/bin/rm -rf "$WORK"' EXIT
  [[ -x $AGENT ]] || { print -r -- "STOP: ~/.local/bin/ops-agent is missing; paste block-airclient-install.zsh first. Nothing changed."; exit 1; }
  ver=$("$AGENT" --version 2>/dev/null || true)
  if [[ $ver != 0.10.0 ]]; then
    print -r -- "STOP: Deploy needs ops-agent 0.10.0 (found: ${ver:-none}); paste block-airclient-install.zsh first. Nothing changed."
    exit 1
  fi
  D=$HOME/.config/ops-centre/deploy
  mkdir -p "$D/profiles" "$D/plans"
  chmod 700 "$D" "$D/plans"
  "$VENV/bin/python" - "$D/profiles" <<'PYEOF'
import shutil, sys
from importlib.resources import files
from pathlib import Path
dst = Path(sys.argv[1])
for src in sorted(files("ops_core").joinpath("data", "deploy-profiles").iterdir(), key=lambda p: p.name):
    if not (dst / src.name).exists():
        (dst / src.name).write_bytes(src.read_bytes())
        print(f"profile: wrote the example ~/.config/ops-centre/deploy/profiles/{src.name} (edit it to taste)")
PYEOF
  KIND=${OPS_DEPLOY_KIND:-brew-install}
  case $KIND in
    brew-make|brew-install|brew-cleanup|settings|themes) ;;
    *) print -r -- "STOP: OPS_DEPLOY_KIND must be brew-make, brew-install, brew-cleanup, settings or themes. Nothing changed."; exit 2 ;;
  esac
  tools=()
  if [[ -n ${OPS_BREW:-} ]]; then tools+=(--brew "$OPS_BREW"); fi
  if [[ -n ${OPS_DEFAULTS:-} ]]; then tools+=(--defaults "$OPS_DEFAULTS"); fi
  if [[ -n ${OPS_KILLALL:-} ]]; then tools+=(--killall "$OPS_KILLALL"); fi
  prof=()
  if [[ -n ${OPS_PROFILE:-} ]]; then prof=(--profile "$OPS_PROFILE"); fi
  print -r -- "== inventory (read-only) =="
  "$AGENT" deploy inventory --local --host "$MAC" "${tools[@]}" --out "$D/inventory-$MAC.json"
  "$VENV/bin/python" -c 'import json,sys; h=json.load(open(sys.argv[1]))["hosts"][sys.argv[2]]; b=h["brew"]; print("inventory:", len(b["formulae"]), "formulae,", len(b["casks"]), "casks | settings read:", len(h["settings"]), "| theme files:", len(h["themes"].get("files") or {}))' "$D/inventory-$MAC.json" "$MAC"
  if [[ ${OPS_DEPLOY_UNDO:-0} == 1 ]]; then
    SAVED=$D/plans/undo-$KIND.json
    [[ -f $D/plans/$KIND.json ]] || { print -r -- "STOP: no applied $KIND plan to undo here. Nothing changed."; exit 1; }
    print -r -- "== dry run: Undo of the last applied $KIND plan =="
    "$AGENT" deploy undo-plan --local --host "$MAC" "${tools[@]}" --plan "$D/plans/$KIND.json" --out "$WORK/plan.json"
  else
    SAVED=$D/plans/$KIND.json
    print -r -- "== dry run: $KIND =="
    rc=0
    "$AGENT" deploy plan --local --host "$MAC" --kind "$KIND" "${prof[@]}" "${tools[@]}" --out "$WORK/plan.json" > "$WORK/plan.txt" 2>&1 || rc=$?
    /bin/cat "$WORK/plan.txt"
    if (( rc != 0 )); then
      if /usr/bin/grep -q 'nothing to do' "$WORK/plan.txt"; then
        print -r -- "Nothing to do: this Mac already matches ($KIND). Nothing changed."
        exit 0
      fi
      exit $rc
    fi
  fi
  if [[ -z ${OPS_TYPED:-} ]]; then
    /bin/cp "$WORK/plan.json" "$SAVED.new"
    chmod 600 "$SAVED.new"
    /bin/mv "$SAVED.new" "$SAVED"
    print -r -- "Dry run only; nothing changed. To apply exactly this plan, paste the block again with OPS_TYPED='<the phrase above>'"
    if [[ $KIND == settings ]]; then
      print -r -- "Settings also need every item acknowledged, one by one: OPS_ACK=<id>,<id>,... (each id listed above)"
    fi
    exit 0
  fi
  [[ -f $SAVED ]] || { print -r -- "STOP: paste once without OPS_TYPED first (dry run). Nothing changed."; exit 1; }
  "$VENV/bin/python" - "$SAVED" "$WORK/plan.json" <<'PYEOF'
import json, sys
key = lambda p: [(i["id"], json.dumps(i.get("new"), sort_keys=True)) for i in json.load(open(p))["items"]]
if key(sys.argv[1]) != key(sys.argv[2]):
    sys.exit("STOP: this Mac changed since your dry run (the plan items differ). Paste again without OPS_TYPED. Nothing changed.")
print("dry run matches the saved plan: applying the saved plan")
PYEOF
  print -r -- "== apply (your typed phrase) =="
  rc=0
  "$AGENT" deploy apply --local --host "$MAC" "${tools[@]}" --plan "$SAVED" || rc=$?
  if (( rc == 3 )); then print -r -- "refused: nothing was changed."; exit 3; fi
  (( rc == 0 ))
  if [[ ${OPS_DEPLOY_UNDO:-0} == 1 ]]; then
    /bin/rm -f "$SAVED"
    print -r -- "Done. Undo applied; every value from before the $KIND plan is back."
  else
    print -r -- "Done. To undo it: paste again with OPS_DEPLOY_UNDO=1 OPS_DEPLOY_KIND=$KIND (dry run first, then its own phrase)."
  fi
)
