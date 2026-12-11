"""Seed fictional maintenance reports when the sample account is available."""

import os

import click
from flask.cli import with_appcontext
from werkzeug.security import generate_password_hash

from db import get_db

DEMO_EMAIL = "demo@campuspin.example"
# Each row is a fictional location and maintenance observation.
SAMPLES = [
    (
        "Projector loses signal",
        "HDMI input flickers during presentations.",
        "Classroom equipment",
        "Medium",
        "Open",
        "Lecture hall A",
        33.6021,
        73.0482,
    ),
    (
        "Loose reading desk",
        "The rear leg moves when the desk is used.",
        "Furniture",
        "Low",
        "Resolved",
        "Reading room",
        33.5995,
        73.0468,
    ),
    (
        "Tap leaking near courtyard",
        "Water collects below the outdoor tap.",
        "Water & sanitation",
        "High",
        "Open",
        "East courtyard",
        33.6014,
        73.0521,
    ),
    (
        "Corridor lights out",
        "Two ceiling lights need inspection.",
        "Electrical",
        "High",
        "In progress",
        "Science corridor",
        33.6040,
        73.0512,
    ),
    (
        "Wi-Fi drops in study area",
        "The wireless connection drops repeatedly.",
        "Connectivity",
        "Medium",
        "In progress",
        "Study commons",
        33.5982,
        73.0499,
    ),
    (
        "Ramp handrail loose",
        "The lower section of the handrail moves.",
        "Accessibility",
        "High",
        "Open",
        "Library entrance",
        33.6008,
        73.0474,
    ),
    (
        "Bench slat repaired",
        "The replacement slat is secure.",
        "Furniture",
        "Low",
        "Resolved",
        "Garden walk",
        33.5976,
        73.0524,
    ),
    (
        "Noticeboard latch sticks",
        "The display case latch needs adjustment.",
        "Other",
        "Low",
        "In progress",
        "Student centre",
        33.6029,
        73.0540,
    ),
]


@click.command("seed-demo")
@with_appcontext
def seed_command():
    db = get_db()
    if db.execute("SELECT id FROM users WHERE email = ?", (DEMO_EMAIL,)).fetchone():
        click.echo("Demo email already exists. Seeding skipped.")
        return
    password = os.environ.get("CAMPUSPIN_DEMO_PASSWORD")
    if password is None:
        password = click.prompt(
            "Choose a demo password", hide_input=True, confirmation_prompt=True
        )
    if not 8 <= len(password) <= 128:
        raise click.ClickException("Choose a password of 8 to 128 characters.")
    with db:
        cursor = db.execute(
            "INSERT INTO users(name,email,password_hash) VALUES(?,?,?) ON CONFLICT(email) DO NOTHING",
            ("Demo User", DEMO_EMAIL, generate_password_hash(password)),
        )
        if not cursor.rowcount:
            click.echo("Demo email already exists. Seeding skipped.")
            return
        for row in SAMPLES:
            title, description, *details = row
            db.execute(
                """INSERT INTO reports(user_id,title,description,category,priority,status,
                   location_label,latitude,longitude) VALUES(?,?,?,?,?,?,?,?,?)""",
                (
                    cursor.lastrowid,
                    title,
                    "Fictional demo data. " + description,
                    *details,
                ),
            )
    click.echo(f"Created {DEMO_EMAIL} with eight fictional demo reports.")
