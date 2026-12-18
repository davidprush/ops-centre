# Ops Centre S3 0.1.2 - disable block (optional; structural only - never run by the builder).
# Boots out and removes only the net.secondbrain.ops-agent and net.secondbrain.ops-collector LaunchAgents, the venv-s3 folder and the three links.
# Configs under ~/.config/ops-centre and the collector cache are kept.
( set -e -o pipefail
  cd ~
  print -r -- "== pre-check: $(hostname -s) $(TZ=America/New_York date '+%Y-%m-%d %H:%M ET') =="
  if /sbin/ifconfig bridge0 2>/dev/null | /usr/bin/grep -q 'status: active'; then
    print -r -- "Thunderbolt Bridge: active (docked)"
  else
    print -r -- "Thunderbolt Bridge: not active (not docked; fine for this install)"
  fi
  if /usr/bin/curl -fsS -m 2 http://127.0.0.1:11434/api/version >/dev/null 2>&1; then
    print -r -- "Ollama: answering on 127.0.0.1:11434"
  else
    print -r -- "Ollama: not answering (fine: the agent reports it and carries on)"
  fi
  print -r -- "swap: $(/usr/sbin/sysctl -n vm.swapusage)"
  print -r -- "== disable =="
  STAGE=$(mktemp -d "${TMPDIR:-/tmp}/ops-s3-disable.XXXXXX")
  for label in net.secondbrain.ops-agent net.secondbrain.ops-collector; do
    /bin/launchctl bootout "gui/$(id -u)/$label" 2>/dev/null || true
    if [[ -f $HOME/Library/LaunchAgents/$label.plist ]]; then
      rm -f "$HOME/Library/LaunchAgents/$label.plist"
      print -r -- "removed LaunchAgent $label" >> "$STAGE/removed.txt"
    fi
  done
  if [[ -d $HOME/.local/share/ops-centre/venv-s3 ]]; then
    rm -rf "$HOME/.local/share/ops-centre/venv-s3"
    print -r -- "removed ~/.local/share/ops-centre/venv-s3" >> "$STAGE/removed.txt"
  fi
  for t in ops ops-agent ops-collector; do
    if [[ -L $HOME/.local/bin/$t ]]; then rm -f "$HOME/.local/bin/$t"; print -r -- "removed ~/.local/bin/$t" >> "$STAGE/removed.txt"; fi
  done
  if [[ -f $STAGE/removed.txt ]]; then /bin/cat "$STAGE/removed.txt"; else print -r -- "nothing to remove"; fi
  rm -rf "$STAGE"
  print -r -- "Done."
)
