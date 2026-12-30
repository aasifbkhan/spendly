# Spec: Login and Logout

## Overview
Visitors can create an account, but they cannot sign in: `GET /login` renders
a form that has no `POST` handler, and `GET /logout` is a stub. This step
checks the submitted email and password against the stored hash, keeps the
user signed in with Flask's session cookie, and lets them sign out. The navbar
reflects which state the visitor is in. Later steps (profile and expenses)
rely on this session to know who the current user is.

## Depends on
- Step 1: Database setup (`users` table, `get_db()`, `seed_db()`)
- Step 2: Registration (`create_user()`, `app.secret_key`, flashed messages)

## Routes
- `GET /login` — render the sign-in form; redirect to `/` if already signed in — public (already implemented, gains the redirect)
- `POST /login` — check credentials, start the session, redirect to `/` — public
- `GET /logout` — clear the session, redirect to `/login` with a success message — public (replaces the stub; safe to visit when signed out)
- `GET /register`, `POST /register` — redirect to `/` if already signed in — public (existing, gains the redirect)

`/profile` is still a stub, so a successful sign-in goes to the landing page.

## Database changes
No database changes. The existing `users` table (`id`, `name`,
`email UNIQUE`, `password_hash`) is sufficient.

New helper in `database/db.py`:
- `get_user_by_email(email)` — returns the matching row (`id`, `name`,
  `email`, `password_hash`) or `None`, and closes the connection.

## Templates
- **Create:** none
- **Modify:**
  - `templates/login.html` — refill `email` after a failed submit (never the
    password). The form action, error block and success messages already exist
  - `templates/base.html` — when signed in, replace "Sign in" and "Get started"
    with the user's name and a "Sign out" link. Give "Sign out" the `nav-cta`
    class, because other nav links are hidden on narrow screens
  - `templates/landing.html` — hide the two "Create free account" buttons when
    signed in

## Files to change
- `app.py`
- `database/db.py`
- `templates/base.html`
- `templates/login.html`
- `templates/landing.html`
- `static/css/style.css` (style for the user's name in the navbar)

## Files to create
None.

## New dependencies
No new dependencies.

## Rules for implementation
- No SQLAlchemy or ORMs
- Parameterised queries only
- Passwords hashed with werkzeug (verify with `check_password_hash`)
- Use CSS variables — never hardcode hex values
- All templates extend `base.html`
- All DB logic goes in `database/db.py`, none in the routes
- Use `url_for()` for internal links and redirects
- Use Flask's built-in `session`; do not add Flask-Login
- Trim and lowercase `email` before the lookup, matching registration. Do not
  trim or otherwise alter the password
- Do not apply the 8-character minimum at sign-in: the seeded demo password
  (`demo123`) has 7 characters
- Use one message, "Invalid email or password.", for both an unknown email and
  a wrong password, so the form does not reveal which accounts exist
- Read form fields with a default of `""` so a missing field shows an error
  instead of crashing
- On success call `session.clear()`, then store `user_id` and `user_name`.
  Never store the password or its hash in the session
- On logout call `session.clear()` before flashing the message
- Out of scope: CSRF protection, "remember me", password reset, rate limiting,
  a `login_required` guard, `/profile` and all expense stub routes

## Definition of done
- [ ] `GET /login` still renders the form
- [ ] Signing in as `demo@spendly.com` / `demo123` redirects to `/`
- [ ] An account created through `/register` can sign in
- [ ] `  Demo@Spendly.com  ` signs in the demo account
- [ ] A wrong password and an unknown email show the same error message
- [ ] After a failed sign-in, the email stays filled in and the password is empty
- [ ] Submitting with a missing field shows an error, not a server crash
- [ ] When signed in, the navbar shows the user's name and "Sign out" instead of
      "Sign in" and "Get started", including on a narrow screen
- [ ] The session survives a page reload and moving between pages
- [ ] When signed in, visiting `/login` or `/register` redirects to `/`
- [ ] When signed in, the landing page shows no "Create free account" button
- [ ] "Sign out" goes to `/login`, shows a success message and restores the
      signed-out navbar
- [ ] Visiting `/logout` while signed out does not error
