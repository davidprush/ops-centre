import json
from pathlib import Path

import pytest

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture(scope="session")
def template_tokens() -> dict:
    return json.loads((FIXTURES / "tokens-template-1.1.json").read_text(encoding="utf-8"))
