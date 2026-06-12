"""Tests for SQL security guardrails."""

import pytest

from src.ai.guardrails import SecurityViolation, validate


def test_valid_select_passes():
    sql = "SELECT id, name FROM users WHERE status = 'active';"
    assert validate(sql) == sql


def test_drop_blocked():
    with pytest.raises(SecurityViolation, match="Layer 1"):
        validate("DROP TABLE users;")


def test_delete_blocked():
    with pytest.raises(SecurityViolation, match="Layer 1"):
        validate("DELETE FROM users WHERE id = 1;")


def test_update_blocked():
    with pytest.raises(SecurityViolation, match="Layer 1"):
        validate("UPDATE users SET status = 'inactive';")


def test_truncate_blocked():
    with pytest.raises(SecurityViolation, match="Layer 1"):
        validate("TRUNCATE TABLE users;")


def test_alter_blocked():
    with pytest.raises(SecurityViolation, match="Layer 1"):
        validate("ALTER TABLE users ADD COLUMN foo TEXT;")


def test_insert_blocked():
    with pytest.raises(SecurityViolation, match="Layer 2"):
        validate("INSERT INTO users (id, status) VALUES (1, 'active');")


def test_multi_statement_first_select_only():
    sql = "SELECT 1; DROP TABLE users;"
    with pytest.raises(SecurityViolation):
        validate(sql)
