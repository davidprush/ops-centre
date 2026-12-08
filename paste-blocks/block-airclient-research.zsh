# Ops Centre S24 0.11.0 - AirClient: research. Paste on AirClient.
# Research on this Mac (you run it yourself): preview first, always. OPS_QUESTION='<question>' is required.
# OPS_RESEARCH_KIND=local (default): the Wikipedia Library through the Second Brain CLI plus NuzeHub feed items, a local
# model on this Mac's loopback Ollama (LM Studio only as the silent fallback), keep_alive 0, and a cited Markdown note in
# the Second Brain vault ($SB_VAULT or the Second Brain config). Nothing leaves the Macs. Paste again with
# OPS_TYPED='CONFIRM LOCAL RESEARCH <sha8>' to run exactly the previewed plan.
# OPS_RESEARCH_KIND=online: a Grok Bot request (question + attached file names, OPS_ATTACH=a.pdf,b.md, 25 MB each) in
# the drop box's to-bots/research/, refused when the cap says no new stages / hard stop or usage is at or above 44%;
# then the research webhook (key from the Keychain, never printed; OPS_WAKE=0 skips it). Paste again with
# OPS_TYPED='APPROVE ONLINE RESEARCH <sha8>'. A wrong or missing phrase writes nothing.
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
    print -r -- "STOP: Research needs ops-agent 0.10.0 (found: ${ver:-none}); paste block-airclient-install.zsh first. Nothing changed."
    exit 1
  fi
  KIND=${OPS_RESEARCH_KIND:-local}
  case $KIND in
    local|online) ;;
    *) print -r -- "STOP: OPS_RESEARCH_KIND must be local or online. Nothing changed."; exit 2 ;;
  esac
  Q=${OPS_QUESTION:-}
  if [[ -z $Q ]]; then
    print -r -- "STOP: set OPS_QUESTION='<your question>' and paste again. Nothing changed."
    exit 2
  fi
  opt=()
  if [[ $KIND == local ]]; then
    if [[ -n ${OPS_OLLAMA_URL:-} ]]; then opt+=(--ollama-url "$OPS_OLLAMA_URL"); fi
    if [[ -n ${OPS_LMSTUDIO_URL:-} ]]; then opt+=(--lmstudio-url "$OPS_LMSTUDIO_URL"); fi
    if [[ -n ${OPS_MODEL:-} ]]; then opt+=(--model "$OPS_MODEL"); fi
    if [[ -n ${OPS_BRAIN:-} ]]; then opt+=(--brain "$OPS_BRAIN"); fi
    if [[ -n ${OPS_FEEDS:-} ]]; then opt+=(--feeds "$OPS_FEEDS"); fi
    if [[ -n ${OPS_VAULT:-} ]]; then opt+=(--vault "$OPS_VAULT"); fi
    print -r -- "== local research: preview (sources offline, model on this Mac's loopback, nothing leaves the Macs) =="
  else
    if [[ -n ${OPS_EXCHANGE_ROOT:-} ]]; then opt+=(--exchange-root "$OPS_EXCHANGE_ROOT"); fi
    if [[ -n ${OPS_KEYCHAIN_SERVICE:-} ]]; then opt+=(--keychain-service "$OPS_KEYCHAIN_SERVICE"); fi
    if [[ ${OPS_WAKE:-1} == 0 ]]; then opt+=(--no-wake); fi
    for a in ${(s:,:)${OPS_ATTACH:-}}; do opt+=(--attach "$a"); done
    print -r -- "== online research: preview (weekly usage and cap from grokbot-status.json; a request file, then the wake) =="
  fi
  rc=0
  OPS_TYPED="${OPS_TYPED:-}" "$AGENT" research "$KIND" --question "$Q" "${opt[@]}" > "$WORK/out.txt" 2>&1 || rc=$?
  /bin/cat "$WORK/out.txt"
  if (( rc == 3 )); then print -r -- "Refused: nothing was written."; exit 3; fi
  (( rc == 0 ))
  if [[ -z ${OPS_TYPED:-} ]]; then
    print -r -- "Preview only; nothing was written."
  else
    print -r -- "Done ($(TZ=America/New_York date '+%b %-d, %Y, %-I:%M %p ET'))."
  fi
)
