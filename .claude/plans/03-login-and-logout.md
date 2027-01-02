# Implementation plan: Step 03, Login and Logout

Spec: `.claude/specs/03-login-and-logout.md`. Branch: `feature/login-and-logout`.

## Context
Users can register but cannot sign in: `GET /login` renders a form with no `POST`
handler and `GET /logout` is a stub. This step adds sign-in and sign-out with
Flask's `session`, and makes the navbar and landing page reflect the signed-in
state. Later steps need the session to know the current user. No schema changes,
no new packages.

## On approval
The request was for a plan only. The only action is to copy this file to
`E:\expense-tracker\expense-tracker\.claude\plans\03-login-and-logout.md`
(plan mode blocks writing there now; the folder is gitignored).
**No code is written** until you ask for it.

## Steps, in order

### 1. `database/db.py`
Add `get_user_by_email(email)`: return `id`, `name`, `email`, `password_hash`,
or `None`. Parameterised query, `get_db()` with `try/finally` close, as in
`create_user`.

### 2. `app.py`
- Import `session`, `check_password_hash` and `get_user_by_email`.
- `register()`: redirect to `landing` if signed in, before the `GET` branch so
  it covers both methods.
- `login()`: accept `GET` and `POST`, with the same signed-in redirect first.
  - Read `email` and `password` with a `""` default; trim and lowercase the
    email only.
  - No user, or `check_password_hash` fails: re-render with
    "Invalid email or password." and the email. Missing fields take this path.
  - Success: `session.clear()`, store `user_id` and `user_name`, redirect to
    `landing`.
  - Do not reuse `validate_registration`; its 8-character rule would block
    `demo123`.
- `logout()`: replace the stub and move it next to `login()`. `session.clear()`,
  **then** flash "You have been signed out." (`"success"`), then redirect to
  `login`. Flashing first would lose the message.

### 3. `templates/login.html`
Refill the email input from `email`. The password stays empty.

### 4. `templates/base.html`
In `.nav-links`, branch on `session.get("user_id")`:
- Signed in: `<span class="nav-user">` with the name, then "Sign out"
  (`url_for('logout')`, class `nav-cta`).
- Signed out: the current two links.

The name must not be an `<a>`: `style.css` hides non-CTA links under 600px.

### 5. `templates/landing.html`
Show both "Create free account" buttons only when signed out. "See how it works"
stays.

### 6. `static/css/style.css`
Add `.nav-user` using CSS variables, truncated with an ellipsis, with a smaller
`max-width` in the 600px media query. Give `.nav-links` and `.nav-user`
`min-width: 0` and stop "Sign out" wrapping, so a long name cannot push it off
screen.

## Known limits (accepted for this step)
- The fallback `SECRET_KEY` is in the repo, so where it is not overridden anyone
  can forge a session cookie and sign in as any user.
- `user_id` is not re-checked, so after a database reset the browser still looks
  signed in.
- Registration still reveals whether an account exists.
- No CSRF protection or rate limiting.
- The landing page's lower section keeps its heading and text with no button.
- `CLAUDE.md`'s route table will be out of date (`/logout`, `POST /login`). It is
  not in the spec's file list, so it is left alone unless you ask.

## Verification (run by a subagent, per CLAUDE.md)
The repo has no tests. Use a throwaway scratchpad script with
`app.test_client()`, setting `database.db.DB_PATH` to a temp file **before**
`from app import app`, so the real database is untouched.

| Definition of done | Check |
|---|---|
| Form renders | `GET /login` returns 200 |
| Demo sign-in | `demo@spendly.com` / `demo123` gives 302 to `/` |
| New account | Register, then sign in |
| Email normalised | `"  Demo@Spendly.com  "` signs in |
| Generic error | Wrong password and unknown email show the same message, no session |
| Refill | Email kept, password absent from the response |
| Missing fields | None or only one field returns 200 with the error |
| Session | Holds `user_id` and `user_name`, persists across requests |
| Navbar | Name and "Sign out" replace "Sign in" and "Get started" |
| Signed-in redirects | `GET`/`POST` on `/login` and `/register` give 302 to `/`, no user created |
| Landing page | No "Create free account" when signed in, both present when signed out |
| Sign-out | 302 to `/login`, message shows once, signed-out navbar returns |
| Signed-out logout | 302, no error |

Browser pass on port 5001, still against the temp database: at 360px and 320px
with a very long name, "Sign out" stays visible on one line with no sideways
scrolling, and the session survives a reload.
