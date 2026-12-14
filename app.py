"""CampusPin routes. Run with python -m flask --app app run."""

import math
import os
import re
import secrets
import sqlite3
from pathlib import Path

from flask import (
    Flask,
    abort,
    flash,
    g,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from flask_wtf.csrf import CSRFProtect
from werkzeug.security import check_password_hash, generate_password_hash

from db import close_db, get_db, init_command, make_admin
from seed import seed_command

CATEGORIES = (
    "Classroom equipment",
    "Furniture",
    "Water & sanitation",
    "Electrical",
    "Connectivity",
    "Accessibility",
    "Other",
)
PRIORITIES = ("Low", "Medium", "High")
STATUSES = ("Open", "In progress", "Resolved")
FILTERS = {"category": CATEGORIES, "priority": PRIORITIES, "status": STATUSES}
PUBLIC = {"login", "signup", "static", "index"}


def local_secret(directory):
    # Publish a fully written key atomically when two local processes start together.
    key = directory / "secret.key"
    if not key.exists():
        temporary = directory / (secrets.token_hex(12) + ".tmp")
        temporary.write_bytes(secrets.token_bytes(32))
        try:
            os.link(temporary, key)
        except FileExistsError:
            pass
        finally:
            temporary.unlink()
    return key.read_bytes()


def report_scope():
    """Administrators can read every report. Other accounts see only their own."""
    if g.user["role"] == "admin":
        return "1=1", []
    return "user_id = ?", [g.user["id"]]


def visible_report(report_id):
    scope, values = report_scope()
    report = (
        get_db()
        .execute(
            f"SELECT * FROM reports WHERE id = ? AND {scope}", (report_id, *values)
        )
        .fetchone()
    )
    if report is None:
        abort(404)
    return report


def report_filters():
    """Only constant column names enter SQL. Every submitted value is bound."""
    scope, values = report_scope()
    conditions = [scope]
    active = {name: request.args.get(name, "").strip() for name in ("q", *FILTERS)}
    for column, choices in FILTERS.items():
        if active[column]:
            if active[column] not in choices:
                abort(400, description=f"Choose a listed {column}.")
            conditions.append(f"{column} = ?")
            values.append(active[column])
    if active["q"]:
        conditions.append("""(instr(lower(title), lower(?)) > 0
                           OR instr(lower(location_label), lower(?)) > 0
                           OR instr(lower(description), lower(?)) > 0)""")
        values.extend([active["q"]] * 3)
    return active, " AND ".join(conditions), values


def validate_report(form, editing):
    errors = {}
    values = {}
    for field, low, high in (
        ("title", 3, 100),
        ("description", 5, 1000),
        ("location_label", 2, 120),
    ):
        values[field] = form.get(field, "").strip()
        if not low <= len(values[field]) <= high:
            errors[field] = f"Enter {low} to {high} characters."
    for field, choices in FILTERS.items():
        values[field] = (
            "Open" if field == "status" and not editing else form.get(field, "")
        )
        if values[field] not in choices:
            errors[field] = "Choose a listed option."
    for field, limit in (("latitude", 90), ("longitude", 180)):
        try:
            number = float(form.get(field, ""))
            if not math.isfinite(number) or abs(number) > limit:
                raise ValueError
            values[field] = number
        except ValueError:
            errors[field] = f"Enter a number between {-limit} and {limit}."
    return values, errors


def create_app(test_config=None):
    app = Flask(__name__, instance_relative_config=True)
    directory = Path(app.instance_path)
    directory.mkdir(parents=True, exist_ok=True)
    app.config.from_mapping(
        DATABASE=str(directory / "campuspin.sqlite3"),
        SECRET_KEY=os.getenv("SECRET_KEY"),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=os.getenv("CAMPUSPIN_HTTPS") == "1",
        MAX_CONTENT_LENGTH=64 * 1024,
        MAP_LAT=float(os.getenv("CAMPUSPIN_LAT", "33.60")),
        MAP_LNG=float(os.getenv("CAMPUSPIN_LNG", "73.05")),
        MAP_ZOOM=int(os.getenv("CAMPUSPIN_ZOOM", "13")),
    )
    app.config.update(test_config or {})
    if not app.config["SECRET_KEY"]:
        app.config["SECRET_KEY"] = local_secret(directory)
    app.teardown_appcontext(close_db)
    app.cli.add_command(init_command)
    app.cli.add_command(seed_command)
    app.cli.add_command(make_admin)

    @app.before_request
    def load_user():
        g.user = None
        if request.endpoint == "static":
            return
        if "user_id" in session:
            g.user = (
                get_db()
                .execute(
                    "SELECT id,name,role FROM users WHERE id=?", (session["user_id"],)
                )
                .fetchone()
            )
            if g.user is None:
                session.clear()
        if request.endpoint and request.endpoint not in PUBLIC and g.user is None:
            if request.endpoint == "map_data":
                return jsonify(error="Sign in to view reports."), 401
            return redirect(url_for("login"))
        # Check both GET and POST before looking up any administrative target.
        if request.endpoint in ("edit", "delete") and g.user["role"] != "admin":
            abort(403)

    CSRFProtect(app)

    @app.after_request
    def private_cache(response):
        if request.endpoint != "static":
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.context_processor
    def options():
        return {
            "categories": CATEGORIES,
            "statuses": STATUSES,
            "priorities": PRIORITIES,
        }

    @app.get("/")
    def index():
        return redirect(url_for("dashboard" if g.user else "login"))

    @app.route("/signup", methods=["GET", "POST"])
    def signup():
        errors = {}
        form = request.form
        if request.method == "POST":
            name = form.get("name", "").strip()
            email = form.get("email", "").strip().lower()
            password = form.get("password", "")
            if not 2 <= len(name) <= 80:
                errors["name"] = "Enter a name of 2 to 80 characters."
            if len(email) > 254 or not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
                errors["email"] = "Enter a valid email address."
            if not 8 <= len(password) <= 128:
                errors["password"] = "Use 8 to 128 characters."
            if password != form.get("confirm"):
                errors["confirm"] = "The passwords must match."
            if not errors:
                db = get_db()
                try:
                    with db:
                        db.execute(
                            "INSERT INTO users(name,email,password_hash) VALUES(?,?,?)",
                            (name, email, generate_password_hash(password)),
                        )
                except sqlite3.IntegrityError:
                    errors["email"] = "This email is already registered."
                else:
                    flash("Account created. Sign in to your workspace.")
                    return redirect(url_for("login"))
        return render_template(
            "signup.html", errors=errors, form=form
        ), 400 if errors else 200

    @app.route("/login", methods=["GET", "POST"])
    def login():
        errors = {}
        if request.method == "POST":
            email = request.form.get("email", "").strip().lower()
            user = (
                get_db()
                .execute("SELECT * FROM users WHERE email=?", (email,))
                .fetchone()
            )
            if user and check_password_hash(
                user["password_hash"], request.form.get("password", "")
            ):
                session.clear()
                session["user_id"] = user["id"]
                return redirect(url_for("dashboard"))
            errors["password"] = "Incorrect email or password."
        return render_template(
            "login.html", errors=errors, form=request.form
        ), 400 if errors else 200

    @app.post("/logout")
    def logout():
        session.clear()
        flash("You have signed out.")
        return redirect(url_for("login"))

    @app.get("/dashboard")
    def dashboard():
        db = get_db()
        scope, values = report_scope()
        counts = dict.fromkeys(STATUSES, 0)
        counts.update(
            dict(
                db.execute(
                    f"SELECT status,count(*) FROM reports WHERE {scope} GROUP BY status",
                    values,
                )
            )
        )
        total = sum(counts.values())
        category_counts = dict(
            db.execute(
                f"SELECT category,count(*) FROM reports WHERE {scope} GROUP BY category",
                values,
            )
        )
        high = db.execute(
            f"SELECT count(*) FROM reports WHERE {scope} AND priority='High' AND status!='Resolved'",
            values,
        ).fetchone()[0]
        recent = db.execute(
            f"SELECT * FROM reports WHERE {scope} ORDER BY created_at DESC,id DESC LIMIT 5",
            values,
        ).fetchall()
        return render_template(
            "dashboard.html",
            counts=counts,
            total=total,
            high=high,
            rate=round(100 * counts["Resolved"] / total, 1) if total else 0,
            category_counts=category_counts,
            recent=recent,
        )

    @app.get("/reports")
    def reports():
        active, where, values = report_filters()
        rows = get_db().execute(
            f"SELECT * FROM reports WHERE {where} ORDER BY created_at DESC,id DESC",
            values,
        )
        return render_template("reports.html", rows=rows.fetchall(), active=active)

    @app.route("/reports/new", methods=["GET", "POST"])
    @app.route(
        "/reports/<int:report_id>/edit", methods=["GET", "POST"], endpoint="edit"
    )
    def report_form(report_id=None):
        existing = visible_report(report_id) if report_id is not None else None
        errors = {}
        if request.method == "POST":
            data, errors = validate_report(request.form, existing is not None)
            if not errors:
                db = get_db()
                fields = (
                    "title",
                    "description",
                    "location_label",
                    "category",
                    "priority",
                    "status",
                    "latitude",
                    "longitude",
                )
                values = tuple(data[key] for key in fields)
                with db:
                    if existing is None:
                        cursor = db.execute(
                            """INSERT INTO reports(title,description,location_label,category,
                            priority,status,latitude,longitude,user_id) VALUES(?,?,?,?,?,?,?,?,?)""",
                            (*values, g.user["id"]),
                        )
                        report_id = cursor.lastrowid
                    else:
                        db.execute(
                            """UPDATE reports SET title=?,description=?,location_label=?,category=?,
                            priority=?,status=?,latitude=?,longitude=?,updated_at=CURRENT_TIMESTAMP
                            WHERE id=? AND user_id=?""",
                            (*values, report_id, existing["user_id"]),
                        )
                flash("Report updated." if existing else "Report created.")
                return redirect(url_for("detail", report_id=report_id))
        form = request.form if request.method == "POST" else dict(existing or {})
        return render_template(
            "report_form.html", existing=existing, form=form, errors=errors
        ), 400 if errors else 200

    @app.get("/reports/<int:report_id>")
    def detail(report_id):
        return render_template("report_detail.html", report=visible_report(report_id))

    @app.route("/reports/<int:report_id>/delete", methods=["GET", "POST"])
    def delete(report_id):
        report = visible_report(report_id)
        if request.method == "POST":
            db = get_db()
            with db:
                db.execute(
                    "DELETE FROM reports WHERE id=? AND user_id=?",
                    (report_id, report["user_id"]),
                )
            flash("Report deleted.")
            return redirect(url_for("reports"))
        return render_template("confirm_delete.html", report=report)

    @app.get("/map")
    def map_page():
        active, _, _ = report_filters()
        return render_template(
            "map.html", active=active, focus=request.args.get("focus", type=int)
        )

    @app.get("/api/reports/map")
    def map_data():
        _, where, values = report_filters()
        rows = get_db().execute(
            f"""SELECT id,title,description,category,priority,status,
            location_label,latitude,longitude FROM reports WHERE {where} ORDER BY created_at DESC,id DESC""",
            values,
        )
        return jsonify(reports=[dict(row) for row in rows])

    def error_page(error):
        code = error.code
        message = {
            400: "Check the form values or reload the page for a fresh form.",
            403: "Only the administrator can edit or delete reports.",
            404: "This page or report is unavailable.",
            413: "The submitted form is too large.",
            500: "The request could not be completed. Please try again.",
        }[code]
        if code == 400 and error.description.startswith("Choose a listed"):
            message = error.description
        if request.endpoint == "map_data":
            return jsonify(error=message), code
        return render_template("error.html", code=code, message=message), code

    for code in (400, 403, 404, 413, 500):
        app.register_error_handler(code, error_page)
    return app
