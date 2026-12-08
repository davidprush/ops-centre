"""Build block-ops-0.14.4.zsh from the .in template: fill the three ops-read PUBLIC key lines and their fingerprints.
Usage: mkblock144.py <template> <out> <keys file: three lines 'ssh-ed25519 BLOB sshush:<mac>:ops-read'>"""
import pathlib
import subprocess
import sys
import tempfile

tpl, out, keys = (pathlib.Path(a) for a in sys.argv[1:4])
lines = sorted((ln.strip() for ln in keys.read_text().splitlines() if ln.strip()), key=lambda x: x.split()[2])
fp = {}
for ln in lines:
    mac = ln.split()[2].split(":")[1]
    with tempfile.NamedTemporaryFile("w", suffix=".pub") as f:
        f.write(ln + "\n")
        f.flush()
        r = subprocess.run(["/usr/bin/ssh-keygen", "-lf", f.name], capture_output=True, text=True, check=True).stdout.split()
    assert r[-1] == "(ED25519)"
    fp[mac] = r[1]
assert sorted(fp) == ["airclient", "airhub", "alphapro"], fp
text = tpl.read_text().replace("@@KEYS@@", "\n".join(lines))
for m, v in fp.items():
    text = text.replace(f"@@FP_{m}@@", v)
assert "@@" not in text
out.write_text(text)
for m in sorted(fp):
    print(m, fp[m])
