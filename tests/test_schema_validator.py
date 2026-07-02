"""Tests for schema-aware SQL validation."""

import pytest

from src.ai.schema_validator import SchemaValidationError, validate_against_schema

SCHEMA = {
    "users": {"id", "status", "region", "created_at"},
    "transactions": {"id", "user_id", "product_id", "quantity", "total_price", "order_date"},
    "products": {"id", "name", "category", "unit_price"},
}


def test_valid_join_passes():
    sql = (
        "SELECT u.status, SUM(t.quantity) AS total_units "
        "FROM users u JOIN transactions t ON u.id = t.user_id "
        "GROUP BY u.status;"
    )
    assert validate_against_schema(sql, SCHEMA) == sql


def test_unknown_table_rejected():
    with pytest.raises(SchemaValidationError, match="Unknown table 'customers'"):
        validate_against_schema("SELECT * FROM customers;", SCHEMA)


def test_unknown_column_rejected():
    with pytest.raises(SchemaValidationError, match="Unknown column 'n'"):
        validate_against_schema("SELECT n FROM users;", SCHEMA)


def test_unknown_qualified_column_rejected():
    with pytest.raises(SchemaValidationError, match="Unknown column"):
        validate_against_schema(
            "SELECT u.nope FROM users u JOIN transactions t ON u.id = t.user_id;",
            SCHEMA,
        )


def test_order_by_select_alias_passes():
    sql = (
        "SELECT u.id, SUM(t.total_price) AS total_spent "
        "FROM users u JOIN transactions t ON u.id = t.user_id "
        "GROUP BY u.id ORDER BY total_spent DESC LIMIT 5;"
    )
    assert validate_against_schema(sql, SCHEMA) == sql


def test_having_select_alias_passes():
    sql = (
        "SELECT u.status, SUM(t.total_price) AS revenue "
        "FROM users u JOIN transactions t ON u.id = t.user_id "
        "GROUP BY u.status HAVING revenue > 1000;"
    )
    assert validate_against_schema(sql, SCHEMA) == sql
