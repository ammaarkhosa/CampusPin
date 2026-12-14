"""Real forms and CSRF tokens against a new on-disk database for every test."""

import re

import pytest

from app import create_app
from db import init_db


@pytest.fixture
def app(tmp_path):
    app = create_app(
        {
            "TESTING": True,
            "DATABASE": str(tmp_path / "test.sqlite3"),
            "SECRET_KEY": "temporary-test-key",
        }
    )
    with app.app_context():
        init_db()
    return app


@pytest.fixture
def client(app):
    return app.test_client()


def post(client, path, values, token_path=None, follow=False):
    html = client.get(token_path or path).get_data(as_text=True)
    token = re.search(r'name="csrf_token" value="([^"]+)"', html)[1]
    return client.post(
        path, data={**values, "csrf_token": token}, follow_redirects=follow
    )


ACCOUNT = {
    "name": "Test Student",
    "email": "STUDENT@example.com",
    "password": " space pass ",
    "confirm": " space pass ",
}
REPORT = {
    "title": "Loose fixture",
    "description": "The wall fixture is loose.",
    "category": "Electrical",
    "priority": "High",
    "location_label": "East hall",
    "latitude": "33.601",
    "longitude": "73.053",
}


@pytest.fixture
def signed(client):
    assert post(client, "/signup", ACCOUNT).status_code == 302
    assert post(client, "/login", ACCOUNT).status_code == 302
    return client


@pytest.fixture
def admin(app):
    """Register a separate account and promote it through the real CLI."""
    client = app.test_client()
    account = {**ACCOUNT, "email": "manager@example.org", "name": "Manager"}
    assert post(client, "/signup", account).status_code == 302
    result = app.test_cli_runner().invoke(args=["make-admin", account["email"]])
    assert result.exit_code == 0, result.output
    assert post(client, "/login", account).status_code == 302
    return client
