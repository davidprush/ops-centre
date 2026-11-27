# Ops Centre S13 0.3.0 - disable block (any Mac). Boots out and removes only net.secondbrain.ops-web, the venv-s13 folder,
# the ~/.local/bin/ops-web link and ~/Applications/Ops.app (only if it is our net.secondbrain.ops-app bundle).
# Leaves the collector cache, the S3 agent/collector and every other app alone.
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
    print -r -- "Ollama: not answering (fine: the Models card shows it as down)"
  fi
  print -r -- "swap: $(/usr/sbin/sysctl -n vm.swapusage)"
  print -r -- "== remove =="
  NOTE=$(mktemp "${TMPDIR:-/tmp}/ops-s13-disable.XXXXXX")
  label=net.secondbrain.ops-web
  if /bin/launchctl print "gui/$(id -u)/$label" >/dev/null 2>&1; then
    /bin/launchctl bootout "gui/$(id -u)/$label"
    print -r -- "booted out $label" | tee -a "$NOTE"
  fi
  rm -f "$HOME/Library/LaunchAgents/$label.plist"
  if [[ -L $HOME/.local/bin/ops-web ]]; then rm -f "$HOME/.local/bin/ops-web"; print -r -- "removed ~/.local/bin/ops-web" | tee -a "$NOTE"; fi
  rm -rf "$HOME/.local/share/ops-centre/venv-s13"
  print -r -- "removed ~/.local/share/ops-centre/venv-s13" | tee -a "$NOTE"
  APP=$HOME/Applications/Ops.app
  if [[ -d $APP ]] && [[ $(/usr/bin/defaults read "$APP/Contents/Info" CFBundleIdentifier 2>/dev/null) == net.secondbrain.ops-app ]]; then
    rm -rf "$APP"
    print -r -- "removed ~/Applications/Ops.app" | tee -a "$NOTE"
  fi
  rm -f "$NOTE"
  print -r -- "Done. ops-web and Ops.app are removed; the collector cache and other Ops Centre parts are untouched."
)
