from __future__ import annotations

import sys
from collections.abc import Iterator
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from webhelpers import Client, build_state, start  # noqa: E402


@pytest.fixture
def fleet(tmp_path: Path) -> tuple[Path, Path]:
    return build_state(tmp_path)


@pytest.fixture
def client(fleet: tuple[Path, Path]) -> Iterator[Client]:
    srv, c = start(*fleet)
    yield c
    srv.shutdown()
    srv.server_close()


@pytest.fixture
def offline_client(tmp_path: Path) -> Iterator[Client]:
    empty = tmp_path / "empty-state"
    empty.mkdir()
    srv, c = start(empty)
    yield c
    srv.shutdown()
    srv.server_close()
