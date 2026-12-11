"""Double-click launcher. Open a browser only after the local port is bound."""

from http.client import HTTPConnection, HTTPException
import sys
import webbrowser

from werkzeug.serving import make_server

from app import create_app
from db import init_db


def campuspin_is_running():
    """A second double-click should reopen the existing browser workspace."""
    connection = HTTPConnection("127.0.0.1", 5000, timeout=1)
    try:
        connection.request("GET", "/login")
        response = connection.getresponse()
        return (
            response.status == 200
            and b'name="application-name" content="CampusPin"' in response.read(4096)
        )
    except (OSError, HTTPException):
        return False
    finally:
        connection.close()


def main():
    address = "http://127.0.0.1:5000"
    open_browser = "/no-browser" not in sys.argv
    if campuspin_is_running():
        print(f"CampusPin is already running at {address}.")
        if open_browser:
            webbrowser.open(address)
        return
    app = create_app()
    with app.app_context():
        init_db()
    with make_server("127.0.0.1", 5000, app, threaded=True) as server:
        print(f"CampusPin is running at {address}. Press Ctrl+C to stop.", flush=True)
        if open_browser:
            webbrowser.open(address)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
