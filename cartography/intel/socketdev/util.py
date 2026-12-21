import logging
import random
import time
from collections.abc import Mapping

import requests
from requests.adapters import HTTPAdapter

from cartography.client.http import CappedRetry

logger = logging.getLogger(__name__)

_RETRY_STATUS_CODES = (408, 429, 500, 502, 503, 504)
_BODY_READ_RETRIES = 3


class _BodyReadRetryAdapter(HTTPAdapter):
    """Repeat a request whose response body fails partway through.

    urllib3's Retry only covers failures before the response headers arrive.
    requests reads the body afterward, so a body that stalls past the read
    timeout or breaks off raises past that Retry. Reading it here, inside the
    adapter, lets those failures be retried too.
    """

    def send(
        self,
        request: requests.PreparedRequest,
        stream: bool = False,
        timeout: float | tuple[float, float] | tuple[float, None] | None = None,
        verify: bool | str = True,
        cert: bytes | str | tuple[bytes | str, bytes | str] | None = None,
        proxies: Mapping[str, str] | None = None,
    ) -> requests.Response:
        attempt = 0
        while True:
            response = super().send(
                request,
                stream=stream,
                timeout=timeout,
                verify=verify,
                cert=cert,
                proxies=proxies,
            )
            if stream:
                return response
            try:
                response.content
                return response
            except (
                requests.exceptions.ChunkedEncodingError,
                requests.exceptions.ConnectionError,
            ):
                response.close()
                if attempt >= _BODY_READ_RETRIES:
                    raise
                attempt += 1
                logger.warning(
                    "Socket.dev response body from %s failed; retrying (%d/%d)",
                    request.path_url,
                    attempt,
                    _BODY_READ_RETRIES,
                    exc_info=True,
                )
                # Socket asks clients to back off exponentially with random jitter.
                time.sleep(random.uniform(0, 2**attempt))


def _create_session(api_token: str) -> requests.Session:
    session = requests.Session()
    session.headers.update(
        {
            "Authorization": f"Bearer {api_token}",
            "Accept": "application/json",
        },
    )
    retry_policy = CappedRetry(
        total=3,
        connect=3,
        read=3,
        status=3,
        # Socket's dependency search is a read that takes its query as a POST body,
        # and starting a fix computation joins an identical one still in flight,
        # so retrying either is as safe as retrying a GET.
        allowed_methods=["GET", "POST"],
        status_forcelist=_RETRY_STATUS_CODES,
        backoff_factor=1,
        # Socket asks clients to back off exponentially with random jitter.
        backoff_jitter=1,
        raise_on_status=False,
    )
    session.mount("https://", _BodyReadRetryAdapter(max_retries=retry_policy))
    return session
