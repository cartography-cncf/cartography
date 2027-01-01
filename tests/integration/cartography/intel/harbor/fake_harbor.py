"""
An in-process HTTP server that answers the Harbor v2.0 API calls Cartography makes,
so tests drive the real client over HTTP.

The behaviors it reproduces were captured from a live Harbor or read from its
source: a rejected credential is served as an anonymous caller, `Link` headers are
relative, repository names are decoded twice, and platform images of a manifest
list are listed only with `q=base=*`.
"""

import base64
import json
import threading
from copy import deepcopy
from http.server import BaseHTTPRequestHandler
from http.server import ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs
from urllib.parse import unquote
from urllib.parse import urlencode
from urllib.parse import urlparse

from tests.data.harbor.registry import ARTIFACTS
from tests.data.harbor.registry import CHILD_DIGESTS
from tests.data.harbor.registry import PROJECTS
from tests.data.harbor.registry import REPORT_TYPE
from tests.data.harbor.registry import REPORTS
from tests.data.harbor.registry import SBOMS

USERNAME = "robot$cartography"
PASSWORD = "test-password"


class FakeHarbor:
    def __init__(self, page_size: int = 100) -> None:
        self.page_size = page_size
        self.projects = deepcopy(PROJECTS)
        self.artifacts = deepcopy(ARTIFACTS)
        self.reports = deepcopy(REPORTS)
        self.sboms = deepcopy(SBOMS)
        # Paths that answer with this status instead of their content.
        self.errors: dict[str, int] = {}
        self._server = ThreadingHTTPServer(("127.0.0.1", 0), _handler_for(self))
        self.registry_id = f"127.0.0.1:{self._server.server_address[1]}"
        self.url = f"http://{self.registry_id}"
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)

    def __enter__(self) -> "FakeHarbor":
        self._thread.start()
        return self

    def __exit__(self, *exc: object) -> None:
        self._server.shutdown()
        self._server.server_close()

    def artifact(self, repository: str, digest: str) -> dict[str, Any]:
        return next(a for a in self.artifacts[repository] if a["digest"] == digest)


def _handler_for(harbor: FakeHarbor) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args: object) -> None:
            pass

        def do_GET(self) -> None:
            url = urlparse(self.path)
            query = {key: values[0] for key, values in parse_qs(url.query).items()}
            path = url.path.removeprefix("/api/v2.0")
            if path in harbor.errors:
                self._send(harbor.errors[path], {"errors": []})
                return
            # The router splits the path before it decodes each part.
            parts = [unquote(part) for part in path.strip("/").split("/")]
            token = base64.b64encode(f"{USERNAME}:{PASSWORD}".encode()).decode()
            authenticated = self.headers.get("Authorization") == f"Basic {token}"
            visible = [
                project
                for project in harbor.projects
                if authenticated or project["metadata"]["public"] == "true"
            ]
            match parts:
                case ["systeminfo"]:
                    info = {"auth_mode": "db_auth"}
                    if authenticated:
                        info["harbor_version"] = "v2.14.0-abc"
                        info["current_time"] = "2026-02-02T00:00:00.000Z"
                    self._send(200, info)
                case ["projects"]:
                    self._send_page(visible, url.path, query)
                case ["projects", project, *_] if project not in [
                    p["name"] for p in visible
                ]:
                    self._send(403, {"errors": [{"code": "FORBIDDEN"}]})
                case ["projects", _, "repositories", encoded, *_] if "/" in encoded:
                    # A slash that is encoded only once does not reach Harbor intact.
                    self._send(404, {"errors": [{"code": "NOT_FOUND"}]})
                case ["projects", project, "repositories"]:
                    self._send_page(
                        [
                            {"name": name, "artifact_count": len(items)}
                            for name, items in harbor.artifacts.items()
                            if name.startswith(f"{project}/")
                        ],
                        url.path,
                        query,
                    )
                case ["projects", project, "repositories", encoded, "artifacts"]:
                    repository = f"{project}/{unquote(encoded)}"
                    if repository not in harbor.artifacts:
                        self._send(404, {"errors": [{"code": "NOT_FOUND"}]})
                        return
                    artifacts = [
                        artifact
                        for artifact in harbor.artifacts[repository]
                        if query.get("q") == "base=*"
                        or artifact["digest"] not in CHILD_DIGESTS
                        or artifact.get("tags")
                    ]
                    if query.get("with_accessory") != "true":
                        artifacts = [{**a, "accessories": None} for a in artifacts]
                    self._send_page(artifacts, url.path, query)
                case [
                    "projects",
                    project,
                    "repositories",
                    encoded,
                    "artifacts",
                    digest,
                    "additions",
                    "vulnerabilities",
                ]:
                    harbor.artifact(f"{project}/{unquote(encoded)}", digest)
                    accepted = self.headers.get("X-Accept-Vulnerabilities", "")
                    report = harbor.reports.get(digest)
                    self._send(
                        200,
                        (
                            {REPORT_TYPE: report}
                            if report and REPORT_TYPE in accepted
                            else {}
                        ),
                    )
                case [
                    "projects",
                    _,
                    "repositories",
                    _,
                    "artifacts",
                    digest,
                    "additions",
                    "sbom",
                ] if (
                    digest in harbor.sboms
                ):
                    self._send(200, harbor.sboms[digest])
                case _:
                    self._send(404, {"errors": [{"code": "NOT_FOUND"}]})

        def _send_page(
            self,
            items: list[dict[str, Any]],
            path: str,
            query: dict[str, str],
        ) -> None:
            page = int(query.get("page", 1))
            size = min(int(query.get("page_size", 10)), harbor.page_size)
            headers = {}
            if page * size < len(items):
                following = urlencode({**query, "page": page + 1})
                headers["Link"] = f'<{path}?{following}>; rel="next"'
            self._send(200, items[(page - 1) * size : page * size], headers)

        def _send(
            self,
            status: int,
            body: Any,
            headers: dict[str, str] | None = None,
        ) -> None:
            payload = json.dumps(body).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            for name, value in (headers or {}).items():
                self.send_header(name, value)
            self.end_headers()
            self.wfile.write(payload)

    return Handler
