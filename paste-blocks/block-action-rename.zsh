# Ops Centre S15 0.5.0 - rename block (run on the Mac being renamed, after the ops-web Rename action is APPROVED).
# Sets the macOS ComputerName, LocalHostName and HostName with scutil. macOS asks for your admin password itself
# (sudo); this block never stores or asks for it. The old name stays an alias in the Ops Centre host map for 7 days.
# Usage: OPS_NEW_NAME=<NewName> then paste. OPS_DRY_RUN=1 prints the exact command without running it.
( set -e -o pipefail
  cd ~
  print -r -- "== pre-check: $(hostname -s) $(TZ=America/New_York date '+%Y-%m-%d %H:%M ET') =="
  if /sbin/ifconfig bridge0 2>/dev/null | /usr/bin/grep -q 'status: active'; then
    print -r -- "Thunderbolt Bridge: active (docked)"
  else
    print -r -- "Thunderbolt Bridge: not active (not docked)"
  fi
  if /usr/bin/curl -fsS -m 2 http://127.0.0.1:11434/api/version >/dev/null 2>&1; then
    print -r -- "Ollama: answering on 127.0.0.1:11434"
  else
    print -r -- "Ollama: not answering (fine for this step)"
  fi
  print -r -- "swap: $(/usr/sbin/sysctl -n vm.swapusage)"
  print -r -- "== action: rename =="
  NEW=${OPS_NEW_NAME:-}
  if [[ ! $NEW =~ '^[A-Za-z][A-Za-z0-9-]{0,30}$' ]]; then
    print -r -- "STOP: set OPS_NEW_NAME to the approved name (letters, digits, '-', max 31) and paste again. Nothing changed."
    exit 2
  fi
  NOTE=$(mktemp "${TMPDIR:-/tmp}/ops-s15-action.XXXXXX")
  LOCAL=${NEW:l}
  print -r -- "now: $(/usr/sbin/scutil --get ComputerName 2>/dev/null || print '?') -> $NEW (Bonjour $LOCAL.local)" | tee -a "$NOTE"
  if [[ ${OPS_DRY_RUN:-0} == 1 ]]; then
    print -r -- "DRY-RUN: sudo /usr/sbin/scutil --set ComputerName $NEW && sudo /usr/sbin/scutil --set LocalHostName $LOCAL && sudo /usr/sbin/scutil --set HostName $LOCAL".local
    rm -f "$NOTE"
    exit 0
  fi
  sudo /usr/sbin/scutil --set ComputerName "$NEW"
  sudo /usr/sbin/scutil --set LocalHostName "$LOCAL"
  sudo /usr/sbin/scutil --set HostName "$LOCAL".local
  print -r -- "ComputerName: $(/usr/sbin/scutil --get ComputerName)  LocalHostName: $(/usr/sbin/scutil --get LocalHostName)"
  rm -f "$NOTE"
  print -r -- "Done. Ops Centre picks up the new name on the next sample; the old name stays an alias for 7 days."
)
