"""Optional live integration tests (require Ollama + mock DB)."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest
import requests

from src.config import load_config
from src.session import Session

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def _ollama_available() -> bool:
    try:
        requests.get("http://localhost:11434/api/tags", timeout=2)
        return True
    except requests.exceptions.RequestException:
        return False


@pytest.fixture(scope="module")
def live_config():
    subprocess.run(["make", "build"], cwd=PROJECT_ROOT, check=True)
    db = PROJECT_ROOT / "sandbox" / "mock_analytics.db"
    if not db.exists():
        subprocess.run(
            [".venv/bin/python", "sandbox/generate_mock_db.py"],
            cwd=PROJECT_ROOT,
            check=True,
        )
    return load_config(PROJECT_ROOT / "config.json")


@pytest.mark.integration
@pytest.mark.skipif(not _ollama_available(), reason="Ollama not running")
def test_live_session_cache_hit(live_config):
    query = "How many users are in each region?"
    with Session(live_config) as session:
        rc1 = session.run_query(query)
        rc2 = session.run_query(query)
    assert rc1 == 0
    assert rc2 == 0
