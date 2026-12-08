from urllib.parse import urlsplit
from urllib.parse import urlunsplit

_CUSTOM_REPORT_PATH_SEGMENT = "customreport2"


def workday_tenant_id(workday_api_url: str) -> str:
    url = urlsplit(workday_api_url)
    segments = url.path.split("/")
    if _CUSTOM_REPORT_PATH_SEGMENT in segments:
        tenant_index = segments.index(_CUSTOM_REPORT_PATH_SEGMENT) + 1
        if tenant_index < len(segments) and segments[tenant_index]:
            return segments[tenant_index]
    # Other URL shapes carry no tenant name in a known place, so the URL stands for the tenant.
    # Credentials, the query and the fragment are dropped: they can hold secrets and can change
    # without the tenant changing.
    host = url.netloc.rpartition("@")[2]
    return urlunsplit((url.scheme, host, url.path.rstrip("/"), "", ""))


def workday_scoped_id(tenant_id: str, workday_id: str) -> str:
    # Employee IDs and organization names repeat across Workday tenants, so two tenants synced
    # into one graph need the tenant to keep their records apart.
    return f"{tenant_id}/{workday_id}"
