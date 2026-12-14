# CampusPin system design

## Scope and verification

CampusPin supports private accounts, persistent issue reporting, a dashboard calculated from stored reports, and an interactive map with an independent report layer. The table links each capability to its implementation and regression coverage.

| ID | Outcome | Implementation | Observable check |
| --- | --- | --- | --- |
| A1 | Durable relational storage | schema.sql, db.get_db, init-db | test_init_constraints_and_auth, test_crud_restart, browser process restart |
| A2 | Signup, login and logout | /signup, /login, /logout | test_init_constraints_and_auth, test_invalid_signup |
| A3 | Protected pages, API and form submissions | load_user, CSRFProtect | test_protection_stale_session |
| A4 | Geolocated create and validation | /reports/new, validate_report | test_invalid_report, browser picker |
| A5 | Read, edit and confirmed delete | /reports/id and its edit/delete forms | test_crud_restart, browser_check |
| A6 | Role-based report access | load_user, report_scope, visible_report, make-admin | test_owner_boundary, test_global_reports_and_owner_visibility, test_promotion_and_database_enforcement |
| A7 | Status totals, bars, recent records and rates | /dashboard | test_empty_and_live_stats, test_counts_seed_and_filters |
| A8 | Matching filters across views | report_filters | test_counts_seed_and_filters, test_html_escaping_and_literal_search |
| A9 | Base tiles, point overlay, popup, focus and picker | /map, /api/reports/map, static/js | browser_check and separate live tile check |
| A10 | Safe text and finite numbers | Jinja escaping, textContent, validate_report | test_html_escaping_and_literal_search, test_invalid_report, browser popup |
| A11 | Usable pages and recoverable map failures | shared templates, semantic forms and status messages | browser_check at three viewport widths |
| A12 | Repeatable demo and empty accounts | seed-demo, registration | test_counts_seed_and_filters, test_empty_and_live_stats |
| A13 | Reproducible handoff | pinned requirements, launchers, local vendors and docs | clean setup and launcher checks in TEST_REPORT.md |

## Design

```mermaid
flowchart LR
    User -->|register or sign in| Browser
    Browser -->|HTML forms or GET map data| Flask
    Flask -->|parameterized queries| SQLite
    Flask -->|HTML or JSON| Browser
    Browser -->|viewport tiles| OSM[OpenStreetMap]
```

```mermaid
erDiagram
    USERS ||--o{ REPORTS : owns
    USERS {
        INTEGER id PK
        TEXT name
        TEXT email UK
        TEXT password_hash
        TEXT role
        TEXT created_at
    }
    REPORTS {
        INTEGER id PK
        INTEGER user_id FK
        TEXT title
        TEXT description
        TEXT category
        TEXT priority
        TEXT status
        TEXT location_label
        REAL latitude
        REAL longitude
        TEXT created_at
        TEXT updated_at
    }
```

**Use cases.** Regular users submit and track their own reports. The administrator can also view and manage every report. The dashboard, map, and filters share the same visibility rules. Signing out clears the session.

**Permissions.** Registration defaults to `user`. The terminal command `make-admin` checks the account under a SQLite write lock. A partial unique index on `users(role)` for `role = 'admin'` enforces the limit. During initialization, older databases gain the role column before the index is created. Every protected request reloads the account and its role by session user ID.

**Data flow.** The server validates the CSRF-protected form, commits the transaction and redirects to a GET. Report creation uses the signed-in ID and Open status. Administrator edits preserve the report owner. Regular users receive 403 for edit and delete requests, and 404 when reading another account's report. The map endpoint returns only permitted report fields.

**Page wireframes**

```text
Dashboard   navigation | overview + create | four totals
            categories + resolution summary | recent five
Reports     navigation | search + three filters | records + edit
Map         navigation | shared filters | count + street map + overlay toggle
New/Edit    navigation | issue fields | location picker + numeric inputs | save
Detail      navigation | title + edit | status, description, times | location + map
```

## Route contracts

| Path | Method | Result |
| --- | --- | --- |
| / | GET | Redirect to sign-in or dashboard |
| /signup, /login | GET, POST | Render form, validate and redirect on success |
| /logout | POST | Clear session and return to login |
| /dashboard | GET | Personal statistics or administrator totals across accounts |
| /reports | GET | Visible reports in descending creation order, ID breaks ties |
| /reports/new | GET, POST | Create with server-assigned Open status |
| /reports/&lt;id&gt; | GET | Read a visible report |
| /reports/&lt;id&gt;/edit | GET, POST | Administrator only, display fields or commit update |
| /reports/&lt;id&gt;/delete | GET, POST | Administrator only, display confirmation or commit removal |
| /map | GET | Render map shell, filters and optional focus |
| /api/reports/map | GET | JSON with a reports array, 401 JSON for anonymous access |

Invalid filter choices return 400. Unknown focus IDs open no popup. Filters use literal substring matching, including punctuation. Numeric limits and enums are checked in Python and SQLite. Text fields are trimmed, emails normalized, passwords left untouched. Account limits are name 2–80, email up to 254, password 8–128 plus confirmation. Report limits are title 3–100, description 5–1000, location 2–120, latitude ±90 and longitude ±180. The database enforces unique email, the report foreign key and enum/range checks. Owner/status and owner/creation indexes support private queries.

## Implementation, deployment and maintenance

The application separates connection lifecycle and seeding from routes, reuses one template for create/edit and one filter helper for both display modes. Shared auth and Leaflet layouts avoid duplicated markup. launch.py binds the loopback port before opening the browser. Optional browser tests live outside pytest collection to avoid requiring a browser on ordinary installs.

The implementation was checked at the database, route and browser levels. [Verification record](TEST_REPORT.md)

The [installation guide](../README.md) covers setup, upgrades, administrator promotion, backups, and environment variables. The street map depends on tile-service availability.
