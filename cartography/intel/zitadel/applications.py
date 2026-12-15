import logging
from collections.abc import Iterable
from collections.abc import Iterator
from typing import Any

import neo4j
import requests

from cartography.client.core.tx import load
from cartography.graph.job import GraphJob
from cartography.intel.zitadel.util import scoped_id
from cartography.intel.zitadel.util import search
from cartography.models.zitadel.application import ZitadelApplicationSchema
from cartography.util import timeit

logger = logging.getLogger(__name__)


@timeit
def sync(
    neo4j_session: neo4j.Session,
    api_session: requests.Session,
    base_url: str,
    common_job_parameters: dict[str, Any],
    project_ids: Iterable[str],
) -> None:
    instance_id = common_job_parameters["INSTANCE_ID"]
    load_applications(
        neo4j_session,
        (
            app
            for project_id in project_ids
            for page in get(api_session, base_url, project_id)
            for app in transform(page, instance_id, project_id)
        ),
        instance_id,
        common_job_parameters["UPDATE_TAG"],
    )
    cleanup(neo4j_session, common_job_parameters)


@timeit
def get(
    api_session: requests.Session, base_url: str, project_id: str
) -> Iterator[list[dict[str, Any]]]:
    # Applications carry their projectId only from ZITADEL v4.10, so list them
    # one project at a time.
    return search(
        api_session,
        base_url,
        "/zitadel.application.v2.ApplicationService/ListApplications",
        "applications",
        body={"filters": [{"projectIdFilter": {"projectId": project_id}}]},
    )


# The API omits enum fields that hold their default value, so transform()
# writes the defaults back. See the OIDCAppType, OIDCAuthMethodType,
# APIAuthMethodType, and OIDCTokenType enums in ZITADEL's application v2 proto.
_OIDC_DEFAULTS = {
    "applicationType": "OIDC_APP_TYPE_WEB",
    "authMethodType": "OIDC_AUTH_METHOD_TYPE_BASIC",
    "accessTokenType": "OIDC_TOKEN_TYPE_BEARER",
}
_API_DEFAULT_AUTH_METHOD = "API_AUTH_METHOD_TYPE_BASIC"


def transform(
    page: list[dict[str, Any]], instance_id: str, project_id: str
) -> list[dict[str, Any]]:
    result = []
    for app in page:
        row: dict[str, Any] = {
            "id": scoped_id(instance_id, app["applicationId"]),
            "application_id": app["applicationId"],
            "name": app.get("name"),
            "state": app.get("state"),
            "enabled": app.get("state") == "APPLICATION_STATE_ACTIVE",
            "project_id": project_id,
            "project_node_id": scoped_id(instance_id, project_id),
            "creation_date": app.get("creationDate"),
            "change_date": app.get("changeDate"),
            "client_id": None,
            "protocol": None,
            "app_type": None,
            "auth_method_type": None,
            "grant_types": None,
            "response_types": None,
            "redirect_uris": None,
            "post_logout_redirect_uris": None,
            "dev_mode": None,
            "access_token_type": None,
            "non_compliant": None,
            "metadata_url": None,
        }
        if "oidcConfiguration" in app:
            oidc = app["oidcConfiguration"]
            row.update(
                {
                    "protocol": "oidc",
                    "client_id": oidc.get("clientId"),
                    "app_type": oidc.get(
                        "applicationType", _OIDC_DEFAULTS["applicationType"]
                    ),
                    "auth_method_type": oidc.get(
                        "authMethodType", _OIDC_DEFAULTS["authMethodType"]
                    ),
                    "grant_types": oidc.get("grantTypes"),
                    "response_types": oidc.get("responseTypes"),
                    "redirect_uris": oidc.get("redirectUris"),
                    "post_logout_redirect_uris": oidc.get("postLogoutRedirectUris"),
                    "dev_mode": oidc.get("developmentMode", False),
                    "non_compliant": oidc.get("nonCompliant", False),
                    "access_token_type": oidc.get(
                        "accessTokenType", _OIDC_DEFAULTS["accessTokenType"]
                    ),
                }
            )
        elif "apiConfiguration" in app:
            api = app["apiConfiguration"]
            row.update(
                {
                    "protocol": "api",
                    "client_id": api.get("clientId"),
                    "auth_method_type": api.get(
                        "authMethodType", _API_DEFAULT_AUTH_METHOD
                    ),
                }
            )
        elif "samlConfiguration" in app:
            saml = app["samlConfiguration"]
            row.update(
                {
                    "protocol": "saml",
                    "metadata_url": saml.get("metadataUrl"),
                }
            )
        result.append(row)
    return result


@timeit
def load_applications(
    neo4j_session: neo4j.Session,
    data: Iterable[dict[str, Any]],
    instance_id: str,
    update_tag: int,
) -> None:
    load(
        neo4j_session,
        ZitadelApplicationSchema(),
        data,
        lastupdated=update_tag,
        INSTANCE_ID=instance_id,
    )


@timeit
def cleanup(
    neo4j_session: neo4j.Session, common_job_parameters: dict[str, Any]
) -> None:
    GraphJob.from_node_schema(ZitadelApplicationSchema(), common_job_parameters).run(
        neo4j_session
    )
