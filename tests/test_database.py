"""Tests for database connector and schema introspector."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from src.database.connector import SQLiteConnector, create_connector
from src.database.introspector import SchemaIntrospector


@pytest.fixture
def temp_db(tmp_path: Path) -> Path:
    db_path = tmp_path / "test.db"
    conn = sqlite3.connect(db_path)
    conn.executescript(
        """
        CREATE TABLE users (id INTEGER PRIMARY KEY, status TEXT);
        CREATE TABLE orders (id INTEGER PRIMARY KEY, user_id INTEGER, amount REAL);
        INSERT INTO users VALUES (1, 'active'), (2, 'inactive');
        INSERT INTO orders VALUES (1, 1, 99.5);
        """
    )
    conn.close()
    return db_path


def test_sqlite_connector_execute(temp_db: Path):
    connector = SQLiteConnector(str(temp_db))
    columns, rows = connector.execute("SELECT status, COUNT(*) FROM users GROUP BY status;")
    connector.close()
    assert "status" in columns
    assert len(rows) == 2


def test_sqlite_connector_missing_file():
    with pytest.raises(FileNotFoundError, match="not found"):
        SQLiteConnector("/nonexistent/path.db")


def test_sqlite_connector_bad_sql(temp_db: Path):
    connector = SQLiteConnector(str(temp_db))
    with pytest.raises(RuntimeError, match="SQL execution failed"):
        connector.execute("SELECT no_such_column FROM users;")
    connector.close()


def test_create_connector_sqlite(temp_db: Path):
    connector = create_connector("sqlite", str(temp_db))
    columns, rows = connector.execute("SELECT COUNT(*) FROM users;")
    connector.close()
    assert rows[0][0] == 2


def test_introspector_includes_counts_and_samples(temp_db: Path):
    intro = SchemaIntrospector(str(temp_db))
    text = intro.serialize()
    assert "Table: users" in text
    assert "rows)" in text
    assert "Sample:" in text
    assert "Table: orders" in text
