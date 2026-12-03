"""Build scratch fixture state folders for ops-web / ops-tui from the shipped fixtures (no real host touched)."""
import json, sys, time, subprocess, plistlib
from pathlib import Path
from types import SimpleNamespace

Z = "/Users/Shared/GrokProjects/ops-centre/s30d-fixes-0.13.6/source/tools"
sys.path.insert(0, Z)
import fleetfixtures as ff
from ops_collector.tiles_extra import timemachine_status, dirlume_installed

OUT = Path(sys.argv[1])
OUT.mkdir(parents=True, exist_ok=True)
NOW = time.time()


def build(name, backups=None, dirlume=None, drives=True):
    st = OUT / name
    st.mkdir(exist_ok=True)
    hm = st / "hostmap.json"
    hm.write_text(json.dumps(ff.hostmap()))
    tr = ff.FakeTransport()
    if drives:
        for h, work, models, gw, gm in (("airhub", "mounted-writable", "mounted-writable", 412.0, 880.0),
                                         ("botmachine", "absent", "mounted-readonly", 0, 1204.0),
                                         ("mediaserver", "mounted-writable", "absent", 95.0, 0)):
            s = ff.fake_sample(h, tb="up")
            s["volumes"] = {"work": work, "models": models}
            s["disks"] = [{"volume": "root", "free_gb": 512.0}, {"volume": "Work", "free_gb": gw}, {"volume": "Models", "free_gb": gm}]
            tr.samples[h] = s
    c = ff.make_collector(str(st), str(hm), lambda: NOW, transport=tr)
    c.cycle(NOW)
    tiles = {}
    if backups is not None:
        tiles["backups"] = backups
    if dirlume is not None:
        tiles["dirlume"] = dirlume
    if tiles:
        (st / "tiles.json").write_text(json.dumps(tiles))
    return st


def fake_tm(dests, answers):
    """A fake tmutil: dests list of (mountpoint); answers {mountpoint or None: stdout|rc}."""
    calls = []

    def run(cmd, **kw):
        calls.append(cmd[1:])
        if cmd[1:3] == ["destinationinfo", "-X"]:
            doc = {"Destinations": [{"Name": f"d{i}", "MountPoint": m, "ID": f"id{i}"} for i, m in enumerate(dests)]}
            return SimpleNamespace(returncode=0, stdout=plistlib.dumps(doc).decode(), stderr="")
        pin = cmd[cmd.index("-d") + 1] if "-d" in cmd else None
        a = answers.get(pin)
        if isinstance(a, int):
            return SimpleNamespace(returncode=a, stdout="", stderr="requires Full Disk Access")
        return SimpleNamespace(returncode=0, stdout=a or "", stderr="")
    return run, calls


def stamp(age_s):
    t = time.localtime(NOW - age_s)
    return time.strftime("/Volumes/TM/Backups.backupdb/mac/%Y-%m-%d-%H%M%S", t)


report = {}
# the real tmutil reachable? (never executed here: fakes only)
run1, calls1 = fake_tm(["/"], {None: stamp(7200)})
report["tm_one"] = (timemachine_status(NOW, run=run1, is_mounted=lambda p: True), calls1)
run2, calls2 = fake_tm(["/", "/tmp"], {"/": stamp(90000), "/tmp": stamp(3000)})
report["tm_two_newest"] = (timemachine_status(NOW, run=run2, is_mounted=lambda p: True), calls2)
run3, calls3 = fake_tm(["/Volumes/zz"], {})
report["tm_not_mounted"] = (timemachine_status(NOW, run=run3, is_mounted=lambda p: False), calls3)
run4, calls4 = fake_tm(["/"], {None: 1})
report["tm_no_access"] = (timemachine_status(NOW, run=run4, is_mounted=lambda p: True), calls4)
run5, calls5 = fake_tm([], {})
report["tm_no_dest"] = (timemachine_status(NOW, run=run5, is_mounted=lambda p: True), calls5)
run6, calls6 = fake_tm(["/", "/tmp"], {"/": stamp(90000), "/tmp": stamp(3000)})
report["tm_unmounted_second"] = (timemachine_status(NOW, run=run6, is_mounted=lambda p: p == "/"), calls6)
for k, (v, calls) in report.items():
    bad = [c for c in calls if any(x in c for x in ("-m", "-t", "startbackup", "mount", "-a"))]
    print(k, v, "calls", calls, "FORBIDDEN" if bad else "ok")

DL = {"state": "installed", "version": "2.0.0-a4", "work_ssd": "mounted", "index_age_s": 5400, "pending": 3,
      "undo_journals": 1, "plan_approved": False}
build("full", backups=report["tm_one"][0], dirlume=DL)
build("tm-newest", backups=report["tm_two_newest"][0], dirlume={"state": "paused", "version": "2.0.0-a4"})
build("tm-notmounted", backups=report["tm_not_mounted"][0], dirlume={"version": "2.0.0-a4", "state": "installed"})
build("tm-noaccess", backups=report["tm_no_access"][0])
build("tm-nodest", backups=report["tm_no_dest"][0])
build("empty", drives=False)
print("states:", sorted(p.name for p in OUT.iterdir()))
