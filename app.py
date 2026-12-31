import os
import re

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
    get_db,
    get_user_by_email,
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
    if not session.get("user_id"):
        return redirect(url_for("login"))

    # Sample data mirroring the seed expenses; a later step queries these.
    rows = [
        ("31 Dec 2026", "Weekly groceries", "Food", 940.0),
        ("26 Dec 2026", "Gift wrapping and card", "Other", 300.0),
        ("22 Dec 2026", "New shoes", "Shopping", 2199.0),
        ("18 Dec 2026", "Movie tickets", "Entertainment", 450.0),
        ("13 Dec 2026", "Pharmacy", "Health", 600.0),
        ("09 Dec 2026", "Electricity bill", "Bills", 1850.0),
        ("05 Dec 2026", "Auto rickshaw fare", "Transport", 120.0),
        ("01 Dec 2026", "Lunch at cafe", "Food", 250.0),
    ]
    transactions = [
        dict(zip(("date", "description", "category", "amount"), row))
        for row in rows
    ]

    totals = {}
    for tx in transactions:
        category = tx["category"]
        totals[category] = totals.get(category, 0) + tx["amount"]
    categories = [
        {"name": category, "amount": amount}
        for category, amount in sorted(
            totals.items(), key=lambda item: item[1], reverse=True
        )
    ]

    name = session.get("user_name", "")
    user = {
        "name": name,
        "initials": "".join(w[0] for w in name.split()[:2]).upper() or "?",
        "email": "demo@spendly.com",
        "member_since": "December 2026",
    }
    stats = {
        "total_spent": sum(totals.values()),
        "transaction_count": len(transactions),
        "top_category": categories[0]["name"],
    }
    return render_template(
        "profile.html",
        user=user,
        stats=stats,
        transactions=transactions,
        categories=categories,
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
