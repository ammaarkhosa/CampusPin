# Verification report

The role-based access update was tested twice on 14 December 2026 using Windows, Python 3.13.14, SQLite 3.50.4 and Chrome 158.0.8127.108. Python dependencies are pinned in [requirements.txt](../requirements.txt). Playwright is an optional test dependency.

## Results

| Check | Observed result |
| --- | --- |
| `.\.venv\Scripts\python.exe -m pytest -q` | First pass **36 passed in 82.15s**. Second pass **36 passed in 80.71s** |
| `.\.venv\Scripts\python.exe -m pip check` | Both passes reported no broken requirements |
| Migration | Repeated initialization preserved all original user and report fields. Two concurrent initializations on a database copy also passed. SQLite integrity and foreign key checks passed |
| Promotion | Two separate CLI processes competed to promote different accounts in a temporary database. One succeeded, one was rejected and one administrator remained. SQLite also rejected a direct second administrator update |
| Authorization | Both runs checked fresh registrations, account and role changes during active sessions, forged roles, forged owners and statuses, cross-account reads, and direct GET and POST attempts. Unauthorized edit and delete requests returned 403. Missing CSRF tokens on permitted administrator routes returned 400 |
| Repeat initialization and seed | init-db preserved records. Second seed reported “Demo email already exists. Seeding skipped.” The final suite also verified preservation of a pre-existing ordinary account with the demo email |
| Windows launcher | `start.bat /no-browser` served the login page with a CSRF token and returned 401 for the anonymous report API |
| Dashboard | Verified the seeded 8 reports and 25% resolution rate, empty accounts, and an administrator dashboard spanning two submitters with 50% resolved |
| Browser regression | Both passes verified registration, shared login, regular submission, administrator promotion and login, cross-account edit and deletion, status changes, marker popups, layer toggling, filters, logout and persistence after process restart |
| Responsive and keyboard | Each pass checked four regular-user views and nine administrator views at 360, 768 and 1440 pixels. All 39 checks passed, including labels, page width and hidden user actions. Skip link and mobile navigation worked |
| Console and degraded services | The final run observed no uncaught JavaScript errors. Blocked tile requests showed a warning while markers and coordinate entry worked. Failed JSON showed a retry link which recovered. Missing Leaflet displayed a fallback message |
| Separate live street tiles | Both runs decoded a real 256-pixel OpenStreetMap tile at the configured center and verified visible attribution |

## What the route tests assert

- **Accounts and requests.** Normalization, unique email, length limits, password confirmation, whitespace-preserving hashing/login, incorrect credentials, logout, stale account session, missing CSRF token and anonymous API access. Tests fetch real CSRF tokens. Protection stays enabled.
- **CRUD and constraints.** Create enforces Open and ignores a forged owner. Idempotent initialization, foreign keys, enum constraints and range checks are exercised. Invalid form values, blank coordinates, out-of-range numbers, NaN and infinity produce errors without a write. The edit prepopulates fields, retains invalid submissions and advances the database timestamp after a successful update.
- **Persistence and ownership.** A fresh application reopens an edited row. The Chrome run additionally terminated the server process and started a new one on the same port with the same on-disk database. Another account could not read, edit or delete the first account's row or see it in filtered results, statistics or JSON.
- **Statistics and search.** Empty state, seeded status totals, category counts, newest five, resolution rate, high-priority unresolved, and changes after writes are checked. All three filters combine with search. Unknown filter choices return 400. Literal punctuation, wildcard characters and SQL-like input are handled as data.
- **Safe rendering and failures.** Markup-like text survives storage and renders as text in detail pages and marker popups. Map JSON excludes account fields. A forced database error produced the friendly 500 page without exposing the internal diagnostic.

## Reproduce the checks

Start in the project directory after running setup.bat.

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m pip check
```

The browser script needs Google Chrome installed, or set `CAMPUSPIN_BROWSER=msedge` for an installed Edge channel. To reproduce on Windows without changing project requirements, run the commands below in PowerShell. Each run creates an isolated, temporary SQLite database and separate loopback server.

```powershell
$browserTools = Join-Path $env:TEMP 'campuspin-browser-tools'
.\.venv\Scripts\python.exe -m pip install --target $browserTools playwright==1.66.0
$env:PYTHONPATH = $browserTools
.\.venv\Scripts\python.exe tests\browser_check.py
.\.venv\Scripts\python.exe tests\browser_check.py --live
Remove-Item Env:\PYTHONPATH
```

The default browser regression intercepts OSM requests and deliberately fails them. Report data, Flask, SQLite, Leaflet, marker icons, popups and interaction controls are real. The separate `--live` command opens one ordinary map view with normal network access. It requires internet access.

## Coverage limits

The checks covered Windows and Chrome, including browser viewport simulation. macOS and Linux installation, physical mobile devices, a full assistive-technology audit and production hosting remain outside this verification. Live tiles depend on OpenStreetMap service availability and an internet connection.
