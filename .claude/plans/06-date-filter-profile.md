# Plan: Date filter for the profile page (Step 6)

## Context
Every figure on `/profile` is all-time, so users cannot see what they spent in a
period. This adds optional `from` and `to` filtering to the stats, recent
transactions and category breakdown. With no filter the page behaves as it does now.

Spec: `.claude/specs/06-date-filter-profile.md`. Branch: `feature/date-filter-profile`.

## Step 0: Save the plan in the project
Plan mode only allows writing this file, so after approval copy it to
`.claude/plans/06-date-filter-profile.md` (that folder is gitignored).

## Decisions (where the spec was silent)
- Error messages:
  - `Please enter valid dates in YYYY-MM-DD format.`
  - `The start date must be on or before the end date.`
- One bad bound drops the whole filter: all data, normal empty-state text, status 200.
- After an error, each value that is a real date stays in its input. Invalid ones are blank.
- Values are stripped of whitespace. Empty means no bound.

## Step 1: `database/db.py`
- `get_expense_stats(user_id, date_from=None, date_to=None)`
- `get_category_totals(user_id, date_from=None, date_to=None)`
- `get_recent_expenses(user_id, limit=10, date_from=None, date_to=None)`

Each `WHERE` clause becomes this fixed literal, before `GROUP BY` / `ORDER BY`:

```sql
WHERE user_id = ? AND (? IS NULL OR date >= ?) AND (? IS NULL OR date <= ?)
```

Parameters: `(user_id, date_from, date_from, date_to, date_to)`, plus `limit` for
recent expenses. Drop "all-time" from the stats docstring. `app.py` is the only caller.

## Step 2: `app.py`
- Import `date` alongside `datetime`.
- Next to `validate_registration`, add:
  - `parse_date(value)`: returns a `date` or `None`. Require
    `re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value)`, then `date.fromisoformat`
    inside `try/except ValueError`. The regex is needed because `fromisoformat`
    alone accepts `20260101` and `2026-W01-1`.
  - `parse_date_filter(raw_from, raw_to)`: returns `(date_from, date_to, error)`,
    dates as ISO strings or `None`. A non-empty value that fails to parse gives the
    format error. Otherwise `from > to` gives the order error. Equal dates are valid.
- `build_transactions`, `build_summary_stats`, `build_category_breakdown`: add
  `date_from=None, date_to=None` and pass them to the helpers by keyword. Remove
  "All-time figures" from the docstring and keep the SECTION markers.
- In `profile()`, after the existing session checks:
  ```python
  date_from, date_to, filter_error = parse_date_filter(
      request.args.get("from", ""), request.args.get("to", "")
  )
  bounds = (None, None) if filter_error else (date_from, date_to)
  ```
  Pass `*bounds` to the three builders. Pass `date_from`, `date_to`,
  `filter_error` and `filter_active=any(bounds)` to the template.

## Step 3: `templates/profile.html`
Between the account header and the stats section:
- `<form class="profile-card profile-filter" method="get" action="{{ url_for('profile') }}">`
- If `filter_error`: `<p class="auth-error profile-filter-error" role="alert">`
- Two `div.form-group.profile-filter-field` blocks: label "From" / "To" and
  `<input class="form-input" type="date">`, with `id`/`name` `from` and `to`,
  `value="{{ date_from or '' }}"` / `date_to`
- `div.profile-filter-actions`: `<button type="submit" class="btn-primary">Apply</button>`
  and `<a class="btn-ghost" href="{{ url_for('profile') }}">Clear</a>`

When `filter_active`, the empty states read "No transactions in this date range."
and "No spending in this date range.". Otherwise they are unchanged. No JavaScript.

## Step 4: `static/css/profile.css`
Above the "Responsive" block:

```css
.profile-filter { display: flex; flex-wrap: wrap; align-items: flex-end; gap: 1rem; }
.profile-filter-error { flex-basis: 100%; margin-bottom: 0; }
.profile-filter-field { flex: 1 1 10rem; min-width: 0; max-width: 14rem; margin-bottom: 0; }
.profile-filter-field .form-input { min-width: 0; }
.profile-filter-actions { display: flex; align-items: center; gap: 0.75rem; }
```

In the `max-width: 600px` query, add
`.profile-filter-field { flex-basis: 100%; max-width: none; }`.
Check that "Apply" and "Clear" match in height and font; adjust here if not.

## Step 5: `tests/test_date_filter.py`
- Use the same header as `tests/test_profile.py`: set `database.db.DB_PATH` to a
  temp file **before** `from app import app` (this file is collected first).
- Fixture: temp `DB_PATH` and `init_db()`, no seeding (seed dates depend on today).
- Base rows: 2026-03-01 Food 100, 03-15 Transport 50, 03-31 Bills 200, 04-10 Food 25.

| Case | Expected |
|---|---|
| No query, and `from=&to=` | 4 rows, 375 |
| `from=2026-03-01&to=2026-03-31` | 3 rows, 350, both ends included |
| Only `from=2026-03-15` | 3 rows, 275 |
| Only `to=2026-03-15` | 2 rows, 150 |
| `from` and `to` both 2026-03-15 | 1 row, 50 |
| Value padded with spaces | same as unpadded |
| `abc`, `2026-02-30`, `20260301`, `2026-W10-1`, `03/01/2026`, SQL-like text | 200, format error, all data |
| Bad `from`, valid `to` | all data, `to` filled, `from` blank |
| `from` later than `to` | order error, all data, both filled |
| Valid filter | inputs keep the dates, no error |
| Empty range | ₹0.00, 0, dash, both range messages, no table or progress bar |
| Invalid filter, user with no expenses | normal "yet" messages |
| More than 10 rows in range, plus some outside | 10 newest in range, stats count all in range |
| Category amounts | sum equals total spent |
| Second user with rows in range | never shown |
| Signed out with `?from=2026-01-01` | redirect to `/login` |
| Filtered page | form action and Clear link are `/profile`, header unchanged |

## Verification
1. Hash `expense_tracker.db`, run `pytest`, confirm the hash is unchanged. Have a
   subagent verify the test results (CLAUDE.md).
2. Run `python app.py` (port 5001) and sign in as `demo@spendly.com` / `demo123`.
3. Check the unfiltered figures, a two-date range, each single bound, an empty
   range, Clear, `?from=abc`, `?from=2026-02-30` and a reversed range.
4. At 375px wide, confirm there is no horizontal page scroll.
5. Sign out and confirm `/profile?from=2026-01-01` redirects to `/login`.

## Out of scope
Preset ranges, pagination, category filtering, and the add, edit and delete stubs.
