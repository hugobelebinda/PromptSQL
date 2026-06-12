"""Tests for configuration loading."""

from __future__ import annotations

from pathlib import Path

import pytest

from src.config import load_config, normalize_config, resolve_path

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_resolve_path_relative():
    p = resolve_path("./sandbox/mock_analytics.db")
    assert p.is_absolute()
    assert p.name == "mock_analytics.db"


def test_normalize_config_requires_sections():
    with pytest.raises(ValueError, match="database"):
        normalize_config({})


def test_load_config_from_project():
    cfg = load_config(PROJECT_ROOT / "config.json")
    assert cfg["ai"]["provider"] == "ollama"
    assert "timeout" in cfg["ai"]
