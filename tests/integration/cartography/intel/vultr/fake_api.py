import copy
import json
from typing import Any

import requests

from cartography.intel.vultr.util import VULTR_API_BASE_URL


class FakeVultrSession:
    """
    Stands in for the requests session at the HTTP boundary.

    `responses` maps an API path to its pages, keyed by the cursor that
    requests each page (None for the first). Paths in `denied` answer 403, as
    Vultr does when the key's user lacks the ACL for that resource.
    """

    def __init__(
        self,
        responses: dict[str, dict[str | None, dict[str, Any]]],
        denied: frozenset[str] = frozenset(),
    ) -> None:
        self.responses = copy.deepcopy(responses)
        self.denied = denied

    def get(
        self,
        url: str,
        params: dict[str, Any] | None = None,
        timeout: Any = None,
    ) -> requests.Response:
        path = url.removeprefix(VULTR_API_BASE_URL)
        response = requests.Response()
        response.url = url
        if path in self.denied:
            response.status_code = 403
            response._content = b'{"error":"Unauthorized"}'
            return response
        cursor = (params or {}).get("cursor")
        response.status_code = 200
        response._content = json.dumps(
            self.responses[path][cursor],
        ).encode()
        return response
