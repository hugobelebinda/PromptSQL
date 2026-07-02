"""Per-query CLI options."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class QueryOptions:
    dry_run: bool = False
    explain: bool = False
    output_format: str = "table"  # table | json | csv
