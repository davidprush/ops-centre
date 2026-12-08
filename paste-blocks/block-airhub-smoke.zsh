# Ops Centre S24 0.11.0 - AirHub: smoke. Paste on AirHub.
# Smoke test: forced-command path, one sample, offline local view, LaunchAgent status, ops-web /healthz and the act fleet status. Changes nothing.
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
  print -r -- "== forced-command path (clean zsh, PATH=/usr/bin:/bin:/usr/sbin:/sbin) =="
  fc=$(/usr/bin/env -i HOME="$HOME" PATH=/usr/bin:/bin:/usr/sbin:/sbin /bin/zsh -f -c '"$HOME/.local/bin/ops-agent" --version' 2>&1) || true
  if [[ $fc == 0.10.0 ]]; then
    print -r -- "~/.local/bin/ops-agent resolves in a clean zsh: ops-agent $fc"
  else
    print -r -- "STOP: ~/.local/bin/ops-agent does not run under the forced-command PATH (got: ${fc[1,80]})"
    exit 1
  fi
  "$AGENT" sample --json > "$WORK/sample.json"
  "$VENV/bin/python" -c 'import json,sys; d=json.load(open(sys.argv[1])); print("sample:", d["host"], "| swap", d.get("swap_used_mb"), "MB")' "$WORK/sample.json"
  "$AGENT" health --json > "$WORK/health.json"
  "$VENV/bin/python" -c 'import json,sys; d=json.load(open(sys.argv[1])); a=d.get("apps", d) if isinstance(d, dict) else d; print("health:", len(a), "app(s) checked")' "$WORK/health.json"
  "$AGENT" local-view --html > "$WORK/local.html"
  /usr/bin/grep -q 'OFFLINE' "$WORK/local.html" && print -r -- "offline local view: OK (Ops.app falls back to it)"
  "$AGENT" launchd status --which both ${OPS_LABEL_SUFFIX:+--label-suffix $OPS_LABEL_SUFFIX}
  "$HOME/.local/bin/ops-web" --version
  if /usr/bin/curl -fsS -m 2 http://127.0.0.1:8090/healthz > "$WORK/hz.json" 2>/dev/null; then
    print -r -- "ops-web: answering on 127.0.0.1:8090 ($(/usr/bin/head -c 120 "$WORK/hz.json"))"
  else
    print -r -- "ops-web: not running. Start it (127.0.0.1 only) on the collector's cache with:"
    print -r -- '  ~/.local/bin/ops-web serve --state-dir "$HOME/Library/Application Support/ops-centre/collector"'
  fi
  if [[ -f "$HOME/Library/Application Support/ops-centre/collector/fleet.json" ]]; then
    print -r -- "collector (first sample per Mac):"
    "$HOME/.local/bin/ops-collector" status || true
  else
    print -r -- "collector: no sample yet (it writes one within a minute of loading)"
  fi
  if [[ -d $HOME/.config/ops-centre/fleet-act ]]; then
    "$AGENT" relocate status --fleet "$HOME/.config/ops-centre/fleet-act" --real-fleet
  fi
  print -r -- "smoke: PASS (AirHub)"
)
