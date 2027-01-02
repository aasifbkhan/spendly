"""Spec tests for .claude/specs/06-date-filter-profile.md.

Error message wording is not fixed by the spec, so an error is detected as
visible text that the unfiltered page does not have.
"""

import hashlib
import os
import re
import sys
import tempfile
from collections import Counter
from html.parser import HTMLParser

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import database.db  # noqa: E402

REAL_DB = os.path.join(ROOT, "expense_tracker.db")


def file_digest(path):
    if not os.path.exists(path):
        return None
    with open(path, "rb") as handle:
        return hashlib.sha256(handle.read()).hexdigest()


# Taken before app is imported, so that an import-time write would show up.
REAL_DB_DIGEST = file_digest(REAL_DB)

# Importing app runs init_db() and seed_db(), so redirect the database first.
database.db.DB_PATH = os.path.join(tempfile.mkdtemp(), "import.db")

from flask import url_for  # noqa: E402

from app import app  # noqa: E402

PASSWORD = "password123"
EMAIL = "asha@example.com"
OTHER_EMAIL = "ravi@example.com"

NO_TX_FILTERED = "No transactions in this date range."
NO_SPEND_FILTERED = "No spending in this date range."
NO_TX = "No transactions yet."
NO_SPEND = "No spending to show yet."

# (date, category, amount, description)
EXPENSES = [
    ("2026-01-31", "Bills", 1000.0, "jan end"),
    ("2026-02-01", "Food", 100.0, "feb first"),
    ("2026-02-15", "Transport", 200.5, "feb mid"),
    ("2026-02-28", "Food", 300.0, "feb last"),
    ("2026-03-01", "Shopping", 5000.0, "mar first"),
]

ALL_STATS = ["₹6,600.50", "5", "Shopping"]
ALL_DESCRIPTIONS = ["mar first", "feb last", "feb mid", "feb first", "jan end"]
ALL_CATEGORIES = [
    ("Shopping", "₹5,000.00"),
    ("Bills", "₹1,000.00"),
    ("Food", "₹400.00"),
    ("Transport", "₹200.50"),
]


# --------------------------------------------------------------------------- #
# HTML helpers                                                                 #
# --------------------------------------------------------------------------- #

VOID_TAGS = {
    "area", "base", "br", "col", "embed", "hr", "img", "input", "link",
    "meta", "source", "track", "wbr",
}


class Node:
    def __init__(self, tag, attrs=None, parent=None):
        self.tag = tag
        self.attrs = dict(attrs or {})
        self.parent = parent
        self.children = []

    def walk(self):
        yield self
        for child in self.children:
            if isinstance(child, Node):
                yield from child.walk()

    def find_all(self, tag=None, cls=None):
        return [
            node
            for node in self.walk()
            if (tag is None or node.tag == tag)
            and (cls is None or cls in (node.attrs.get("class") or "").split())
        ]

    def strings(self):
        for child in self.children:
            if isinstance(child, Node):
                if child.tag not in ("script", "style"):
                    yield from child.strings()
            elif child.strip():
                yield " ".join(child.split())

    def text(self):
        return " ".join(self.strings())


class TreeBuilder(HTMLParser):
    def __init__(self):
        super().__init__()
        self.root = Node("document")
        self.current = self.root

    def handle_starttag(self, tag, attrs):
        node = Node(tag, attrs, self.current)
        self.current.children.append(node)
        if tag not in VOID_TAGS:
            self.current = node

    def handle_startendtag(self, tag, attrs):
        self.current.children.append(Node(tag, attrs, self.current))

    def handle_endtag(self, tag):
        node = self.current
        while node is not self.root and node.tag != tag:
            node = node.parent
        if node is not self.root:
            self.current = node.parent

    def handle_data(self, data):
        self.current.children.append(data)


class Page:
    def __init__(self, html):
        self.html = html
        builder = TreeBuilder()
        builder.feed(html)
        builder.close()
        self.root = builder.root
        mains = self.root.find_all("main")
        assert mains, "Expected the page to extend base.html, with a <main>"
        self.main = mains[0]

    @property
    def stats(self):
        """[total spent, transaction count, top category]."""
        return [n.text() for n in self.main.find_all(cls="profile-stat-value")]

    @property
    def rows(self):
        """One [date, description, category, amount] list per table row."""
        rows = [
            [cell.text() for cell in row.find_all("td")]
            for row in self.main.find_all("tr")
        ]
        return [row for row in rows if row]

    @property
    def descriptions(self):
        return [row[1] for row in self.rows]

    @property
    def categories(self):
        """(name, amount) pairs in the order shown."""
        pairs = []
        for breakdown in self.main.find_all(cls="profile-breakdown"):
            for item in breakdown.find_all("li"):
                spans = item.find_all("span")
                pairs.append((spans[0].text(), spans[1].text()))
        return pairs

    @property
    def strings(self):
        return Counter(self.main.strings())

    def date_input(self, name):
        found = [
            n for n in self.main.find_all("input")
            if n.attrs.get("name") == name
        ]
        assert len(found) == 1, f"Expected exactly one input named {name!r}"
        return found[0]

    def filled(self):
        """The (from, to) values shown in the filter inputs."""
        return tuple(
            self.date_input(name).attrs.get("value") or ""
            for name in ("from", "to")
        )


def money(text):
    return float(text.replace("₹", "").replace(",", ""))


# --------------------------------------------------------------------------- #
# Database helpers and fixtures                                                #
# --------------------------------------------------------------------------- #


def run_sql(sql, params=()):
    conn = database.db.get_db()
    try:
        rows = conn.execute(sql, params).fetchall()
        conn.commit()
        return [tuple(row) for row in rows]
    finally:
        conn.close()


def add_expense(user_id, day, category="Food", amount=10.0, text="x"):
    run_sql(
        "INSERT INTO expenses (user_id, amount, category, date, description) "
        "VALUES (?, ?, ?, ?, ?)",
        (user_id, amount, category, day, text),
    )


def snapshot():
    return (
        run_sql("SELECT * FROM users ORDER BY id"),
        run_sql("SELECT * FROM expenses ORDER BY id"),
    )


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(database.db, "DB_PATH", str(tmp_path / "test.db"))
    monkeypatch.setitem(app.config, "TESTING", True)
    database.db.init_db()
    return app.test_client()


def sign_in(client, email):
    response = client.post(
        "/login", data={"email": email, "password": PASSWORD}
    )
    assert response.status_code == 302, "Expected sign in to succeed"


@pytest.fixture
def user_id(client):
    """A signed-in user with no expenses."""
    new_id = database.db.create_user("Asha Rao", EMAIL, PASSWORD)
    sign_in(client, EMAIL)
    return new_id


@pytest.fixture
def other_id(client):
    """A second user with expenses on the same dates as EXPENSES."""
    new_id = database.db.create_user("Ravi Iyer", OTHER_EMAIL, PASSWORD)
    for day, _, _, _ in EXPENSES:
        add_expense(new_id, day, "Health", 99999.0, f"private {day}")
    return new_id


@pytest.fixture
def data(user_id, other_id):
    """The signed-in user with EXPENSES, alongside another user's rows."""
    for day, category, amount, text in EXPENSES:
        add_expense(user_id, day, category, amount, text)
    return user_id


def view(client, query=None):
    response = client.get("/profile", query_string=query)
    assert response.status_code == 200, f"Expected 200 for query {query!r}"
    return Page(response.get_data(as_text=True))


def assert_same_figures(page, expected):
    assert page.stats == expected.stats, "Summary stats differ"
    assert page.rows == expected.rows, "Transactions differ"
    assert page.categories == expected.categories, "Breakdown differs"


def assert_error_and_unfiltered(page, unfiltered):
    assert_same_figures(page, unfiltered)
    assert page.strings - unfiltered.strings, "Expected an error message"
    assert not unfiltered.strings - page.strings, (
        "Expected all of the unfiltered page to remain"
    )


def assert_no_error(page, unfiltered):
    assert_same_figures(page, unfiltered)
    assert page.strings == unfiltered.strings, "Did not expect an error"


# --------------------------------------------------------------------------- #
# Filtering                                                                    #
# --------------------------------------------------------------------------- #


class TestUnfiltered:
    def test_profile_without_query_shows_all_expenses(self, client, data):
        page = view(client)

        assert page.stats == ALL_STATS
        assert page.descriptions == ALL_DESCRIPTIONS
        assert page.categories == ALL_CATEGORIES
        assert page.filled() == ("", "")

    @pytest.mark.parametrize(
        "query", ["from=&to=", "from=", "to="], ids=["both", "from", "to"]
    )
    def test_profile_empty_parameters_show_all_without_error(
        self, client, data, query
    ):
        assert_no_error(view(client, query), view(client))

    def test_profile_without_expenses_keeps_original_empty_states(
        self, client, user_id
    ):
        page = view(client, "from=&to=")

        assert NO_TX in page.main.text()
        assert NO_SPEND in page.main.text()
        assert NO_TX_FILTERED not in page.main.text()
        assert NO_SPEND_FILTERED not in page.main.text()


class TestRanges:
    @pytest.mark.parametrize(
        "query, stats, descriptions, categories",
        [
            pytest.param(
                {"from": "2026-02-01", "to": "2026-02-28"},
                ["₹600.50", "3", "Food"],
                ["feb last", "feb mid", "feb first"],
                [("Food", "₹400.00"), ("Transport", "₹200.50")],
                id="both-bounds-inclusive",
            ),
            pytest.param(
                {"from": "2026-02-15"},
                ["₹5,500.50", "3", "Shopping"],
                ["mar first", "feb last", "feb mid"],
                [
                    ("Shopping", "₹5,000.00"),
                    ("Food", "₹300.00"),
                    ("Transport", "₹200.50"),
                ],
                id="from-only",
            ),
            pytest.param(
                {"to": "2026-02-15"},
                ["₹1,300.50", "3", "Bills"],
                ["feb mid", "feb first", "jan end"],
                [
                    ("Bills", "₹1,000.00"),
                    ("Transport", "₹200.50"),
                    ("Food", "₹100.00"),
                ],
                id="to-only",
            ),
            pytest.param(
                {"from": "2026-02-15", "to": "2026-02-15"},
                ["₹200.50", "1", "Transport"],
                ["feb mid"],
                [("Transport", "₹200.50")],
                id="same-day",
            ),
            pytest.param(
                {"from": "2026-02-15", "to": ""},
                ["₹5,500.50", "3", "Shopping"],
                ["mar first", "feb last", "feb mid"],
                [
                    ("Shopping", "₹5,000.00"),
                    ("Food", "₹300.00"),
                    ("Transport", "₹200.50"),
                ],
                id="from-with-empty-to",
            ),
            pytest.param(
                {"from": "", "to": "2026-01-31"},
                ["₹1,000.00", "1", "Bills"],
                ["jan end"],
                [("Bills", "₹1,000.00")],
                id="to-with-empty-from",
            ),
        ],
    )
    def test_profile_range_limits_every_section(
        self, client, data, query, stats, descriptions, categories
    ):
        page = view(client, query)

        assert page.stats == stats
        assert page.descriptions == descriptions
        assert page.categories == categories
        assert page.filled() == (query.get("from", ""), query.get("to", ""))
        total = sum(money(amount) for _, amount in page.categories)
        assert total == pytest.approx(money(page.stats[0])), (
            "Category amounts must add up to the total spent"
        )
        assert "private" not in page.html, "Another user's expenses leaked"

    def test_profile_range_covering_everything_matches_unfiltered(
        self, client, data
    ):
        page = view(client, {"from": "2000-01-01", "to": "2099-12-31"})

        assert_no_error(page, view(client))

    def test_profile_spaces_around_dates_are_trimmed(self, client, data):
        page = view(client, {"from": " 2026-02-15 ", "to": "  "})

        assert page.descriptions == ["mar first", "feb last", "feb mid"]
        assert page.filled() == ("2026-02-15", "")

    def test_profile_leap_day_is_a_valid_date(self, client, user_id):
        add_expense(user_id, "2024-02-29", text="leap")
        add_expense(user_id, "2024-03-01", text="after")

        page = view(client, {"from": "2024-02-29", "to": "2024-02-29"})

        assert page.descriptions == ["leap"]

    def test_profile_range_across_years_orders_correctly(
        self, client, user_id
    ):
        for day in ("2025-11-30", "2025-12-31", "2026-01-01", "2026-02-01"):
            add_expense(user_id, day, text=day)

        page = view(client, {"from": "2025-12-31", "to": "2026-01-01"})

        assert page.descriptions == ["2026-01-01", "2025-12-31"]

    def test_profile_range_shows_ten_newest_and_counts_all(
        self, client, user_id
    ):
        for day in (7, 2, 12, 5, 1, 9, 3, 11, 4, 10, 6, 8):
            add_expense(user_id, f"2026-06-{day:02d}", text=f"day {day}")
        add_expense(user_id, "2026-05-31", amount=500, text="before")
        add_expense(user_id, "2026-07-01", amount=500, text="after")

        page = view(client, {"from": "2026-06-01", "to": "2026-06-30"})

        assert page.descriptions == [f"day {d}" for d in range(12, 2, -1)]
        assert page.stats[:2] == ["₹120.00", "12"]
        assert page.categories == [("Food", "₹120.00")]

    def test_profile_older_range_is_not_hidden_by_newer_rows(
        self, client, user_id
    ):
        add_expense(user_id, "2025-01-10", text="old")
        for day in range(1, 13):
            add_expense(user_id, f"2026-06-{day:02d}", text="new")

        page = view(client, {"to": "2025-12-31"})

        assert page.descriptions == ["old"]
        assert page.stats[1] == "1"


class TestEmptyRange:
    @pytest.mark.parametrize(
        "query",
        [
            {"from": "2030-01-01", "to": "2030-12-31"},
            {"from": "2030-01-01"},
            {"to": "2000-01-01"},
        ],
        ids=["both", "from-only", "to-only"],
    )
    def test_profile_empty_range_shows_zeroes_and_range_messages(
        self, client, data, query
    ):
        page = view(client, query)
        text = page.main.text()

        assert page.stats == ["₹0.00", "0", "—"]
        assert page.rows == []
        assert page.categories == []
        assert NO_TX_FILTERED in text
        assert NO_SPEND_FILTERED in text
        assert NO_TX not in text
        assert NO_SPEND not in text

    def test_profile_filter_leaves_account_header_unchanged(
        self, client, data
    ):
        run_sql(
            "UPDATE users SET created_at = ? WHERE id = ?",
            ("2025-03-15 10:00:00", data),
        )

        page = view(client, {"from": "2030-01-01"})

        for expected in ("Asha Rao", EMAIL, "Member since March 2025"):
            assert expected in page.main.text(), f"Header lacks {expected!r}"


# --------------------------------------------------------------------------- #
# Validation                                                                   #
# --------------------------------------------------------------------------- #

INVALID_VALUES = [
    "abc",
    "2026-02-30",
    "2025-02-29",
    "2026-13-01",
    "2026-00-10",
    "2026-2-1",
    "01-02-2026",
    "2026/02/01",
    "20260201",
    "2026-W06-1",
    "2026-02-01T00:00:00",
    "2026-02-01' OR '1'='1",
    "2026-02-01; DROP TABLE expenses; --",
    "9" * 5000,
]


def short_id(value):
    return value if len(value) < 50 else "very-long"


class TestValidation:
    @pytest.mark.parametrize("bound", ["from", "to"])
    @pytest.mark.parametrize("value", INVALID_VALUES, ids=short_id)
    def test_profile_invalid_date_shows_error_and_all_data(
        self, client, data, bound, value
    ):
        assert_error_and_unfiltered(
            view(client, {bound: value}), view(client)
        )

    @pytest.mark.parametrize(
        "query",
        [
            {"from": "2026-02-15", "to": "abc"},
            {"from": "abc", "to": "2026-02-15"},
        ],
        ids=["bad-to", "bad-from"],
    )
    def test_profile_one_invalid_bound_drops_the_whole_filter(
        self, client, data, query
    ):
        assert_error_and_unfiltered(view(client, query), view(client))

    @pytest.mark.parametrize(
        "start, end",
        [("2026-02-28", "2026-02-01"), ("2026-02-02", "2026-02-01")],
        ids=["weeks-apart", "one-day-apart"],
    )
    def test_profile_from_after_to_shows_error_and_all_data(
        self, client, data, start, end
    ):
        page = view(client, {"from": start, "to": end})

        assert_error_and_unfiltered(page, view(client))

    def test_profile_invalid_filter_without_expenses_keeps_empty_states(
        self, client, user_id
    ):
        page = view(client, {"from": "abc"})

        assert page.stats == ["₹0.00", "0", "—"]
        assert NO_TX in page.main.text()
        assert NO_SPEND in page.main.text()

    def test_profile_markup_in_date_is_not_reflected_unescaped(
        self, client, data
    ):
        payload = '"><script>alert("xss")</script>'

        page = view(client, {"from": payload, "to": payload})

        assert payload not in page.html
        assert page.stats == ALL_STATS


# --------------------------------------------------------------------------- #
# Form                                                                         #
# --------------------------------------------------------------------------- #


def profile_url():
    with app.test_request_context():
        return url_for("profile")


def filter_form(page):
    forms = [
        form for form in page.main.find_all("form")
        if any(n.attrs.get("name") == "from" for n in form.find_all("input"))
    ]
    assert len(forms) == 1, "Expected one filter form"
    return forms[0]


class TestFilterForm:
    def test_profile_form_submits_by_get_to_profile(self, client, user_id):
        form = filter_form(view(client))

        assert (form.attrs.get("method") or "get").lower() == "get"
        assert form.attrs.get("action") == profile_url()

    def test_profile_form_has_two_labelled_date_inputs(self, client, user_id):
        page = view(client)
        form = filter_form(page)
        labels = form.find_all("label")

        for name in ("from", "to"):
            field = page.date_input(name)
            assert field.attrs.get("type") == "date"
            wrapped = any(field in label.walk() for label in labels)
            linked = field.attrs.get("id") is not None and any(
                label.attrs.get("for") == field.attrs["id"] for label in labels
            )
            assert wrapped or linked, f"Input {name!r} has no label"

    def test_profile_form_has_apply_submit_button(self, client, user_id):
        form = filter_form(view(client))

        buttons = [
            b for b in form.find_all("button")
            if (b.attrs.get("type") or "submit") == "submit"
        ]
        labels = [b.text() for b in buttons] + [
            i.attrs.get("value")
            for i in form.find_all("input")
            if i.attrs.get("type") == "submit"
        ]

        assert "Apply" in labels

    def test_profile_form_sits_between_header_and_stats(self, client, user_id):
        page = view(client)
        order = list(page.main.walk())
        email = next(
            n for n in order
            if any(isinstance(c, str) and EMAIL in c for c in n.children)
        )
        stat = page.main.find_all(cls="profile-stat-value")[0]

        assert order.index(email) < order.index(filter_form(page))
        assert order.index(filter_form(page)) < order.index(stat)

    def test_profile_clear_link_returns_to_unfiltered_page(
        self, client, data
    ):
        filtered = view(client, {"from": "2026-02-01", "to": "2026-02-28"})
        links = [
            a for a in filtered.main.find_all("a") if a.text() == "Clear"
        ]
        assert len(links) == 1, "Expected one Clear link"
        assert links[0].attrs.get("href") == profile_url()

        cleared = Page(
            client.get(links[0].attrs["href"]).get_data(as_text=True)
        )

        assert cleared.stats == ALL_STATS
        assert cleared.descriptions == ALL_DESCRIPTIONS
        assert cleared.filled() == ("", "")

    def test_profile_filtered_page_has_no_inline_styles(self, client, data):
        page = view(client, {"from": "2026-02-01"})

        assert page.main.find_all("style") == []
        assert [n for n in page.main.walk() if "style" in n.attrs] == []

    def test_profile_stylesheet_has_no_hardcoded_hex_colours(self):
        path = os.path.join(ROOT, "static", "css", "profile.css")
        with open(path, encoding="utf-8") as handle:
            css = re.sub(r"/\*.*?\*/", "", handle.read(), flags=re.S)

        values = re.findall(r":([^;{}]*)[;}]", css)

        assert [v for v in values if re.search(r"#[0-9a-fA-F]{3,8}\b", v)] == []


# --------------------------------------------------------------------------- #
# Access control                                                               #
# --------------------------------------------------------------------------- #


class TestAccess:
    @pytest.mark.parametrize(
        "query",
        [
            "from=2026-01-01",
            "to=2026-01-01",
            "from=2026-01-01&to=2026-12-31",
            "from=abc",
            "from=2026-01-01&user_id=1",
        ],
    )
    def test_profile_signed_out_redirects_to_login(self, client, query):
        response = client.get("/profile", query_string=query)

        assert response.status_code == 302
        assert response.headers["Location"].endswith("/login")

    def test_profile_after_logout_redirects_to_login(self, client, data):
        client.get("/logout")

        response = client.get("/profile?from=2026-01-01")

        assert response.status_code == 302
        assert response.headers["Location"].endswith("/login")

    @pytest.mark.parametrize(
        "extra", [{}, {"from": "2026-01-01"}, {"from": "abc"}],
        ids=["no-filter", "filtered", "invalid-filter"],
    )
    def test_profile_user_id_in_query_is_ignored(
        self, client, data, other_id, extra
    ):
        page = view(client, {**extra, "user_id": other_id})

        assert page.stats == ALL_STATS
        assert page.descriptions == ALL_DESCRIPTIONS
        assert "private" not in page.html

    def test_profile_each_user_sees_own_rows_for_same_range(
        self, client, data
    ):
        client.get("/logout")
        sign_in(client, OTHER_EMAIL)

        page = view(client, {"from": "2026-02-01", "to": "2026-02-28"})

        assert page.stats == ["₹299,997.00", "3", "Health"]
        assert page.descriptions == [
            "private 2026-02-28",
            "private 2026-02-15",
            "private 2026-02-01",
        ]


# --------------------------------------------------------------------------- #
# Database                                                                     #
# --------------------------------------------------------------------------- #


class TestHelpers:
    @pytest.mark.parametrize(
        "date_from, date_to, total, count",
        [
            (None, None, 6600.5, 5),
            ("2026-02-01", "2026-02-28", 600.5, 3),
            ("2026-02-15", None, 5500.5, 3),
            (None, "2026-02-15", 1300.5, 3),
            ("2030-01-01", None, 0, 0),
        ],
    )
    def test_get_expense_stats_applies_optional_bounds(
        self, data, date_from, date_to, total, count
    ):
        row = database.db.get_expense_stats(data, date_from, date_to)

        assert row["total_spent"] == pytest.approx(total)
        assert row["transaction_count"] == count

    def test_get_category_totals_applies_inclusive_bounds(self, data):
        rows = database.db.get_category_totals(
            data, "2026-02-01", "2026-02-28"
        )

        assert [(r["category"], r["amount"]) for r in rows] == [
            ("Food", 400.0),
            ("Transport", 200.5),
        ]

    def test_get_recent_expenses_takes_bounds_after_limit(self, data):
        rows = database.db.get_recent_expenses(
            data, 2, "2026-02-01", "2026-02-28"
        )

        assert [r["description"] for r in rows] == ["feb last", "feb mid"]

    def test_get_recent_expenses_accepts_bounds_by_keyword(self, data):
        rows = database.db.get_recent_expenses(
            data, date_from="2026-03-01", date_to=None
        )

        assert [r["description"] for r in rows] == ["mar first"]

    def test_helpers_existing_calls_still_return_everything(self, data):
        stats = database.db.get_expense_stats(data)
        totals = database.db.get_category_totals(data)
        recent = database.db.get_recent_expenses(data)

        assert stats["transaction_count"] == 5
        assert len(totals) == 4
        assert [r["description"] for r in recent] == ALL_DESCRIPTIONS


class TestDatabaseSafety:
    def test_profile_requests_do_not_change_the_database(self, client, data):
        before = snapshot()

        for query in (
            None,
            {"from": "2026-02-01", "to": "2026-02-28"},
            {"from": "2030-01-01"},
            {"from": "abc"},
            {"from": "2026-03-01", "to": "2026-01-01"},
            {"from": "'; DELETE FROM expenses; --"},
            {"to": "' OR 1=1; DROP TABLE users; --"},
        ):
            view(client, query)

        assert snapshot() == before

    def test_real_database_is_not_used_or_changed(self, client, data):
        view(client, {"from": "2026-02-01"})

        assert os.path.abspath(database.db.DB_PATH) != REAL_DB
        assert file_digest(REAL_DB) == REAL_DB_DIGEST
