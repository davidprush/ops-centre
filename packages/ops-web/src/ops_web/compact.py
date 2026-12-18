"""S19 (0.10.0): fewer bytes for the fleet card and the Models card in ``/partial``, with the same rendering.

``/partial`` must stay at or under 28,672 B (30,720 B budget minus 2,048 B headroom) in every state. This pass runs on
those two cards' finished HTML only and changes how the markup is spelled, not what it draws:

* long layout-only class names get short aliases (``CLASS_ALIASES``); ``ops.css`` lists every alias next to the long
  name in the same rule, so both spellings get the same style (the long names stay valid for every other card);
* attribute values that HTML allows unquoted lose their quotes, and the optional end tags ``</td>``, ``</th>``,
  ``</tr>``, ``</li>``, ``</thead>``, ``</tbody>`` are left out where HTML closes them by itself (same DOM);
* in the fleet card (``spans=True``) every ``<span>`` is spelled ``<i>``: ``ops.css`` sets ``font-style: normal`` on
  ``i`` inside ``.fleet`` (and on a dragged chip's ghost) and lists ``> i`` next to each ``> span`` rule, so the
  boxes, fonts and colours are the same;
* in the Models card (``models=True``) the state labels (``span.st``) and the headroom bars (``span.hb`` and its fill)
  are spelled ``<i>``; ``ops.css`` gives ``.mx i.st`` the ``.st`` font size and lists ``.hb i`` next to ``.hb span``;
* table ``scope`` attributes (simple one-row / one-column headers, which browsers infer) and the link-strip segments'
  unused ``data-from`` / ``data-to`` are dropped; ``title`` tooltips are kept (hover shows the same text); in
  Models-card links ``&amp;`` and ``%3A`` are spelled ``&`` and ``:`` (the same URL).

Nothing JavaScript reads is renamed or dropped (role classes, ``data-*`` hooks, ``.drag-status``, ``.menu.tools``).
The 0 differing pixels proof (both themes, 1440x900, card crops and full page) is in the S19 evidence.
"""

from __future__ import annotations

import re

CLASS_ALIASES: dict[str, str] = {
    "section-label": "sl", "metric": "mt", "metrics": "mts", "ip-label": "il", "ip-val": "iv", "ip-row": "ir",
    "rname": "rn", "hdot": "hd", "mval": "mv", "mlab": "ml", "card-model": "cmo", "card-name": "cna",
    "card-head": "chd", "linkchip": "lch", "pathrow": "pth", "seg-label": "sgl", "uptime": "upt", "aname": "an",
    "aver": "av", "ident": "idt", "glyph": "gl", "chips": "cps", "drive-pill": "dpl", "drive-list": "dls",
    "mname": "mna", "fleet-main": "flm", "link-strip": "lks", "link-note": "lkn", "on-machine": "onm",
}
_CLASS = re.compile(r'class="([^"]+)"')
_DROP = re.compile(r' (?:scope|data-from|data-to)="[^"]*"')
_ST = re.compile(r'<span class="st ([a-z]+)">([^<]*)</span>')
_HB = re.compile(r'<span class="hb ([a-z]+)"><span style="([^"]*)"></span></span>')
_HREF = re.compile(r'href="([^"]*)"')
_UNQUOTE = re.compile(r'(<[a-z][^<>]*?\s[a-z-]+)="([A-Za-z0-9_.:#%-]+)"(?=[\s>])')
_OPTIONAL_END = re.compile(r"</(?:td|th)>(?=<(?:td|th|/tr)\b)|</li>(?=<(?:li|/ul|/ol)\b)"
                           r"|</tr>(?=<(?:tr|/tbody|/thead)\b)"
                           r"|</thead>(?=<tbody)|</tbody>(?=</table)")


def _classes(m: re.Match[str]) -> str:
    return 'class="' + " ".join(CLASS_ALIASES.get(t, t) for t in m.group(1).split()) + '"'


def _href(m: re.Match[str]) -> str:
    return 'href="' + m.group(1).replace("&amp;", "&").replace("%3A", ":") + '"'


def compact(html: str, spans: bool = False, models: bool = False) -> str:
    """The same rendering in fewer bytes (``spans``: also spell ``<span>`` as ``<i>``, fleet card only; ``models``: the
    Models card's state labels and headroom bars as ``<i>``)."""
    if models:
        html = _HB.sub(r'<i class="hb \1"><i style="\2"></i></i>', _ST.sub(r'<i class="st \1">\2</i>', html))
    s = _DROP.sub("", _CLASS.sub(_classes, html))
    if spans:
        s = s.replace("<span", "<i").replace("</span>", "</i>")
    s = _HREF.sub(_href, s)
    while True:
        t = _UNQUOTE.sub(r"\1=\2", s)
        if t == s:
            break
        s = t
    return _OPTIONAL_END.sub("", s)


def alias_css(css: str) -> str:
    """Each rule whose selector names a long class also gets the alias spelling (used to build ``ops.css``)."""
    def rule(m: re.Match[str]) -> str:
        sels = [x.strip() for x in m.group(2).split(",")]
        out = list(sels)
        for sel in sels:
            alt = sel
            for long, short in CLASS_ALIASES.items():
                alt = re.sub(r"\." + re.escape(long) + r"(?![\w-])", "." + short, alt)
            if alt != sel and alt not in out:
                out.append(alt)
        return m.group(0) if out == sels else m.group(1) + ", ".join(out) + " {" + m.group(3) + "}"
    return re.sub(r"(\s*)([^{}@/\s][^{}@/]*?)\s*\{([^{}]*)\}", rule, css)
