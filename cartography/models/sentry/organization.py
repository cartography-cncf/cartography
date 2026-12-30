from dataclasses import dataclass

from cartography.models.core.common import PropertyRef
from cartography.models.core.nodes import CartographyNodeProperties
from cartography.models.core.nodes import CartographyNodeSchema
from cartography.models.core.nodes import ExtraNodeLabels
from cartography.models.ontology.labels import TENANT


@dataclass(frozen=True)
class SentryOrganizationNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef("id", description="Sentry organization ID.")
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)
    name: PropertyRef = PropertyRef("name", description="Organization name.")
    slug: PropertyRef = PropertyRef(
        "slug",
        extra_index=True,
        description="URL-friendly organization identifier.",
    )
    status: PropertyRef = PropertyRef(
        "status",
        description="Current organization status.",
    )
    date_created: PropertyRef = PropertyRef(
        "date_created",
        description="ISO 8601 timestamp when the organization was created.",
    )
    require_2fa: PropertyRef = PropertyRef(
        "require2FA",
        extra_index=True,
        description="Whether the organization requires two-factor authentication.",
    )
    is_early_adopter: PropertyRef = PropertyRef(
        "isEarlyAdopter",
        description="Whether the organization is an early adopter.",
    )
    data_scrubber: PropertyRef = PropertyRef(
        "dataScrubber",
        description="Whether server-side data scrubbing is on for every project in the organization.",
    )
    data_scrubber_defaults: PropertyRef = PropertyRef(
        "dataScrubberDefaults",
        description="Whether the default scrubbers, which remove values such as passwords, tokens, and credit card numbers, are on for every project in the organization.",
    )
    sensitive_fields: PropertyRef = PropertyRef(
        "sensitiveFields",
        description="Additional field names that the data scrubber removes for every project in the organization.",
    )
    safe_fields: PropertyRef = PropertyRef(
        "safeFields",
        description="Field names that the data scrubber leaves in place for every project in the organization.",
    )
    scrub_ip_addresses: PropertyRef = PropertyRef(
        "scrubIPAddresses",
        description="Whether Sentry drops IP addresses from new events for every project in the organization.",
    )


@dataclass(frozen=True)
class SentryOrganizationSchema(CartographyNodeSchema):
    """A Sentry organization."""

    label: str = "SentryOrganization"
    properties: SentryOrganizationNodeProperties = SentryOrganizationNodeProperties()
    extra_node_labels: ExtraNodeLabels = ExtraNodeLabels([TENANT])
