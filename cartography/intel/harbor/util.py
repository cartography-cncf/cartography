import requests


def optional_time(value: str | None) -> str | None:
    """Return None for the zero time that Harbor sends when an event never happened."""
    if not value or value.startswith("0001-01-01"):
        return None
    return value


def is_not_found(error: requests.HTTPError) -> bool:
    return error.response is not None and error.response.status_code == 404
