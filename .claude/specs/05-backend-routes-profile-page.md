# Spec: Backend Routes for Profile Page

## Overview
Step 4 built the profile page on hardcoded sample data, so every signed-in user
sees the same email, join date and transactions. This step connects `GET /profile`
to the database: the account header, summary stats, recent transactions and
category breakdown all come from the signed-in user's own rows. It comes before
the add, edit and delete expense steps so that their results have somewhere real
to appear.

## Depends on
- Step 1: Database setup (`users` and `expenses` tables, `get_db()`)
- Step 2: Registration (`create_user()`)
- Step 3: Login and logout (`session["user_id"]`)
- Step 4: Profile page design (`templates/profile.html`)

## Routes
No new routes. The existing route changes behaviour:

- `GET /profile`: renders the signed-in user's own data. Access: logged-in.
  - A signed-out visitor is redirected to `/login`
  - A session whose `user_id` matches no user is cleared and redirected to
    `/login`

## Database changes
No database changes. The existing `users` and `expenses` tables hold everything
the page needs.

New read helpers in `database/db.py`, each opening and closing its own connection:

- `get_user_by_id(user_id)`: `id`, `name`, `email`, `created_at`, or `None`.
  Does not select `password_hash`
- `get_expense_stats(user_id)`: total spent and number of transactions, both
  all-time. Total is `0` when there are no expenses
- `get_category_totals(user_id)`: one row per category with its summed amount,
  largest first, ties broken by category name
- `get_recent_expenses(user_id, limit=10)`: newest first, ordered by `date` then
  `id`, both descending

## Templates
- **Create:** none
- **Modify:** `templates/profile.html`
  - Show an empty state in the transactions and category sections when the user
    has no expenses
  - Show a dash for a missing description
  - Keep the existing layout and classes otherwise

## Files to change
- `app.py`: replace the sample data in `profile()` with calls to the helpers
- `database/db.py`: add the four read helpers
- `templates/profile.html`: empty states and missing description
- `static/css/profile.css`: empty state style

## Files to create
- `tests/test_profile.py`

## New dependencies
No new dependencies.

## Rules for implementation
- No SQLAlchemy or ORMs
- Parameterised queries only
- Passwords hashed with werkzeug
- Use CSS variables. Never hardcode hex values
- All templates extend `base.html`
- All SQL lives in `database/db.py`, none in `app.py`
- Every expense query filters by `user_id`, taken from the session and never from
  the URL or query string
- Summing and counting happen in SQL, not by looping over rows in the route
- Top category is the first row of `get_category_totals()`, or a dash when there
  are no expenses
- The stats cover all of the user's expenses, not only the ones in the recent
  transactions table
- Format dates for display in Python: transactions as `31 Dec 2026`, member-since
  as `December 2026`. Stored values stay ISO format
- Take the name, email and initials from the user row, not from the session
- Show amounts in ₹ with thousands separators and two decimals
- Do not implement the add, edit or delete expense stubs
- Date filtering and pagination are out of scope
- Tests must use a temporary database: set `database.db.DB_PATH` before importing
  `app`, because importing it runs `init_db()` and `seed_db()`

## Definition of done
- [ ] Visiting `/profile` while signed out redirects to `/login`
- [ ] Signing in as `demo@spendly.com` / `demo123` on a freshly seeded database
      shows a total of ₹6,709.00, 8 transactions and Shopping as the top category
- [ ] The header shows the signed-in user's own email and join month
- [ ] A newly registered user sees ₹0.00, 0 transactions, a dash for top category
      and the empty states, with no errors
- [ ] One user never sees another user's expenses
- [ ] With more than 10 expenses, the table shows the 10 newest and the stats
      still count all of them
- [ ] Category amounts add up to the total spent shown
- [ ] An expense with no description shows a dash, not `None`
- [ ] Deleting the signed-in user's row and reloading `/profile` redirects to
      `/login`
- [ ] `app.py` contains no SQL and no sample transaction data
- [ ] `pytest` passes and leaves `expense_tracker.db` unchanged
