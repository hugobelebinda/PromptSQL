"""Tests for SQL retry and schema validation in session."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from unittest.mock import patch

import pytest

from src.config import normalize_config
from src.query_options import QueryOptions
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
def mock_preflight():
    with (
        patch("src.session.check_cache_lib"),
        patch("src.session.check_database"),
        patch("src.session.check_ollama"),
    ):
        yield


def test_sql_retry_on_execution_error(config, mock_embedder, mock_preflight):
    bad_sql = "SELECT * FROM users ORDER BY 100;"
    good_sql = (
        "SELECT u.status, SUM(t.quantity) AS total_units "
        "FROM users u JOIN transactions t ON u.id = t.user_id "
        "GROUP BY u.status;"
    )

    with patch("src.session.create_llm_provider") as factory:
        llm = factory.return_value
        llm.generate.return_value = bad_sql
        llm.generate_fix.return_value = good_sql

        with Session(config) as session:
            rc = session.run_query("units by status")

    assert rc == 0
    llm.generate_fix.assert_called_once()


def test_schema_validation_blocks_bad_sql(config, mock_embedder, mock_preflight):
    with patch("src.session.create_llm_provider") as factory:
        llm = factory.return_value
        llm.generate.return_value = "SELECT n FROM users;"

        with Session(config) as session:
            rc = session.run_query("bad query")

    assert rc == 1
    llm.generate_fix.assert_not_called()


def test_dry_run_skips_execution(config, mock_embedder, mock_preflight, capsys):
    with patch("src.session.create_llm_provider") as factory:
        llm = factory.return_value
        llm.generate.return_value = "SELECT COUNT(*) FROM users;"

        with Session(config) as session:
            rc = session.run_query(
                "count users",
                options=QueryOptions(dry_run=True, output_format="json"),
            )

    assert rc == 0
    out = capsys.readouterr().out
    assert '"sql"' in out
    assert "SELECT COUNT(*) FROM users" in out
