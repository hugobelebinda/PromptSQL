"""Database schema introspection for LLM context injection."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from src.config import PROJECT_ROOT


class SchemaIntrospector:
    def __init__(self, db_path: str, db_type: str = "sqlite") -> None:
        self.db_path = db_path
        self.db_type = db_type
        self._hints = self._load_hints()

    def _load_hints(self) -> dict:
        hints_path = PROJECT_ROOT / "sandbox" / "schema_hints.json"
        if hints_path.exists():
            with hints_path.open(encoding="utf-8") as f:
                return json.load(f)
        return {}

    def serialize(self) -> str:
        if self.db_type == "sqlite":
            return self._serialize_sqlite()
        raise NotImplementedError(f"Introspection not implemented for {self.db_type}")

    def _serialize_sqlite(self) -> str:
        conn = sqlite3.connect(self.db_path)
        try:
            tables = conn.execute(
                "SELECT name FROM sqlite_master "
                "WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
            ).fetchall()

            lines: list[str] = []
            for (table_name,) in tables:
                cols = conn.execute(f"PRAGMA table_info({table_name})").fetchall()
                col_defs = ", ".join(f"{c[1]}: {c[2]}" for c in cols)
                count = conn.execute(f"SELECT COUNT(*) FROM {table_name}").fetchone()[0]
                lines.append(f"Table: {table_name} ({count} rows) [{col_defs}]")

                hint = self._hints.get(table_name, {})
                if hint.get("description"):
                    lines.append(f"  Note: {hint['description']}")
                if hint.get("aliases"):
                    lines.append(f"  Also called: {', '.join(hint['aliases'])}")
                for col, desc in hint.get("columns", {}).items():
                    lines.append(f"  {table_name}.{col}: {desc}")

                samples = conn.execute(f"SELECT * FROM {table_name} LIMIT 2").fetchall()
                if samples:
                    sample_cols = [c[1] for c in cols]
                    for row in samples:
                        pairs = ", ".join(
                            f"{sample_cols[i]}={repr(row[i])[:40]}"
                            for i in range(min(len(sample_cols), len(row)))
                        )
                        lines.append(f"  Sample: {pairs}")

            fk_lines = self._foreign_keys_sqlite(conn, tables)
            lines.extend(fk_lines)
            return "\n".join(lines)
        finally:
            conn.close()

    def get_schema_map(self) -> dict[str, set[str]]:
        if self.db_type == "sqlite":
            return self._schema_map_sqlite()
        raise NotImplementedError(f"Schema map not implemented for {self.db_type}")

    def _schema_map_sqlite(self) -> dict[str, set[str]]:
        conn = sqlite3.connect(self.db_path)
        try:
            tables = conn.execute(
                "SELECT name FROM sqlite_master "
                "WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
            ).fetchall()
            schema: dict[str, set[str]] = {}
            for (table_name,) in tables:
                cols = conn.execute(f"PRAGMA table_info({table_name})").fetchall()
                schema[table_name.lower()] = {c[1].lower() for c in cols}
            return schema
        finally:
            conn.close()

    def _foreign_keys_sqlite(
        self, conn: sqlite3.Connection, tables: list[tuple[str]]
    ) -> list[str]:
        fk_lines: list[str] = []
        for (table_name,) in tables:
            fks = conn.execute(f"PRAGMA foreign_key_list({table_name})").fetchall()
            for fk in fks:
                fk_lines.append(
                    f"Foreign Keys: {table_name}.{fk[3]} references {fk[2]}.{fk[4]}"
                )
        return fk_lines
