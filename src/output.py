"""Machine-readable query output formats."""

from __future__ import annotations

import csv
import json
import sys
from io import StringIO
from typing import Any


def emit_json(
    query: str,
    sql: str,
    columns: list[str],
    rows: list[tuple[Any, ...]],
    *,
    from_cache: bool,
    explain_rows: list[tuple[Any, ...]] | None = None,
) -> None:
    payload: dict[str, Any] = {
        "query": query,
        "sql": sql,
        "from_cache": from_cache,
        "columns": columns,
        "rows": [list(row) for row in rows],
    }
    if explain_rows is not None:
        payload["explain"] = [list(row) for row in explain_rows]
    json.dump(payload, sys.stdout, indent=2, default=str)
    sys.stdout.write("\n")


def emit_csv(columns: list[str], rows: list[tuple[Any, ...]]) -> None:
    buffer = StringIO()
    writer = csv.writer(buffer)
    if columns:
        writer.writerow(columns)
    for row in rows:
        writer.writerow(row)
    sys.stdout.write(buffer.getvalue())
