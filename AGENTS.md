# Working on CampusPin

Keep the Flask/Jinja/SQLite design straightforward to maintain. Shared server rules live in app.py and db.py. Bind SQL values, validate form choices and scope every report query to the session owner. Keep browser popups text-only and retain manual coordinate entry.

Use setup.bat for Windows setup, start.bat for a local demo, and the virtual environment's Python with `-m pytest -q` for regression tests. Use `-m flask --app app init-db` for safe schema initialization and `seed-demo` explicitly for fixtures. Keep real instance data, credentials and virtual environments outside version control.

Update docs/TEST_REPORT.md with observed results when verification changes. Keep third-party assets and their licenses together.
