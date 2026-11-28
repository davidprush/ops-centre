# Ops Centre S15 0.5.0 - remove-computer key clean-up block (run on BotMachine after the ops-web Remove action is
# APPROVED and done). Hands the key clean-up on the other Macs to SSHush's own "authkeys" approval, which shows its
# own plan and typed phrase. This block edits no key file itself.
# Usage: OPS_MACHINE=<machine> then paste. OPS_DRY_RUN=1 prints the exact command without running it.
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
  print -r -- "== action: remove computer (SSHush authkeys) =="
  M=${OPS_MACHINE:-}
  if [[ ! $M =~ '^[A-Za-z][A-Za-z0-9-]{0,30}$' ]]; then
    print -r -- "STOP: set OPS_MACHINE to the removed machine's name and paste again. Nothing changed."
    exit 2
  fi
  NOTE=$(mktemp "${TMPDIR:-/tmp}/ops-s15-action.XXXXXX")
  print -r -- "SSHush authkeys removal for $M (SSHush asks for its own typed approval)" | tee -a "$NOTE"
  if [[ ${OPS_DRY_RUN:-0} == 1 ]]; then
    print -r -- "DRY-RUN: sshush authkeys remove $M --approve"
    rm -f "$NOTE"
    exit 0
  fi
  if ! command -v sshush >/dev/null 2>&1; then
    print -r -- "STOP: sshush is not on PATH on this Mac; nothing changed."
    rm -f "$NOTE"
    exit 1
  fi
  sshush authkeys remove "$M" --approve
  rm -f "$NOTE"
  print -r -- "Done. $M stays in Ops Centre as removed, with its history kept."
)
