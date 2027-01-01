import os
import sqlite3
import random
from pathlib import Path
from datetime import date, timedelta

DB_PATH = Path(os.environ.get("FINSIGHT_DB_PATH", str(Path(__file__).parent / "finance.db")))


def get_conn() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db(seed_if_empty: bool = True) -> None:
    conn = get_conn()
    cur = conn.cursor()

    cur.executescript(
        """
        CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS categories (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE,
            color TEXT NOT NULL DEFAULT '#6366f1',
            type TEXT NOT NULL DEFAULT 'expense',
            monthly_budget INTEGER NOT NULL DEFAULT 0
        );

        CREATE TABLE IF NOT EXISTS transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            amount_cents INTEGER NOT NULL,
            type TEXT NOT NULL CHECK(type IN ('expense', 'income', 'savings')),
            category_id INTEGER NOT NULL,
            date TEXT NOT NULL,
            note TEXT DEFAULT '',
            payment_method TEXT DEFAULT 'UPI',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (category_id) REFERENCES categories(id) ON DELETE RESTRICT
        );

        CREATE TABLE IF NOT EXISTS goals (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            target_cents INTEGER NOT NULL,
            current_cents INTEGER NOT NULL DEFAULT 0,
            target_date TEXT NOT NULL,
            color TEXT NOT NULL DEFAULT '#10b981',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS goal_contributions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            goal_id INTEGER NOT NULL,
            amount_cents INTEGER NOT NULL,
            date TEXT NOT NULL,
            note TEXT DEFAULT '',
            FOREIGN KEY (goal_id) REFERENCES goals(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS advisor_cache (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            signature TEXT NOT NULL,
            provider TEXT NOT NULL,
            model TEXT NOT NULL,
            payload TEXT NOT NULL,
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        """
    )

    # Default settings
    defaults = {
        "currency_code": "INR",
        "currency_symbol": "₹",
        "monthly_income_target": "0",
        "theme": "light",
        "llm_provider": "gemini",
        "llm_model": "gemini-2.5-flash",
        "llm_base_url": "",
        "llm_api_key": "",
    }
    for k, v in defaults.items():
        cur.execute("INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)", (k, v))

    ensure_default_categories(conn)
    conn.commit()

    if seed_if_empty:
        count = cur.execute("SELECT COUNT(*) FROM transactions").fetchone()[0]
        if count == 0:
            seed_sample_data(conn)

    conn.close()


def ensure_default_categories(conn: sqlite3.Connection) -> None:
    cur = conn.cursor()
    categories = [
        ("Food & Dining", "#f97316", "expense", 0),
        ("Groceries", "#22c55e", "expense", 0),
        ("Transport", "#3b82f6", "expense", 0),
        ("Housing & Bills", "#8b5cf6", "expense", 0),
        ("Shopping", "#ec4899", "expense", 0),
        ("Entertainment", "#eab308", "expense", 0),
        ("Health", "#14b8a6", "expense", 0),
        ("Salary", "#10b981", "income", 0),
        ("Freelance", "#06b6d4", "income", 0),
        ("Investments", "#6366f1", "savings", 0),
    ]
    for name, color, ctype, budget in categories:
        cur.execute(
            "INSERT OR IGNORE INTO categories (name, color, type, monthly_budget) VALUES (?, ?, ?, ?)",
            (name, color, ctype, budget),
        )


def seed_sample_data(conn: sqlite3.Connection) -> None:
    cur = conn.cursor()
    rng = random.Random(42)

    # Expense & income categories (budgets in minor units / cents-equivalent)
    categories = [
        ("Food & Dining", "#f97316", "expense", 1400000),
        ("Groceries", "#22c55e", "expense", 900000),
        ("Transport", "#3b82f6", "expense", 600000),
        ("Housing & Bills", "#8b5cf6", "expense", 2400000),
        ("Shopping", "#ec4899", "expense", 800000),
        ("Entertainment", "#eab308", "expense", 500000),
        ("Health", "#14b8a6", "expense", 400000),
        ("Salary", "#10b981", "income", 0),
        ("Freelance", "#06b6d4", "income", 0),
        ("Investments", "#6366f1", "savings", 0),
    ]
    cat_ids = {}
    for name, color, ctype, budget in categories:
        cur.execute(
            "INSERT OR IGNORE INTO categories (name, color, type, monthly_budget) VALUES (?, ?, ?, ?)",
            (name, color, ctype, budget),
        )
        cat_ids[name] = cur.execute(
            "SELECT id FROM categories WHERE name = ?", (name,)
        ).fetchone()[0]

    today = date.today()
    start_date = today - timedelta(days=95)

    food_notes = ["Lunch bowl", "Coffee & snacks", "Dinner out", "Takeout biryani", "Bakery", "Team lunch"]
    grocery_notes = ["Fresh veggies", "Weekly groceries", "Milk & pantry", "Fruits & eggs"]
    transport_notes = ["Metro pass", "Cab ride", "Fuel refill", "Auto fare"]
    shopping_notes = ["Headphones", "Running shoes", "Desk lamp", "Books", "Clothing"]
    ent_notes = ["Movie tickets", "Streaming plan", "Concert", "Weekend outing"]
    health_notes = ["Pharmacy", "Gym membership", "Checkup", "Supplements"]

    methods = ["UPI", "Credit Card", "Debit Card", "Cash", "Net Banking"]
    transactions = []

    d = start_date
    while d <= today:
        ds = d.isoformat()
        is_weekend = d.weekday() >= 5

        # Monthly salary on 1st
        if d.day == 1:
            transactions.append((8500000, "income", cat_ids["Salary"], ds, "Monthly salary", "Net Banking"))
            transactions.append((2000000, "expense", cat_ids["Housing & Bills"], ds, "Rent", "Net Banking"))
            transactions.append((1200000, "savings", cat_ids["Investments"], ds, "Monthly index fund SIP", "Net Banking"))

        # Electricity/internet around 5th
        if d.day == 5:
            transactions.append((rng.randint(2400, 3600) * 100, "expense", cat_ids["Housing & Bills"], ds, "Utilities & internet", "UPI"))

        # Occasional freelance income
        if d.day in (14, 24) and rng.random() < 0.65:
            transactions.append((rng.randint(8000, 18000) * 100, "income", cat_ids["Freelance"], ds, "Side project milestone", "Net Banking"))

        # Daily food spend (higher on weekends)
        if rng.random() < (0.95 if is_weekend else 0.78):
            amt = rng.randint(450, 1450) if is_weekend else rng.randint(180, 620)
            transactions.append((amt * 100, "expense", cat_ids["Food & Dining"], ds, rng.choice(food_notes), rng.choice(methods[:3])))

        # Groceries ~2x per week
        if rng.random() < 0.28:
            transactions.append((rng.randint(400, 1500) * 100, "expense", cat_ids["Groceries"], ds, rng.choice(grocery_notes), "UPI"))

        # Transport
        if rng.random() < 0.45:
            transactions.append((rng.randint(120, 680) * 100, "expense", cat_ids["Transport"], ds, rng.choice(transport_notes), "UPI"))

        # Entertainment (mostly weekends)
        if is_weekend and rng.random() < 0.55:
            transactions.append((rng.randint(350, 1600) * 100, "expense", cat_ids["Entertainment"], ds, rng.choice(ent_notes), "Credit Card"))

        # Shopping
        if rng.random() < 0.14:
            transactions.append((rng.randint(700, 3400) * 100, "expense", cat_ids["Shopping"], ds, rng.choice(shopping_notes), "Credit Card"))

        # Health
        if d.day == 10 or rng.random() < 0.05:
            transactions.append((rng.randint(350, 1800) * 100, "expense", cat_ids["Health"], ds, rng.choice(health_notes), "UPI"))

        d += timedelta(days=1)

    cur.executemany(
        """
        INSERT INTO transactions (amount_cents, type, category_id, date, note, payment_method)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        transactions,
    )

    # Sample goals
    goals = [
        ("Emergency Fund", 30000000, 16500000, (today + timedelta(days=240)).isoformat(), "#10b981"),
        ("Japan Trip", 18000000, 7200000, (today + timedelta(days=300)).isoformat(), "#3b82f6"),
        ("New Laptop", 12000000, 8800000, (today + timedelta(days=90)).isoformat(), "#8b5cf6"),
    ]
    for name, target_c, current_c, tdate, color in goals:
        cur.execute(
            "INSERT INTO goals (name, target_cents, current_cents, target_date, color) VALUES (?, ?, ?, ?, ?)",
            (name, target_c, current_c, tdate, color),
        )
        gid = cur.lastrowid
        # Add 3 historical contributions summing to current_c
        c1 = int(current_c * 0.4)
        c2 = int(current_c * 0.35)
        c3 = current_c - c1 - c2
        cur.executemany(
            "INSERT INTO goal_contributions (goal_id, amount_cents, date, note) VALUES (?, ?, ?, ?)",
            [
                (gid, c1, (today - timedelta(days=60)).isoformat(), "Initial transfer"),
                (gid, c2, (today - timedelta(days=30)).isoformat(), "Monthly deposit"),
                (gid, c3, (today - timedelta(days=5)).isoformat(), "Top-up"),
            ],
        )

    conn.commit()
