"""A fake Mill API, so the tests need neither a network nor an account."""

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest


def device(name, kind="Sensors", **changes):
    return {
        "deviceId": f"id-{name}",
        "customName": name,
        "isConnected": True,
        "deviceType": {"parentType": {"name": kind}, "childType": {"name": "Mill Sense"}},
        "lastMetrics": {
            "time": 1766300000000,
            "temperature": 21.4,
            "humidity": 38,
            "eco2": 612,
            "tvoc": 0,
            "batteryPercentage": 90,
        },
        **changes,
    }


class FakeMill:
    def __init__(self):
        self.token = "token-1"
        self.refresh_works = True
        self.fail_with = None
        self.requests = []
        self.routes = {
            "/houses": {"ownHouses": [{"id": "h1", "name": "Home"}], "sharedHouses": None},
            "/houses/h1/devices": [
                {"roomName": "Bedroom", "devices": [device("A"), device("Heater", "Heaters")]}
            ],
            "/houses/h1/devices/independent": {"items": [device("B")]},
        }

    def respond(self, method, path, auth, body):
        self.requests.append(path)
        tokens = {"idToken": self.token, "refreshToken": "refresh"}
        if path == "/customer/auth/sign-in":
            ok = body == {"login": "user", "password": "secret"}
            return (200, tokens) if ok else (401, {"error": "Incorrect login or password"})
        if path == "/customer/auth/refresh":
            ok = self.refresh_works and auth == "Bearer refresh"
            return (200, tokens) if ok else (401, {})
        if self.fail_with:
            return self.fail_with, {}
        if auth != f"Bearer {self.token}":
            return 401, {}
        return 200, self.routes[path]


@pytest.fixture
def mill():
    fake = FakeMill()

    class Handler(BaseHTTPRequestHandler):
        def handle_any(self):
            raw = self.rfile.read(int(self.headers.get("Content-Length") or 0))
            status, reply = fake.respond(
                self.command,
                self.path,
                self.headers.get("Authorization"),
                json.loads(raw) if raw else None,
            )
            data = json.dumps(reply).encode()
            self.send_response(status)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        do_GET = do_POST = handle_any

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01})
    thread.start()
    fake.url = f"http://127.0.0.1:{server.server_port}"
    yield fake
    server.shutdown()
    server.server_close()
    thread.join()
