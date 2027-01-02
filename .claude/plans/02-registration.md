# Implementation plan: Step 02, Registration

Spec: `.claude/specs/02-registration.md`. Branch: `feature/registration-01`.

## Context
`GET /register` renders a form, but there is no `POST` handler, so sign-up does nothing.
This step adds validation, user creation with a hashed password, and a redirect to
`/login` with a success message. No schema changes and no new packages.

## On approval
First copy this plan to `.claude/plans/02-registration.md` (plan mode only allows
writing to this file). The request was for the plan only, so **no code is written**
until you ask for it.

## Steps, in order

### 1. `database/db.py`
Add `create_user(name, email, password)`, returning the new id, or `None` if the email is taken.
- Reuse `get_db()`; `sqlite3` and `generate_password_hash` are already imported.
- Parameterised `INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)`.
- Catch `sqlite3.IntegrityError` around the insert only. Commit on success, return `lastrowid`.
- Close the connection in `finally`.

### 2. `app.py`
- Import `os`, `re`; `flash`, `redirect`, `request`, `url_for`; and `create_user`.
- `app.secret_key = os.environ.get("SECRET_KEY") or "dev-only-secret-key"`
- Add `validate_registration(name, email, password)`, returning an error string or `None`.
- Change `register()` to `methods=["GET", "POST"]`, keeping the function name.

POST flow: read fields with a `""` default, `name.strip()`, `email.strip().lower()`,
password unchanged, validate, then `create_user`. On error, re-render `register.html` with
`error`, `name`, `email`. On success, `flash(..., "success")` and `redirect(url_for("login"))`.

| Order | Check | Message |
|---|---|---|
| 1 | All fields non-empty | All fields are required. |
| 2 | `re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email)` | Please enter a valid email address. |
| 3 | `len(password) >= 8` | Password must be at least 8 characters. |
| 4 | `create_user` returns `None` | An account with that email already exists. |

Stubs, the `init_db()`/`seed_db()` block and port 5001 are unchanged.

### 3. `templates/register.html`
- `action="{{ url_for('register') }}"`
- `value="{{ name or '' }}"` and `value="{{ email or '' }}"`
- `minlength="8"` on the password input, with no `value`

### 4. `templates/login.html`
- `action="{{ url_for('login') }}"`
- Above the error block, render `get_flashed_messages(category_filter=["success"])`
  in `<div class="auth-success">`.

### 5. `static/css/style.css`
Add `.auth-success` after `.auth-error`, matching its spacing and size, using
`var(--accent-light)` for the background and `var(--accent)` for text and border.

## Known limits (accepted by the spec)
- Submitting the sign-in form still returns 405 until the login step.
- No CSRF protection, so the form accepts cross-site submissions.
- The duplicate message reveals that an email is registered.
- The fallback secret key is public; set `SECRET_KEY` for any real deployment.
- No maximum field lengths, and a password of 8 spaces is accepted.

## Verification (run by a subagent, per CLAUDE.md)
Use a throwaway script in the scratchpad with `app.test_client()`. Importing `app` runs
`init_db()`/`seed_db()`, so set `database.db.DB_PATH` to a temporary file **before**
`from app import app`. Confirm the real `expense_tracker.db` is unchanged.

| Definition of done | Check |
|---|---|
| Form renders | `GET /register` returns 200 with the form |
| Valid submit | 302 to `/login`; success message shows once |
| Hashed password | New row; `password_hash` differs; `check_password_hash` passes |
| Email normalised | `"  Test@Example.com  "` stored as `test@example.com` |
| Duplicates | Any letter case, and `demo@spendly.com`, rejected with no new row |
| Short password | 7 characters rejected server-side; 8 accepted |
| Blank name | `""` and `"   "` rejected |
| Refill | Name and email kept; password absent from the response |

Also check a `POST` with no fields, a malformed email, and that `/`, `/login`, `/terms`
and `/privacy` return 200. Then do a browser pass on port 5001 against the temporary
database, stop that server, and check `git status` for unexpected files.
