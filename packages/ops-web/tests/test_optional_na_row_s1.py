"""Unified Ops Centre Stage 1: the muted n/a row for a stopped or absent optional app."""

from ops_web.view import app_rows


def _p(app: str, status: str, summary: str) -> dict:
    return {"schema": "ops-health/1", "app": app, "version": "1.3.5", "host": "airhub", "status": status, "summary": summary}


def test_na_row_is_muted_and_labelled() -> None:
    rows = app_rows({"airhub": {"apps": [_p("nuzehub", "ok", "na")]}}, "airhub")
    assert rows == [{"app": "nuzehub", "version": "n/a", "status": "na", "summary": "n/a"}]


def test_other_rows_unchanged() -> None:
    rows = app_rows({"airhub": {"apps": [_p("nuzehub", "down", "web down (off)"), _p("brain", "ok", "fine")] }}, "airhub")
    assert [r["status"] for r in rows] == ["down", "ok"]
    assert rows[0]["version"] == "1.3.5"
