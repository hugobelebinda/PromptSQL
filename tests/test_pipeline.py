"""Integration tests for the Text -> Cache -> LLM -> DB pipeline."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from unittest.mock import patch

import pytest

from src.config import load_config, normalize_config
from src.session import Session

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DB_PATH = PROJECT_ROOT / "sandbox" / "mock_analytics.db"
CONFIG_PATH = PROJECT_ROOT / "config.json"


@pytest.fixture(scope="module", autouse=True)
def setup_env():
    subprocess.run(["make", "build"], cwd=PROJECT_ROOT, check=True)
    if not DB_PATH.exists():
        subprocess.run(
            [".venv/bin/python", "sandbox/generate_mock_db.py"],
            cwd=PROJECT_ROOT,
            check=True,
        )


@pytest.fixture
def config(tmp_path):
    raw = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    raw["database"]["path"] = str(DB_PATH)
    raw["cache"]["persistence_path"] = str(tmp_path / "cache.json")
    return normalize_config(raw)


@pytest.fixture
def mock_embedder():
    with patch("src.session.Embedder") as cls:
        instance = cls.return_value
        instance.embed.return_value = [1.0] + [0.0] * 383
        yield instance


@pytest.fixture
def mock_llm():
    with patch("src.session.create_llm_provider") as factory:
        llm = factory.return_value
        llm.generate.return_value = (
            "SELECT u.status, SUM(t.quantity) AS total_units "
            "FROM users u JOIN transactions t ON u.id = t.user_id "
            "GROUP BY u.status;"
        )
        yield llm


@pytest.fixture
def mock_preflight():
    with (
        patch("src.session.check_cache_lib"),
        patch("src.session.check_database"),
        patch("src.session.check_ollama"),
    ):
        yield


def test_pipeline_cache_miss_then_hit(config, mock_embedder, mock_llm, mock_preflight):
    query = "Compare the total units bought by customers grouped by user status"

    with patch("src.session.formatter.render_welcome"):
        with Session(config) as session:
            rc1 = session.run_query(query)
            assert rc1 == 0
            rc2 = session.run_query(query)
            assert rc2 == 0

    mock_llm.generate.assert_called_once()
