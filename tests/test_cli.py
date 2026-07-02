"""CLI smoke tests."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module", autouse=True)
def setup_env():
    subprocess.run(["make", "build"], cwd=PROJECT_ROOT, check=True)
    db = PROJECT_ROOT / "sandbox" / "mock_analytics.db"
    if not db.exists():
        subprocess.run(
            [".venv/bin/python", "sandbox/generate_mock_db.py"],
            cwd=PROJECT_ROOT,
            check=True,
        )


def test_main_one_shot_with_mocked_session():
    from src.main import run_query

    config = {
        "database": {"type": "sqlite", "path": str(PROJECT_ROOT / "sandbox" / "mock_analytics.db")},
        "ai": {
            "provider": "ollama",
            "ollama_url": "http://localhost:11434",
            "llm_model": "test",
            "embedding_model": "all-MiniLM-L6-v2",
            "embedding_dimensions": 384,
            "timeout": 120,
        },
        "cache": {"similarity_threshold": 0.95, "max_entries": 1000},
    }

    mock_session = MagicMock()
    mock_session.run_query.return_value = 0

    with patch("src.main.Session", return_value=mock_session):
        rc = run_query("test question", config, show_welcome=False, session=None)

    assert rc == 0
    mock_session.run_query.assert_called_once_with("test question", options=None)
    mock_session.close.assert_called_once()


def test_main_missing_config_exits_with_error():
    result = subprocess.run(
        [str(PROJECT_ROOT / ".venv/bin/python"), "-m", "src.main", "q", "--config", "missing.json"],
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 1
    assert "not found" in result.stdout.lower() or "not found" in result.stderr.lower()


def test_load_config_resolves_db_path():
    from src.config import load_config

    cfg = load_config(PROJECT_ROOT / "config.json")
    assert Path(cfg["database"]["path"]).is_absolute()
    assert Path(cfg["database"]["path"]).exists()
