"""SQLite helpers for Spendly: connection, schema and development seed data."""

import os
import sqlite3
from datetime import date

from werkzeug.security import generate_password_hash

DB_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "expense_tracker.db",
)

# (category, amount, description)
SAMPLE_EXPENSES = [
    ("Food", 250.0, "Lunch at cafe"),
    ("Transport", 120.0, "Auto rickshaw fare"),
    ("Bills", 1850.0, "Electricity bill"),
    ("Health", 600.0, "Pharmacy"),
    ("Entertainment", 450.0, "Movie tickets"),
    ("Shopping", 2199.0, "New shoes"),
    ("Other", 300.0, "Gift wrapping and card"),
    ("Food", 940.0, "Weekly groceries"),
]


# Fixed SQL text only: the bounds are still passed through ? placeholders.
DATE_RANGE_SQL = (
    "AND (? IS NULL OR date >= ?) AND (? IS NULL OR date <= ?) "
)


def date_range_params(date_from, date_to):
    """Return the values for the placeholders in DATE_RANGE_SQL."""
    return (date_from, date_from, date_to, date_to)


def get_db():
    """Return a new connection; the caller is responsible for closing it."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    """Create the tables if they do not exist. Safe to call repeatedly."""
    conn = get_db()
    try:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                name          TEXT NOT NULL,
                email         TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                created_at    TEXT DEFAULT (datetime('now'))
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS expenses (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id     INTEGER NOT NULL REFERENCES users (id),
                amount      REAL NOT NULL,
                category    TEXT NOT NULL,
                date        TEXT NOT NULL,
                description TEXT,
                created_at  TEXT DEFAULT (datetime('now'))
            )
            """
        )
        conn.commit()
    finally:
        conn.close()


def create_user(name, email, password):
    """Insert a user. Return the new id, or None if the email is taken."""
    password_hash = generate_password_hash(password)
    conn = get_db()
    try:
        try:
            user_id = conn.execute(
                "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
                (name, email, password_hash),
            ).lastrowid
        except sqlite3.IntegrityError:
            return None
        conn.commit()
        return user_id
    finally:
        conn.close()


def get_user_by_email(email):
    """Return the user row for this email, or None if there is no such user."""
    conn = get_db()
    try:
        return conn.execute(
            "SELECT id, name, email, password_hash FROM users WHERE email = ?",
            (email,),
        ).fetchone()
    finally:
        conn.close()


def get_user_by_id(user_id):
    """Return the user row for this id, or None. Omits the password hash."""
    conn = get_db()
    try:
        return conn.execute(
            "SELECT id, name, email, created_at FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()
    finally:
        conn.close()


def get_expense_stats(user_id, date_from=None, date_to=None):
    """Return one row with the user's total_spent and transaction_count.

    date_from and date_to are inclusive ISO date strings; None means no bound.
    """
    conn = get_db()
    try:
        return conn.execute(
            "SELECT TOTAL(amount) AS total_spent, COUNT(*) AS transaction_count "
            "FROM expenses WHERE user_id = ? " + DATE_RANGE_SQL,
            (user_id, *date_range_params(date_from, date_to)),
        ).fetchone()
    finally:
        conn.close()


def get_category_totals(user_id, date_from=None, date_to=None):
    """Return (category, amount) rows, largest amount first, then by name.

    Date bounds work as in get_expense_stats().
    """
    conn = get_db()
    try:
        return conn.execute(
            "SELECT category, SUM(amount) AS amount FROM expenses "
            "WHERE user_id = ? " + DATE_RANGE_SQL +
            "GROUP BY category ORDER BY amount DESC, category ASC",
            (user_id, *date_range_params(date_from, date_to)),
        ).fetchall()
    finally:
        conn.close()


def get_recent_expenses(user_id, limit=10, date_from=None, date_to=None):
    """Return the user's newest expenses, at most `limit` rows.

    Date bounds work as in get_expense_stats().
    """
    conn = get_db()
    try:
        return conn.execute(
            "SELECT id, date, description, category, amount FROM expenses "
            "WHERE user_id = ? " + DATE_RANGE_SQL +
            "ORDER BY date DESC, id DESC LIMIT ?",
            (user_id, *date_range_params(date_from, date_to), limit),
        ).fetchall()
    finally:
        conn.close()


def seed_db():
    """Insert a demo user and sample expenses, only if there are no users."""
    conn = get_db()
    try:
        if conn.execute("SELECT 1 FROM users LIMIT 1").fetchone():
            return

        user_id = conn.execute(
            "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
            ("Demo User", "demo@spendly.com", generate_password_hash("demo123")),
        ).lastrowid

        # Spread the dates from the 1st of this month up to today.
        today = date.today()
        last = len(SAMPLE_EXPENSES) - 1
        rows = [
            (
                user_id,
                amount,
                category,
                today.replace(day=1 + i * (today.day - 1) // last).isoformat(),
                description,
            )
            for i, (category, amount, description) in enumerate(SAMPLE_EXPENSES)
        ]
        conn.executemany(
            "INSERT INTO expenses (user_id, amount, category, date, description) "
            "VALUES (?, ?, ?, ?, ?)",
            rows,
        )
        conn.commit()
    finally:
        conn.close()
