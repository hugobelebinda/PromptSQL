"""Validate generated SQL against the live database schema."""

from __future__ import annotations

import sqlglot
from sqlglot import exp


class SchemaValidationError(Exception):
    """Raised when SQL references unknown tables or columns."""


def validate_against_schema(
    sql: str, schema: dict[str, set[str]]
) -> str:
    if not schema:
        return sql.strip()

    try:
        parsed = sqlglot.parse_one(sql, read="sqlite")
    except Exception as exc:
        raise SchemaValidationError(f"Could not parse SQL for schema check: {exc}") from exc

    table_names: set[str] = set()
    for table in parsed.find_all(exp.Table):
        if table.name:
            table_names.add(table.name.lower())

    for table in table_names:
        if table not in schema:
            raise SchemaValidationError(
                f"Unknown table '{table}'. Available: {', '.join(sorted(schema))}"
            )

    alias_map = _build_alias_map(parsed, schema)
    select_aliases = _collect_select_aliases(parsed)
    referenced_tables = set(alias_map.values()) | table_names

    for column in parsed.find_all(exp.Column):
        col_name = column.name
        if not col_name or col_name == "*":
            continue

        table_ref = column.table
        if table_ref:
            resolved = alias_map.get(table_ref.lower(), table_ref.lower())
            if resolved not in schema:
                raise SchemaValidationError(f"Unknown table alias '{table_ref}'")
            if col_name not in schema[resolved]:
                raise SchemaValidationError(
                    f"Unknown column '{table_ref}.{col_name}' on table '{resolved}'. "
                    f"Available: {', '.join(sorted(schema[resolved]))}"
                )
        else:
            candidates = [
                tbl
                for tbl in referenced_tables
                if col_name in schema.get(tbl, set())
            ]
            if not candidates:
                if col_name.lower() in select_aliases:
                    continue
                raise SchemaValidationError(
                    f"Unknown column '{col_name}'. "
                    f"Not found on referenced tables: {', '.join(sorted(referenced_tables))}"
                )

    return sql.strip()


def _collect_select_aliases(parsed: exp.Expression) -> set[str]:
    """SELECT aliases (e.g. AS total_spent) may appear in ORDER BY / HAVING."""
    aliases: set[str] = set()
    for select in parsed.find_all(exp.Select):
        for expr in select.expressions:
            if isinstance(expr, exp.Alias) and expr.alias:
                aliases.add(expr.alias.lower())
    return aliases


def _build_alias_map(parsed: exp.Expression, schema: dict[str, set[str]]) -> dict[str, str]:
    alias_map: dict[str, str] = {}

    for table in parsed.find_all(exp.Table):
        name = table.name
        if not name:
            continue
        real_name = name.lower()
        if real_name not in schema:
            continue
        alias_map[real_name] = real_name
        if table.alias:
            alias_map[table.alias.lower()] = real_name

    for from_clause in parsed.find_all(exp.From):
        for node in from_clause.expressions:
            _register_table_node(node, schema, alias_map)

    for join in parsed.find_all(exp.Join):
        _register_table_node(join.this, schema, alias_map)

    return alias_map


def _register_table_node(
    node: exp.Expression | None,
    schema: dict[str, set[str]],
    alias_map: dict[str, str],
) -> None:
    if node is None:
        return
    if isinstance(node, exp.Table):
        real_name = node.name.lower()
        if real_name in schema:
            alias_map[real_name] = real_name
            if node.alias:
                alias_map[node.alias.lower()] = real_name
    elif isinstance(node, exp.Alias) and isinstance(node.this, exp.Table):
        real_name = node.this.name.lower()
        if real_name in schema:
            alias_map[real_name] = real_name
            alias_map[node.alias.lower()] = real_name
