"""Startup checks before running queries."""

from __future__ import annotations

from pathlib import Path

import requests

from src.config import cache_lib_path


def check_cache_lib() -> None:
    lib = cache_lib_path()
    if not lib.exists():
        raise FileNotFoundError(
            f"Cache library not found at {lib}. Run 'make build' first."
        )


def check_database(db_path: str) -> None:
    path = Path(db_path)
    if not path.exists():
        raise FileNotFoundError(
            f"Database not found: {path}\n"
            "Generate it with: python sandbox/generate_mock_db.py"
        )


def check_ollama(ollama_url: str, model: str, timeout: int = 5) -> None:
    """Warn-only check; raises RuntimeError if Ollama is unreachable."""
    url = ollama_url.rstrip("/")
    try:
        response = requests.get(f"{url}/api/tags", timeout=timeout)
        response.raise_for_status()
    except requests.exceptions.RequestException as exc:
        raise RuntimeError(
            f"Ollama is unreachable at {url}. "
            "Start it with `ollama serve` and pull your model."
        ) from exc

    try:
        tags = response.json().get("models", [])
        names = {m.get("name", "").split(":")[0] for m in tags}
        model_base = model.split(":")[0]
        if model_base not in names and model not in {m.get("name") for m in tags}:
            raise RuntimeError(
                f"Model '{model}' not found in Ollama. Pull it with: ollama pull {model}"
            )
    except (ValueError, KeyError):
        pass
