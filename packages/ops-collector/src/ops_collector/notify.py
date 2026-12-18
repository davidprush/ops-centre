"""Notifier interface for red alerts (Spec 2.1 decision 20: macOS notifications, default on).

``OsascriptNotifier`` posts a local notification; tests and the fake-fleet harness pass ``RecordingNotifier`` (or
``notify = false``) so nothing is posted to the GUI session.
"""

from __future__ import annotations

import subprocess
from typing import Protocol


class Notifier(Protocol):
    def notify(self, title: str, body: str) -> None: ...


class NullNotifier:
    def notify(self, title: str, body: str) -> None:
        return None


class RecordingNotifier:
    def __init__(self) -> None:
        self.sent: list[tuple[str, str]] = []

    def notify(self, title: str, body: str) -> None:
        self.sent.append((title, body))


def _quote(text: str) -> str:
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"')[:200] + '"'


class OsascriptNotifier:
    def notify(self, title: str, body: str) -> None:
        script = f"display notification {_quote(body)} with title {_quote(title)}"
        try:
            subprocess.run(["/usr/bin/osascript", "-e", script], capture_output=True, timeout=3, check=False)
        except (OSError, subprocess.SubprocessError):
            return
