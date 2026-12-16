import json
from pathlib import Path

import pytest

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def sample_response() -> dict:
    return json.loads((FIXTURES / "sample_response.json").read_text(encoding="utf-8"))
