import sqlite3
from urllib.parse import urlencode

import pytest
from conftest import ACCOUNT, REPORT, post
from flask import template_rendered
from werkzeug.security import check_password_hash

from app import create_app
from db import get_db, init_db


def stats(app, client):
    captured = {}

    def capture(sender, template, context, **extra):
        captured.update(context)

    with template_rendered.connected_to(capture, app):
        assert client.get("/dashboard").status_code == 200
    return captured


def test_init_constraints_and_auth(app, client):
    with app.app_context():
        init_db()
        db = get_db()
        assert db.execute("PRAGMA foreign_keys").fetchone()[0] == 1
        assert {
            r[0]
            for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")
        } == {"users", "reports"}
    assert client.get("/").location.endswith("/login")
    assert post(client, "/signup", ACCOUNT).location.endswith("/login")
    assert (
        post(
            client, "/signup", {**ACCOUNT, "email": " student@example.com "}
        ).status_code
        == 400
    )
    assert (
        post(
            client, "/login", {**ACCOUNT, "password": ACCOUNT["password"].strip()}
        ).status_code
        == 400
    )
    assert post(client, "/login", ACCOUNT).location.endswith("/dashboard")
    with app.app_context():
        row = get_db().execute("SELECT * FROM users").fetchone()
        assert row["email"] == "student@example.com"
        assert row["password_hash"] != ACCOUNT["password"]
        assert check_password_hash(row["password_hash"], ACCOUNT["password"])
    assert client.get("/").location.endswith("/dashboard")
    assert client.get("/logout").status_code == 405
    assert post(client, "/logout", {}, "/dashboard").location.endswith("/login")
    assert client.get("/api/reports/map").status_code == 401


@pytest.mark.parametrize(
    "field,value",
    [
        ("name", "a"),
        ("name", "a" * 81),
        ("email", "bad"),
        ("email", "a" * 251 + "@x.io"),
        ("password", "short"),
        ("password", "x" * 129),
        ("confirm", "wrong"),
    ],
)
def test_invalid_signup(client, field, value):
    assert post(client, "/signup", {**ACCOUNT, field: value}).status_code == 400


def test_protection_stale_session(app, client, signed, admin):
    for path in (
        "/logout",
        "/reports/new",
        "/login",
        "/signup",
    ):
        assert client.post(path).status_code == 400
    for path in ("/reports/1/edit", "/reports/1/delete"):
        assert admin.post(path).status_code == 400
        assert signed.post(path).status_code == 403
    with app.app_context(), get_db() as db:
        db.execute("DELETE FROM users")
    for path in (
        "/dashboard",
        "/reports",
        "/reports/new",
        "/reports/1",
        "/reports/1/edit",
        "/reports/1/delete",
        "/map",
    ):
        assert client.get(path).location.endswith("/login")
    response = client.get("/api/reports/map")
    assert response.status_code == 401 and response.is_json


@pytest.mark.parametrize(
    "field,value",
    [
        ("latitude", ""),
        ("latitude", "NaN"),
        ("longitude", "Infinity"),
        ("latitude", "91"),
        ("longitude", "-181"),
        ("longitude", "abc"),
        ("category", "Invalid"),
        ("priority", "Urgent"),
        ("title", "ab"),
        ("title", "a" * 101),
        ("description", "    "),
        ("description", "x" * 1001),
        ("location_label", "a"),
        ("location_label", "x" * 121),
    ],
)
def test_invalid_report(signed, field, value):
    html = post(signed, "/reports/new", {**REPORT, field: value})
    assert html.status_code == 400 and b'aria-invalid="true"' in html.data
    assert signed.get("/api/reports/map").json == {"reports": []}


def test_crud_restart(app, signed, admin):
    response = post(
        signed, "/reports/new", {**REPORT, "status": "Resolved", "user_id": 999}
    )
    path = response.location
    assert path == "/reports/1"
    new = signed.get("/api/reports/map").json["reports"][0]
    assert new["status"] == "Open" and new["title"] == REPORT["title"]
    changes = {
        "title": "Updated desk",
        "description": "Loose lower supports",
        "category": "Furniture",
        "priority": "Low",
        "status": "Resolved",
        "location_label": "West hall",
        "latitude": "0",
        "longitude": "-180",
    }
    assert post(admin, path + "/edit", {**changes, "status": "Done"}).status_code == 400
    assert post(admin, path + "/edit", changes).location == path
    # Rebuild the app and sign in again against the same database.
    restarted = create_app(
        {
            "TESTING": True,
            "DATABASE": app.config["DATABASE"],
            "SECRET_KEY": "restart-test",
        }
    )
    fresh = restarted.test_client()
    post(fresh, "/login", ACCOUNT)
    updated = fresh.get("/api/reports/map").json["reports"][0]
    assert updated == {**changes, "id": 1, "latitude": 0, "longitude": -180}
    assert fresh.get(path + "/delete").status_code == 403
    manager = restarted.test_client()
    post(manager, "/login", {**ACCOUNT, "email": "manager@example.org"})
    assert manager.get(path + "/delete").status_code == 200
    assert fresh.get(path).status_code == 200
    assert (
        post(manager, path + "/delete", {}, follow=True).data.count(b"Report deleted.")
        == 1
    )
    assert fresh.get(path).status_code == 404
    assert fresh.get("/api/reports/map").json == {"reports": []}


def test_owner_boundary(app, signed):
    post(signed, "/reports/new", REPORT)
    other = app.test_client()
    second = {**ACCOUNT, "email": "other@example.org"}
    post(other, "/signup", second)
    post(other, "/login", second)
    assert other.get("/reports/1").status_code == 404
    for suffix in ("edit", "delete"):
        assert other.get("/reports/1/" + suffix).status_code == 403
        assert (
            post(other, "/reports/1/" + suffix, REPORT, "/dashboard").status_code == 403
        )
    assert stats(app, other)["total"] == 0
    for path in ("/reports?q=fixture", "/map?focus=1", "/dashboard"):
        assert REPORT["title"].encode() not in other.get(path).data
    assert other.get("/api/reports/map?q=fixture").json == {"reports": []}
    post(other, "/reports/new", {**REPORT, "title": "Second record", "user_id": 1})
    assert [r["title"] for r in signed.get("/api/reports/map").json["reports"]] == [
        REPORT["title"]
    ]


def test_counts_seed_and_filters(app, client, monkeypatch, admin):
    runner = app.test_cli_runner()
    monkeypatch.setenv("CAMPUSPIN_DEMO_PASSWORD", ACCOUNT["password"])
    assert runner.invoke(args=["seed-demo"]).exit_code == 0
    post(client, "/login", {**ACCOUNT, "email": "demo@campuspin.example"})
    dashboard = stats(app, client)
    assert dashboard["counts"] == {"Open": 3, "In progress": 3, "Resolved": 2}
    assert (dashboard["total"], dashboard["rate"], dashboard["high"]) == (8, 25, 3)
    assert dashboard["category_counts"]["Furniture"] == 2
    assert [r["id"] for r in dashboard["recent"]] == [8, 7, 6, 5, 4]
    query = urlencode(
        {
            "q": "COURTYARD",
            "category": "Water & sanitation",
            "priority": "High",
            "status": "Open",
        }
    )
    result = client.get("/api/reports/map?" + query)
    assert result.headers["Cache-Control"] == "no-store"
    rows = result.json["reports"]
    assert len(rows) == 1 and rows[0]["id"] == 3
    assert set(rows[0]) == {"id", *REPORT, "status"}
    assert rows[0]["title"].encode() in client.get("/reports?" + query).data
    for q in ("%',1=1 --", "no-matches"):
        query = urlencode({"q": q})
        assert client.get("/api/reports/map?" + query).json == {"reports": []}
        assert b"No matching reports" in client.get("/reports?" + query).data
    for path in ("/api/reports/map", "/map", "/reports"):
        assert client.get(path + "?priority=X").status_code == 400
    assert post(admin, "/reports/3/delete", {}).status_code == 302
    assert "skipped" in runner.invoke(args=["seed-demo"]).output
    assert stats(app, client)["total"] == 7
    assert stats(app, client)["high"] == 2


def test_empty_and_live_stats(app, signed, admin):
    empty = stats(app, signed)
    assert (empty["total"], empty["high"], empty["rate"]) == (0, 0, 0)
    post(signed, "/reports/new", REPORT)
    assert stats(app, signed)["high"] == 1
    post(admin, "/reports/1/edit", {**REPORT, "status": "Resolved"})
    assert stats(app, signed)["rate"] == 100
    post(admin, "/reports/1/delete", {})
    assert stats(app, signed)["total"] == 0


def test_html_escaping_and_literal_search(signed):
    title = "<b>100%_fixed</b>"
    post(signed, "/reports/new", {**REPORT, "title": title})
    assert b"&lt;b&gt;100%_fixed&lt;/b&gt;" in signed.get("/reports/1").data
    assert signed.get("/api/reports/map?q=%25_").json["reports"][0]["title"] == title
    for term in ("LOOSE", "East hall"):
        assert (
            len(
                signed.get("/api/reports/map", query_string={"q": term}).json["reports"]
            )
            == 1
        )


def test_db_enforces_contract(app, signed):
    post(signed, "/reports/new", REPORT)
    with app.app_context():
        for field, value in (
            ("user_id", 999),
            ("category", "X"),
            ("priority", "X"),
            ("status", "X"),
            ("latitude", 91),
            ("longitude", -181),
        ):
            with pytest.raises(sqlite3.IntegrityError), get_db() as db:
                db.execute(f"UPDATE reports SET {field}=? WHERE id=1", (value,))


def test_seed_preserves_existing_account(app, client):
    account = {**ACCOUNT, "email": "demo@campuspin.example"}
    post(client, "/signup", account)
    post(client, "/login", account)
    post(client, "/reports/new", REPORT)
    result = app.test_cli_runner().invoke(args=["seed-demo"])
    assert result.exit_code == 0 and "skipped" in result.output
    with app.app_context():
        user = get_db().execute("SELECT * FROM users").fetchone()
        assert user["name"] == ACCOUNT["name"]
        assert check_password_hash(user["password_hash"], ACCOUNT["password"])
    assert [r["title"] for r in client.get("/api/reports/map").json["reports"]] == [
        REPORT["title"]
    ]


def test_edit_updates_timestamp_and_retains_invalid_input(app, signed, admin):
    post(signed, "/reports/new", REPORT)
    with app.app_context(), get_db() as db:
        db.execute("UPDATE reports SET updated_at='2000-01-01 00:00:00' WHERE id=1")
    invalid = post(
        admin,
        "/reports/1/edit",
        {**REPORT, "status": "Open", "title": "New title", "latitude": "91"},
    )
    assert invalid.status_code == 400 and b'value="New title"' in invalid.data
    post(admin, "/reports/1/edit", {**REPORT, "status": "Resolved"})
    with app.app_context():
        row = get_db().execute("SELECT updated_at FROM reports WHERE id=1").fetchone()
        assert row["updated_at"] > "2000-01-01 00:00:00"


def test_database_failure_has_friendly_page(app, signed, monkeypatch):
    app.config["PROPAGATE_EXCEPTIONS"] = False

    def unavailable():
        raise sqlite3.OperationalError("internal database diagnostic")

    monkeypatch.setattr("app.get_db", unavailable)
    page = signed.get("/dashboard")
    assert page.status_code == 500 and b"Request interrupted" in page.data
    assert b"internal database diagnostic" not in page.data


def test_regular_user_cannot_escalate_or_modify_reports(app, client):
    forged = {**ACCOUNT, "role": "admin", "is_admin": "1"}
    assert post(client, "/signup", forged).status_code == 302
    assert post(client, "/login", forged).status_code == 302
    with client.session_transaction() as session:
        session["role"] = "admin"
    data = {**REPORT, "status": "Resolved", "role": "admin", "user_id": "99"}
    assert post(client, "/reports/new", data).status_code == 302
    for path in ("/reports", "/reports/1", "/dashboard"):
        page = client.get(path + "?role=admin").data
        assert b"Administrator" not in page
        assert b"/reports/1/edit" not in page and b"/reports/1/delete" not in page
    for report_id in (1, 999):
        for action in ("edit", "delete"):
            path = f"/reports/{report_id}/{action}?role=admin"
            assert client.get(path).status_code == 403
            assert post(client, path, data, "/dashboard").status_code == 403
    with app.app_context():
        db = get_db()
        assert db.execute("SELECT role FROM users").fetchone()[0] == "user"
        row = db.execute("SELECT * FROM reports").fetchone()
        assert row["user_id"] == 1 and row["status"] == "Open"


def test_promotion_and_database_enforcement(app, signed):
    runner = app.test_cli_runner()
    missing = runner.invoke(args=["make-admin", "missing@example.org"])
    assert missing.exit_code != 0 and "Account not found" in missing.output
    result = runner.invoke(args=["make-admin", "  STUDENT@example.com  "])
    assert result.exit_code == 0 and "Promoted" in result.output
    assert b"Administrator" in signed.get("/dashboard").data
    repeated = runner.invoke(args=["make-admin", ACCOUNT["email"]])
    assert repeated.exit_code == 0 and "already" in repeated.output
    other = {**ACCOUNT, "email": "other@example.org"}
    assert post(app.test_client(), "/signup", other).status_code == 302
    rejected = runner.invoke(args=["make-admin", other["email"]])
    assert rejected.exit_code != 0 and "Another administrator" in rejected.output
    with app.app_context():
        init_db()
        db = get_db()
        for role in ("admin", "invalid"):
            with pytest.raises(sqlite3.IntegrityError), db:
                db.execute(
                    "UPDATE users SET role=? WHERE email=?", (role, other["email"])
                )
        assert (
            db.execute("SELECT count(*) FROM users WHERE role='admin'").fetchone()[0]
            == 1
        )
        # Simulate a role change while an authenticated session is still open.
        with db:
            db.execute("UPDATE users SET role='user' WHERE role='admin'")
    assert signed.get("/reports/1/edit").status_code == 403
    assert b"Administrator" not in signed.get("/dashboard").data


def test_global_reports_and_owner_visibility(app, signed, admin):
    another = app.test_client()
    account = {**ACCOUNT, "email": "other@example.org"}
    post(another, "/signup", account)
    post(another, "/login", account)
    post(signed, "/reports/new", REPORT)
    post(another, "/reports/new", {**REPORT, "title": "Broken lamp"})
    assert (
        post(admin, "/reports/1/edit", {**REPORT, "status": "Resolved"}).status_code
        == 302
    )
    dashboard = stats(app, admin)
    assert (dashboard["total"], dashboard["high"], dashboard["rate"]) == (2, 1, 50)
    assert dashboard["category_counts"] == {"Electrical": 2}
    assert [row["id"] for row in dashboard["recent"]] == [2, 1]
    assert stats(app, signed)["rate"] == 100 and stats(app, another)["rate"] == 0
    assert len(admin.get("/api/reports/map").json["reports"]) == 2
    query = "?q=lamp&priority=High&category=Electrical&status=Open"
    assert b"Broken lamp" in admin.get("/reports" + query).data
    assert admin.get("/api/reports/map" + query).json["reports"][0]["id"] == 2
    assert signed.get("/api/reports/map" + query).json["reports"] == []
    assert admin.get("/reports/2").status_code == 200
    assert post(admin, "/reports/2/delete", {}).status_code == 302
    assert stats(app, another)["total"] == 0
    assert post(admin, "/logout", {}, "/dashboard").status_code == 302
    assert admin.get("/reports/1/edit").location.endswith("/login")
    assert admin.get("/api/reports/map").status_code == 401


def test_legacy_migration_preserves_data(app, signed):
    post(signed, "/reports/new", REPORT)
    with app.app_context():
        db = get_db()
        # Recreate the previous five-column users table with an existing report.
        with db:
            db.execute("DROP INDEX users_single_admin")
            db.execute("ALTER TABLE users DROP COLUMN role")
        user = tuple(db.execute("SELECT * FROM users").fetchone())
        report = tuple(db.execute("SELECT * FROM reports").fetchone())
        init_db()
        init_db()
        assert tuple(db.execute("SELECT * FROM users").fetchone()) == (*user, "user")
        assert tuple(db.execute("SELECT * FROM reports").fetchone()) == report
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
    assert post(app.test_client(), "/login", ACCOUNT).status_code == 302
    assert signed.get("/reports/1/edit").status_code == 403
