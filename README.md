# CampusPin

CampusPin is a map-based campus maintenance and issue management system. Users submit issues with geographic coordinates and track their status. One administrator can manage reports across all accounts.

## Features

- Everyone signs in through the same page. Registration creates a regular user, including the first account.
- **Users** can submit reports with a category, priority, and location. They can view their own reports, dashboard, and map. New reports start **Open**.
- **The administrator** can also see all reports and aggregate statistics, edit details and locations, change status to **Open**, **In progress**, or **Resolved**, and confirm deletions. Editing preserves the original submitter.
- Pick a location on the map or enter latitude and longitude. The report map uses a street base layer and a toggleable marker overlay. Select a marker for a report preview and detail link.
- Search by title, description, or location. Combine the search with category, status, and priority filters in the list or map.
- Track status totals, category counts, resolution rate, high-priority unresolved issues, and recent reports. The dashboard recalculates when loaded or refreshed.
- Use the responsive interface on desktop and mobile. Dates and times are displayed in UTC.

## Screenshots

The dashboard and report map below show fictional sample data.

![CampusPin dashboard with status totals, category counts, and resolution rate](docs/screenshots/dashboard.png)

![CampusPin report map with street tiles, an issue marker overlay, and a report popup](docs/screenshots/report-map.png)

## Technology stack

| Layer | Technology |
| --- | --- |
| Server | Python 3.12 or 3.13, Flask, Werkzeug, Flask-WTF |
| Persistence | SQLite via Python's `sqlite3` module |
| Interface | Jinja, HTML, CSS, JavaScript, Bootstrap 5 |
| Mapping | Leaflet 1.9.4 and OpenStreetMap raster tiles |
| Verification | pytest and optional Playwright browser checks |

Bootstrap and Leaflet ship with the application. See the [third-party notices](docs/THIRD_PARTY.md) for versions and attribution.

## Architecture

```mermaid
flowchart LR
    Browser <-->|HTML forms and report JSON| Flask
    Flask <-->|Parameterized SQL| SQLite
    Browser -->|Street tile requests| OSM[OpenStreetMap]
```

Flask renders pages with Jinja and supplies report data to Leaflet. Each protected request loads the account and role from SQLite using the signed session's user ID. The server checks permissions and validates CSRF tokens on form submissions. Passwords are hashed. The browser fetches street tiles separately from the report data.

## Database design

| Table | Purpose |
| --- | --- |
| `users` | Account name, unique normalized email, password hash, creation time, and role (`user` or `admin`) |
| `reports` | Owner, title, description, category, priority, status, location label, coordinates, and timestamps |

A user can own many reports. Every report references one user through `reports.user_id`. SQLite enforces the foreign key, coordinate ranges, and permitted categories, priorities, and statuses. The local database is `instance/campuspin.sqlite3`. See the [schema](schema.sql) and [system design](docs/SDLC.md) for the full entity relationship diagram and route contracts.

## Project structure

| Path | Contents |
| --- | --- |
| `app.py` | Flask configuration, routes, authentication, validation, dashboard, and map endpoint |
| `db.py`, `schema.sql` | SQLite connection management and schema |
| `seed.py` | Optional fictional account and report data |
| `templates/` | Server-rendered views and shared forms |
| `static/` | Application styles, map JavaScript, and bundled browser libraries |
| `setup.bat`, `start.bat`, `launch.py` | Windows setup and local launcher |
| `tests/`, `docs/` | Automated checks, system design, and verification notes |

## Installation and execution

Get the source by cloning `https://github.com/ammaarkhosa/CampusPin.git` or downloading and extracting the GitHub ZIP. Install Python with pip. Python 3.13 is the verified version, and the Windows setup also accepts Python 3.12. First-time dependency installation requires internet access.

### Windows

1. Double-click **setup.bat** to create a virtual environment, install the pinned dependencies, and initialize SQLite.
2. Double-click **start.bat** to start the server and open the default browser.

To run the same setup from PowerShell, open it in the project directory.

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m flask --app app init-db
.\.venv\Scripts\python.exe -m flask --app app run
```

If Python is on your PATH and you have no `py` launcher, use `python -m venv .venv` on the first line.

### macOS and Linux

```sh
python3.13 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -m flask --app app init-db
python -m flask --app app run
```

Open [http://127.0.0.1:5000](http://127.0.0.1:5000) and register to start with an empty workspace. Press **Ctrl+C** in the server terminal to stop the application.

### Upgrading an existing installation

Stop the previous server and back up `instance/`. Run **setup.bat** or `python -m flask --app app init-db` in the activated virtual environment. The migration adds a role to existing accounts and assigns them `user`. A partial unique index enforces a single administrator per database. Repeating initialization preserves accounts, roles, and reports. The Windows launcher also runs initialization on startup.

### Designate the administrator

Register the intended account on the website first. Verify the email belongs to that account before granting access. In the project directory on the server, replace `your@email.com` with the registered address and run this once in PowerShell.

```powershell
.\.venv\Scripts\python.exe -m flask --app app make-admin your@email.com
```

With an activated virtual environment, use `python -m flask --app app make-admin your@email.com`. Only the terminal command grants this role. It rejects an unknown email or a different account when an administrator already exists.

Sign in at `/login` with the account's existing email and password. The **Administrator** label appears beside the account name. An existing session picks up the new role on its next request. All devices must connect to the same running installation. The default launcher listens on the local computer only.

### Optional sample data

After initializing the database, run `python -m flask --app app seed-demo` with the virtual environment active. On Windows you can run `.\.venv\Scripts\python.exe -m flask --app app seed-demo` directly. Choose a password when prompted and sign in as `demo@campuspin.example`. The command adds eight fictional reports and skips an existing account at that address.

## Configuration and storage

| Setting | Purpose |
| --- | --- |
| `SECRET_KEY` | Session signing key. If unset, CampusPin creates a persistent key in the local instance folder |
| `CAMPUSPIN_HTTPS=1` | Enables the Secure cookie flag when serving over HTTPS |
| `CAMPUSPIN_LAT`, `CAMPUSPIN_LNG`, `CAMPUSPIN_ZOOM` | Initial map center and zoom |

Stop the app before backing up or restoring `instance/`. To reset the database, move the directory to a safe location, then rerun initialization. Keep backups and the active instance directory private.

## Testing

Run the following in the virtual environment.

```sh
python -m pip check
python -m pytest -q
```

The tests use temporary SQLite databases and cover authentication, permissions, report CRUD, persistence, search and dashboard calculations. The optional Chrome suite also checks marker interaction and responsive layouts. See the [test report](docs/TEST_REPORT.md) for browser commands and recorded results.

## Known limitations

- A database can have one administrator. Until an account is promoted, everyone can submit and track their own reports and editing is unavailable.
- OpenStreetMap tiles need an internet connection. Report markers and manual coordinates remain available if tiles fail.
- The included launcher serves on localhost and uses Werkzeug's development server. Public hosting requires a production WSGI server, HTTPS, and additional operational controls.
- Windows is the verified installation environment. macOS and Linux instructions are provided for local setup.

## Author

Ammaar Khosa. [GitHub profile](https://github.com/ammaarkhosa)
