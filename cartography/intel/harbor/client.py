import logging
import threading
from collections.abc import Iterator
from typing import Any
from urllib.parse import quote
from urllib.parse import urljoin
from urllib.parse import urlparse

import requests
from requests.adapters import HTTPAdapter

from cartography.client.http import CappedRetry

logger = logging.getLogger(__name__)

_TIMEOUT = (60, 60)
# Harbor rejects a page size above 100.
_PAGE_SIZE = 100
_RETRY_STATUSES = [429, 500, 502, 503, 504]
# Without this header Harbor looks only for reports in its older native format.
_VULNERABILITY_REPORT_TYPES = ", ".join(
    [
        "application/vnd.security.vulnerability.report; version=1.1",
        "application/vnd.scanner.adapter.vuln.report.harbor+json; version=1.0",
    ],
)


class HarborClient:
    """
    Read-only client for the Harbor v2.0 REST API.

    It never calls the distribution API (`/v2/`): Harbor counts each manifest
    GET there as a pull, which would change the pull times that tag retention
    policies act on.
    """

    def __init__(
        self,
        url: str,
        username: str | None = None,
        password: str | None = None,
    ) -> None:
        parsed = urlparse(url)
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            raise ValueError(
                "Harbor URL must include a scheme and a host, such as https://harbor.example.com.",
            )
        # Credentials in the URL would end up in node IDs and log lines.
        if "@" in parsed.netloc:
            raise ValueError(
                "Harbor URL must not contain credentials. Pass them with "
                "--harbor-username and --harbor-password-env-var.",
            )
        # Falling back to anonymous access would sync only public projects, and
        # cleanup would then delete every private one.
        if bool(username) != bool(password):
            raise ValueError(
                "Harbor needs both a username and a password, or neither for anonymous access.",
            )
        self.registry_id = parsed.netloc
        self.base_url = f"{parsed.scheme}://{parsed.netloc}"
        self._auth = (username, password) if username and password else None
        # Reports are fetched in threads, and a requests session isn't guaranteed
        # to be thread-safe, so each thread gets its own.
        self._local = threading.local()

    @property
    def _session(self) -> requests.Session:
        if not hasattr(self._local, "session"):
            self._local.session = self._new_session()
        return self._local.session

    def _new_session(self) -> requests.Session:
        session = requests.Session()
        session.auth = self._auth
        session.headers["X-Accept-Vulnerabilities"] = _VULNERABILITY_REPORT_TYPES
        adapter = HTTPAdapter(
            max_retries=CappedRetry(
                total=5,
                backoff_factor=1,
                status_forcelist=_RETRY_STATUSES,
                allowed_methods=["GET"],
                respect_retry_after_header=True,
            ),
        )
        session.mount("https://", adapter)
        session.mount("http://", adapter)
        return session

    def _get(
        self,
        url: str,
        params: dict[str, Any] | None = None,
    ) -> requests.Response:
        response = self._session.get(url, params=params, timeout=_TIMEOUT)
        response.raise_for_status()
        return response

    def _paginate(
        self,
        path: str,
        params: dict[str, Any] | None = None,
    ) -> Iterator[list[dict[str, Any]]]:
        url = f"{self.base_url}/api/v2.0{path}"
        query: dict[str, Any] | None = {**(params or {}), "page_size": _PAGE_SIZE}
        while True:
            response = self._get(url, query)
            yield response.json() or []
            next_link = response.links.get("next", {}).get("url")
            if not next_link:
                return
            # The next link carries its own query string.
            url = urljoin(self.base_url, next_link)
            query = None
            # The credentials go with every request, so a next link to another
            # origin is refused rather than followed.
            if not url.startswith(f"{self.base_url}/"):
                raise ValueError(
                    f"Harbor {self.registry_id} sent a pagination link to another origin.",
                )

    def get_system_info(self) -> dict[str, Any]:
        """
        Return general information about the instance, and check that Harbor
        accepted the credentials.

        Harbor treats a wrong, disabled, or expired credential as an anonymous
        caller: it answers 200 and lists only public projects. It returns
        `current_time` only to authenticated callers, which tells them apart.
        """
        info = self._get(f"{self.base_url}/api/v2.0/systeminfo").json()
        if self._auth and not info.get("current_time"):
            raise PermissionError(
                f"Harbor {self.registry_id} did not accept the configured credentials. "
                "Check the username and password, and whether the robot account is "
                "disabled or expired.",
            )
        return info

    def list_projects(self) -> Iterator[list[dict[str, Any]]]:
        return self._paginate("/projects", {"with_detail": "true"})

    def list_repositories(self, project_name: str) -> Iterator[list[dict[str, Any]]]:
        return self._paginate(f"/projects/{quote(project_name, safe='')}/repositories")

    def list_artifacts(
        self,
        project_name: str,
        repository_name: str,
        with_accessories: bool = False,
    ) -> Iterator[list[dict[str, Any]]]:
        return self._paginate(
            f"{_repository_path(project_name, repository_name)}/artifacts",
            {
                # Include the platform images that a manifest list references,
                # which Harbor otherwise leaves out.
                "q": "base=*",
                "with_tag": "true",
                "with_label": "true",
                "with_immutable_status": "true",
                "with_scan_overview": "true",
                "with_accessory": "true" if with_accessories else "false",
            },
        )

    def get_vulnerability_report(
        self,
        project_name: str,
        repository_name: str,
        digest: str,
    ) -> dict[str, Any] | None:
        """
        Return the artifact's vulnerability report, or None when Harbor has none.
        """
        path = _repository_path(project_name, repository_name)
        # The response maps the one report type that Harbor found to its report.
        reports = self._get(
            f"{self.base_url}/api/v2.0{path}/artifacts/{digest}/additions/vulnerabilities",
        ).json()
        return next(iter(reports.values()), None)

    def get_sbom(
        self,
        project_name: str,
        repository_name: str,
        sbom_digest: str,
    ) -> dict[str, Any]:
        """
        Return an SPDX document that Harbor generated. `sbom_digest` is the digest of
        the SBOM accessory, not of the image it describes.
        """
        path = _repository_path(project_name, repository_name)
        return self._get(
            f"{self.base_url}/api/v2.0{path}/artifacts/{sbom_digest}/additions/sbom",
        ).json()


def _repository_path(project_name: str, repository_name: str) -> str:
    # Harbor decodes the repository name twice, so a name that contains a slash
    # must be encoded twice.
    repository = quote(quote(repository_name, safe=""), safe="")
    return f"/projects/{quote(project_name, safe='')}/repositories/{repository}"
