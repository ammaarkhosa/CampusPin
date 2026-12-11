# Verification report

Tested on 11 December 2026 on Windows 10 x64 build 19045. Runtime was Python 3.13.14, pip 26.1.2, SQLite 3.50.4, Flask 3.1.3, Flask-WTF 1.3.0 and pytest 9.2.0. Browser runs used Chrome 158.0.8127.108 with Playwright 1.66.0. Browser tooling is an optional test dependency.

## Results

| Check | Observed result |
| --- | --- |
| `.\.venv\Scripts\python.exe -m pytest -q` | **32 passed in 47.64s** |
| `.\.venv\Scripts\python.exe -m pip check` | No broken requirements found |
| Fresh source extraction on Windows | setup.bat created a new virtual environment and SQLite database. The optional seed command created eight reports. pip check found no broken requirements and 32 tests passed in 20.70s |
| Repeat initialization and seed | init-db preserved records. Second seed reported “Demo email already exists. Seeding skipped.” The final suite also verified preservation of a pre-existing ordinary account with the demo email |
| Installed project start.bat | Opened the default browser at the local URL. GET / redirected to /login, which returned HTTP 200. Local CSS and Bootstrap JS returned HTTP 200 |
| Fictional sample account | Dashboard rendered 8 total reports, including 3 Open, 3 In progress and 2 Resolved, with a 25% resolution rate and 3 high-priority unresolved reports. All eight markers fit inside the map. Enter on a focused marker opened its popup |
| Browser regression | Passed account creation, login, location click, manual coordinate entry, create, detail, popup, overlay off/on, edit, filter, delete, logout and a real server process restart |
| Responsive and keyboard | Nine page types at each of 360, 768 and 1440 pixels, 27 checks. No page-wide horizontal overflow. Visible main heading and labeled visible form controls. Skip link, mobile menu and keyboard marker activation worked |
| Console and degraded services | The final run observed no uncaught JavaScript errors. Blocked tile requests showed a warning while markers and coordinate entry worked. Failed JSON showed a retry link which recovered. Missing Leaflet displayed a fallback message |
| Accessibility and visual inspection | Reviewed desktop sign-in, populated dashboard and report map in Chrome. Calculated 11 foreground/background text pairs including primary action, statuses, muted text and errors. Lowest measured ratio was 5.72 to 1 |
| Separate live street tiles | Chrome decoded a real 256-pixel OpenStreetMap tile at the default map center with attribution visible. A second check of the prepared eight-pin map displayed actual street imagery |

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

One browser run reported a connection reset in Chrome. The test now waits for pending requests before the intentional server shutdowns. The regression run and the live tile check both passed afterward.

## Coverage limits

The checks covered Windows and Chrome, including browser viewport simulation. macOS and Linux installation, physical mobile devices, a full assistive-technology audit and production hosting remain outside this verification. Live tiles depend on OpenStreetMap service availability and an internet connection.
