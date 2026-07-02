"""Database connector abstraction."""

from __future__ import annotations

import sqlite3
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any
from urllib.parse import quote


class DatabaseConnector(ABC):
    @abstractmethod
    def execute(self, sql: str) -> tuple[list[str], list[tuple[Any, ...]]]:
        pass

    @abstractmethod
    def close(self) -> None:
        pass


class SQLiteConnector(DatabaseConnector):
    def __init__(self, db_path: str, read_only: bool = True) -> None:
        path = Path(db_path)
        if not path.exists():
            raise FileNotFoundError(
                f"SQLite database not found: {path}\n"
                "Generate it with: python sandbox/generate_mock_db.py"
            )
        if read_only:
            uri = f"file:{quote(str(path.resolve()))}?mode=ro"
            self._conn = sqlite3.connect(uri, uri=True)
        else:
            self._conn = sqlite3.connect(str(path))

    def execute(self, sql: str) -> tuple[list[str], list[tuple[Any, ...]]]:
        try:
            cursor = self._conn.execute(sql)
        except sqlite3.OperationalError as exc:
            raise RuntimeError(f"SQL execution failed: {exc}") from exc
        columns = [desc[0] for desc in cursor.description] if cursor.description else []
        rows = cursor.fetchall()
        return columns, rows

    def explain(self, sql: str) -> tuple[list[str], list[tuple[Any, ...]]]:
        return self.execute(f"EXPLAIN QUERY PLAN {sql.rstrip(';')}")

    def close(self) -> None:
        self._conn.close()


class PostgresConnector(DatabaseConnector):
    """Stub for future PostgreSQL support."""

    def __init__(self, dsn: str) -> None:
        raise NotImplementedError("PostgreSQL connector is not yet implemented.")

    def execute(self, sql: str) -> tuple[list[str], list[tuple[Any, ...]]]:
        raise NotImplementedError

    def close(self) -> None:
        pass


def create_connector(db_type: str, path: str, read_only: bool = True) -> DatabaseConnector:
    if db_type == "sqlite":
        return SQLiteConnector(path, read_only=read_only)
    if db_type == "postgres":
        return PostgresConnector(path)
    raise ValueError(f"Unsupported database type: {db_type}")
