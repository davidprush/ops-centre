# Ops Centre interfaces

## ops-peers/1 — Ops's own peer list (Stage F5)

Ops's install block reads this file. It replaces the block's old reads of SSHush's folders
(~/.local/share/sshush/keys/ops-read/*.pub, ssh_config.d/sshush.conf) and the key list that used to be
written into the script. SSHush 1.1.11 stays frozen. Ops reads SSHush only through its documented CLI.

Producer: BotMachine, using tools/gen-peers.py --hostmap <ops-hostmap/1> --keys <collected ops-read public keys> --out peers.toml.
That command writes peers.toml and peers.toml.sha256.
Consumer: the Ops install block, which uses tools/validate-peers.py or the same checks embedded in the block.
Library: ops_core.peers (stdlib only): loads, validate, dumps, fingerprint, stale_reasons.

    schema = "ops-peers/1"
    generated_at = "2026-12-16T22:00:00Z"   # ISO 8601 UTC, seconds, Z suffix
    source_host = "botmachine"

    [[peer]]
    name = "airhub"                          # one of the five ops-hostmap/1 hosts, each at most once
    host = "<host name>"                     # a host name, never an IP address
    user = "david"
    port = 22
    ssh_key_type = "ssh-ed25519"
    public_key = "<base64 blob>"             # public half only
    fingerprint_sha256 = "SHA256:<43 chars>" # must equal the OpenSSH fingerprint of public_key

Rules:
- An enrolled peer has exactly these keys, plus optionally `tb_host` and `enrolled`. Unknown keys at the top or in a peer make the file malformed.
- `tb_host` (optional): the peer's Thunderbolt link-local address, 169.254.x.x. The install block writes it as the peer's `thunderbolt` address in real-fleet-local.toml.
- `enrolled` (optional, default true): a boolean. A host with no collected ops-read key is listed with `enrolled = false` and only name, host, user and port (no key fields); the generator prints why. Today that is BotMachine and MediaServer, so the list keeps all five ops-hostmap/1 hosts. The install block prints "<name>: not enrolled in peers.toml, skipped" for them and does not poll them or add their keys.
- Since 2026-12-16 (real probe, 19:08 ET) the real list uses `host = "<name>.local"` so DHCP changes do not break it (gen-peers.py --local-names), and `tb_host` for airhub, alphapro and airclient (gen-peers.py --tb). This Mac's own ops-read key is found by globbing ~/.local/share/sshush/keys/ops-read/*.pub for the file whose fingerprint equals this Mac's fingerprint in peers.toml; zero or more than one match stops the block. The block does not call SSHush and does not parse ssh config, because no <peer>-ops-read Host entries exist on the real Macs.
- Delivery: in the kit, next to its pinned sha256, fetched by the usual sha-pinned scp.
  A sha mismatch stops the block, and nothing changes.
- Stale: generated_at is older than 30 days or more than 10 minutes in the future, or this Mac's own
  ops-read fingerprint is not in the list. This Mac's fingerprint is the one in peers.toml for this Mac, matched against its ops-read .pub files (see above).
  A stale list stops the block with a clear message, and nothing changes.
- Validator exit codes: 0 usable, 2 sha mismatch, 3 malformed or missing, 4 stale.
- Nothing prints key material. Messages show fingerprints only.
