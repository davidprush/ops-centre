"""S17 (0.8.0): ops_core.deploy documents, plans, approvals and journal (pure; no tools run)."""

from __future__ import annotations

import hashlib
import json
import os
import stat
from importlib.resources import files

import pytest

from ops_core import deploy as d

SECRETS = [
    "AKIA" + "Q" * 16,
    "-----BEGIN " + "OPENSSH PRIVATE KEY-----",
    "https://example.invalid/x?key=" + "a1" * 12,
    "Bearer " + "tok" * 10,
]
PRIVATE = ["10." + "20.30.40", "192." + "168.1.9", "airhub" + ".lo" + "cal"]


def inv(host: str = "fake-airhub", formulae: dict[str, str] | None = None, casks: dict[str, str] | None = None,
        settings: dict[str, object] | None = None, themes: dict[str, str | None] | None = None) -> dict[str, object]:
    brew = {"state": "ok", "parser": "test", "formulae": formulae if formulae is not None else
            {"git": "2.52.0", "jq": "1.8.1", "node": "24.11.0"}, "casks": casks if casks is not None else
            {"ghostty": "1.2.3"}}
    return d.build_inventory(host, brew, settings or {}, themes or {})


def test_version_and_constants() -> None:
    import ops_core

    assert ops_core.__version__ == "0.10.1"
    assert len(d.SETTINGS) == 15 and len(d.MANUAL) == 5
    assert {s.id for s in d.SETTINGS} >= {"dock.tilesize", "dock.autohide", "dock.orientation", "finder.extensions",
                                          "finder.pathbar", "finder.view", "keyboard.repeat", "keyboard.delay",
                                          "trackpad.tap", "trackpad.speed", "screenshot.format",
                                          "screenshot.location", "clock.format", "ghostty.theme", "btop.theme"}


def test_vendored_pack_matches_its_manifest() -> None:
    base = files("ops_core").joinpath("data", "huddy-pack")
    want = dict(ln.split()[::-1] for ln in base.joinpath("PACK.sha256").read_text().splitlines() if ln.strip() and not ln.startswith("#"))
    pack = d.pack_files()
    assert len(pack) == 6
    for pf, data in pack.items():
        assert hashlib.sha256(data).hexdigest() == want[pf]


def test_brewfile_round_trip_and_bad_tokens() -> None:
    text = d.render_brewfile(["jq", "git"], ["ghostty"], "t")
    assert d.parse_brewfile(text) == {"brew": ["git", "jq"], "cask": ["ghostty"], "tap": []}
    with pytest.raises(d.DeployRefused):
        d.parse_brewfile('brew "git; rm -rf ~"\n')


def test_example_profiles_ship_and_parse() -> None:
    prof = d.example_profiles()
    assert {"Brewfile.core", "Brewfile.alphapro", "settings-core.toml"} <= set(prof)
    wanted, shareable = d.parse_settings_profile(prof["settings-core.toml"])
    assert set(wanted) == {s.id for s in d.SETTINGS}
    assert shareable == []  # nothing pre-marked shareable
    for text in prof.values():
        assert "desktop" not in text.lower() and "/Volumes/Work" not in text


def test_brew_diff_keys_match_sshush() -> None:
    out = d.brew_diff({"a": "1", "b": "1"}, {"b": "2", "c": "1"})
    assert out == {"only_reference": ["a"], "only_other": ["c"], "version_differs": ["b"]}


def test_make_diff_install_plans_list_every_package() -> None:
    a = inv()
    b = inv("fake-alphapro", {"git": "2.52.0", "ollama": "0.13.0"}, {"ghostty": "1.2.3", "obsidian": "1.10.3"})
    mk = d.plan_brew_make(a)
    assert [i["id"] for i in mk["items"]] == ["brew:git", "brew:jq", "brew:node", "cask:ghostty"]
    assert mk["phrase"] == f"APPROVE BREWFILE fake-airhub {mk['sha256'][:8]}"
    df = d.plan_brew_diff(b, a)
    ids = [i["id"] for i in df["items"]]
    assert ids == ["brew:ollama", "cask:obsidian", "other:jq", "other:node"]
    assert df["profile"] == "Brewfile.fake-airhub.missing-from-fake-alphapro"
    text = d.render_brewfile(["git", "jq", "ripgrep", "wget"], ["ghostty", "visual-studio-code"])
    ins = d.plan_brew_install(a, "Brewfile.core", text)
    assert [i["id"] for i in ins["items"]] == ["brew:ripgrep", "brew:wget", "cask:visual-studio-code"]
    assert all(o["op"] == "brew-bundle-install" for o in ins["ops"])  # no removals in an install plan
    assert "node" not in json.dumps(ins["ops"])


def test_cleanup_is_a_separate_plan_and_mixed_plans_are_refused() -> None:
    a = inv()
    text = d.render_brewfile(["git"], ["ghostty"])
    cl = d.plan_brew_cleanup(a, "Brewfile.core", text)
    assert cl["kind"] == "brew-cleanup" and [i["id"] for i in cl["items"]] == ["brew:jq", "brew:node"]
    assert cl["phrase"].startswith("APPROVE BREW CLEANUP fake-airhub 2 ")
    body = {"kind": "brew-install", "host": "fake-airhub", "items": [{"id": "x"}],
            "ops": [{"op": "brew-bundle-install"}, {"op": "brew-bundle-cleanup"}]}
    with pytest.raises(d.DeployRefused, match="mix install and cleanup"):
        d.seal(body)
    with pytest.raises(d.DeployRefused, match="never removes"):
        d.seal({**body, "ops": [{"op": "brew-uninstall"}]})


def test_missing_or_wrong_phrase_is_refused() -> None:
    p = d.plan_brew_make(inv())
    for typed in ("", "APPROVE", p["phrase"] + " ", p["phrase"].lower()):
        with pytest.raises(d.DeployRefused):
            d.check_approval(p, typed)
    d.check_approval(p, p["phrase"])
    tampered = {**p, "items": p["items"][:1]}
    with pytest.raises(d.DeployRefused, match="changed"):
        d.check_approval(tampered, p["phrase"])


def test_every_candidate_setting_can_be_planned_and_needs_every_ack() -> None:
    wanted, _ = d.parse_settings_profile(d.example_profiles()["settings-core.toml"])
    p = d.plan_settings(inv(), wanted, "settings-core.toml")
    assert [i["id"] for i in p["items"]] == [s.id for s in d.SETTINGS]
    ids = [i["id"] for i in p["items"]]
    with pytest.raises(d.DeployRefused, match="acknowledge every item"):
        d.check_approval(p, p["phrase"], ids[:-1])
    with pytest.raises(d.DeployRefused, match="acknowledge every item"):
        d.check_approval(p, p["phrase"], [])
    d.check_approval(p, p["phrase"], ids)
    same = d.plan_settings(inv(settings={"dock.tilesize": wanted["dock.tilesize"]}), wanted)
    assert "dock.tilesize" not in [i["id"] for i in same["items"]]  # unchanged keys are left out


def test_manual_list_and_non_candidates_are_never_planned() -> None:
    for key in d.MANUAL_IDS:
        with pytest.raises(d.DeployRefused, match="manual only"):
            d.parse_settings_profile(f'[settings]\n"{key}" = true\n')
    with pytest.raises(d.DeployRefused):
        d.plan_settings(inv(), {"com.apple.keychain": True})


@pytest.mark.parametrize("loc", ["~/Desktop", "~/Desktop/shots", "/Users/x/Desktop", "~/desktop", "Desktop"])
def test_screenshot_location_never_desktop(loc: str) -> None:
    with pytest.raises(d.DeployRefused):
        d.check_value(d.SETTING["screenshot.location"], loc)


def test_zsh_fragments_need_the_shareable_mark() -> None:
    with pytest.raises(d.DeployRefused, match="not marked shareable"):
        d.plan_settings(inv(), {"dock.tilesize": 40}, zsh={"aliases": "alias ll='ls -l'\n"})
    p = d.plan_settings(inv(), {"dock.tilesize": 40}, zsh={"aliases": d.ZSH_MARK + "\nalias ll='ls -l'\n"})
    assert "zsh:aliases" in [i["id"] for i in p["items"]]


def test_theme_hash_diff_plan() -> None:
    pack = d.pack_files()
    themes = {rel: hashlib.sha256(pack[pf]).hexdigest() for _, pf, rel in d.theme_targets()}
    stale = dict(themes)
    first = d.theme_targets()[1][2]
    stale[first] = "0" * 64
    p = d.plan_themes(inv(themes=stale))
    assert [i["id"] for i in p["items"]] == [f"theme:{first}"]
    assert p["phrase"].startswith("APPROVE THEMES fake-airhub 1 ")
    with pytest.raises(d.DeployRefused, match="nothing to do"):
        d.plan_themes(inv(themes=themes))


def test_preview_only_plans_are_never_approved() -> None:
    text = d.render_brewfile(["ripgrep"], [])
    p = d.plan_brew_install(inv("airhub"), "Brewfile.core", text, preview_only=True)
    with pytest.raises(d.DeployRefused, match="preview only"):
        d.check_approval(p, p["phrase"])


@pytest.mark.parametrize("bad", SECRETS + PRIVATE)
def test_planted_secrets_and_private_names_are_caught(bad: str) -> None:
    with pytest.raises(d.DeployRefused):
        d.validate_inventory(inv(formulae={"git": bad}))
    assert d.leak_reason({"x": bad})
    with pytest.raises(d.DeployRefused):
        d.seal({"kind": "brew-make", "host": "h", "items": [{"id": "i", "label": bad}], "ops": []})


def test_safe_rel_refuses_sensitive_paths() -> None:
    for rel in ("Library/Keychains/login.keychain-db", ".ssh/id_ed25519", "../x", "/etc/hosts",
                "Library/Application Support/Google/Chrome/Default/Cookies", "Desktop/x"):
        with pytest.raises(d.DeployRefused):
            d.safe_rel(rel)
    assert d.safe_rel(".config/btop/themes/huddy.theme") == ".config/btop/themes/huddy.theme"


def test_journal_is_private_and_scrubbed(tmp_path) -> None:
    j = d.DeployJournal(tmp_path / "j")
    p = d.plan_brew_make(inv())
    j.write("plan", p)
    j.write("note", None, detail=SECRETS[0])
    assert stat.S_IMODE(os.stat(j.path).st_mode) == 0o600
    assert stat.S_IMODE(os.stat(j.folder).st_mode) == 0o700
    raw = j.path.read_text()
    assert SECRETS[0] not in raw
    assert "withheld" in j.entries()[1]["note"]
    ents = j.entries()
    assert ents[0]["plan_sha256"] == p["sha256"] and ents[0]["phrase"] == p["phrase"]


def test_fleet_document_refuses_a_bad_host_but_keeps_others() -> None:
    good = inv()
    bad = {**good, "host": "fake-alphapro", "brew": {**good["brew"], "formulae": {"git": SECRETS[0]}}}  # type: ignore[dict-item]
    out = d.load_fleet({"schema": d.FLEET_SCHEMA, "hosts": {"fake-airhub": good, "fake-alphapro": bad}})
    assert out["hosts"]["fake-airhub"]["brew"]["state"] == "ok"
    assert "refused" in json.dumps(out["hosts"]["fake-alphapro"])
    assert SECRETS[0] not in json.dumps(out)


def test_undo_plan_has_its_own_phrase() -> None:
    p = d.plan_brew_make(inv())
    rec = {"ops": [{"op": "profile-restore", "name": p["profile"], "restore": None, "now": "written"}]}
    u = d.plan_undo(p, rec)
    assert u["kind"] == "undo" and u["undo_of"] == p["sha256"]
    assert u["phrase"] == f"APPROVE UNDO fake-airhub {p['sha256'][:8]} {u['sha256'][:8]}"
    assert u["items"][0]["new"] == "absent"
