#!/bin/zsh
# A scratch, user-level sshd on 127.0.0.1 for the over-ssh colour check. Usage:
#   sshd-scratch.zsh start <dir> <port>   (writes <dir>/ssh_config with host alias ops-s3-local)
#   sshd-scratch.zsh stop <dir>           (stops it and removes <dir>)
# No AcceptEnv: like a stock sshd, only TERM reaches the remote side (COLORTERM is not forwarded).
set -e -o pipefail
cmd=$1 dir=$2 port=${3:-22022}
case $cmd in
  start)
    mkdir -p "$dir" && chmod 700 "$dir"
    /usr/bin/ssh-keygen -q -t ed25519 -N '' -C ops-s3-scratch-host -f "$dir/host_ed25519"
    /usr/bin/ssh-keygen -q -t ed25519 -N '' -C ops-s3-scratch-client -f "$dir/client_ed25519"
    cp "$dir/client_ed25519.pub" "$dir/authorized_keys"
    me=$(id -un)
    cat > "$dir/sshd_config" <<CFG
ListenAddress 127.0.0.1
Port $port
HostKey $dir/host_ed25519
AuthorizedKeysFile $dir/authorized_keys
PidFile $dir/sshd.pid
UsePAM no
StrictModes no
PasswordAuthentication no
KbdInteractiveAuthentication no
PubkeyAuthentication yes
AllowUsers $me
PermitUserEnvironment no
CFG
    cat > "$dir/ssh_config" <<CFG
Host ops-s3-local
  HostName 127.0.0.1
  Port $port
  User $me
  IdentityFile $dir/client_ed25519
  IdentitiesOnly yes
  StrictHostKeyChecking no
  UserKnownHostsFile $dir/known_hosts
  LogLevel ERROR
CFG
    /usr/sbin/sshd -f "$dir/sshd_config" -E "$dir/sshd.log"
    for i in {1..40}; do [[ -s "$dir/sshd.pid" ]] && break; sleep 0.25; done
    /usr/bin/ssh -F "$dir/ssh_config" -o BatchMode=yes ops-s3-local 'print -r -- "scratch sshd ok: COLORTERM=${COLORTERM-<unset>}"'
    ;;
  stop)
    if [[ -s "$dir/sshd.pid" ]]; then kill "$(cat "$dir/sshd.pid")" 2>/dev/null || true; fi
    sleep 0.5
    rm -rf "$dir"
    print -r -- "scratch sshd stopped; $dir removed"
    ;;
  *) print -r -- "usage: sshd-scratch.zsh start|stop <dir> [port]"; exit 2 ;;
esac
