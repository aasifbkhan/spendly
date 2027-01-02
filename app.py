import os
import re
from datetime import date, datetime

from flask import (
    Flask,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash

from database.db import (
    create_user,
    get_category_totals,
    get_db,
    get_expense_stats,
    get_recent_expenses,
    get_user_by_email,
    get_user_by_id,
    init_db,
    seed_db,
)

app = Flask(__name__)
# The fallback is for local development only; set SECRET_KEY when deploying.
app.secret_key = os.environ.get("SECRET_KEY") or "dev-only-secret-key"

with app.app_context():
    init_db()
    seed_db()


def validate_registration(name, email, password):
    """Return an error message for invalid sign-up input, or None."""
    if not (name and email and password):
        return "All fields are required."
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        return "Please enter a valid email address."
    if len(password) < 8:
        return "Password must be at least 8 characters."
    return None


def parse_date(value):
    """Return the date for a YYYY-MM-DD string, or None if it is not one."""
    # fromisoformat alone also accepts forms such as 20260101 and 2026-W01-1.
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


def parse_date_filter(raw_from, raw_to):
    """Return (date_from, date_to, error) for the profile date filter.

    The dates are ISO strings, or None when empty or invalid.
    """
    raw_from, raw_to = raw_from.strip(), raw_to.strip()
    start, end = parse_date(raw_from), parse_date(raw_to)

    error = None
    if (raw_from and not start) or (raw_to and not end):
        error = "Please enter valid dates in YYYY-MM-DD format."
    elif start and end and start > end:
        error = "The start date must be on or before the end date."

    return (
        start.isoformat() if start else None,
        end.isoformat() if end else None,
        error,
    )


def format_date(value, pattern):
    """Format a stored ISO date or datetime string for display."""
    return datetime.fromisoformat(value).strftime(pattern)


def build_user_header(user):
    """Return the account header values for a users row."""
    initials = "".join(word[0] for word in user["name"].split()[:2]).upper()
    return {
        "name": user["name"],
        "initials": initials or "?",
        "email": user["email"],
        "member_since": format_date(user["created_at"], "%B %Y"),
    }


# === SECTION 1: transaction history : BEGIN ===
def build_transactions(user_id, date_from=None, date_to=None):
    """Return up to 10 newest expenses as dicts with keys
    date ("31 Dec 2026"), description (raw, may be None), category, amount.
    """
    return [
        {
            "date": format_date(row["date"], "%d %b %Y"),
            "description": row["description"],
            "category": row["category"],
            "amount": row["amount"],
        }
        for row in get_recent_expenses(
            user_id, date_from=date_from, date_to=date_to
        )
    ]
# === SECTION 1 : END ===


# === SECTION 2: summary stats : BEGIN ===
def build_summary_stats(user_id, date_from=None, date_to=None):
    """Return a dict with keys total_spent (float), transaction_count (int),
    top_category (str, "—" when there are no expenses).
    """
    stats = get_expense_stats(user_id, date_from=date_from, date_to=date_to)
    totals = get_category_totals(user_id, date_from=date_from, date_to=date_to)
    return {
        "total_spent": stats["total_spent"],
        "transaction_count": stats["transaction_count"],
        "top_category": totals[0]["category"] if totals else "—",
    }
# === SECTION 2 : END ===


# === SECTION 3: category breakdown : BEGIN ===
def build_category_breakdown(user_id, date_from=None, date_to=None):
    """Return a list of dicts with keys name, amount, in the order
    get_category_totals() gives. Empty list when there are no expenses.
    """
    return [
        {"name": row["category"], "amount": row["amount"]}
        for row in get_category_totals(
            user_id, date_from=date_from, date_to=date_to
        )
    ]
# === SECTION 3 : END ===


# ------------------------------------------------------------------ #
# Routes                                                              #
# ------------------------------------------------------------------ #

@app.route("/")
def landing():
    return render_template("landing.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if session.get("user_id"):
        return redirect(url_for("landing"))

    if request.method == "GET":
        return render_template("register.html")

    name = request.form.get("name", "").strip()
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")

    error = validate_registration(name, email, password)
    if not error and create_user(name, email, password) is None:
        error = "An account with that email already exists."
    if error:
        return render_template(
            "register.html", error=error, name=name, email=email
        )

    flash("Account created. Please sign in.", "success")
    return redirect(url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if session.get("user_id"):
        return redirect(url_for("landing"))

    if request.method == "GET":
        return render_template("login.html")

    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")

    user = get_user_by_email(email)
    if user is None or not check_password_hash(user["password_hash"], password):
        return render_template(
            "login.html", error="Invalid email or password.", email=email
        )

    session.clear()
    session["user_id"] = user["id"]
    session["user_name"] = user["name"]
    return redirect(url_for("profile"))


@app.route("/logout")
def logout():
    # Clear before flashing: the flashed message is stored in the session.
    session.clear()
    flash("You have been signed out.", "success")
    return redirect(url_for("login"))


@app.route("/profile")
def profile():
    user_id = session.get("user_id")
    if not user_id:
        return redirect(url_for("login"))

    user = get_user_by_id(user_id)
    if user is None:
        session.clear()
        return redirect(url_for("login"))

    date_from, date_to, filter_error = parse_date_filter(
        request.args.get("from", ""), request.args.get("to", "")
    )
    # An invalid filter is dropped whole, so the page shows everything.
    # date_from and date_to still refill the form so the user can correct them,
    # which is why they are kept separate from bounds.
    bounds = (None, None) if filter_error else (date_from, date_to)

    return render_template(
        "profile.html",
        user=build_user_header(user),
        stats=build_summary_stats(user_id, *bounds),
        transactions=build_transactions(user_id, *bounds),
        categories=build_category_breakdown(user_id, *bounds),
        date_from=date_from,
        date_to=date_to,
        filter_error=filter_error,
        filter_active=any(bounds),
    )


@app.route("/terms")
def terms():
    return render_template("terms.html")


@app.route("/privacy")
def privacy():
    return render_template("privacy.html")


# ------------------------------------------------------------------ #
# Placeholder routes — students will implement these                  #
# ------------------------------------------------------------------ #

@app.route("/expenses/add")
def add_expense():
    return "Add expense — coming in Step 7"


@app.route("/expenses/<int:id>/edit")
def edit_expense(id):
    return "Edit expense — coming in Step 8"


@app.route("/expenses/<int:id>/delete")
def delete_expense(id):
    return "Delete expense — coming in Step 9"


if __name__ == "__main__":
    app.run(debug=True, port=5001)
