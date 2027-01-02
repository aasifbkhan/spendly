# Spec: Date Filter for Profile Page

## Overview
Step 5 connected the profile page to the database, but every figure on it is
all-time, so a user cannot see what they spent in a particular period. This step
adds a date filter to `GET /profile`: the user picks a start date, an end date or
both, and the summary stats, recent transactions and category breakdown show only
the expenses in that range. Without a filter the page behaves as it does now.

## Depends on
- Step 1: Database setup (`expenses.date` stored as `YYYY-MM-DD` text)
- Step 3: Login and logout (`session["user_id"]`)
- Step 4: Profile page design (`templates/profile.html`)
- Step 5: Backend routes for the profile page (the read helpers)

## Routes
No new routes. The existing route gains two optional query parameters:

- `GET /profile?from=YYYY-MM-DD&to=YYYY-MM-DD`: renders the signed-in user's
  data for that range. Access: logged-in.
  - Both bounds are inclusive
  - Either may be omitted or empty, leaving that side of the range open
  - With neither, the page shows all expenses
  - A value that is not a real date in `YYYY-MM-DD` form, or a `from` later than
    `to`, shows an error message and the unfiltered data, with status 200

## Database changes
No database changes. `expenses.date` is ISO text, so comparing strings orders the
dates correctly.

Existing helpers in `database/db.py` gain optional `date_from=None` and
`date_to=None` arguments (ISO date strings, `None` meaning no bound):

- `get_expense_stats(user_id, date_from, date_to)`
- `get_category_totals(user_id, date_from, date_to)`
- `get_recent_expenses(user_id, limit=10, date_from, date_to)`

The new arguments go after the existing ones, so current calls keep working.

## Templates
- **Create:** none
- **Modify:** `templates/profile.html`
  - Add a filter form between the account header and the summary stats:
    `method="get"`, action `url_for('profile')`, two labelled
    `<input type="date">` fields named `from` and `to`, an "Apply" button and a
    "Clear" link to `url_for('profile')`
  - Keep the applied dates filled in after submitting
  - Show the error message when the filter is invalid
  - When a filter is active and matches nothing, the empty states read
    "No transactions in this date range." and "No spending in this date range."
    Without a filter they keep their current text

## Files to change
- `app.py`: read and validate `from` and `to`, pass them to the three
  `build_*` functions and the template
- `database/db.py`: add the date bounds to the three expense queries
- `templates/profile.html`: filter form, error message, filtered empty states
- `static/css/profile.css`: filter form styles

## Files to create
- `tests/test_date_filter.py`

## New dependencies
No new dependencies.

## Rules for implementation
- No SQLAlchemy or ORMs
- Parameterised queries only. Do not build SQL with f-strings or by joining
  user input; a fixed condition such as `(? IS NULL OR date >= ?)` covers an
  optional bound
- Passwords hashed with werkzeug
- Use CSS variables. Never hardcode hex values
- All templates extend `base.html`
- All SQL lives in `database/db.py`, none in `app.py`
- Every expense query still filters by `user_id`, taken from the session and never
  from the query string
- Parse dates with `datetime.date`, in a helper outside the route function, and
  pass only the resulting ISO strings to the database
- The stats, recent transactions and category breakdown all use the same range.
  The account header is not affected
- The transactions table still shows at most the 10 newest rows in the range; the
  stats count every expense in the range
- The form works without JavaScript
- Page styles go in `static/css/profile.css` with class names prefixed `profile-`.
  Reuse existing classes from `style.css` where they fit. No `<style>` tags or
  `style` attributes
- Internal links use `url_for()`
- Preset ranges (such as "This month"), pagination and category filtering are out
  of scope
- Do not implement the add, edit or delete expense stubs
- Tests must use a temporary database, as `tests/test_profile.py` does

## Definition of done
- [ ] `/profile` with no query string shows the same figures as before this step
- [ ] Choosing both dates and pressing "Apply" limits the stats, transactions and
      category breakdown to that range, and the inputs keep the chosen dates
- [ ] Expenses dated exactly on `from` or on `to` are included
- [ ] Setting only `from` shows that date onwards; setting only `to` shows up to
      that date
- [ ] Setting `from` and `to` to the same day shows only that day
- [ ] Category amounts add up to the total spent shown for the range
- [ ] A range with no expenses shows ₹0.00, 0 transactions, a dash for top
      category and the date-range empty states, with no errors
- [ ] With more than 10 expenses in the range, the table shows the 10 newest and
      the stats count all of them
- [ ] `/profile?from=abc`, `/profile?from=2026-02-30` and a `from` later than `to`
      each show an error message and the unfiltered data, not a server error
- [ ] "Clear" returns to the unfiltered page
- [ ] A filtered view never includes another user's expenses
- [ ] Visiting `/profile?from=2026-01-01` while signed out redirects to `/login`
- [ ] At 375px wide the filter form fits without horizontal page scroll
- [ ] `pytest` passes and leaves `expense_tracker.db` unchanged
