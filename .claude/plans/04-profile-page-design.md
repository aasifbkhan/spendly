# Plan: Step 04, Profile Page Design

## Context
`GET /profile` is still a stub. This step replaces it with a designed page (account header, summary stats, recent transactions, category breakdown) built on sample data from the view, and sends users there after login. No database queries, schema changes or new pip packages.

Sources: `.claude/specs/04-profile-page-design.md`, `CLAUDE.md`, `.claude/skills/frontend-design/SKILL.md`. The spec wins over the skill, and existing tokens and classes win over skill defaults (pinned Lucide, current radii and fonts, bordered cards without `rgba` shadows).

Branch: `feature/profile-page-design-01`.

## Steps

### 0. Save this plan in the project
Copy this plan to `.claude/plans/04-profile-page-design.md`, matching the existing `01`-`03` naming. Plan mode only allows writing outside the project, so this happens first after approval.

### 1. `static/css/style.css`
Add to `:root`:
```css
--category-food: var(--accent-2);
--category-transport: #4f86d6;      /* hue of .mock-bar-travel */
--category-bills: #8377d4;          /* hue of .mock-bar-bills */
--category-health: var(--accent);
--category-entertainment: #b5477e;
--category-shopping: var(--danger);
--category-other: var(--ink-muted);
```
In the 600px media query, keep the profile link visible and give long names room:
```css
.nav-links a:not(.nav-cta):not(.nav-user) { display: none; }
.navbar { padding: 0 1rem; }
.nav-links { gap: 1rem; }
```
`.nav-user` already truncates with an ellipsis, so "Sign out" stays whole.

### 2. `templates/base.html`
- Turn the name `<span class="nav-user">` into `<a href="{{ url_for('profile') }}" class="nav-user" title="...">`.
- Add `<link rel="icon" href="data:,">` so a missing favicon doesn't log a console error.
- After `{% block scripts %}`, so a slow CDN can't delay page scripts:
```html
<script src="https://unpkg.com/lucide@1.98.0/dist/umd/lucide.min.js"></script>
<script>if (window.lucide) { lucide.createIcons(); }</script>
```

### 3. `templates/privacy.html`
Replace the Third Party Services paragraph: "Spendly loads its fonts from Google Fonts and its icons from the unpkg CDN, so your browser contacts Google and unpkg when you visit. They receive technical details such as your IP address and handle them under their own privacy policies."

### 4. `app.py`
- In `login()`, redirect success to `url_for("profile")`. Existing signed-in guards stay as they are.
- Move `profile()` out of the placeholder section. No new imports:
  - Guard: `if not session.get("user_id"): return redirect(url_for("login"))`.
  - `transactions`: a list of 8 dicts (`date`, `description`, `category`, `amount`) mirroring the seed expenses in `database/db.py`, dated December 2026.
  - `categories`: totals summed from `transactions`, sorted largest first.
  - `stats`: `total_spent`, `transaction_count` and `top_category`, all derived so they can't drift (₹6,709.00, 8, Shopping).
  - `user`: `name` from the session, `initials` as `"".join(w[0] for w in name.split()[:2]).upper() or "?"`, sample `email` and `member_since`.
  - `render_template("profile.html", ...)`.

### 5. `templates/profile.html` (new)
Extends `base.html`, title "Profile — Spendly", links `profile.css` in `{% block head %}`.
```
div.profile-page
  header.profile-card.profile-header     avatar initials; name, email (mail), member since (calendar)
  section.profile-stats                  3 cards: Total spent (wallet), Transactions (receipt), Top category (tag)
  div.profile-columns
    section.profile-card                 "Recent transactions" (list): table in div.profile-table-wrap
    section.profile-card                 "Spending by category" (chart-pie): ul
```
- Icons: `<i data-lucide="..." class="profile-icon" aria-hidden="true"></i>`.
- Amounts: `₹{{ "{:,.2f}".format(x) }}`.
- Category badge and breakdown row carry `profile-cat-{{ name|lower }}`.
- Bars: `<progress class="profile-bar" value="{{ c.amount }}" max="{{ stats.total_spent }}">` with an `aria-label`. Each shows the share of total spending.
- Rely on autoescaping (no `|safe`), and use no `style` attributes.

### 6. `static/css/profile.css` (new)
`profile-` classes only, no hex or `rgb()` values, 4/8px spacing.
- Page: `max-width: var(--max-width)`, centred, grid with `gap: 1.5rem`.
- Cards: `--paper-card`, `1px solid --border`, `--radius-md`, `min-width: 0`.
- Header: flex, 64px accent avatar; identity block `min-width: 0; overflow-wrap: anywhere`.
- Stats `repeat(3, minmax(0, 1fr))`; columns `minmax(0, 2fr) minmax(0, 1fr)`. Columns stack below 900px, stats below 600px.
- Table wrapper `overflow-x: auto`; row hover; amounts right-aligned, `tabular-nums`, `nowrap`.
- `.profile-icon` 16px.
- Seven `.profile-cat-*` rules set `--profile-cat`, used by the badge dot and bar.
- `.profile-bar`: `appearance: none`, with **separate** rules for `::-webkit-progress-bar`, `::-webkit-progress-value` and `::-moz-progress-bar`.

## Known limits (not changed in this step)
- Every user sees the sample email and spending; only the name is real, as the spec requires.
- Signed-in visitors to `/login` and `/register` still go to the landing page.
- The query step should decide on Indian digit grouping and on no-cache headers (Back after sign-out may show a cached profile).
- `.claude/plans/` appears to be gitignored, so the saved plan won't be committed.

## Verification (run by a subagent, per CLAUDE.md)
No tests exist in the repo. Use a throwaway scratchpad script that sets `database.db.DB_PATH` to a temp file **before** `from app import app`, so `expense_tracker.db` is untouched.

With `app.test_client()`:
- Signed-out `/profile` gives 302 to `/login`; demo login gives 302 to `/profile`.
- All four sections render with "Demo User"; no `style="` in the output.
- Progress values add up to ₹6,709.00; count is 8; top category is Shopping.
- Names with odd whitespace, one word, empty or HTML give correct initials and escaped output.
- `/terms` links to `/profile`; `/privacy` mentions unpkg.
- `profile.css` has no hex or `rgb` values.
- After `/logout`, `/profile` redirects to `/login`.

In a browser on port 5001, against the temp database:
- At 375px there is no horizontal page scroll, and the table scrolls inside its card.
- Below 600px the name link and "Sign out" are both visible, including with a long name.
- Icons render (names are unconfirmed against 1.98.0), the console is clean, and bars are proportional.
- The landing page video modal still opens.
