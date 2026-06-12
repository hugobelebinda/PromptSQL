"""Configuration loading, validation, and path resolution."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]

_REQUIRED_KEYS = {
    "database": ("type", "path"),
    "ai": ("embedding_model", "embedding_dimensions"),
    "cache": ("similarity_threshold", "max_entries"),
}


def resolve_path(path: str | Path, base: Path | None = None) -> Path:
    """Resolve a path relative to project root when not absolute."""
    p = Path(path)
    if p.is_absolute():
        return p.resolve()
    root = base or PROJECT_ROOT
    return (root / p).resolve()


def load_config(config_path: str | Path) -> dict[str, Any]:
    path = resolve_path(config_path)
    if not path.exists():
        raise FileNotFoundError(f"Config not found: {path}")
    with path.open(encoding="utf-8") as f:
        raw = json.load(f)
    return normalize_config(raw)


def normalize_config(config: dict[str, Any]) -> dict[str, Any]:
    """Validate required keys and resolve filesystem paths."""
    for section, keys in _REQUIRED_KEYS.items():
        if section not in config:
            raise ValueError(f"Missing config section: {section}")
        for key in keys:
            if key not in config[section]:
                raise ValueError(f"Missing config key: {section}.{key}")

    ai = config["ai"]
    ai.setdefault("provider", "ollama")
    ai.setdefault("ollama_url", "http://localhost:11434")
    ai.setdefault("llm_model", "deepseek-coder:6.7b")
    ai.setdefault("timeout", 120)

    db = config["database"]
    db["path"] = str(resolve_path(db["path"]))

    return config


def cache_lib_path() -> Path:
    env = __import__("os").environ.get("PROMPTSQL_CACHE_LIB")
    if env:
        return Path(env).resolve()
    return PROJECT_ROOT / "src" / "cache" / "libcache.so"
