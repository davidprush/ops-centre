# Ops Centre S24 0.11.0 - AirHub: hostmap. Paste on AirHub.
# Host map (David-local only): writes templates with <PLACEHOLDERS> on the first paste and stops; after you fill them
# from your network notes, validates ~/.config/ops-centre/hostmap.json and real-fleet.toml, and builds the act-gated fleet folder ~/.config/ops-centre/fleet-act.
# No address is printed, copied or sent anywhere.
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
  [[ -x $AGENT ]] || { print -r -- "STOP: ~/.local/bin/ops-agent is missing; paste the install block first."; exit 1; }
  C=$HOME/.config/ops-centre
  mkdir -p "$C"
  T=$WORK/templates
  mkdir -p "$T"
  cat > "$T/hostmap.json.template" <<'TPLEOF'
{
 "schema": "ops-hostmap/1",
 "machines": [
  {"name": "airhub", "display_name": "AirHub", "model": null, "lan_address": "<AIRHUB_WIFI_NAME>", "local_name": null, "thunderbolt_address": "<AIRHUB_TB_ADDRESS>", "link": "unknown", "ssh_alias": "airhub", "status": "active"},
  {"name": "alphapro", "display_name": "AlphaPro", "model": null, "lan_address": "<ALPHAPRO_WIFI_NAME>", "local_name": null, "thunderbolt_address": "<ALPHAPRO_TB_ADDRESS>", "link": "unknown", "ssh_alias": "alphapro", "status": "active"},
  {"name": "airclient", "display_name": "AirClient", "model": null, "lan_address": "<AIRCLIENT_WIFI_NAME>", "local_name": null, "thunderbolt_address": null, "link": "unknown", "ssh_alias": "airclient", "status": "active"},
  {"name": "botmachine", "display_name": "BotMachine", "model": null, "lan_address": null, "local_name": null, "thunderbolt_address": null, "link": "unknown", "ssh_alias": "botmachine", "status": "active"},
  {"name": "mediaserver", "display_name": "MediaServer", "model": null, "lan_address": null, "local_name": null, "thunderbolt_address": null, "link": "unknown", "ssh_alias": "mediaserver", "status": "observe-only"}
 ]
}
TPLEOF
  cat > "$T/real-fleet.toml.template" <<'TPLEOF'
schema = "ops-real-fleet/1"
this = "airhub"
known_hosts = "~/.ssh/known_hosts"
act_identity = "<PATH_TO_THE_OPS_ACT_PRIVATE_KEY_FILE>"
read_identity = "<PATH_TO_THE_OPS_READ_PRIVATE_KEY_FILE>"
no_thunderbolt = [["airclient", "airhub"]]

[hosts.airhub]
user = "<AIRHUB_USER>"
home = "<AIRHUB_HOME>"

[hosts.alphapro]
user = "<ALPHAPRO_USER>"
home = "<ALPHAPRO_HOME>"
thunderbolt = "<ALPHAPRO_TB_ADDRESS>"
wifi = "<ALPHAPRO_WIFI_NAME>"

[hosts.airclient]
user = "<AIRCLIENT_USER>"
home = "<AIRCLIENT_HOME>"
wifi = "<AIRCLIENT_WIFI_NAME>"
TPLEOF
  need=0
  for f in hostmap.json real-fleet.toml; do
    if [[ ! -f $C/$f ]]; then
      /bin/cp "$T/$f.template" "$C/$f"
      chmod 600 "$C/$f"
      print -r -- "wrote the template ~/.config/ops-centre/$f (mode 600, David-local, never copied anywhere)"
      need=1
    fi
  done
  if /usr/bin/grep -q '<[A-Z_]*>' "$C/hostmap.json" "$C/real-fleet.toml"; then
    print -r -- "STOP: fill the <PLACEHOLDERS> in ~/.config/ops-centre/hostmap.json and real-fleet.toml from your network notes"
    print -r -- "(Thunderbolt addresses and Wi-Fi names stay in these files only), then paste this block again."
    exit 2
  fi
  chmod 600 "$C/hostmap.json"
  "$VENV/bin/python" - "$C/hostmap.json" <<'PYEOF'
import sys
from ops_core.hostmap import load_hostmap
d = load_hostmap(sys.argv[1], missing="empty")
if not d["machines"]:
    sys.exit("STOP: hostmap.json has no machines")
n = sum(1 for m in d["machines"] for k in ("lan_address", "thunderbolt_address") if m.get(k))
print(f"hostmap.json: valid ops-hostmap/1, {len(d['machines'])} machines, {n} endpoints (values not printed)")
PYEOF
  chmod 600 "$C/real-fleet.toml"
  rm -rf "$WORK/check-fleet"
  "$AGENT" relocate real-fleet-init --config "$C/real-fleet.toml" --out "$WORK/check-fleet"
  if [[ ! -d $C/fleet-act ]]; then
    "$AGENT" relocate real-fleet-init --config "$C/real-fleet.toml" --out "$C/fleet-act"
  else
    print -r -- "~/.config/ops-centre/fleet-act already exists (kept); remove it and paste again to rebuild it"
  fi
  print -r -- "Done. Host map checked (addresses not printed)."
)
