# Ops Centre S24 0.11.0 - BotMachine: grokexchange. Paste on BotMachine.
# Optional, David runs it on BotMachine: creates the GrokExchange drop box (/Users/Shared/GrokExchange, or
# OPS_EXCHANGE_ROOT) with to-bots/, from-bots/ and their research/ folders: the root 0700 (this account only), the
# folders 0750. Writes ~/.config/ops-centre/grokbot.json (0600) pointing the Grok Bot window at it, unless it exists.
# The status file grokbot-status.json is Brainstorm's to write. OPS_SET_WAKE_KEY=1 stores the routine webhook key in
# the Keychain from a hidden prompt (never printed); without it the key step is skipped. Safe to paste again.
( set -e -o pipefail
  cd ~
  print -r -- "== pre-check: $(hostname -s) $(TZ=America/New_York date '+%Y-%m-%d %H:%M ET') =="
  if /sbin/ifconfig bridge0 2>/dev/null | /usr/bin/grep -q 'status: active'; then
    print -r -- "Thunderbolt Bridge: active (docked)"
  else
    print -r -- "Thunderbolt Bridge: not active (not docked)"
    if [[ 0 == 1 && ${OPS_UNDOCKED_OK:-0} != 1 ]]; then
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
  MAC=botmachine
  if [[ ${OPS_MAC_CHECK:-1} == 1 ]]; then
    here=${(L)$(/usr/sbin/scutil --get LocalHostName 2>/dev/null || hostname -s)}
    if [[ $here != ${MAC}* ]]; then
      print -r -- "STOP: this block is for BotMachine but this Mac is '$here'. Nothing changed."
      exit 2
    fi
  fi
  VENV=$HOME/.local/share/ops-centre/venv-s24
  AGENT=$HOME/.local/bin/ops-agent
  WORK=$(mktemp -d "${TMPDIR:-/tmp}/ops-s24-ops-block.XXXXXX")
  trap '/bin/rm -rf "$WORK"' EXIT
  ROOT=${OPS_EXCHANGE_ROOT:-/Users/Shared/GrokExchange}
  CFG=$HOME/.config/ops-centre/grokbot.json
  print -r -- "== GrokExchange drop box: $ROOT =="
  for d in "$ROOT" "$ROOT/to-bots" "$ROOT/to-bots/research" "$ROOT/from-bots" "$ROOT/from-bots/research"; do
    if [[ -d $d ]]; then print -r -- "kept: ${d#$ROOT}/"; else /bin/mkdir -p "$d"; print -r -- "made: ${d#$ROOT}/"; fi
  done
  /bin/chmod 700 "$ROOT"
  /bin/chmod 750 "$ROOT/to-bots" "$ROOT/to-bots/research" "$ROOT/from-bots" "$ROOT/from-bots/research"
  print -r -- "modes: root $(/usr/bin/stat -f %Lp "$ROOT") (this account only; nobody else can enter), folders $(/usr/bin/stat -f %Lp "$ROOT/to-bots")"
  print -r -- "status file: $ROOT/grokbot-status.json (Brainstorm's routine publishes it through the BotMachine bridge)"
  if [[ -f $ROOT/grokbot-status.json ]]; then
    print -r -- "status file: present"
  else
    print -r -- "status file: not written yet (the Grok Bot window shows unavailable until it is)"
  fi
  if [[ -f $CFG ]]; then
    print -r -- "Grok Bot window config: kept ($CFG)"
  else
    /bin/mkdir -p "${CFG:h}"
    ( umask 077; print -r -- "{\"exchange_root\": \"$ROOT\"}" > "$CFG" )
    print -r -- "Grok Bot window config: written 0600 ($CFG)"
  fi
  if [[ ${OPS_SET_WAKE_KEY:-0} == 1 ]]; then
    print -r -- "Paste the routine webhook key at the prompt; it is not echoed and never printed."
    /usr/bin/security add-generic-password -U -a "$USER" -s ops-centre-grokbot-webhook -w
    print -r -- "wake key: stored in the Keychain (service ops-centre-grokbot-webhook)"
  else
    print -r -- "wake key: skipped (paste again with OPS_SET_WAKE_KEY=1 to store it in the Keychain; it is never printed)"
  fi
  print -r -- "Start ops-web with the window: ~/.local/bin/ops-web serve <your usual flags> --grokbot-config $CFG"
  print -r -- "Done ($(TZ=America/New_York date '+%b %-d, %Y, %-I:%M %p ET'))."
)
