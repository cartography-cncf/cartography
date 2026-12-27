import json
from http.server import BaseHTTPRequestHandler
from http.server import ThreadingHTTPServer
from threading import Event
from threading import Thread
from typing import Any

import pytest
import requests

import cartography.intel.socketdev.alerts as alerts
import cartography.intel.socketdev.dependencies as dependencies
import cartography.intel.socketdev.util as socketdev_util

# Longer than the read timeout the tests give the client.
_STALL_SECONDS = 0.5


class _ScriptedSocketApi(BaseHTTPRequestHandler):
    """Answers each request with the next scripted (status, body).

    Besides an HTTP status, a script entry can name a network failure:
    "headers late" sends nothing until the client times out, "body stalls" sends
    half the body and then nothing, and "body cut off" sends half and hangs up.
    """

    script: list[tuple[int | str, dict[str, Any]]] = []

    def do_GET(self) -> None:
        status, body = type(self).script.pop(0)
        payload = json.dumps(body).encode()
        if status == "headers late":
            Event().wait(_STALL_SECONDS)
            return
        self.send_response(200 if isinstance(status, str) else status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        if status == "body stalls":
            self.wfile.write(payload[: len(payload) // 2])
            self.wfile.flush()
            Event().wait(_STALL_SECONDS)
            return
        if status == "body cut off":
            self.wfile.write(payload[: len(payload) // 2])
            return
        self.wfile.write(payload)

    def do_POST(self) -> None:
        self.rfile.read(int(self.headers["Content-Length"]))
        self.do_GET()

    def log_message(self, format: str, *args: object) -> None:
        pass


@pytest.fixture
def socket_api(mocker):
    server = ThreadingHTTPServer(("127.0.0.1", 0), _ScriptedSocketApi)
    server.handle_error = lambda request, client_address: None
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    create_session = socketdev_util._create_session

    # The module's session retries only over https, and the local server is http.
    def create_session_for_local_server(api_token: str) -> requests.Session:
        session = create_session(api_token)
        session.mount("http://", session.adapters["https://"])
        return session

    for module in (alerts, dependencies):
        mocker.patch.object(
            module,
            "_create_session",
            side_effect=create_session_for_local_server,
        )
        mocker.patch.object(
            module,
            "_BASE_URL",
            f"http://127.0.0.1:{server.server_port}",
        )
        mocker.patch.object(module, "_TIMEOUT", (1, _STALL_SECONDS / 2))
    mocker.patch("time.sleep")

    yield _ScriptedSocketApi

    server.shutdown()
    server.server_close()
    thread.join()
