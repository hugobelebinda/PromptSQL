"""Generate a large e-commerce analytics SQLite database."""

from __future__ import annotations

import random
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent / "mock_analytics.db"

REGIONS = ["Western", "Eastern", "Northern", "Southern"]
STATUSES = ["active", "inactive", "churned"]
CATEGORIES = ["Electronics", "Apparel", "Home", "Sports", "Books", "Luxury", "Jewelry"]

NUM_USERS = 150_000
NUM_PRODUCTS = 2_000
NUM_TRANSACTIONS = 1_200_000
BATCH_SIZE = 10_000

# product_id ranges by tier (inclusive)
TIER_STANDARD = (1, 1_400)       # $5 – $500
TIER_PREMIUM = (1_401, 1_800)    # $500 – $5,000
TIER_LUXURY = (1_801, 2_000)     # $5,000 – $25,000


def _product_price_and_name(pid: int, category: str) -> tuple[str, float]:
    if pid <= TIER_STANDARD[1]:
        tier = "Standard"
        price = round(random.uniform(5.0, 500.0), 2)
    elif pid <= TIER_PREMIUM[1]:
        tier = "Premium"
        price = round(random.uniform(500.0, 5_000.0), 2)
    else:
        tier = "Luxury"
        price = round(random.uniform(5_000.0, 25_000.0), 2)
    return f"{tier} {category} Item {pid}", price


def _pick_product_id() -> int:
    """Weighted selection: most purchases are standard, some premium/luxury."""
    roll = random.random()
    if roll < 0.78:
        return random.randint(*TIER_STANDARD)
    if roll < 0.96:
        return random.randint(*TIER_PREMIUM)
    return random.randint(*TIER_LUXURY)


def _transaction_total(unit_price: float, quantity: int) -> float:
    return round(unit_price * quantity * random.uniform(0.97, 1.03), 2)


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
        CREATE INDEX idx_transactions_price ON transactions(total_price);
        CREATE INDEX idx_users_status ON users(status);
        CREATE INDEX idx_products_category ON products(category);
        CREATE INDEX idx_products_price ON products(unit_price);
        """
    )

    random.seed(42)
    base_date = datetime(2020, 1, 1)

    users = [
        (
            uid,
            random.choice(STATUSES),
            random.choice(REGIONS),
            (base_date + timedelta(days=random.randint(0, 1600))).isoformat(),
        )
        for uid in range(1, NUM_USERS + 1)
    ]
    conn.executemany("INSERT INTO users VALUES (?,?,?,?)", users)

    products: list[tuple] = []
    product_prices: dict[int, float] = {}
    for pid in range(1, NUM_PRODUCTS + 1):
        if pid > TIER_PREMIUM[1]:
            category = random.choice(["Luxury", "Jewelry", "Electronics", "Home"])
        elif pid > TIER_STANDARD[1]:
            category = random.choice(CATEGORIES)
        else:
            category = random.choice(
                [c for c in CATEGORIES if c not in {"Luxury", "Jewelry"}]
            )
        name, price = _product_price_and_name(pid, category)
        products.append((pid, name, category, price))
        product_prices[pid] = price
    conn.executemany("INSERT INTO products VALUES (?,?,?,?)", products)

    batch: list[tuple] = []
    for tid in range(1, NUM_TRANSACTIONS + 1):
        uid = random.randint(1, NUM_USERS)
        pid = _pick_product_id()
        unit_price = product_prices[pid]

        if pid > TIER_PREMIUM[1]:
            qty = random.randint(1, 2)
        elif pid > TIER_STANDARD[1]:
            qty = random.randint(1, 5)
        else:
            qty = random.randint(1, 12)

        total = _transaction_total(unit_price, qty)
        order_date = (base_date + timedelta(days=random.randint(0, 1800))).isoformat()
        batch.append((tid, uid, pid, qty, total, order_date))

        if len(batch) >= BATCH_SIZE:
            conn.executemany("INSERT INTO transactions VALUES (?,?,?,?,?,?)", batch)
            batch.clear()

    if batch:
        conn.executemany("INSERT INTO transactions VALUES (?,?,?,?,?,?)", batch)

    conn.commit()
    conn.close()
    print(
        f"Created {DB_PATH} with {NUM_USERS:,} users, "
        f"{NUM_PRODUCTS:,} products, {NUM_TRANSACTIONS:,} transactions."
    )


if __name__ == "__main__":
    main()
