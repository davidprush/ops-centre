"""S17 (0.8.0): the Deploy engine on the scratch fleet (stub brew / defaults / killall in scratch HOMEs; offline)."""

from __future__ import annotations

import hashlib
import json
import os
import stat
import subprocess
import sys
from pathlib import Path

import pytest

from ops_agent.deploy import DeployHost, cleanup_listed
from ops_agent.deploy_cli import fleet_hosts, make_plan
from ops_agent.deployfix import make_deploy_fleet
from ops_core import deploy as d


@pytest.fixture
def fleet(tmp_path):
    cfg_path = make_deploy_fleet(tmp_path / "fleet")
    cfg, hosts = fleet_hosts(cfg_path)
    return cfg_path, cfg, hosts


def cellar(h: DeployHost) -> dict[str, dict[str, str]]:
    return json.loads((h.home / ".stub-brew" / "cellar.json").read_text())


def test_scratch_home_refuses_the_real_tools(tmp_path) -> None:
    for kw in ({"brew": "/opt/homebrew/bin/brew"}, {"brew": "brew"}, {"defaults": "/usr/bin/defaults"},
               {"killall": "/usr/bin/killall"}):
        args = {"brew": str(tmp_path / "b"), "defaults": str(tmp_path / "d"), "killall": str(tmp_path / "k"), **kw}
        with pytest.raises(d.DeployRefused):
            DeployHost("fake-airhub", tmp_path / "home", **args)


def test_inventory_and_diffs_on_the_fake_fleet(fleet) -> None:
    _, cfg, hosts = fleet
    a, b = hosts["fake-airhub"].inventory(), hosts["fake-alphapro"].inventory()
    assert a["brew"]["state"] == "ok" and sorted(a["brew"]["formulae"]) == ["btop", "git", "jq", "node", "tmux", "wget"]
    assert a["brew"]["formulae"]["git"] == "2.52.0"
    df = d.brew_diff(b["brew"]["formulae"], a["brew"]["formulae"])
    assert df["only_reference"] == ["ffmpeg", "ollama", "python@3.13", "ripgrep"] and df["only_other"] == ["node"]
    assert a["settings"]["dock.tilesize"] == 48 and a["settings"]["trackpad.tap"] is None
    assert a["settings"]["ghostty.theme"] == "Builtin Dark" and a["settings"]["btop.theme"] == "Default"
    pack = d.pack_files()
    assert a["themes"][".config/ghostty/themes/HUDdy"] == hashlib.sha256(pack["ghostty/HUDdy"]).hexdigest()
    assert a["themes"][".vscode/extensions/davidprush.huddy-theme-1.0.1/package.json"] is None
    doc = {"schema": d.FLEET_SCHEMA, "hosts": {k: h.inventory() for k, h in hosts.items()}}
    assert set(d.load_fleet(doc)["hosts"]) == {"fake-airhub", "fake-alphapro", "fake-airclient", "fake-mediaserver"}


@pytest.mark.skipif(not os.environ.get("OPS_SSHUSH_PYTHON"), reason="SSHush 1.1.2 python not given (OPS_SSHUSH_PYTHON)")
def test_inventory_uses_sshush_brew_module(fleet) -> None:
    _, cfg, hosts = fleet
    h = hosts["fake-airhub"]
    h.sshush_python = os.environ["OPS_SSHUSH_PYTHON"]
    inv = h.inventory()
    assert inv["brew"]["parser"] == "sshush.ops.brew (SSHush 1.1.2)"
    assert inv["brew"]["formulae"]["git"] == "2.52.0"


def test_make_brewfile_dry_run_plan_approve_apply_undo(fleet) -> None:
    _, cfg, hosts = fleet
    h = hosts["fake-alphapro"]
    p = make_plan(cfg, hosts, "fake-alphapro", "brew-make")
    assert p["dry_run"][0].startswith("would write profile Brewfile.fake-alphapro: 9 formulae, 5 casks")
    assert len(p["items"]) == 14
    target = Path(cfg["profiles"]) / "Brewfile.fake-alphapro"
    with pytest.raises(d.DeployRefused):
        h.apply(p, "APPROVE BREWFILE fake-alphapro")
    assert not target.exists()
    res = h.apply(p, p["phrase"])
    assert res["status"] == "done" and target.exists()
    assert d.parse_brewfile(target.read_text())["brew"] == sorted(cellar(h)["formulae"])
    u = d.plan_undo(p, h.undo_record(p["sha256"]))
    h.apply(u, u["phrase"])
    assert not target.exists()


def test_diff_with_mac_writes_a_missing_profile_then_install_uses_it(fleet) -> None:
    _, cfg, hosts = fleet
    p = make_plan(cfg, hosts, "fake-alphapro", "brew-diff", other="fake-airhub")
    assert p["dry_run"][0] == "7 missing on fake-airhub, 1 only on fake-airhub, 0 versions differ"
    hosts["fake-alphapro"].apply(p, p["phrase"])
    name = "Brewfile.fake-airhub.missing-from-fake-alphapro"
    assert (Path(cfg["profiles"]) / name).is_file()
    air = hosts["fake-airhub"]
    ins = make_plan(cfg, hosts, "fake-airhub", "brew-install", profile=name)
    assert [i["id"] for i in ins["items"]] == ["brew:ffmpeg", "brew:ollama", "brew:python@3.13", "brew:ripgrep",
                                               "cask:lm-studio", "cask:obsidian", "cask:raycast"]
    lines: list[str] = []
    res = air.apply(ins, ins["phrase"], on_line=lines.append)
    assert res["status"] == "done"
    assert "Installing ollama" in lines and lines[-1].startswith("`brew bundle` complete!")
    assert "node" in cellar(air)["formulae"]  # nothing removed


def test_install_missing_dry_run_live_output_and_undo(fleet) -> None:
    _, cfg, hosts = fleet
    h = hosts["fake-airhub"]
    before = cellar(h)
    p = make_plan(cfg, hosts, "fake-airhub", "brew-install", profile="Brewfile.core")
    assert p["dry_run"][0] == "\u2192 Formula ripgrep needs to be installed or updated."
    assert [i["id"] for i in p["items"]] == ["brew:ripgrep"]
    assert [o["op"] for o in p["ops"]] == ["brew-bundle-install"]
    for typed in ("", "wrong", p["phrase"][:-1]):
        with pytest.raises(d.DeployRefused):
            h.apply(p, typed)
        assert cellar(h) == before  # a missing or wrong phrase does nothing
    lines: list[str] = []
    res = h.apply(p, p["phrase"], on_line=lines.append)
    assert lines == ["Installing ripgrep", "`brew bundle` complete! 1 Brewfile dependencies now installed."]
    assert res["lines"] == lines and "ripgrep" in cellar(h)["formulae"] and "node" in cellar(h)["formulae"]
    u = d.plan_undo(p, h.undo_record(p["sha256"]))
    assert u["phrase"].startswith(f"APPROVE UNDO fake-airhub {p['sha256'][:8]} ")
    h.apply(u, u["phrase"])
    assert cellar(h) == before


def test_cleanup_needs_its_own_plan_and_phrase(fleet) -> None:
    _, cfg, hosts = fleet
    h = hosts["fake-airhub"]
    ins = make_plan(cfg, hosts, "fake-airhub", "brew-install", profile="Brewfile.core")
    h.apply(ins, ins["phrase"])
    assert "node" in cellar(h)["formulae"]  # install never removes
    cl = make_plan(cfg, hosts, "fake-airhub", "brew-cleanup", profile="Brewfile.core")
    assert cl["kind"] == "brew-cleanup" and [i["id"] for i in cl["items"]] == ["brew:node"]
    assert cl["dry_run"][:2] == ["Would uninstall formulae:", "node"]
    with pytest.raises(d.DeployRefused):
        h.apply(cl, ins["phrase"])  # the install phrase never approves a removal
    res = h.apply(cl, cl["phrase"])
    assert res["status"] == "done" and "node" not in cellar(h)["formulae"]
    u = d.plan_undo(cl, h.undo_record(cl["sha256"]))
    h.apply(u, u["phrase"])
    assert "node" in cellar(h)["formulae"]


def test_cleanup_refused_when_the_dry_run_changed(fleet) -> None:
    _, cfg, hosts = fleet
    h = hosts["fake-airhub"]
    cl = make_plan(cfg, hosts, "fake-airhub", "brew-cleanup", profile="Brewfile.core")
    c = cellar(h)
    c["formulae"]["htop"] = "3.4.1"
    (h.home / ".stub-brew" / "cellar.json").write_text(json.dumps(c))
    with pytest.raises(d.DeployRefused, match="preview again"):
        h.apply(cl, cl["phrase"])
    assert "htop" in cellar(h)["formulae"] and "node" in cellar(h)["formulae"]


def test_cleanup_listed_parses_brew_output() -> None:
    out = ["Would uninstall casks:", "raycast", "Would uninstall formulae:", "htop  node", "",
           "Run `brew bundle cleanup --force` to make these changes."]
    assert cleanup_listed(out) == ["htop", "node", "raycast"]


def _all_new_values(cur: dict[str, object]) -> dict[str, object]:
    alt = {"dock.tilesize": 40, "dock.autohide": False, "dock.orientation": "left", "finder.extensions": False,
           "finder.pathbar": True, "finder.view": "clmv", "keyboard.repeat": 3, "keyboard.delay": 30,
           "trackpad.tap": True, "trackpad.speed": 2.0, "screenshot.format": "jpg",
           "screenshot.location": "~/Pictures/Shots", "clock.format": "HH:mm", "ghostty.theme": "HUDdy",
           "btop.theme": "huddy"}
    assert set(alt) == {s.id for s in d.SETTINGS}
    return {k: v for k, v in alt.items() if cur.get(k) != v}


def test_every_setting_planned_acked_applied_and_undone(fleet) -> None:
    _, cfg, hosts = fleet
    h = hosts["fake-airhub"]
    inv0 = h.inventory()
    wanted = _all_new_values(inv0["settings"])
    assert len(wanted) == 15
    p = d.plan_settings(inv0, wanted, "settings-test")
    ids = [i["id"] for i in p["items"]]
    assert ids == [s.id for s in d.SETTINGS]
    for acks in ([], ids[:-1], ids[1:]):
        with pytest.raises(d.DeployRefused, match="acknowledge every item"):
            h.apply(p, p["phrase"], acks)
        assert h.settings_current() == inv0["settings"]  # nothing written
    res = h.apply(p, p["phrase"], ids)
    assert res["status"] == "done"
    now = h.settings_current()
    assert all(now[k] == v for k, v in wanted.items())
    assert (h.home / ".stub-killall.log").read_text().split() == ["Dock", "Finder"]
    # re-applying still needs a fresh acknowledgement of every item
    again = d.plan_settings(inv0, wanted, "settings-test")
    with pytest.raises(d.DeployRefused, match="acknowledge every item"):
        h.apply(again, again["phrase"], [])
    u = d.plan_undo(p, h.undo_record(p["sha256"]))
    with pytest.raises(d.DeployRefused, match="acknowledge every item"):
        h.apply(u, u["phrase"], [])
    h.apply(u, u["phrase"], [i["id"] for i in u["items"]])
    assert h.settings_current() == inv0["settings"]  # Undo restores every previous value (absent ones too)


def test_manual_items_are_never_written(fleet) -> None:
    _, cfg, hosts = fleet
    h = hosts["fake-airhub"]
    prefs = (h.home / "Library" / "Preferences" / "ops-stub-defaults.json").read_text()
    for key in d.MANUAL_IDS:
        with pytest.raises(d.DeployRefused):
            d.plan_settings(h.inventory(), {key: True})
    assert (h.home / "Library" / "Preferences" / "ops-stub-defaults.json").read_text() == prefs
    forged = d.plan_settings(h.inventory(), {"dock.tilesize": 40})
    forged = {**forged, "ops": [{"op": "setting-write", "id": "firewall", "value": True}]}
    forged["sha256"] = d.plan_sha(forged)
    forged["phrase"] = d.phrase_for(forged)
    with pytest.raises(d.DeployRefused):
        h.apply(forged, forged["phrase"], [i["id"] for i in forged["items"]])
    assert "firewall" not in (h.home / "Library" / "Preferences" / "ops-stub-defaults.json").read_text()


def test_screenshot_location_desktop_refused_by_engine(fleet) -> None:
    _, cfg, hosts = fleet
    with pytest.raises(d.DeployRefused):
        d.plan_settings(hosts["fake-airhub"].inventory(), {"screenshot.location": "~/Desktop"})


def test_zsh_fragment_only_when_marked_and_listed(fleet) -> None:
    _, cfg, hosts = fleet
    h = hosts["fake-airhub"]
    z = h.home / ".config" / "zsh"
    z.mkdir(parents=True)
    (z / "aliases.zsh").write_text(d.ZSH_MARK + "\nalias ll='ls -l'\n")
    (z / "private.zsh").write_text("export X=1\n")
    assert h.zsh_fragments([]) == {}  # nothing pre-marked: empty until David lists one
    frags = h.zsh_fragments(["aliases"])
    p = d.plan_settings(h.inventory(), {"dock.tilesize": 40}, zsh=frags)
    ids = [i["id"] for i in p["items"]]
    h.apply(p, p["phrase"], ids)
    assert (h.home / d.ZSH_DIR / "aliases.zsh").read_text().startswith(d.ZSH_MARK)
    with pytest.raises(d.DeployRefused):
        d.plan_settings(h.inventory(), {"dock.tilesize": 41}, zsh=h.zsh_fragments(["private"]))


def test_themes_bring_to_current_and_undo_restores_bytes(fleet) -> None:
    _, cfg, hosts = fleet
    h = hosts["fake-airclient"]
    ghost = h.home / ".config/ghostty/themes/HUDdy"
    old = ghost.read_bytes()
    p = make_plan(cfg, hosts, "fake-airclient", "themes")
    assert len(p["items"]) == 6 and p["dry_run"][0].startswith("6 file(s) would change")
    with pytest.raises(d.DeployRefused):
        h.apply(p, "")
    assert ghost.read_bytes() == old
    h.apply(p, p["phrase"])
    pack = d.pack_files()
    cur = {rel: hashlib.sha256(pack[pf]).hexdigest() for _, pf, rel in d.theme_targets()}
    assert h.themes_current() == cur
    with pytest.raises(d.DeployRefused, match="nothing to do"):
        make_plan(cfg, hosts, "fake-airclient", "themes")
    u = d.plan_undo(p, h.undo_record(p["sha256"]))
    h.apply(u, u["phrase"])
    assert ghost.read_bytes() == old
    assert not (h.home / ".config/btop/themes/huddy.theme").exists()  # absent before -> absent again


def test_huddy_theme_package_untouched_by_theme_apply(fleet) -> None:
    import huddy_theme

    root = Path(huddy_theme.__file__).parent
    before = {p: p.read_bytes() for p in root.rglob("*") if p.is_file() and "__pycache__" not in p.parts}
    _, cfg, hosts = fleet
    p = make_plan(cfg, hosts, "fake-airhub", "themes")
    hosts["fake-airhub"].apply(p, p["phrase"])
    after = {p: p.read_bytes() for p in root.rglob("*") if p.is_file() and "__pycache__" not in p.parts}
    assert before == after and huddy_theme.__version__ == "0.2.1"  # S26: huddy-theme 0.2.1 (author metadata; theme pack content untouched)


def test_undo_record_and_journal_are_private_and_scrubbed(fleet) -> None:
    _, cfg, hosts = fleet
    h = hosts["fake-airhub"]
    p = make_plan(cfg, hosts, "fake-airhub", "themes")
    h.apply(p, p["phrase"])
    rec = h.undo_dir / f"{p['sha256'][:16]}.json"
    assert stat.S_IMODE(os.stat(rec).st_mode) == 0o600 and stat.S_IMODE(os.stat(rec.parent).st_mode) == 0o700
    j = h.journal.path
    assert stat.S_IMODE(os.stat(j).st_mode) == 0o600
    events = [e["event"] for e in h.journal.entries()]
    assert events[-2:] == ["apply-start", "apply"]
    assert "base64" not in j.read_text() and len(j.read_text()) < 4096  # previous bytes never in the journal


def test_live_preview_plans_are_never_applied(fleet) -> None:
    _, cfg, hosts = fleet
    for kind in ("brew-install", "settings", "themes"):
        p = make_plan(cfg, hosts, "fake-airhub", kind, preview_live=True)
        assert p["host"] == "airhub" and p["preview_only"] is True
        with pytest.raises(d.DeployRefused):
            hosts["fake-airhub"].apply(p, p["phrase"], [i["id"] for i in p["items"]])


def test_observe_only_mediaserver_and_cli(fleet, tmp_path) -> None:
    cfg_path, cfg, hosts = fleet
    assert next(x for x in cfg["hosts"] if x["id"] == "fake-mediaserver")["observe_only"] is True
    exe = [sys.executable, "-m", "ops_agent"]
    r = subprocess.run([*exe, "deploy", "plan", "--fleet", str(cfg_path), "--host", "fake-airhub", "--kind",
                        "brew-install", "--out", str(tmp_path / "p.json")], capture_output=True, text=True, check=False)
    assert r.returncode == 0, r.stderr
    plan = json.loads((tmp_path / "p.json").read_text())
    assert f"phrase: {plan['phrase']}" in r.stdout and "brew:ripgrep" in r.stdout
    r = subprocess.run([*exe, "deploy", "apply", "--fleet", str(cfg_path), "--host", "fake-airhub", "--plan",
                        str(tmp_path / "p.json"), "--typed", "nope"], capture_output=True, text=True, check=False)
    assert r.returncode == 3 and "refused" in r.stderr
    r = subprocess.run([*exe, "deploy", "apply", "--fleet", str(cfg_path), "--host", "fake-airhub", "--plan",
                        str(tmp_path / "p.json")], capture_output=True, text=True, check=False,
                       env={**os.environ, "OPS_TYPED": plan["phrase"]})
    assert r.returncode == 0 and "| Installing ripgrep" in r.stdout
    r = subprocess.run([*exe, "deploy", "plan", "--fleet", str(cfg_path), "--host", "fake-airhub", "--kind",
                        "themes", "--preview-live"], capture_output=True, text=True, check=False)
    assert r.returncode == 0 and "PREVIEW ONLY" in r.stdout and "phrase:" not in r.stdout
