"""Cite formatter (S2 Default 7). No network and no library access: input is a record, output is text.

Markdown link by default, plain text on request. URLs never carry a query string: it is stripped (and the reason
recorded) or the record is refused; a key parameter value is never echoed. The output passes through the scrubber.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from urllib.parse import urlsplit, urlunsplit

from .scrub import scrub


class CiteRefused(ValueError):
    """The record was refused (the message never contains the URL or its query)."""


@dataclass(frozen=True)
class CiteRecord:
    title: str
    article_id: str | int
    revision: str | int
    replica_date: str | None = None  # YYYY-MM-DD
    url: str | None = None


@dataclass(frozen=True)
class Cite:
    text: str
    notes: tuple[str, ...] = field(default_factory=tuple)


def _md_escape(text: str) -> str:
    for ch in ("\\", "[", "]", "*", "_", "`"):
        text = text.replace(ch, "\\" + ch)
    return text


def clean_url(url: str, on_query: str = "strip") -> tuple[str | None, list[str]]:
    """The URL without query string and fragment-borne secrets, plus notes. ``on_query``: ``strip`` or ``refuse``."""
    notes: list[str] = []
    parts = urlsplit(url.strip())
    if parts.scheme not in ("http", "https") or not parts.netloc:
        return None, ["url dropped: not an http(s) URL"]
    if "@" in parts.netloc:
        return None, ["url dropped: has credentials"]
    if parts.query or "?" in url:
        if on_query == "refuse":
            raise CiteRefused("url has a query string; refused")
        notes.append("query string stripped")
    fragment = parts.fragment
    if fragment and ("=" in fragment or "&" in fragment):
        fragment = ""
        notes.append("fragment parameters stripped")
    return urlunsplit((parts.scheme, parts.netloc, parts.path, "", fragment)), notes


def format_cite(record: CiteRecord, style: str = "markdown", on_query: str = "strip") -> Cite:
    """``[Title](url) · article 123 · rev 456 · replica 2026-11-20`` (Markdown) or the same as plain text."""
    if style not in ("markdown", "plain"):
        raise ValueError("style must be 'markdown' or 'plain'")
    notes: list[str] = []
    url = None
    if record.url:
        url, n = clean_url(record.url, on_query)
        notes += n
    title = " ".join(str(record.title).split()) or "Untitled"
    meta = [f"article {record.article_id}", f"rev {record.revision}"]
    if record.replica_date:
        meta.append(f"replica {record.replica_date}")
    if style == "markdown":
        head = f"[{_md_escape(title)}]({url})" if url else f"*{_md_escape(title)}*"
    else:
        head = title
    text = " · ".join([head, *meta])
    if style == "plain" and url:
        text += f" · {url}"
    clean, found = scrub(text)
    if found:
        notes.append(f"scrubbed: {found.summary()}")
    return Cite(clean, tuple(notes))
