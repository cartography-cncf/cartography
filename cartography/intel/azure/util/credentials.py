import logging
import uuid
from typing import Any
from typing import Optional

import jwt
from azure.identity import AzureCliCredential
from azure.identity import ClientSecretCredential
from azure.mgmt.resource.subscriptions import SubscriptionClient

from cartography.intel.common.access_token import AZURE_RESOURCE_MANAGER
from cartography.intel.common.access_token import log_token_lifetime
from cartography.intel.common.access_token import make_static_credential

logger = logging.getLogger(__name__)


def _first_subscription_id(credential: Any) -> Optional[str]:
    subscription_client = SubscriptionClient(credential)
    subscription = next(subscription_client.subscriptions.list(), None)
    return subscription.subscription_id if subscription else None


def _get_tenant_id_from_token(credential: Any) -> str:
    """
    Return the tenant GUID from the ``tid`` claim of an ARM access token, in
    lowercase, so every authentication method keys the tenant on the same ID.
    """
    token = credential.get_token("https://management.azure.com/.default")
    decoded_token = jwt.decode(token.token, options={"verify_signature": False})
    tenant_id = decoded_token.get("tid")
    if not tenant_id:
        raise ValueError("The Azure access token has no tid claim")
    return str(tenant_id).lower()


def _tenant_guid(tenant_id: Optional[str], credential: Any) -> str:
    """
    Return the lowercase GUID of a configured tenant, which can be a GUID in any
    case or a domain. Only a domain needs a token to resolve.
    """
    try:
        return str(uuid.UUID(tenant_id or ""))
    except ValueError:
        return _get_tenant_id_from_token(credential)


class Credentials:
    """
    A simple data container for the credential object and its associated IDs.
    """

    def __init__(
        self,
        credential: Any,
        tenant_id: Optional[str] = None,
        subscription_id: Optional[str] = None,
    ) -> None:
        self.credential = credential
        self.tenant_id = tenant_id
        self.subscription_id = subscription_id


class Authenticator:

    def authenticate_cli(self) -> Optional[Credentials]:
        """
        Implements authentication using the Azure CLI with the modern library.
        """
        logging.getLogger("urllib3").setLevel(logging.ERROR)
        logging.getLogger(
            "azure.core.pipeline.policies.http_logging_policy",
        ).setLevel(logging.ERROR)
        try:
            credential = AzureCliCredential()

            subscription_client = SubscriptionClient(credential)
            subscription = next(subscription_client.subscriptions.list())
            subscription_id = subscription.subscription_id

            tenant_id = _get_tenant_id_from_token(credential)

            return Credentials(
                credential=credential,
                tenant_id=tenant_id,
                subscription_id=subscription_id,
            )
        except Exception as e:
            logger.error(
                f"Failed to authenticate with Azure CLI. Have you run 'az login'? Details: {e}"
            )
            return None

    def authenticate_sp(
        self,
        tenant_id: Optional[str] = None,
        client_id: Optional[str] = None,
        client_secret: Optional[str] = None,
        subscription_id: Optional[str] = None,
    ) -> Optional[Credentials]:
        """
        Implements authentication using a Service Principal with the modern library.
        """
        try:
            credential = ClientSecretCredential(
                client_id=client_id,
                client_secret=client_secret,
                tenant_id=tenant_id,
            )
            # Key the tenant on its lowercase GUID, as CLI and token auth do, so
            # one tenant never gets two nodes.
            return Credentials(
                credential=credential,
                tenant_id=_tenant_guid(tenant_id, credential),
                subscription_id=subscription_id,
            )
        except Exception as e:
            logger.error(
                (
                    "Failed to authenticate with Service Principal. "
                    "Please ensure the tenant ID, client ID, and client secret are correct. Details: %s"
                ),
                e,
            )
            return None

    def authenticate_access_token(self, access_token: str) -> Credentials:
        """
        Authenticate with a pre-issued Azure Resource Manager access token, such as
        a signed-in user's delegated ``user_impersonation`` token. The token is
        validated up front so a Microsoft Graph token or an expired token fails
        with a clear message instead of a generic 401 from the first ARM call.
        """
        credential, claims = make_static_credential(
            access_token,
            AZURE_RESOURCE_MANAGER,
        )
        log_token_lifetime(AZURE_RESOURCE_MANAGER, claims)
        subscription_id = _first_subscription_id(credential)
        if not subscription_id:
            raise RuntimeError(
                "No Azure subscriptions found. Ensure the identity behind the "
                "access token has a role such as Reader on at least one subscription.",
            )
        return Credentials(
            credential=credential,
            tenant_id=claims.tenant_id.lower(),
            subscription_id=subscription_id,
        )
