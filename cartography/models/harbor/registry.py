from dataclasses import dataclass

from cartography.models.core.common import PropertyRef
from cartography.models.core.nodes import CartographyNodeProperties
from cartography.models.core.nodes import CartographyNodeSchema


@dataclass(frozen=True)
class HarborRegistryNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef(
        "id",
        description="Harbor host, with the port when the URL names one, such as `harbor.example.com`.",
    )
    url: PropertyRef = PropertyRef(
        "url",
        description="Base URL that Cartography calls the Harbor API on.",
    )
    version: PropertyRef = PropertyRef(
        "version",
        description="Harbor release and commit. Not set when Harbor hides it from anonymous callers.",
    )
    auth_mode: PropertyRef = PropertyRef(
        "auth_mode",
        description="How Harbor authenticates users, such as `db_auth`, `ldap_auth`, or `oidc_auth`.",
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class HarborRegistrySchema(CartographyNodeSchema):
    """
    A Harbor instance. Each sync covers one instance, so this node is the scope
    that its projects, repositories, tags, images, and vulnerability data are
    cleaned up under. Cartography records what the configured account can see:
    a project that the account loses access to is removed on the next sync.
    """

    label: str = "HarborRegistry"
    properties: HarborRegistryNodeProperties = HarborRegistryNodeProperties()
