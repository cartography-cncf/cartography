from dataclasses import dataclass

from cartography.models.core.common import PropertyRef
from cartography.models.core.nodes import CartographyNodeProperties
from cartography.models.core.nodes import CartographyNodeSchema
from cartography.models.core.relationships import CartographyRelProperties
from cartography.models.core.relationships import CartographyRelSchema
from cartography.models.core.relationships import LinkDirection
from cartography.models.core.relationships import make_target_node_matcher
from cartography.models.core.relationships import OtherRelationships
from cartography.models.core.relationships import TargetNodeMatcher


@dataclass(frozen=True)
class SpaceliftWorkerNodeProperties(CartographyNodeProperties):
    """
    Properties for a Spacelift Worker node.
    """

    id: PropertyRef = PropertyRef(
        "id", description="Spacelift account ID and worker ID, joined by a slash."
    )
    spacelift_id: PropertyRef = PropertyRef(
        "spacelift_id", extra_index=True, description="Spacelift worker ID."
    )
    name: PropertyRef = PropertyRef(
        "name", extra_index=True, description="Worker name."
    )
    status: PropertyRef = PropertyRef("status", description="Current worker status.")
    worker_pool_id: PropertyRef = PropertyRef(
        "worker_pool_id", description="ID of the worker's pool."
    )
    spacelift_account_id: PropertyRef = PropertyRef(
        "spacelift_account_id", description="ID of the containing Spacelift account."
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class SpaceliftWorkerToAccountRelProperties(CartographyRelProperties):
    """
    Properties for the RESOURCE relationship between a Worker and its Account.
    """

    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class SpaceliftWorkerToAccountRel(CartographyRelSchema):
    """A Spacelift account contains a worker."""

    target_node_label: str = "SpaceliftAccount"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("spacelift_account_id", set_in_kwargs=True)},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "RESOURCE"
    properties: SpaceliftWorkerToAccountRelProperties = (
        SpaceliftWorkerToAccountRelProperties()
    )


@dataclass(frozen=True)
class SpaceliftWorkerToWorkerPoolRelProperties(CartographyRelProperties):
    """
    Properties for the CONTAINS relationship between a Worker Pool and its Worker.
    """

    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class SpaceliftWorkerToWorkerPoolRel(CartographyRelSchema):
    """A Spacelift worker pool contains a worker."""

    target_node_label: str = "SpaceliftWorkerPool"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("_worker_pool_id")},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "CONTAINS"
    properties: SpaceliftWorkerToWorkerPoolRelProperties = (
        SpaceliftWorkerToWorkerPoolRelProperties()
    )


@dataclass(frozen=True)
class SpaceliftWorkerSchema(CartographyNodeSchema):
    """An execution worker in a Spacelift worker pool."""

    label: str = "SpaceliftWorker"
    properties: SpaceliftWorkerNodeProperties = SpaceliftWorkerNodeProperties()
    sub_resource_relationship: SpaceliftWorkerToAccountRel = (
        SpaceliftWorkerToAccountRel()
    )
    other_relationships: OtherRelationships = OtherRelationships(
        [
            SpaceliftWorkerToWorkerPoolRel(),
        ],
    )
