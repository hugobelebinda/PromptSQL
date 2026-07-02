"""Tests for cache persistence."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from src.cache.cache_bridge import CacheBridge

PROJECT_ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module", autouse=True)
def build_lib():
    subprocess.run(["make", "build"], cwd=PROJECT_ROOT, check=True)


def test_cache_persistence_roundtrip(tmp_path: Path):
    path = tmp_path / "cache.json"
    vec = [1.0] + [0.0] * 383
    sql = "SELECT 1;"

    cache = CacheBridge(
        max_entries=10,
        dimensions=384,
        threshold=0.95,
        persistence_path=str(path),
    )
    cache.store(vec, sql)
    cache.close()

    assert path.exists()
    payload = json.loads(path.read_text(encoding="utf-8"))
    assert payload["dimensions"] == 384
    assert len(payload["entries"]) == 1

    cache2 = CacheBridge(
        max_entries=10,
        dimensions=384,
        threshold=0.95,
        persistence_path=str(path),
    )
    loaded_sql, score, hit = cache2.lookup(vec)
    cache2.close()

    assert hit is True
    assert loaded_sql == sql
    assert score >= 0.99
