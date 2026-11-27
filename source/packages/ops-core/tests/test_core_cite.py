"""Cite formatter (S2 Default 7)."""

from __future__ import annotations

import pytest

from ops_core.cite import CiteRecord, CiteRefused, clean_url, format_cite

REC = CiteRecord(title="Ops Centre [draft]", article_id=123, revision=456, replica_date="2026-11-20",
                 url="https://example.test/wiki/Ops_Centre")


def test_markdown_is_the_default():
    c = format_cite(REC)
    assert c.text == "[Ops Centre \\[draft\\]](https://example.test/wiki/Ops_Centre) · article 123 · rev 456 · replica 2026-11-20"
    assert c.notes == ()


def test_plain_option():
    c = format_cite(REC, style="plain")
    assert c.text == "Ops Centre [draft] · article 123 · rev 456 · replica 2026-11-20 · https://example.test/wiki/Ops_Centre"


def test_no_url_and_no_replica():
    assert format_cite(CiteRecord("A *b*", 1, 2)).text == "*A \\*b\\** · article 1 · rev 2"
    assert format_cite(CiteRecord("  ", 1, 2), style="plain").text == "Untitled · article 1 · rev 2"


def test_query_string_stripped_with_reason():
    c = format_cite(CiteRecord("T", 1, 2, url="https://example.test/p" + chr(63) + "key=abcdef123456"))
    assert c.text == "[T](https://example.test/p) · article 1 · rev 2"
    assert "query string stripped" in c.notes
    assert "abcdef123456" not in c.text + " ".join(c.notes)


def test_query_string_refused_on_request():
    with pytest.raises(CiteRefused) as exc:
        format_cite(CiteRecord("T", 1, 2, url="https://example.test/p" + chr(63) + "key=abcdef123456"), on_query="refuse")
    assert "abcdef123456" not in str(exc.value) and "example.test" not in str(exc.value)


@pytest.mark.parametrize("url, note", [("ftp://example.test/x", "not an http(s) URL"),
                                       ("https://user:pw@example.test/x", "has credentials"),
                                       ("example.test/x", "not an http(s) URL")])
def test_bad_urls_dropped(url, note):
    cleaned, notes = clean_url(url)
    assert cleaned is None and any(note in n for n in notes)


def test_fragment_parameters_stripped():
    cleaned, notes = clean_url("https://example.test/p#access_token=abc")
    assert cleaned == "https://example.test/p" and "fragment parameters stripped" in notes
    assert clean_url("https://example.test/p#History") == ("https://example.test/p#History", [])


def test_scrubber_applied(planted, secret_values):
    c = format_cite(CiteRecord(f"Note {planted['api-key']}", 1, 2), style="plain")
    assert "[redacted:api-key]" in c.text and any(n.startswith("scrubbed:") for n in c.notes)
    for v in secret_values:
        assert v not in c.text


def test_bad_style():
    with pytest.raises(ValueError):
        format_cite(REC, style="html")
