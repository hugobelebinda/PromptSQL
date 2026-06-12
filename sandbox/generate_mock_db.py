"""Generate a 500k-row e-commerce analytics SQLite database."""

from __future__ import annotations

import random
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent / "mock_analytics.db"

REGIONS = ["Western", "Eastern", "Northern", "Southern"]
STATUSES = ["active", "inactive", "churned"]
CATEGORIES = ["Electronics", "Apparel", "Home", "Sports", "Books"]


def main() -> None:
    if DB_PATH.exists():
        DB_PATH.unlink()

    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=OFF")

    conn.executescript(
        """
        CREATE TABLE users (
            id INTEGER PRIMARY KEY,
            status TEXT NOT NULL,
            region TEXT NOT NULL,
            created_at TEXT NOT NULL
        );

        CREATE TABLE products (
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            category TEXT NOT NULL,
            unit_price REAL NOT NULL
        );

        CREATE TABLE transactions (
            id INTEGER PRIMARY KEY,
            user_id INTEGER NOT NULL,
            product_id INTEGER NOT NULL,
            quantity INTEGER NOT NULL,
            total_price REAL NOT NULL,
            order_date TEXT NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users(id),
            FOREIGN KEY (product_id) REFERENCES products(id)
        );

        CREATE INDEX idx_transactions_user ON transactions(user_id);
        CREATE INDEX idx_transactions_date ON transactions(order_date);
        CREATE INDEX idx_users_status ON users(status);
        """
    )

    random.seed(42)
    base_date = datetime(2020, 1, 1)

    # 50k users
    users = []
    for uid in range(1, 50_001):
        users.append(
            (
                uid,
                random.choice(STATUSES),
                random.choice(REGIONS),
                (base_date + timedelta(days=random.randint(0, 1400))).isoformat(),
            )
        )
    conn.executemany("INSERT INTO users VALUES (?,?,?,?)", users)

    # 500 products
    products = []
    for pid in range(1, 501):
        cat = random.choice(CATEGORIES)
        products.append(
            (
                pid,
                f"{cat} Item {pid}",
                cat,
                round(random.uniform(5.0, 500.0), 2),
            )
        )
    conn.executemany("INSERT INTO products VALUES (?,?,?,?)", products)

    # 450k transactions (batched)
    batch: list[tuple] = []
    batch_size = 10_000
    tid = 1
    for _ in range(450_000):
        uid = random.randint(1, 50_000)
        pid = random.randint(1, 500)
        qty = random.randint(1, 10)
        price = round(random.uniform(10.0, 2000.0), 2)
        order_date = (base_date + timedelta(days=random.randint(0, 1600))).isoformat()
        batch.append((tid, uid, pid, qty, price, order_date))
        tid += 1
        if len(batch) >= batch_size:
            conn.executemany("INSERT INTO transactions VALUES (?,?,?,?,?,?)", batch)
            batch.clear()
    if batch:
        conn.executemany("INSERT INTO transactions VALUES (?,?,?,?,?,?)", batch)

    conn.commit()
    conn.close()
    print(f"Created {DB_PATH} with 50k users, 500 products, 450k transactions.")


if __name__ == "__main__":
    main()
