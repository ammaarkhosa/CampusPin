# CampusPin

CampusPin is a private, map-based campus maintenance workspace. Register, record a location, follow its status, and explore your reports on a map. Reports stay in the account that created them. The project does not dispatch work orders.

## Install from the ZIP on Windows

1. Extract the entire ZIP into a folder you can write to.
2. Install Python 3.13 with pip if needed. Enable “Add python.exe to PATH” or install the Python launcher. The setup script also accepts Python 3.12.
3. Double-click **setup.bat** to install the pinned packages and create a local SQLite database. First-time setup needs internet access.
4. Double-click **start.bat**. Your default browser opens at **http://127.0.0.1:5000**. Keep the console open while using the site and press **Ctrl+C** in that console to stop it.

Create an account for an empty workspace. To add the eight fictional demo reports, open PowerShell in the extracted folder after setup and run the command below. Choose an 8–128 character password when prompted, then sign in as **demo@campuspin.example**. Seeding skips an existing demo email.

```powershell
.\.venv\Scripts\python.exe -m flask --app app seed-demo
```

The ZIP contains the application, documentation and bundled browser libraries. Setup creates a new virtual environment and database on the destination computer.

## Manual Windows setup in PowerShell

Run in the project directory. Use `py -3.13` or `py -3.12` instead of `python` on the first line if your Python launcher manages multiple versions.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m flask --app app init-db
.\.venv\Scripts\python.exe -m flask --app app seed-demo
.\.venv\Scripts\python.exe -m flask --app app run
```

Calling the virtual environment's interpreter directly also works when PowerShell script activation is restricted. To activate it optionally, run `.\.venv\Scripts\Activate.ps1`.

## macOS or Linux

Use a Python 3.12 or 3.13 interpreter with venv, pip, and SQLite support. Substitute `python3.12` if appropriate.

```sh
python3.13 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -m flask --app app init-db
python -m flask --app app seed-demo
python -m flask --app app run
```

Open **http://127.0.0.1:5000**. Stop Flask with **Ctrl+C**. Skip the seed command for a blank installation. For unattended seeding the CLI also accepts an 8–128 character password in `CAMPUSPIN_DEMO_PASSWORD`. Remove that environment variable after use.

## Use the workspace

- **Dashboard** shows your status totals, resolution rate, high-priority unresolved count, category distribution, and five newest reports. Rates use one decimal place where needed.
- **New report** accepts a title, description, category, priority, location label and coordinates. Click the map or enter latitude and longitude manually. A new report starts Open.
- **Reports** supports a literal, case-insensitive search in title, description and location. Category, status and priority filters combine with the search. Open a title to read, edit, locate or delete the record.
- **Map** loads the same filtered records. Click a marker or focus it and press Enter. The layer control toggles the issue markers. The map and list link to one another with active filters.
- **Edit report** can move the marker and change status. Delete requires a separate confirmation. Dates and times are displayed in UTC.

The fictional demo has three Open, three In progress and two Resolved records, with three high-priority unresolved and a 25% resolution rate. Its coordinates are illustrative. The map starts near Rawalpindi/Islamabad and fits matching reports when there are results.

## Architecture and source guide

The browser sends HTML forms to Flask. Flask verifies the session, CSRF token, ownership and form values, then reads or commits SQLite rows. Jinja renders HTML. Leaflet fetches the signed-in user's point data from Flask and street tiles from OpenStreetMap. Bootstrap and Leaflet code load from local files. Only the street imagery depends on an external service during normal use.

| File | Responsibility |
| --- | --- |
| `app.py` | Application factory, validation, authentication, owner-scoped CRUD, filters, dashboard and map JSON |
| `db.py`, `schema.sql` | Request-scoped connections, constraints, indexes and idempotent initialization |
| `seed.py` | Explicit, transactional fictional dataset |
| `templates/` | Server-rendered pages, shared form controls, map and account layouts |
| `static/js/` | Shared tile setup, report markers and coordinate picker |
| `static/css/style.css`, `static/vendor/` | Interface styles and bundled browser libraries |
| `launch.py`, `start.bat`, `setup.bat` | Windows installation and local browser launch |
| `tests/` | Isolated Flask tests and optional Chrome acceptance run |
| `docs/` | System design, route contracts, third-party notices and verification results |

## Verification

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m pip check
```

On an activated environment use `python -m pytest -q`. Tests create temporary databases. Browser regression and live tile checks have separate commands. [Test report](docs/TEST_REPORT.md)

## Configuration, maintenance and troubleshooting

- The default database and stable session-signing key are created in ignored `instance/`. Keep this directory private. To supply your own persistent secret set `SECRET_KEY`. Changing it invalidates existing sessions. Set `CAMPUSPIN_HTTPS=1` only when serving over HTTPS to enable Secure cookies.
- To change the initial map view, set `CAMPUSPIN_LAT`, `CAMPUSPIN_LNG` and `CAMPUSPIN_ZOOM` to valid numeric values before starting Flask. Use latitude within ±85 for the street map, longitude within ±180 and zoom 0–19.
- **Backup** by stopping the server and copying the entire `instance` directory to a private location. **Restore** with the server stopped. Rename the current instance directory as a backup, copy the saved one into place and restart.
- **Reset** only when you intend to remove all local accounts and reports. Stop the server, verify your backup, and move `instance` aside. Run setup again for a fresh database, then seed if wanted. Delete the old backup yourself only after verifying the reset. Neither launcher deletes records.
- If Python opens the Microsoft Store or cannot be found, use the installed Python launcher or install Python with PATH enabled. If a dependency is missing, rerun setup. If port 5000 is busy, stop the existing instance or run `python -m flask --app app run --port 5001` in the activated environment and open that port.
- If a POST returns 400 after an idle session, reload the form for a fresh CSRF token and submit again. If the map cannot load street tiles, use the list or numeric coordinates and retry when connected. CampusPin does not cache offline tile packs.
- Test dependency upgrades in a fresh virtual environment, rerun both suites and update the pins and license notes together. The local development server has debug disabled by default. A production deployment would also need a production WSGI server, HTTPS, rate limiting, password recovery, email verification and moderation.

[SDLC and traceability](docs/SDLC.md) · [Third-party notices](docs/THIRD_PARTY.md)
