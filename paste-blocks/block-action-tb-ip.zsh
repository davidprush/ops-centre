# Ops Centre S15 0.5.0 - Thunderbolt Bridge address block (run on the Mac whose bridge address changes, after the
# ops-web Change IP action is APPROVED and the new address answered ping + ssh). LAN addresses stay on the router
# (DHCP reservation) - this block only touches the "Thunderbolt Bridge" service. macOS asks for your admin password
# itself (sudo); the block never stores or asks for it. Usage: OPS_TB_ADDRESS=<address> [OPS_TB_MASK=255.255.255.0]
# then paste. OPS_DRY_RUN=1 prints the exact command without running it.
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
  print -r -- "== action: change Thunderbolt Bridge address =="
  ADDR=${OPS_TB_ADDRESS:-}
  MASK=${OPS_TB_MASK:-255.255.255.0}
  if [[ ! $ADDR =~ '^([0-9]{1,3}\.){3}[0-9]{1,3}$' || ! $MASK =~ '^([0-9]{1,3}\.){3}[0-9]{1,3}$' ]]; then
    print -r -- "STOP: set OPS_TB_ADDRESS to the approved address (and OPS_TB_MASK if not /24) and paste again. Nothing changed."
    exit 2
  fi
  if ! /usr/sbin/networksetup -listallnetworkservices 2>/dev/null | /usr/bin/grep -qx 'Thunderbolt Bridge'; then
    print -r -- "STOP: this Mac has no 'Thunderbolt Bridge' network service. Nothing changed."
    exit 2
  fi
  NOTE=$(mktemp "${TMPDIR:-/tmp}/ops-s15-action.XXXXXX")
  print -r -- "Thunderbolt Bridge -> manual (new address and mask set; the old address stays a fallback in Ops Centre for 24 h)" | tee -a "$NOTE"
  if [[ ${OPS_DRY_RUN:-0} == 1 ]]; then
    print -r -- "DRY-RUN: sudo /usr/sbin/networksetup -setmanual \"Thunderbolt Bridge\" <OPS_TB_ADDRESS> <OPS_TB_MASK>"
    rm -f "$NOTE"
    exit 0
  fi
  sudo /usr/sbin/networksetup -setmanual "Thunderbolt Bridge" "$ADDR" "$MASK"
  /usr/sbin/networksetup -getinfo "Thunderbolt Bridge" | /usr/bin/grep -E '^(Manual|Subnet)' | /usr/bin/sed 's/[0-9.]*$/(set)/'
  rm -f "$NOTE"
  print -r -- "Done. Ops Centre keeps the old address as a fallback until the new one has answered for 24 h."
)
