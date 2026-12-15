import logging
from urllib.parse import urlsplit

import neo4j
import requests
from requests.adapters import HTTPAdapter
from urllib3.util import Retry

from cartography.config import Config
from cartography.intel.devin.inventory import identifier
from cartography.intel.devin.inventory import sync
from cartography.util import timeit

logger = logging.getLogger(__name__)

DEFAULT_API_URL = "https://api.devin.ai"


def validate_api_url(value: str) -> str:
    url = urlsplit(value)
    if (
        url.scheme != "https"
        or not url.hostname
        or url.username is not None
        or url.path not in ("", "/")
        or url.query
        or url.fragment
    ):
        raise ValueError(
            "Devin API URL must be an HTTPS origin without credentials, path, query, or fragment"
        )
    return value.rstrip("/")


@timeit
def start_devin_ingestion(neo4j_session: neo4j.Session, config: Config) -> None:
    if (
        not config.devin_api_key
        and not config.devin_enterprise_id
        and not config.devin_api_url
    ):
        logger.info("Devin Enterprise import is not configured - skipping this module.")
        return
    if not config.devin_api_key or not config.devin_enterprise_id:
        raise ValueError(
            "Devin ingestion requires an API key and a stable enterprise ID"
        )

    api_url = validate_api_url(config.devin_api_url or DEFAULT_API_URL)
    enterprise = identifier(config.devin_enterprise_id)
    with requests.Session() as api:
        api.mount(
            "https://",
            HTTPAdapter(
                max_retries=Retry(
                    total=3,
                    backoff_factor=1,
                    status_forcelist=(429, 500, 502, 503, 504),
                    allowed_methods={"GET"},
                )
            ),
        )
        api.headers.update(
            {
                "Authorization": f"Bearer {config.devin_api_key}",
                "Accept": "application/json",
            }
        )
        sync(neo4j_session, api, api_url, enterprise, config.update_tag)
