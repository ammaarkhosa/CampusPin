"""One SQLite connection per request or CLI command."""

import sqlite3

import click
from flask import current_app, g
from flask.cli import with_appcontext


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(current_app.config["DATABASE"], timeout=10)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


def close_db(error=None):
    connection = g.pop("db", None)
    if connection is not None:
        connection.close()


def init_db():
    db = get_db()
    with db, current_app.open_resource("schema.sql", mode="r") as schema:
        # Serialize startup so two launchers cannot both try to add the column.
        db.executescript("BEGIN IMMEDIATE;\n" + schema.read())
        columns = {row["name"] for row in db.execute("PRAGMA table_info(users)")}
        if "role" not in columns:
            db.execute("""ALTER TABLE users ADD COLUMN role TEXT NOT NULL
                          DEFAULT 'user' CHECK (role IN ('user', 'admin'))""")
        # Only admin rows enter this index. Regular accounts are unrestricted.
        db.execute("""CREATE UNIQUE INDEX IF NOT EXISTS users_single_admin
                      ON users(role) WHERE role = 'admin'""")


@click.command("init-db")
@with_appcontext
def init_command():
    init_db()
    click.echo("Database ready.")


@click.command("make-admin")
@click.argument("email")
@with_appcontext
def make_admin(email):
    """Promote an existing account to the database's sole administrator."""
    email = email.strip().lower()
    init_db()
    db = get_db()
    with db:
        # Hold the write lock from the first check through the promotion.
        db.execute("BEGIN IMMEDIATE")
        account = db.execute(
            "SELECT id, role FROM users WHERE email = ?", (email,)
        ).fetchone()
        if account is None:
            raise click.ClickException(
                "Account not found. Register through the website first."
            )
        if account["role"] == "admin":
            click.echo("This account is already the administrator.")
            return
        if db.execute("SELECT 1 FROM users WHERE role = 'admin'").fetchone():
            raise click.ClickException("Another administrator already exists.")
        db.execute("UPDATE users SET role = 'admin' WHERE id = ?", (account["id"],))
    click.echo(f"Promoted {email} to administrator.")
