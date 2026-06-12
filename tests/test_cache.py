"""Tests for the C vector cache engine and Python bridge."""

from __future__ import annotations

import math
import subprocess
from pathlib import Path

import pytest

from src.cache.cache_bridge import CacheBridge

PROJECT_ROOT = Path(__file__).resolve().parents[1]
LIB_PATH = PROJECT_ROOT / "src" / "cache" / "libcache.so"
DIMS = 4
THRESHOLD = 0.95


@pytest.fixture(scope="module", autouse=True)
def build_lib():
    if not LIB_PATH.exists():
        subprocess.run(["make", "build"], cwd=PROJECT_ROOT, check=True)


def _unit_vector(axis: int) -> list[float]:
    v = [0.0] * DIMS
    v[axis] = 1.0
    return v


def test_cache_hit_on_identical_vector():
    with CacheBridge(max_entries=10, dimensions=DIMS, threshold=THRESHOLD) as cache:
        vec = _unit_vector(0)
        cache.store(vec, "SELECT 1;")
        sql, score, hit = cache.lookup(vec)
        assert hit is True
        assert sql == "SELECT 1;"
        assert score == pytest.approx(1.0, abs=1e-5)


def test_cache_miss_on_orthogonal_vector():
    with CacheBridge(max_entries=10, dimensions=DIMS, threshold=THRESHOLD) as cache:
        cache.store(_unit_vector(0), "SELECT 1;")
        sql, score, hit = cache.lookup(_unit_vector(1))
        assert hit is False
        assert sql is None
        assert score < THRESHOLD


def test_dimension_mismatch_raises():
    with CacheBridge(max_entries=10, dimensions=DIMS, threshold=THRESHOLD) as cache:
        with pytest.raises(ValueError, match="Expected 4-dim"):
            cache.lookup([1.0, 0.0])


def test_free_and_reinit_cycle():
    for _ in range(100):
        with CacheBridge(max_entries=5, dimensions=DIMS, threshold=THRESHOLD) as cache:
            cache.store(_unit_vector(0), "SELECT 1;")
            _, _, hit = cache.lookup(_unit_vector(0))
            assert hit is True


def test_cosine_orthogonal_score():
    with CacheBridge(max_entries=10, dimensions=DIMS, threshold=THRESHOLD) as cache:
        cache.store(_unit_vector(0), "SELECT 1;")
        _, score, _ = cache.lookup(_unit_vector(1))
        assert score == pytest.approx(0.0, abs=1e-5)


def test_cache_count():
    with CacheBridge(max_entries=10, dimensions=DIMS, threshold=THRESHOLD) as cache:
        assert cache.count() == 0
        cache.store(_unit_vector(0), "SELECT 1;")
        cache.store(_unit_vector(1), "SELECT 2;")
        assert cache.count() == 2
