"""Optional browser acceptance run. See TEST_REPORT.md. Uses a temporary database."""

import argparse
import multiprocessing
import os
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from werkzeug.serving import make_server

from app import create_app
from db import init_db


def serve(database, connection, port):
    import logging

    logging.getLogger("werkzeug").setLevel(logging.ERROR)
    app = create_app({"DATABASE": database, "SECRET_KEY": "browser-test-only"})
    with app.app_context():
        init_db()
    with make_server("127.0.0.1", port, app, threaded=True) as server:
        connection.send(server.server_port)
        connection.close()
        server.serve_forever()


@contextmanager
def server(database, port=0):
    reader, writer = multiprocessing.Pipe(duplex=False)
    process = multiprocessing.Process(target=serve, args=(database, writer, port))
    process.start()
    writer.close()
    try:
        assert reader.poll(25), "Temporary Flask server did not start"
        yield reader.recv()
    finally:
        reader.close()
        process.terminate()
        process.join(10)


def fill(page, fields):
    for name, value in fields.items():
        control = page.locator("#" + name)
        if control.evaluate("element => element.tagName") == "SELECT":
            control.select_option(value)
        else:
            control.fill(value)


def check_layout(page):
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), page.url
    expect(page.locator("main h1")).to_be_visible()
    for control in page.locator(
        "main input:visible,main select:visible,main textarea:visible"
    ).all():
        assert control.evaluate("el => el.labels.length > 0"), page.url


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--live",
        action="store_true",
        help="Separate interactive-map tile availability check",
    )
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as folder, sync_playwright() as playwright:
        db = str(Path(folder) / "browser.sqlite3")
        browser = playwright.chromium.launch(
            channel=os.getenv("CAMPUSPIN_BROWSER", "chrome"), headless=True
        )
        print("Browser:", browser.version, flush=True)
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        if not args.live:
            # Exercise tile failure without contacting OpenStreetMap in regression tests.
            page.route("https://tile.openstreetmap.org/**", lambda route: route.abort())
        errors = []
        console_errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on(
            "console",
            lambda message: (
                console_errors.append(f"{message.text} ({message.location['url']})")
                if message.type == "error"
                else None
            ),
        )
        with server(db) as port:
            base = f"http://127.0.0.1:{port}"
            page.goto(base)
            expect(page.get_by_role("heading", name="Welcome back")).to_be_visible()
            page.keyboard.press("Tab")
            expect(page.get_by_text("Skip to content")).to_be_focused()
            page.keyboard.press("Enter")
            expect(page.locator("main")).to_be_focused()
            page.get_by_role("link", name="Create an account").click()
            credentials = {
                "email": "browser@example.org",
                "password": "test-local-pass",
            }
            fill(
                page,
                {
                    **credentials,
                    "confirm": credentials["password"],
                    "name": "Browser Student",
                },
            )
            page.get_by_role("button", name="Create account").click()
            fill(page, credentials)
            page.get_by_role("button", name="Sign in").click()
            expect(page.get_by_text("No reports yet")).to_be_visible()
            if args.live:
                page.locator("nav").get_by_role("link", name="Map", exact=True).click()
                page.wait_for_function(
                    """() => [...document.querySelectorAll('.leaflet-tile-loaded')]
                    .some(img => img.naturalWidth === 256)""",
                    timeout=30000,
                )
                expect(
                    page.locator(".leaflet-control-attribution").get_by_text(
                        "OpenStreetMap"
                    )
                ).to_be_visible()
                print(
                    "Live OSM street tile decoded at the configured center. Attribution visible."
                )
                browser.close()
                return

            page.get_by_role("link", name="Create a report").click()
            title = "<b>Projector fixture</b>"
            fill(
                page,
                {
                    "title": title,
                    "description": "Bracket loose in class.",
                    "location_label": "Science lab",
                    "category": "Classroom equipment",
                    "priority": "High",
                },
            )
            page.locator("#picker").click(position={"x": 150, "y": 110})
            assert page.locator("#latitude").input_value()
            expect(page.locator(".leaflet-marker-icon")).to_have_count(1)
            fill(page, {"latitude": "33.602", "longitude": "73.051"})
            expect(page.locator(".leaflet-marker-icon")).to_have_count(1)
            expect(page.locator("#tile-warning")).to_be_visible()
            page.get_by_role("button", name="Create report").click()
            expect(page.get_by_role("heading", name=title)).to_be_visible()
            page.get_by_role("link", name="Locate on map").click()
            popup = page.locator(".leaflet-popup-content")
            for value in (
                title,
                "Science lab",
                "Classroom equipment",
                "High",
                "Open",
                "Bracket loose in class.",
            ):
                expect(popup).to_contain_text(value)
            expect(popup.locator("b")).to_have_count(0)
            expect(popup.get_by_role("link", name="View report")).to_have_attribute(
                "href", "/reports/1"
            )
            expect(page.locator(".leaflet-control-attribution")).to_contain_text(
                "OpenStreetMap"
            )
            toggle = page.get_by_role("checkbox", name="Reported issues")
            toggle.uncheck()
            expect(page.locator(".leaflet-marker-icon")).to_have_count(0)
            toggle.check()
            page.locator(".leaflet-marker-icon").click()
            popup.get_by_role("link", name="View report").click()
            expect(page.get_by_role("link", name="Edit report")).to_have_count(0)
            expect(page.get_by_role("link", name="Delete report")).to_have_count(0)
            expect(page.locator(".admin-label")).to_have_count(0)
            for width in (360, 768, 1440):
                page.set_viewport_size({"width": width, "height": 900})
                for path in ("/dashboard", "/reports", "/reports/1", "/map"):
                    page.goto(base + path)
                    check_layout(page)
                    expect(
                        page.locator('a[href$="/edit"], a[href$="/delete"]')
                    ).to_have_count(0)
            page.get_by_role("button", name="Log out").click()

            # Use a second registered account and promote it outside the browser.
            manager = {**credentials, "email": "manager@example.org"}
            page.get_by_role("link", name="Create an account").click()
            fill(
                page,
                {**manager, "confirm": manager["password"], "name": "Site Manager"},
            )
            page.get_by_role("button", name="Create account").click()
            application = create_app(
                {"DATABASE": db, "SECRET_KEY": "browser-test-only"}
            )
            result = application.test_cli_runner().invoke(
                args=["make-admin", manager["email"]]
            )
            assert result.exit_code == 0, result.output
            fill(page, manager)
            page.get_by_role("button", name="Sign in").click()
            expect(page.locator(".admin-label")).to_have_text("Administrator")
            expect(page.locator(".metric-1 strong")).to_have_text("1")
            page.locator("nav").get_by_role("link", name="Map", exact=True).click()
            page.locator(".leaflet-marker-icon").click()
            popup.get_by_role("link", name="View report").click()
            page.get_by_role("link", name="Edit report").click()
            fill(
                page,
                {
                    "status": "Resolved",
                    "title": "Repaired bracket",
                    "latitude": "33.62",
                    "longitude": "73.06",
                },
            )
            page.get_by_role("button", name="Save changes").click()
            expect(page.locator("main")).to_contain_text("33.62")
            # Let local assets finish before intentionally stopping the server.
            page.wait_for_load_state("networkidle")
        # New OS process on the same port reads the committed SQLite file and signed session.
        with server(db, port):
            page.reload()
            expect(page.get_by_role("heading", name="Repaired bracket")).to_be_visible()
            page.get_by_role("link", name="Locate on map").click()
            expect(page.locator(".leaflet-popup-content")).to_contain_text("Resolved")
            expect(page.locator(".leaflet-popup-content")).to_contain_text(
                "Repaired bracket"
            )
            filters = page.locator(".filters")
            fill(
                page,
                {
                    "q": "bracket",
                    "status": "Resolved",
                    "priority": "High",
                    "category": "Classroom equipment",
                },
            )
            filters.get_by_role("button", name="Apply").click()
            expect(page.locator("#map-state")).to_have_text("1 report")
            page.get_by_role("link", name="View filtered list").click()
            expect(page.locator("tbody tr")).to_have_count(1)
            for width in (360, 768, 1440):
                page.set_viewport_size({"width": width, "height": 900})
                for path in (
                    "/dashboard",
                    "/reports",
                    "/map",
                    "/reports/new",
                    "/reports/1",
                    "/reports/1/edit",
                    "/reports/1/delete",
                    "/login",
                    "/signup",
                ):
                    page.goto(base + path)
                    check_layout(page)
                if width == 360:
                    page.get_by_role("button", name="Menu").click()
                    page.locator("nav").get_by_role(
                        "link", name="Reports", exact=True
                    ).click()
                    expect(page.locator("tbody")).to_contain_text("Repaired bracket")
            page.goto(base + "/map")
            page.get_by_role("button", name="Zoom in").click()
            page.locator("#report-map").focus()
            page.keyboard.press("ArrowRight")
            page.route(
                "**/api/reports/map*",
                lambda route: route.fulfill(status=503, body="Unavailable"),
            )
            page.reload()
            expect(page.locator("#map-state")).to_contain_text("could not load")
            page.unroute("**/api/reports/map*")
            page.get_by_role("link", name="Retry", exact=True).click()
            expect(page.locator("#map-state")).to_have_text("1 report")
            page.route("**/leaflet.js", lambda route: route.abort())
            page.reload()
            expect(page.locator("#map-state")).to_contain_text("Map unavailable")
            page.goto(base + "/reports/new")
            expect(page.locator("#picker-state")).to_contain_text("Enter coordinates")
            page.unroute("**/leaflet.js")
            page.goto(base + "/reports/1/delete")
            page.get_by_role("link", name="Cancel").click()
            page.get_by_role("link", name="Delete report").click()
            page.get_by_role("button", name="Delete report").click()
            expect(page.get_by_role("status")).to_have_text("Report deleted.")
            page.goto(base + "/map")
            expect(page.locator("#map-state")).to_have_text("No matching reports.")
            expect(page.locator(".leaflet-marker-icon")).to_have_count(0)
            page.get_by_role("button", name="Log out").click()
            expect(page.get_by_role("heading", name="Welcome back")).to_be_visible()
            page.wait_for_load_state("networkidle")
        assert not errors, errors
        unexpected = [
            line
            for line in console_errors
            if "ERR_FAILED" not in line and "503" not in line
        ]
        assert not unexpected, unexpected
        print(
            "Passed both roles, CRUD, process restart, map interactions, fallback states, keyboard and 39 responsive page checks."
        )
        browser.close()


if __name__ == "__main__":
    main()
