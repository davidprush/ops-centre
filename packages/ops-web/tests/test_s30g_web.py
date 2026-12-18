"""0.13.9 (David's review of 0.13.8): at short windows the Computer actions panel flows after the cards instead of
covering them, and host and path labels wrap at dot, slash, colon or space boundaries instead of an ellipsis."""

from __future__ import annotations

import re
from pathlib import Path

from ops_web import render

STATIC = Path(render.__file__).parent / "static"
WORD = re.compile(r"[A-Za-z0-9]{2,}")


def _tail() -> str:
    css = (STATIC / "ops.css").read_text()
    return css[css.index("/* 0.13.9"):]


def _rule(css: str, selector: str) -> str:
    m = re.search(re.escape(selector) + r" \{([^}]*)\}", css)
    assert m is not None, selector
    return m.group(1)


def test_short_windows_do_not_pin_the_actions_panel() -> None:
    tail = _tail()
    m = re.search(r"@media \(max-width: 1599px\) and \(max-height: 800px\) \{\s*\.fleet > \.actions \{([^}]*)\}", tail)
    assert m is not None
    body = m.group(1)
    assert "position: relative" in body and "bottom: auto" in body and "sticky" not in body


def test_tall_windows_keep_the_0138_pinned_panel() -> None:
    css = (STATIC / "ops.css").read_text()
    pinned = re.search(r"@media \(max-width: 1599px\) \{\s*\.fleet > \.actions \{([^}]*)\}", css)
    assert pinned is not None and "position: sticky" in pinned.group(1) and "bottom: 0" in pinned.group(1)
    # the short-window rule comes after it (so it wins at 800 px and below) and is limited to those heights
    assert css.index("(max-height: 800px)") > pinned.start()
    assert css.count("(max-height: 800px)") == 1 and "min-height" not in _tail()


def test_breakable_adds_break_points_only_after_separators() -> None:
    out = render.breakable("tb.host-a.example.test")
    assert out == "tb.<wbr>host-a.<wbr>example.<wbr>test"
    assert render.breakable("/Volumes/Models/llm") == "/<wbr>Volumes/<wbr>Models/<wbr>llm"
    assert render.breakable("<x>.y") == "&lt;x&gt;.<wbr>y"  # escaped first
    assert render.breakable("AlphaPro") == "AlphaPro" and render.breakable("end.") == "end."
    for word in WORD.findall("tb.host-a.example.test AlphaPro"):
        assert "<wbr>" not in word  # never inside a word


def _card(addresses: list[dict[str, str]], peers: list[str]) -> str:
    c = {"id": "airclient", "name": "AirClient", "model": "MacBook Air", "glyph": "\u25c7", "tone": "ok", "badge": "Online",
         "state": "online", "observe_only": False, "addresses": addresses, "metrics": [], "roles": [], "drives": [],
         "apps": [], "tb_peers": peers, "reason": "", "link": "Via TB", "link_tone": "tb", "uptime": "3d 4h"}
    return render.card(c, live=False)


def test_card_labels_carry_break_points_and_no_ellipsis() -> None:
    try:
        html = _card([{"label": "LAN", "value": "airclient.local"}, {"label": "TB", "value": "tb.host-a.example.test"}],
                     ["AlphaPro"])
    except KeyError as missing:  # the card needs a field this sketch left out: name it in the failure
        raise AssertionError(f"card() needs {missing}") from None
    assert '<span class="ip-val">tb.<wbr>host-a.<wbr>example.<wbr>test</span>' in html
    assert '<span class="ip-val">airclient.<wbr>local</span>' in html
    assert '<span class="peers">TB to AlphaPro</span>' in html and "\u2026" not in html


def test_label_css_wraps_without_ellipsis() -> None:
    tail = _tail()
    for sel in (".ip-val, .iv", ".peers"):
        body = _rule(tail, sel)
        assert "white-space: normal" in body and "text-overflow: clip" in body and "overflow: visible" in body
        assert "word-break: normal" in body and "overflow-wrap: normal" in body
    assert "break-all" not in tail and "anywhere" not in tail and "#ffffff" not in tail.lower()
