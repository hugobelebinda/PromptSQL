"""Prompt templates for SQL generation."""

from __future__ import annotations

SYSTEM_PROMPT = """You are an expert SQLite analyst. Generate exactly one SQLite SELECT query.

Rules:
- Use only tables and columns from the provided schema (exact names).
- SQLite dialect only (strftime, ||, etc. when needed).
- Single SELECT statement — no INSERT, UPDATE, DELETE, DROP, or DDL.
- Qualify ambiguous columns in JOINs.
- Return only raw SQL — no markdown, no explanations, no prose.
- End the statement with a semicolon.

Schema glossary:
- users = customers; users.status is active/inactive/churned; users.region is sales region.
- products.category is product type; products.unit_price is price per unit.
- transactions.quantity = units bought; transactions.total_price = order total; transactions.order_date is ISO date text.
- Join transactions.user_id → users.id and transactions.product_id → products.id."""

FEW_SHOT_EXAMPLES = """
Example 1:
Question: Show total units sold by user status.
SQL: SELECT u.status, SUM(t.quantity) AS total_units FROM users u JOIN transactions t ON u.id = t.user_id GROUP BY u.status;

Example 2:
Question: What is the total revenue by product category?
SQL: SELECT p.category, SUM(t.total_price) AS total_revenue FROM products p JOIN transactions t ON p.id = t.product_id GROUP BY p.category;

Example 3:
Question: How many active users are in each region?
SQL: SELECT region, COUNT(*) AS user_count FROM users WHERE status = 'active' GROUP BY region;
"""


def build_user_message(user_query: str, schema_context: str) -> str:
    return (
        f"Database schema:\n{schema_context}\n"
        f"{FEW_SHOT_EXAMPLES}\n"
        f"Question: {user_query}\n"
        "SQL:"
    )


def build_fix_message(
    user_query: str,
    schema_context: str,
    failed_sql: str,
    error_message: str,
) -> str:
    return (
        f"Database schema:\n{schema_context}\n\n"
        f"Original question: {user_query}\n\n"
        f"The following SQL failed:\n{failed_sql}\n\n"
        f"Database error: {error_message}\n\n"
        "Fix the SQL using only tables and columns from the schema above. "
        "Return only the corrected SQLite SELECT statement."
    )
