import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))

from voiceaudit.pipeline import build_engine  # noqa: E402


@pytest.fixture(scope="session")
def engine():
    return build_engine()


@pytest.fixture(scope="session")
def rules_only():
    return build_engine(use_model=False)
