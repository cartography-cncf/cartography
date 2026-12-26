"""
An in-process HTTP server that speaks the OCI Distribution API the way CNCF
Distribution (`registry:2`) does, so tests drive the real client over HTTP.

The behaviors it reproduces were captured from `registry:2` and Docker Hub:
Basic and Bearer challenges, a token endpoint that returns `token` and
`access_token`, `Link` pagination with `last=` on the catalog and tag lists,
`Docker-Content-Digest` on manifest and blob responses, and a 404 for a manifest
whose media type the request's `Accept` header does not list.
"""

import base64
import json
import re
import threading
from dataclasses import dataclass
from dataclasses import field
from http.server import BaseHTTPRequestHandler
from http.server import ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs
from urllib.parse import quote
from urllib.parse import urlparse

USERNAME = "cartography"
PASSWORD = "test-password"

_REPOSITORY_PATH = re.compile(
    r"^/v2/(?P<name>.+)/(?:(?P<tags>tags/list)|manifests/(?P<reference>[^/]+)|blobs/(?P<blob>[^/]+))$",
)


@dataclass
class RegistryContent:
    # Repository name to its tags, each mapped to the manifest digest it points to.
    repositories: dict[str, dict[str, str]]
    # Manifest digest to the manifest, as a dict or as the exact bytes to serve.
    manifests: dict[str, dict[str, Any] | bytes]
    blobs: dict[str, dict[str, Any]] = field(default_factory=dict)


@dataclass
class RegistryBehavior:
    auth: str = "bearer"
    page_size: int | None = None
    head_allowed: bool = True
    sends_digest_header: bool = True
    catalog_allowed: bool = True
    next_link_origin: str = ""
    denied_repositories: dict[str, int] = field(default_factory=dict)
    denied_token_scopes: set[str] = field(default_factory=set)
    max_repository_name_length: int | None = None


class FakeRegistry:
    def __init__(
        self,
        content: RegistryContent,
        behavior: RegistryBehavior | None = None,
    ) -> None:
        self.content = content
        self.behavior = behavior or RegistryBehavior()
        self._server = ThreadingHTTPServer(("127.0.0.1", 0), _handler_for(self))
        self.registry_id = f"127.0.0.1:{self._server.server_address[1]}"
        self.url = f"http://{self.registry_id}"
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)

    def __enter__(self) -> "FakeRegistry":
        self._thread.start()
        return self

    def __exit__(self, *exc: object) -> None:
        self._server.shutdown()
        self._server.server_close()


def _handler_for(registry: FakeRegistry) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args: object) -> None:
            pass

        def do_GET(self) -> None:
            self._route()

        def do_HEAD(self) -> None:
            if not registry.behavior.head_allowed:
                self._send(405, b"")
                return
            self._route()

        def _route(self) -> None:
            parsed = urlparse(self.path)
            query = {key: values[0] for key, values in parse_qs(parsed.query).items()}
            if parsed.path == "/token":
                self._token(query)
                return
            if parsed.path == "/v2/":
                if self._authorized("registry:catalog:*"):
                    self._send_json(200, {})
                return
            if parsed.path == "/v2/_catalog":
                if not self._authorized("registry:catalog:*"):
                    return
                if not registry.behavior.catalog_allowed:
                    self._send_error(
                        403, "DENIED", "requested access to the resource is denied"
                    )
                    return
                self._send_page(
                    "/v2/_catalog",
                    sorted(registry.content.repositories),
                    query,
                    lambda page: {"repositories": page},
                )
                return
            match = _REPOSITORY_PATH.match(parsed.path)
            if not match or match["name"] not in registry.content.repositories:
                self._send_error(
                    404, "NAME_UNKNOWN", "repository name not known to registry"
                )
                return
            name = match["name"]
            limit = registry.behavior.max_repository_name_length
            if limit is not None and len(name) > limit:
                self._send_error(400, "NAME_INVALID", "repository name too long")
                return
            if status := registry.behavior.denied_repositories.get(name):
                self._send_error(status, "DENIED", "repository access denied")
                return
            if not self._authorized(f"repository:{name}:pull"):
                return
            if match["tags"]:
                self._send_page(
                    f"/v2/{name}/tags/list",
                    sorted(registry.content.repositories[name]),
                    query,
                    lambda page: {"name": name, "tags": page},
                )
            elif match["reference"]:
                self._manifest(name, match["reference"])
            else:
                self._blob(match["blob"])

        def _authorized(self, scope: str) -> bool:
            auth = registry.behavior.auth
            header = self.headers.get("Authorization", "")
            basic = (
                "Basic "
                + base64.b64encode(
                    f"{USERNAME}:{PASSWORD}".encode(),
                ).decode()
            )
            if auth == "anonymous":
                return True
            if auth == "basic" and header == basic:
                return True
            if auth == "bearer" and header == f"Bearer token-for:{scope}":
                return True
            challenge = (
                'Basic realm="Registry"'
                if auth == "basic"
                else f'Bearer realm="{registry.url}/token",service="fake-registry",scope="{scope}"'
            )
            self._send_error(
                401,
                "UNAUTHORIZED",
                "authentication required",
                {"WWW-Authenticate": challenge},
            )
            return False

        def _token(self, query: dict[str, str]) -> None:
            expected = (
                "Basic "
                + base64.b64encode(
                    f"{USERNAME}:{PASSWORD}".encode(),
                ).decode()
            )
            if self.headers.get("Authorization") != expected:
                self._send_json(401, {"details": "incorrect username or password"})
                return
            if query["scope"] in registry.behavior.denied_token_scopes:
                self._send_error(403, "DENIED", "repository access denied")
                return
            token = f"token-for:{query['scope']}"
            self._send_json(
                200, {"token": token, "access_token": token, "expires_in": 300}
            )

        def _send_page(
            self,
            path: str,
            items: list[str],
            query: dict[str, str],
            body: Any,
        ) -> None:
            limit = int(query.get("n", len(items) or 1))
            if registry.behavior.page_size:
                limit = min(limit, registry.behavior.page_size)
            remaining = [item for item in items if item > query.get("last", "")]
            page = remaining[:limit]
            headers = {}
            if len(remaining) > limit:
                origin = registry.behavior.next_link_origin
                next_path = f"{path}?last={quote(page[-1], safe='')}&n={limit}"
                headers["Link"] = f'<{origin}{next_path}>; rel="next"'
            self._send_json(200, body(page), headers)

        def _manifest(self, name: str, reference: str) -> None:
            digest = registry.content.repositories[name].get(reference, reference)
            manifest = registry.content.manifests.get(digest)
            if manifest is None:
                self._send_error(404, "MANIFEST_UNKNOWN", "manifest unknown")
                return
            raw = (
                manifest
                if isinstance(manifest, bytes)
                else json.dumps(manifest).encode()
            )
            media_type = json.loads(raw)["mediaType"]
            if media_type not in self.headers.get("Accept", ""):
                self._send_error(404, "MANIFEST_UNKNOWN", "manifest unknown")
                return
            headers = {"Content-Type": media_type}
            if registry.behavior.sends_digest_header:
                headers["Docker-Content-Digest"] = digest
            self._send(200, raw, headers)

        def _blob(self, digest: str) -> None:
            blob = registry.content.blobs.get(digest)
            if blob is None:
                self._send_error(404, "BLOB_UNKNOWN", "blob unknown to registry")
                return
            raw = json.dumps(blob).encode()
            headers = {
                "Content-Type": "application/octet-stream",
                "Docker-Content-Digest": digest,
            }
            self._send(200, raw, headers)

        def _send_error(
            self,
            status: int,
            code: str,
            message: str,
            headers: dict[str, str] | None = None,
        ) -> None:
            self._send_json(
                status,
                {"errors": [{"code": code, "message": message, "detail": None}]},
                headers,
            )

        def _send_json(
            self,
            status: int,
            body: Any,
            headers: dict[str, str] | None = None,
        ) -> None:
            raw = json.dumps(body).encode()
            self._send(
                status,
                raw,
                {"Content-Type": "application/json; charset=utf-8", **(headers or {})},
            )

        def _send(
            self,
            status: int,
            raw: bytes,
            headers: dict[str, str] | None = None,
        ) -> None:
            self.send_response(status)
            self.send_header("Docker-Distribution-Api-Version", "registry/2.0")
            for key, value in (headers or {}).items():
                self.send_header(key, value)
            # A HEAD response carries the length of the body a GET would return
            # and no body, as registry:2 does, or the bytes would be read as the
            # start of the next response on a kept-alive connection.
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(raw)

    return Handler
