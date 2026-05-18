import os
import tempfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
_tmp = Path(tempfile.mkdtemp())
os.environ.update({
    "llm_provider": "test",
    "database_url": f"sqlite:///{_tmp/'agent.db'}",
    "sandbox_dir": str(ROOT / "sandbox"),
    "csv_path": str(ROOT / "data" / "sales.csv"),
})


@pytest.fixture(autouse=True)
def reset_rate_limits():
    from app.permissions import reset_rate_limits
    reset_rate_limits()
    yield
