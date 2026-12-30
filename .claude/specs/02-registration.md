# Spec: Registration

## Overview
`GET /register` already renders a sign-up form, but submitting it does
nothing because there is no `POST` handler. This step makes registration
work: the app validates the input, stores a new user with a hashed
password, and sends the visitor to the sign-in page with a success message.
It gives later steps (login, logout, profile, expenses) real accounts to
work with.

## Depends on
- Step 1: Database setup (`users` table, `get_db()`, `init_db()`)

## Routes
- `GET /register` — render the registration form — public (already implemented)
- `POST /register` — validate input, create the user, redirect to `/login` — public

No auto-login. Sessions belong to the login step.

## Database changes
No database changes. The existing `users` table (`name`, `email UNIQUE`,
`password_hash`, `created_at`) is sufficient.

New helper in `database/db.py`:
- `create_user(name, email, password)` — hashes the password, inserts the
  row, commits and closes the connection. Returns the new user id, or `None`
  if the email is already registered (catch `sqlite3.IntegrityError`).

## Templates
- **Create:** none
- **Modify:**
  - `templates/register.html`
    - Change the hardcoded `action="/register"` to `url_for('register')`
    - Refill `name` and `email` after a failed submit (never the password)
    - Add `minlength="8"` to the password input
  - `templates/login.html`
    - Show flashed success messages above the form
    - Change the hardcoded `action="/login"` to `url_for('login')`

## Files to change
- `app.py`
- `database/db.py`
- `templates/register.html`
- `templates/login.html`
- `static/css/style.css` (add an `.auth-success` class next to `.auth-error`)

## Files to create
None.

## New dependencies
No new dependencies.

## Rules for implementation
- No SQLAlchemy or ORMs
- Parameterised queries only
- Passwords hashed with werkzeug (`generate_password_hash`)
- Use CSS variables — never hardcode hex values
- All templates extend `base.html`
- All DB logic goes in `database/db.py`, none in the route
- Use `url_for()` for internal links and redirects
- Set `app.secret_key` (required by `flash`) from the `SECRET_KEY`
  environment variable, with a development-only fallback
- Trim `name` and `email`, and lowercase `email` before storing it. Do not
  trim or otherwise alter the password
- Validate on the server, even where the HTML already does:
  - all three fields are present
  - `email` looks like an email address
  - `password` is at least 8 characters
- On a validation error or duplicate email, re-render `register.html` with
  the message in the existing `error` variable
- Read form fields with a default of `""` so a missing field shows an error
  instead of crashing
- Out of scope: CSRF protection, confirm-password field, email verification,
  login, logout, and all stub routes

## Definition of done
- [ ] `GET /register` still renders the form
- [ ] Submitting valid details redirects to `/login` and shows a success message
- [ ] The new row is in `users`, and `password_hash` is not the plain password
- [ ] `  Test@Example.com  ` is stored as `test@example.com`
- [ ] Registering the same email again, in any letter case, shows an error and
      adds no row
- [ ] `demo@spendly.com` is rejected as already registered
- [ ] A password under 8 characters is rejected by the server, even with the
      browser check bypassed
- [ ] A blank or whitespace-only name is rejected
- [ ] After an error, name and email stay filled in and the password is empty
