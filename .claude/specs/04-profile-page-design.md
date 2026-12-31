# Spec: Profile Page Design

## Overview
This step replaces the `GET /profile` stub with a designed profile page where a
signed-in user can see their account details and an overview of their spending:
summary figures, recent transactions and a breakdown by category. It is a design
step. The layout and components are built with hardcoded sample data passed from
the route, so that a later step can swap in database queries without changing the
template. It also gives signed-in users a home inside the app, which login has
lacked while `/profile` was a stub.

## Depends on
- Step 1: Database setup
- Step 2: Registration
- Step 3: Login and logout (`session["user_id"]` and `session["user_name"]`)

## Routes
No new routes. The existing stub is implemented:

- `GET /profile`: renders the profile page. Access: logged-in. A signed-out
  visitor is redirected to `/login`.

One behaviour change: a successful `POST /login` redirects to `profile` instead
of `landing`.

## Database changes
No database changes. This step does not query the database.

## Templates
- **Create:** `templates/profile.html`, extending `base.html`, with four sections:
  1. **Account header:** initials avatar, name, email, member-since date
  2. **Summary stats:** total spent, number of transactions, top category
  3. **Recent transactions:** table of date, description, category, amount
  4. **Category breakdown:** one row per category with amount and a
     proportional bar
- **Modify:**
  - `templates/base.html`: make the signed-in user's name in the navbar a link to
    `profile`, and load Lucide icons
  - `templates/privacy.html`: list the Lucide CDN (unpkg) alongside Google Fonts
    as a third-party service

## Files to change
- `app.py`: implement `profile()`, change the post-login redirect
- `templates/base.html`
- `templates/privacy.html`
- `static/css/style.css`: add category color variables to `:root`, and keep the
  profile link visible below 600px (the current rule hides `.nav-links` links
  that lack `.nav-cta`)

## Files to create
- `templates/profile.html`
- `static/css/profile.css`

## New dependencies
No new pip packages. Lucide icons are loaded from the unpkg CDN, as required by
`.claude/skills/frontend-design/SKILL.md`. Pin an exact version, not `@latest`.

## Rules for implementation
- No SQLAlchemy or ORMs
- Parameterised queries only
- Passwords hashed with werkzeug
- Use CSS variables. Never hardcode hex values
- All templates extend `base.html`
- Read `.claude/skills/frontend-design/SKILL.md` before building the UI. Where it
  conflicts with existing tokens or classes (for example border radius), the
  existing ones win
- No queries or other database logic in this step
- Define the sample data in the `profile()` view and pass it to the template. Do
  not hardcode it in the HTML
- Show the signed-in user's name from the session. All other values are samples
- Sample data must be consistent: the category amounts add up to the total spent,
  the top category is the largest one, and the transaction count matches the
  transactions behind those amounts
- Use only the fixed categories: Food, Transport, Bills, Health, Entertainment,
  Shopping, Other
- Show amounts in ₹ with two decimals, right-aligned, using `tabular-nums`
- Page styles go in `static/css/profile.css`, linked through `{% block head %}`,
  with class names prefixed `profile-`. No `<style>` tags or `style` attributes;
  set bar widths without them (for example with `<progress>`)
- Internal links use `url_for()`
- Vanilla JS only

## Definition of done
- [ ] Visiting `/profile` while signed out redirects to `/login`
- [ ] Signing in as `demo@spendly.com` / `demo123` lands on `/profile`
- [ ] The page shows the account header, summary stats, recent transactions and
      category breakdown
- [ ] The header and navbar show the signed-in user's name
- [ ] The navbar name links to `/profile` from other pages, such as `/terms`
- [ ] The profile link and "Sign out" are both visible below 600px wide
- [ ] At 375px wide the page has no horizontal page scroll
- [ ] Category amounts add up to the total spent shown
- [ ] Lucide icons render and the browser console has no errors
- [ ] The privacy page mentions the icon CDN
- [ ] `profile.css` contains no hex color values
- [ ] `/logout` still signs the user out, and `/profile` then redirects to
      `/login`
