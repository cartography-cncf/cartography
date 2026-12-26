from dataclasses import dataclass

from cartography.models.core.common import PropertyRef
from cartography.models.core.nodes import CartographyNodeProperties
from cartography.models.core.nodes import CartographyNodeSchema
from cartography.models.core.relationships import CartographyRelProperties
from cartography.models.core.relationships import CartographyRelSchema
from cartography.models.core.relationships import LinkDirection
from cartography.models.core.relationships import make_target_node_matcher
from cartography.models.core.relationships import TargetNodeMatcher


@dataclass(frozen=True)
class HarborProjectNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef(
        "id",
        description="Registry ID and project name joined by `/`, such as `harbor.example.com/library`.",
    )
    name: PropertyRef = PropertyRef(
        "name",
        extra_index=True,
        description="Project name.",
    )
    project_id: PropertyRef = PropertyRef(
        "project_id",
        description="Numeric project ID within the Harbor instance.",
    )
    owner_name: PropertyRef = PropertyRef(
        "owner_name",
        description="Username of the account that created the project.",
    )
    public: PropertyRef = PropertyRef(
        "public",
        description="Whether anyone can pull from the project without authentication.",
    )
    is_proxy_cache: PropertyRef = PropertyRef(
        "is_proxy_cache",
        description="Whether the project is a pull-through cache of another registry.",
    )
    auto_scan: PropertyRef = PropertyRef(
        "auto_scan",
        description="Whether Harbor scans each image for vulnerabilities when it is pushed.",
    )
    prevent_vulnerable_images: PropertyRef = PropertyRef(
        "prevent_vulnerable_images",
        description="Whether Harbor blocks pulls of images with vulnerabilities at or above `severity_threshold`.",
    )
    severity_threshold: PropertyRef = PropertyRef(
        "severity_threshold",
        description="Lowest severity that blocks a pull when `prevent_vulnerable_images` is true, such as `high`.",
    )
    content_trust_enabled: PropertyRef = PropertyRef(
        "content_trust_enabled",
        description="Whether Harbor blocks pulls of images without a Notation signature.",
    )
    cosign_content_trust_enabled: PropertyRef = PropertyRef(
        "cosign_content_trust_enabled",
        description="Whether Harbor blocks pulls of images without a Cosign signature.",
    )
    reuse_system_cve_allowlist: PropertyRef = PropertyRef(
        "reuse_system_cve_allowlist",
        description="Whether the project uses the system CVE allowlist instead of its own.",
    )
    cve_allowlist: PropertyRef = PropertyRef(
        "cve_allowlist",
        description="CVE identifiers in the project allowlist, which Harbor ignores when it decides whether to block a pull. Findings for these CVEs are still recorded.",
    )
    repo_count: PropertyRef = PropertyRef(
        "repo_count",
        description="Number of repositories in the project.",
    )
    created_at: PropertyRef = PropertyRef(
        "creation_time",
        description="When the project was created.",
    )
    updated_at: PropertyRef = PropertyRef(
        "update_time",
        description="When the project was last changed.",
    )
    registry_id: PropertyRef = PropertyRef(
        "REGISTRY_ID",
        set_in_kwargs=True,
        extra_index=True,
        description="ID of the `HarborRegistry` that holds the project.",
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class HarborProjectRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class HarborRegistryToProjectRel(CartographyRelSchema):
    """Links the Harbor registry to a project it holds."""

    target_node_label: str = "HarborRegistry"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("REGISTRY_ID", set_in_kwargs=True)},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "RESOURCE"
    properties: HarborProjectRelProperties = HarborProjectRelProperties()


@dataclass(frozen=True)
class HarborProjectSchema(CartographyNodeSchema):
    """
    A Harbor project, which groups repositories and sets their access and scan policy.
    """

    label: str = "HarborProject"
    properties: HarborProjectNodeProperties = HarborProjectNodeProperties()
    sub_resource_relationship: HarborRegistryToProjectRel = HarborRegistryToProjectRel()
