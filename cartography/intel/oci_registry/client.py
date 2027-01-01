import base64
import hashlib
import logging
import re
from collections.abc import Iterator
from typing import Any
from urllib.parse import urljoin
from urllib.parse import urlparse

import requests
from requests.adapters import HTTPAdapter

from cartography.client.http import CappedRetry

logger = logging.getLogger(__name__)

_TIMEOUT = (60, 60)
_PAGE_SIZE = 1000
_RETRY_STATUSES = [429, 500, 502, 503, 504]
_CHALLENGE_PARAM = re.compile(r'(\w+)="([^"]*)"')

MANIFEST_ACCEPT = ", ".join(
    [
        "application/vnd.oci.image.index.v1+json",
        "application/vnd.oci.image.manifest.v1+json",
        "application/vnd.docker.distribution.manifest.list.v2+json",
        "application/vnd.docker.distribution.manifest.v2+json",
    ],
)
MANIFEST_LIST_MEDIA_TYPES = frozenset(
    [
        "application/vnd.oci.image.index.v1+json",
        "application/vnd.docker.distribution.manifest.list.v2+json",
    ],
)


def registry_id_from_url(url: str) -> str:
    netloc = urlparse(url).netloc
    # Credentials in the URL would end up in node IDs and log lines.
    if "@" in netloc:
        raise ValueError(
            "OCI registry URL must not contain credentials. Pass the username and "
            "password separately, such as with --oci-registry-username and "
            "--oci-registry-password-env-var.",
        )
    if not netloc:
        raise ValueError(
            "OCI registry URL has no host. Use a URL such as https://registry.example.com.",
        )
    return netloc


class OCIRegistryAuthenticationError(requests.HTTPError):
    """The registry's token server rejected the configured credentials."""


class OCIRegistryClient:
    """
    Read-only client for the OCI Distribution Specification API.

    Authentication follows whatever the registry asks for in its
    `WWW-Authenticate` challenge: Basic, or the Bearer token flow in which the
    client trades its credentials at the challenge's realm for a token scoped
    to one repository. That covers CNCF Distribution, Harbor, Quay, Zot, Nexus,
    and Docker Hub without a provider-specific code path.
    """

    def __init__(
        self,
        url: str,
        username: str | None = None,
        password: str | None = None,
    ) -> None:
        self.registry_id = registry_id_from_url(url)
        self.base_url = f"{urlparse(url).scheme}://{self.registry_id}"
        self._credentials = (username, password) if username and password else None
        # Keyed by the scope the token was issued for: a Bearer token for one
        # repository is rejected for another, while a Basic header fits all.
        self._authorizations: dict[str, str] = {}
        self._session = requests.Session()
        retry_policy = CappedRetry(
            total=5,
            backoff_factor=1,
            status_forcelist=_RETRY_STATUSES,
            allowed_methods=["GET", "HEAD"],
            respect_retry_after_header=True,
        )
        adapter = HTTPAdapter(max_retries=retry_policy)
        self._session.mount("https://", adapter)
        self._session.mount("http://", adapter)

    def _request(
        self,
        method: str,
        url: str,
        scope: str,
        accept: str | None = None,
        params: dict[str, Any] | None = None,
    ) -> requests.Response:
        headers: dict[str, str] = {}
        if accept:
            headers["Accept"] = accept
        if scope in self._authorizations:
            headers["Authorization"] = self._authorizations[scope]
        response = self._session.request(
            method,
            url,
            headers=headers,
            params=params,
            timeout=_TIMEOUT,
        )
        challenge = response.headers.get("WWW-Authenticate")
        if response.status_code != 401 or not challenge:
            return response
        self._authorizations[scope] = self._authorize(challenge, scope, response)
        headers["Authorization"] = self._authorizations[scope]
        return self._session.request(
            method,
            url,
            headers=headers,
            params=params,
            timeout=_TIMEOUT,
        )

    def _authorize(
        self, challenge: str, scope: str, challenge_response: requests.Response
    ) -> str:
        scheme, _, rest = challenge.partition(" ")
        if scheme.lower() == "basic":
            if not self._credentials:
                raise requests.HTTPError(
                    f"OCI registry {self.registry_id} requires a username and password.",
                    response=challenge_response,
                )
            token = base64.b64encode(":".join(self._credentials).encode()).decode()
            return f"Basic {token}"
        if scheme.lower() != "bearer":
            raise requests.HTTPError(
                f"OCI registry {self.registry_id} asked for unsupported authentication scheme {scheme!r}.",
            )
        params = dict(_CHALLENGE_PARAM.findall(rest))
        realm = params.pop("realm")
        params.setdefault("scope", scope)
        response = self._session.get(
            realm,
            params=params,
            auth=self._credentials,
            timeout=_TIMEOUT,
        )
        # A token server can deny a repository-scoped request. With supplied
        # credentials, a token endpoint 401 indicates failed authentication.
        if self._credentials and response.status_code == 401:
            raise OCIRegistryAuthenticationError(
                f"OCI registry {self.registry_id} token server rejected the configured credentials (HTTP 401).",
                response=response,
            )
        response.raise_for_status()
        body = response.json()
        return f"Bearer {body.get('token') or body['access_token']}"

    def _paginate(self, path: str, scope: str, key: str) -> Iterator[list[str]]:
        url: str | None = urljoin(self.base_url, path)
        params: dict[str, Any] | None = {"n": _PAGE_SIZE}
        while url:
            response = self._request("GET", url, scope, params=params)
            response.raise_for_status()
            yield response.json().get(key) or []
            next_link = response.links.get("next", {}).get("url")
            if not next_link:
                return
            # The next link carries its own query string, including the page size.
            url = urljoin(self.base_url, next_link)
            params = None
            # The registry's credentials go with every request, so a next link to
            # another origin is refused rather than followed.
            if not url.startswith(f"{self.base_url}/"):
                raise ValueError(
                    f"OCI registry {self.registry_id} sent a pagination link to another origin.",
                )

    def list_repositories(self) -> Iterator[list[str]]:
        return self._paginate("/v2/_catalog", "registry:catalog:*", "repositories")

    def list_tags(self, repository: str) -> Iterator[list[str]]:
        return self._paginate(
            f"/v2/{repository}/tags/list",
            _pull_scope(repository),
            "tags",
        )

    def get_manifest_digest(self, repository: str, reference: str) -> str | None:
        """
        Resolve a tag to its manifest digest with a HEAD request. Returns None
        when the tag is gone, and falls back to a GET for a registry that
        rejects HEAD or omits `Docker-Content-Digest`.
        """
        url = f"{self.base_url}/v2/{repository}/manifests/{reference}"
        scope = _pull_scope(repository)
        response = self._request("HEAD", url, scope, accept=MANIFEST_ACCEPT)
        if response.status_code == 404:
            return None
        digest = response.headers.get("Docker-Content-Digest")
        if response.ok and digest:
            return digest
        manifest = self.get_manifest(repository, reference)
        return manifest["_digest"] if manifest else None

    def get_manifest(self, repository: str, reference: str) -> dict[str, Any] | None:
        """
        Fetch a manifest or manifest list. Returns None when the reference is
        gone, which happens when a tag moves or an image is deleted mid-sync.
        """
        url = f"{self.base_url}/v2/{repository}/manifests/{reference}"
        response = self._request(
            "GET",
            url,
            _pull_scope(repository),
            accept=MANIFEST_ACCEPT,
        )
        if response.status_code == 404:
            return None
        response.raise_for_status()
        manifest = response.json()
        # A registry that omits the header gets the digest computed from the
        # bytes served, which is what the header reports when present.
        manifest["_digest"] = response.headers.get("Docker-Content-Digest") or (
            f"sha256:{hashlib.sha256(response.content).hexdigest()}"
        )
        return manifest

    def get_blob(self, repository: str, digest: str) -> dict[str, Any]:
        url = f"{self.base_url}/v2/{repository}/blobs/{digest}"
        response = self._request("GET", url, _pull_scope(repository))
        response.raise_for_status()
        return response.json()


def _pull_scope(repository: str) -> str:
    return f"repository:{repository}:pull"
