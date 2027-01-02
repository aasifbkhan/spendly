# Plan: Step 01, database setup

## Context
`database/db.py` is only a comment stub and `app.py` has no database wiring. Later steps (auth, profile, expenses) need a data layer. This implements `.claude/specs/01-database-setup.md`: SQLite helpers, schema and demo seed data.

## Steps

**0. Save this plan** to `.claude/plans/01-database-setup.md` (gitignored, so it won't be committed).

**1. `database/db.py`** (replace the stub)
- Imports: `os`, `sqlite3`, `datetime.date`, `werkzeug.security.generate_password_hash`.
- `DB_PATH`: `expense_tracker.db` in the project root, built from `__file__` (already in `.gitignore`).
- `get_db()`: connect to `DB_PATH` (read at call time, so checks can override it), set `row_factory = sqlite3.Row`, run `PRAGMA foreign_keys = ON`, return the connection.
- `init_db()`: two `CREATE TABLE IF NOT EXISTS` statements, commit, close.
  - `users`: `id INTEGER PRIMARY KEY AUTOINCREMENT`, `name TEXT NOT NULL`, `email TEXT UNIQUE NOT NULL`, `password_hash TEXT NOT NULL`, `created_at TEXT DEFAULT (datetime('now'))`.
  - `expenses`: `id INTEGER PRIMARY KEY AUTOINCREMENT`, `user_id INTEGER NOT NULL REFERENCES users(id)`, `amount REAL NOT NULL`, `category TEXT NOT NULL`, `date TEXT NOT NULL`, `description TEXT`, `created_at TEXT DEFAULT (datetime('now'))`.
- `seed_db()`:
  - Return early if `users` has any row.
  - Insert Demo User / `demo@spendly.com` / hashed `demo123`; take the id from `lastrowid`.
  - Insert 8 expenses with `executemany`: one for each of Food, Transport, Bills, Health, Entertainment, Shopping and Other, plus a second Food, with rupee-scale amounts.
  - Dates for row `i` in 0..7: `today.replace(day=1 + i * (today.day - 1) // 7).isoformat()` (current month, never in the future).
  - Commit once after both inserts; close in `finally`.
- All values go through `?` placeholders.

**2. `app.py`**
- `from database.db import get_db, init_db, seed_db` (`get_db` is unused for now; the spec asks for it).
- After `app = Flask(__name__)`: `with app.app_context(): init_db(); seed_db()`.
- Routes, stubs and port 5001 stay unchanged.

## Notes
- Early in a month, several seed expenses share a date (all of them on the 1st). That is the cost of avoiding future dates.
- Importing `app` creates and seeds the real database, so tests must set `database.db.DB_PATH` first.
- Out of scope: the register and login forms POST to GET-only routes; email uniqueness is case-sensitive (handle at registration).

## Verification
Per `CLAUDE.md`, a subagent runs and checks these. No test files are added (the spec says none).

**A. Temporary database** (throwaway script; set `database.db.DB_PATH` to a temp file, then import `app`):
- File is created; `init_db()` and `seed_db()` can be re-run.
- `PRAGMA foreign_keys` is 1; the schema in `sqlite_master` matches.
- Exactly 1 user, with `check_password_hash(hash, "demo123")` true.
- Exactly 8 expenses, all 7 categories, `typeof(amount) = 'real'`, `YYYY-MM-DD` dates in the current month and not after today.
- A duplicate email, a `user_id` of 9999 and a NULL amount each raise `sqlite3.IntegrityError`.
- All existing routes return 200 through `app.test_client()`.

**B. Real startup**
- Run `python app.py` with the venv; `GET http://127.0.0.1:5001/` returns 200.
- `expense_tracker.db` holds 1 user and 8 expenses, and the counts are the same after a restart.
- Stop the server that was started; `git status` does not list the database.

**C. Review** `db.py`: no string formatting or concatenation in SQL.
