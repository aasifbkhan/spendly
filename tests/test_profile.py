import os
import re
import sys
import tempfile

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import database.db  # noqa: E402

# Importing app runs init_db() and seed_db(), so redirect the database first.
database.db.DB_PATH = os.path.join(tempfile.mkdtemp(), "import.db")

from app import app  # noqa: E402


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(database.db, "DB_PATH", str(tmp_path / "test.db"))
    database.db.init_db()
    database.db.seed_db()
    app.config["TESTING"] = True
    return app.test_client()


def execute(sql, params=()):
    conn = database.db.get_db()
    try:
        row_id = conn.execute(sql, params).lastrowid
        conn.commit()
        return row_id
    finally:
        conn.close()


def add_expense(user_id, amount, category="Food", day="2026-12-05", text="x"):
    execute(
        "INSERT INTO expenses (user_id, amount, category, date, description) "
        "VALUES (?, ?, ?, ?, ?)",
        (user_id, amount, category, day, text),
    )


def sign_in(client, email="demo@spendly.com", password="demo123"):
    client.post("/login", data={"email": email, "password": password})


def new_user(client, name="Asha Rao", email="asha@example.com"):
    user_id = database.db.create_user(name, email, "password123")
    sign_in(client, email, "password123")
    return user_id


def profile(client, query=""):
    response = client.get("/profile" + query)
    assert response.status_code == 200
    return response.get_data(as_text=True)


def stats(html):
    """Return [total spent, transaction count, top category]."""
    return re.findall(r'class="profile-stat-value">(.*?)</p>', html)


def descriptions(html):
    return re.findall(
        r'<td class="profile-nowrap">.*?</td>\s*<td>(.*?)</td>', html, re.S
    )


def test_signed_out_redirects_to_login(client):
    response = client.get("/profile")
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/login")


def test_demo_user_totals(client):
    sign_in(client)
    assert stats(profile(client)) == ["₹6,709.00", "8", "Shopping"]


def test_header_uses_own_account(client):
    user_id = new_user(client)
    execute(
        "UPDATE users SET created_at = ? WHERE id = ?",
        ("2025-03-15 10:00:00", user_id),
    )
    html = profile(client)
    assert "asha@example.com" in html
    assert ">AR</div>" in html
    assert "Member since March 2025" in html
    assert "demo@spendly.com" not in html


def test_new_user_sees_empty_states(client):
    new_user(client)
    html = profile(client)
    assert stats(html) == ["₹0.00", "0", "—"]
    assert "No transactions yet." in html
    assert "No spending to show yet." in html
    assert "<table" not in html
    assert "<progress" not in html


def test_users_only_see_their_own_expenses(client):
    user_id = new_user(client)
    add_expense(user_id, 75, text="Asha only")
    html = profile(client, "?user_id=1")
    assert stats(html) == ["₹75.00", "1", "Food"]
    assert descriptions(html) == ["Asha only"]
    assert "New shoes" not in html


def test_table_shows_ten_newest_but_stats_count_all(client):
    user_id = new_user(client)
    for day in (7, 2, 12, 5, 1, 9, 3, 11, 4, 10, 6, 8):
        add_expense(user_id, 10, day=f"2026-12-{day:02d}", text=f"day {day}")
    html = profile(client)
    assert descriptions(html) == [f"day {d}" for d in range(12, 2, -1)]
    assert stats(html)[:2] == ["₹120.00", "12"]


def test_same_date_lists_latest_entry_first(client):
    user_id = new_user(client)
    add_expense(user_id, 1, text="first")
    add_expense(user_id, 2, text="second")
    assert descriptions(profile(client)) == ["second", "first"]


def test_date_is_formatted_for_display(client):
    user_id = new_user(client)
    add_expense(user_id, 1, day="2026-12-05")
    assert "05 Dec 2026" in profile(client)


def test_categories_are_ordered_and_add_up(client):
    user_id = new_user(client)
    add_expense(user_id, 50, "Transport")
    add_expense(user_id, 100, "Food")
    add_expense(user_id, 100, "Bills")
    add_expense(user_id, 30, "Transport")
    html = profile(client)
    names = re.findall(r'aria-label="(\w+) share of total', html)
    values = re.findall(r'<progress class="profile-bar" value="([\d.]+)"', html)
    assert names == ["Bills", "Food", "Transport"]
    assert sum(map(float, values)) == 280
    assert stats(html) == ["₹280.00", "4", "Bills"]


def test_row_amounts_have_separators_and_two_decimals(client):
    user_id = new_user(client)
    add_expense(user_id, 1234567.5)
    amounts = re.findall(r'class="profile-amount">(₹[^<]*)<', profile(client))
    # One cell in the transactions table, one in the category breakdown.
    assert amounts == ["₹1,234,567.50", "₹1,234,567.50"]


@pytest.mark.parametrize("text", [None, ""])
def test_missing_description_shows_dash(client, text):
    user_id = new_user(client)
    add_expense(user_id, 1, text=text)
    assert descriptions(profile(client)) == ["—"]


def test_deleted_user_is_signed_out(client):
    user_id = new_user(client)
    execute("DELETE FROM users WHERE id = ?", (user_id,))
    response = client.get("/profile")
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/login")
    with client.session_transaction() as session:
        assert "user_id" not in session
