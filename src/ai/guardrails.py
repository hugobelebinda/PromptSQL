"""SQL security guardrails — regex + AST validation."""

from __future__ import annotations

import re
import sys

import sqlglot
from sqlglot import exp

BLOCKED_PATTERN = re.compile(
    r"\b(DROP|DELETE|ALTER|GRANT|TRUNCATE|UPDATE)\b",
    re.IGNORECASE,
)


class SecurityViolation(Exception):
    """Raised when generated SQL fails security validation."""


def validate(sql: str) -> str:
    if not sql or not sql.strip():
        raise SecurityViolation("Empty SQL statement rejected.")

    if BLOCKED_PATTERN.search(sql):
        _alert_breach("Blocked destructive keyword detected in SQL.")
        raise SecurityViolation("Destructive SQL keyword blocked by Layer 1 regex.")

    try:
        parsed = sqlglot.parse_one(sql, read="sqlite")
    except Exception as exc:
        _alert_breach(f"SQL parse failure: {exc}")
        raise SecurityViolation(f"SQL parse error: {exc}") from exc

    if not isinstance(parsed, exp.Select) and not _is_select_wrapper(parsed):
        _alert_breach(f"Non-SELECT statement type: {type(parsed).__name__}")
        raise SecurityViolation("Only SELECT statements are permitted (Layer 2 AST).")

    return sql.strip()


def _is_select_wrapper(node: exp.Expression) -> bool:
    if isinstance(node, exp.Subquery):
        return isinstance(node.this, exp.Select)
    if isinstance(node, exp.Union):
        return all(
            isinstance(branch, exp.Select) or _is_select_wrapper(branch)
            for branch in node.expressions
        )
    return False


def _alert_breach(message: str) -> None:
    sys.stdout.write("\a")
    sys.stdout.flush()
    sys.stderr.write(f"[SECURITY BREACH] {message}\n")
