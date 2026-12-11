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
| A6 | Private workspace | owned_report and session owner in all SQL | test_owner_boundary |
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

**Use cases.** A visitor registers or signs in. A signed-in user can search reports, record an issue at a location, inspect a map marker, update a status, or confirm deletion. The dashboard summarizes the account's reports. Logging out ends the session. The seeding command creates a fictional sample account on request.

**Data flow.** A user posts a CSRF-protected form. The route gets the owner from the signed session, validates values, commits a SQLite transaction and redirects to a GET. Recent reports, counts, and JSON reflect the next read of those rows. Report-specific reads and writes require both the report ID and the owner. A missing or foreign record produces the same 404.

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
| /dashboard | GET | Current owner's calculated statistics |
| /reports | GET | Owner's records in descending creation order, ID breaks ties |
| /reports/new | GET, POST | Create with server-assigned Open status |
| /reports/&lt;id&gt; | GET | Read owned report |
| /reports/&lt;id&gt;/edit | GET, POST | Display fields or commit update |
| /reports/&lt;id&gt;/delete | GET, POST | Display confirmation or commit removal |
| /map | GET | Render map shell, filters and optional focus |
| /api/reports/map | GET | JSON with a reports array, 401 JSON for anonymous access |

Invalid filter choices return 400. Unknown focus IDs open no popup. Filters use literal substring matching, including punctuation. Numeric limits and enums are checked in Python and SQLite. Text fields are trimmed, emails normalized, passwords left untouched. Account limits are name 2–80, email up to 254, password 8–128 plus confirmation. Report limits are title 3–100, description 5–1000, location 2–120, latitude ±90 and longitude ±180. The database enforces unique email, the report foreign key and enum/range checks. Owner/status and owner/creation indexes support private queries.

## Implementation, deployment and maintenance

The application separates connection lifecycle and seeding from routes, reuses one template for create/edit and one filter helper for both display modes. Shared auth and Leaflet layouts avoid duplicated markup. launch.py binds the loopback port before opening the browser. Optional browser tests live outside pytest collection to avoid requiring a browser on ordinary installs.

The implementation was checked at the database, route and browser levels. [Verification record](TEST_REPORT.md)

Setup, backup, restore, reset, dependency updates and environment variables are described in the [installation guide](../README.md). No roles, uploads, live tracking, work-order delivery, external accounts, geocoding or production deployment are included. A live street map depends on tile-service availability.
