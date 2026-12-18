"""F5: ops-peers/1 generator and validator (BotMachine fixtures only; fresh throwaway keys)."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from ops_core import peers

ROOT = Path(__file__).resolve().parents[3]
GEN, VAL = ROOT / "tools" / "gen-peers.py", ROOT / "tools" / "validate-peers.py"
sys.path.insert(0, str(ROOT / "tools"))
import fleetfixtures  # noqa: E402

pytestmark = pytest.mark.skipif(not shutil.which("ssh-keygen"), reason="no ssh-keygen")
NOW = "2026-12-16T22:00:00Z"


def _key(tmp: Path, mac: str) -> tuple[str, str]:
    k = tmp / f"k-{mac}"
    subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", f"sshush:{mac}:ops-read", "-f", str(k)], check=True)
    blob = (tmp / f"k-{mac}.pub").read_text().split()[1]
    fp = subprocess.run(["ssh-keygen", "-lf", str(k) + ".pub"], capture_output=True, text=True, check=True).stdout.split()[1]
    return blob, fp


@pytest.fixture()
def kit(tmp_path: Path) -> dict:
    keys, fps = [], {}
    for mac in ("airhub", "alphapro", "airclient"):
        blob, fp = _key(tmp_path, mac)
        keys.append(f"ssh-ed25519 {blob} sshush:{mac}:ops-read")
        fps[mac] = (blob, fp)
    (tmp_path / "keys.txt").write_text("\n".join(keys) + "\n")
    (tmp_path / "hostmap.json").write_text(json.dumps(fleetfixtures.hostmap()))
    out = tmp_path / "peers.toml"
    r = subprocess.run([sys.executable, str(GEN), "--hostmap", str(tmp_path / "hostmap.json"), "--keys",
                        str(tmp_path / "keys.txt"), "--out", str(out), "--now", NOW], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    return {"out": out, "fps": fps, "gen": r.stdout, "tmp": tmp_path}


def val(f: Path, *a: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(VAL), str(f), *a], capture_output=True, text=True)


def test_fingerprint_matches_ssh_keygen(kit: dict) -> None:
    for blob, fp in kit["fps"].values():
        assert peers.fingerprint(blob) == fp


def test_generator_writes_the_collected_hosts_and_lists_the_rest_unenrolled(kit: dict) -> None:
    doc = peers.loads(kit["out"].read_text())
    assert [p["name"] for p in doc["peer"]] == ["airhub", "alphapro", "airclient", "botmachine", "mediaserver"]
    un = [p for p in doc["peer"] if p["name"] in ("botmachine", "mediaserver")]
    assert all(p["enrolled"] is False and not set(p) & set(peers.KEY_FIELDS) and p["host"] == p["name"] + ".local" for p in un)
    assert doc["source_host"] == "botmachine" and doc["generated_at"] == NOW
    assert all(p["user"] == "david" and p["port"] == 22 for p in doc["peer"])
    assert all(p["ssh_key_type"] == "ssh-ed25519" for p in doc["peer"] if p.get("enrolled", True))
    assert "botmachine: no collected ops-read key, listed with enrolled=false" in kit["gen"]
    assert "mediaserver: no collected ops-read key, listed with enrolled=false" in kit["gen"]
    sha = (kit["out"].parent / "peers.toml.sha256").read_text().split()[0]
    assert sha == peers.sha256_text(kit["out"].read_text())


def test_generator_is_deterministic_and_round_trips(kit: dict) -> None:
    text = kit["out"].read_text()
    assert peers.dumps(peers.loads(text)) == text


def test_generator_prints_no_key_material(kit: dict) -> None:
    for blob, _ in kit["fps"].values():
        assert blob not in kit["gen"]
    r = val(kit["out"])
    for blob, _ in kit["fps"].values():
        assert blob not in r.stdout + r.stderr


def test_validator_accepts_the_pinned_list_on_a_listed_mac(kit: dict) -> None:
    sha = peers.sha256_text(kit["out"].read_text())
    r = val(kit["out"], "--sha256", sha, "--own-fingerprint", kit["fps"]["alphapro"][1], "--now", NOW)
    assert r.returncode == 0 and "peer airhub: SHA256:" in r.stdout


def test_sha_mismatch_stops(kit: dict) -> None:
    r = val(kit["out"], "--sha256", "0" * 64)
    assert r.returncode == 2 and "Nothing changed" in r.stdout


@pytest.mark.parametrize("old,new", [
    ('host = "host-a.example.test"', 'host = "192.0.2.10"'),
    ('port = 22', 'port = 0'),
    ('name = "airhub"', 'name = "laptop9"'),
    ('source_host = "botmachine"', 'source_host = "airhub"'),
    ('schema = "ops-peers/1"', 'schema = "ops-peers/2"'),
    ('ssh_key_type = "ssh-ed25519"', 'ssh_key_type = "ssh-rsa"'),
])
def test_malformed_lists_stop(kit: dict, old: str, new: str) -> None:
    text = kit["out"].read_text()
    assert old in text
    bad = kit["tmp"] / "bad.toml"
    bad.write_text(text.replace(old, new, 1))
    r = val(bad)
    assert r.returncode == 3 and "malformed" in r.stdout


def test_wrong_fingerprint_and_extra_keys_stop(kit: dict) -> None:
    text = kit["out"].read_text()
    fp = kit["fps"]["airhub"][1]
    bad = kit["tmp"] / "bad.toml"
    bad.write_text(text.replace(fp, kit["fps"]["alphapro"][1], 1))
    assert val(bad).returncode == 3
    bad.write_text(text + 'private_key = "x"\n')
    assert val(bad).returncode == 3
    assert val(kit["tmp"] / "missing.toml").returncode == 3


def test_a_list_older_than_30_days_is_stale(kit: dict) -> None:
    own = kit["fps"]["airclient"][1]
    assert val(kit["out"], "--own-fingerprint", own, "--now", "2027-01-14T22:00:00Z").returncode == 0  # 29 days
    r = val(kit["out"], "--own-fingerprint", own, "--now", "2027-01-16T22:00:00Z")  # 31 days
    assert r.returncode == 4 and "older than 30 days" in r.stdout


def test_a_list_without_this_macs_key_is_stale(tmp_path: Path, kit: dict) -> None:
    _, other = _key(tmp_path, "airhub-new")
    r = val(kit["out"], "--own-fingerprint", other, "--now", NOW)
    assert r.returncode == 4 and other in r.stdout and "not in the peer list" in r.stdout
    r = val(kit["out"], "--own-fingerprint", "", "--now", NOW)
    assert r.returncode == 4 and "no ops-read key" in r.stdout


def test_a_future_dated_list_is_refused(kit: dict) -> None:
    r = val(kit["out"], "--own-fingerprint", kit["fps"]["airhub"][1], "--now", "2026-12-01T00:00:00Z")
    assert r.returncode == 4 and "future" in r.stdout


def _raises(text: str) -> bool:
    try:
        peers.loads(text)
    except peers.PeersError:
        return True
    return False


def test_tb_host_is_optional_and_must_be_link_local(kit: dict) -> None:
    text = kit["out"].read_text()
    assert all("tb_host" not in p for p in peers.loads(text)["peer"])
    fp = kit["fps"]["airhub"][1]
    good = text.replace(f'fingerprint_sha256 = "{fp}"', f'fingerprint_sha256 = "{fp}"\ntb_host = "169.254.1.4"', 1)
    assert good != text
    assert peers.loads(good)["peer"][0]["tb_host"] == "169.254.1.4"
    assert peers.dumps(peers.loads(good)) == good
    for badv in ("192.0.2.28", "airhub-tb", "169.254.1"):
        assert _raises(good.replace('tb_host = "169.254.1.4"', f'tb_host = "{badv}"'))


def test_unenrolled_peers_carry_no_key_and_enrolled_is_a_bool(kit: dict) -> None:
    text = kit["out"].read_text()
    assert _raises(text.replace('enrolled = false', 'enrolled = "no"', 1))
    blob = kit["fps"]["airhub"][0]
    old = 'name = "botmachine"\nhost = "botmachine.local"\nuser = "david"\nport = 22'
    assert old in text
    assert _raises(text.replace(old, old + '\npublic_key = "' + blob + '"', 1))
    assert val(kit["out"]).returncode == 0


def test_real_peers_list_validates() -> None:
    real = ROOT.parent / "f5-harness" / "kit-real" / "peers.toml"
    if not real.exists():
        pytest.skip("real kit not present")
    doc = peers.loads(real.read_text())
    assert [p["name"] for p in doc["peer"]] == ["airhub", "alphapro", "airclient", "botmachine", "mediaserver"]
    assert [p.get("tb_host") for p in doc["peer"][:3]] == ["169.254.1.4", "169.254.1.2", "169.254.1.3"]
    assert all(p["host"] == p["name"] + ".local" and p["user"] == "david" and p["port"] == 22 for p in doc["peer"])
    sha = (real.parent / "peers.toml.sha256").read_text().split()[0]
    assert sha == peers.sha256_text(real.read_text()) == "9a97527e66aae83c26fe50731dd2b3a66aecc041eb18c33cacdaa724d769c2d5"
