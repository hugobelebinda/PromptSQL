"""Python ctypes interface to the native vector cache shared library."""

from __future__ import annotations

import atexit
import json
import os
from ctypes import CDLL, POINTER, c_char_p, c_float, c_int
from pathlib import Path
from typing import Optional


def _project_root() -> Path:
    return Path(__file__).resolve().parents[2]


def _resolve_lib_path(lib_path: Optional[str] = None) -> Path:
    if lib_path:
        return Path(lib_path)
    env_path = os.environ.get("PROMPTSQL_CACHE_LIB")
    if env_path:
        return Path(env_path)
    return _project_root() / "src" / "cache" / "libcache.so"


class CacheBridge:
    """High-level wrapper around the C vector cache engine."""

    _lib: Optional[CDLL] = None
    _initialized = False

    def __init__(
        self,
        max_entries: int,
        dimensions: int,
        threshold: float = 0.95,
        lib_path: Optional[str] = None,
        persistence_path: Optional[str] = None,
    ) -> None:
        self.threshold = threshold
        self.dimensions = dimensions
        self.persistence_path = Path(persistence_path) if persistence_path else None
        self._entries: list[tuple[list[float], str]] = []
        self._load_library(lib_path)
        result = self._lib.init_cache(c_int(max_entries), c_int(dimensions))
        if result != 0:
            raise RuntimeError("Failed to initialize vector cache")
        self._load_from_disk()
        CacheBridge._initialized = True
        atexit.register(self.close)

    @classmethod
    def _load_library(cls, lib_path: Optional[str] = None) -> None:
        if cls._lib is not None:
            return

        path = _resolve_lib_path(lib_path)
        if not path.exists():
            raise FileNotFoundError(
                f"Cache library not found at {path}. Run 'make build' first."
            )

        lib = CDLL(str(path))

        lib.init_cache.argtypes = [c_int, c_int]
        lib.init_cache.restype = c_int

        lib.cache_add.argtypes = [POINTER(c_float), c_char_p]
        lib.cache_add.restype = c_int

        lib.cache_lookup.argtypes = [
            POINTER(c_float),
            c_float,
            c_char_p,
            c_int,
            POINTER(c_float),
        ]
        lib.cache_lookup.restype = c_int

        lib.cache_get_count.argtypes = []
        lib.cache_get_count.restype = c_int

        lib.free_cache.argtypes = []
        lib.free_cache.restype = None

        cls._lib = lib

    def _pack_vector(self, embedding: list[float]) -> POINTER(c_float):
        if len(embedding) != self.dimensions:
            raise ValueError(
                f"Expected {self.dimensions}-dim vector, got {len(embedding)}"
            )
        arr = (c_float * self.dimensions)(*embedding)
        return arr

    def lookup(self, embedding: list[float]) -> tuple[Optional[str], float, bool]:
        """Return (sql, score, is_hit)."""
        from ctypes import create_string_buffer

        vec = self._pack_vector(embedding)
        score = c_float(0.0)
        buf = create_string_buffer(8192)
        idx = self._lib.cache_lookup(
            vec,
            c_float(self.threshold),
            buf,
            c_int(8192),
            score,
        )
        matched_sql = buf.value.decode("utf-8") if buf.value else None
        hit = idx >= 0
        return matched_sql, float(score.value), hit

    def store(self, embedding: list[float], sql: str) -> int:
        vec = self._pack_vector(embedding)
        entry_id = self._lib.cache_add(vec, sql.encode("utf-8"))
        if entry_id < 0:
            raise RuntimeError("Failed to store cache entry")
        self._entries.append((list(embedding), sql))
        return entry_id

    def count(self) -> int:
        return int(self._lib.cache_get_count())

    def _load_from_disk(self) -> None:
        if self.persistence_path is None or not self.persistence_path.exists():
            return
        try:
            with self.persistence_path.open(encoding="utf-8") as f:
                payload = json.load(f)
        except (OSError, json.JSONDecodeError):
            return

        if payload.get("dimensions") != self.dimensions:
            return

        for item in payload.get("entries", []):
            embedding = item.get("embedding")
            sql = item.get("sql")
            if not isinstance(embedding, list) or not isinstance(sql, str):
                continue
            if len(embedding) != self.dimensions:
                continue
            try:
                self.store(embedding, sql)
            except RuntimeError:
                break

    def _save_to_disk(self) -> None:
        if self.persistence_path is None:
            return
        self.persistence_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "dimensions": self.dimensions,
            "entries": [
                {"embedding": embedding, "sql": sql}
                for embedding, sql in self._entries
            ],
        }
        tmp_path = self.persistence_path.with_suffix(".tmp")
        with tmp_path.open("w", encoding="utf-8") as f:
            json.dump(payload, f)
        tmp_path.replace(self.persistence_path)

    def close(self) -> None:
        if CacheBridge._lib is not None and CacheBridge._initialized:
            self._save_to_disk()
            CacheBridge._lib.free_cache()
            CacheBridge._initialized = False

    def __del__(self) -> None:
        try:
            self.close()
        except Exception:
            pass

    def __enter__(self) -> "CacheBridge":
        return self

    def __exit__(self, *args: object) -> None:
        self.close()
