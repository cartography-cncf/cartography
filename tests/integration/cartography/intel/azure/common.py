import time

import neo4j
from azure.core.credentials import AccessToken

from cartography.intel.azure.util.credentials import Credentials

ARM = "https://management.azure.com"


class _StaticTokenCredential:
    """Hands the Azure SDK a token so a test can serve recorded REST responses."""

    def get_token(self, *scopes, **kwargs) -> AccessToken:
        return AccessToken("token", int(time.time()) + 3600)


def recorded_api_credentials() -> Credentials:
    return Credentials(_StaticTokenCredential())


def create_test_azure_subscription(
    neo4j_session: neo4j.Session, subscription_id: str, update_tag: int
) -> None:

    neo4j_session.run(
        """
        MERGE (sub:AzureSubscription{id: $subscription_id})
        ON CREATE SET sub.firstseen = timestamp()
        SET sub.lastupdated = $update_tag,
            sub.name = $display_name,
            sub.state = $state
        """,
        subscription_id=subscription_id,
        display_name="Test Subscription",
        state="Enabled",
        update_tag=update_tag,
    )
