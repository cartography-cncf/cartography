from dataclasses import dataclass
from typing import ClassVar

import pytest

import cartography.analysis.gsuite as gsuite_analysis
import cartography.analysis.ontology as ontology_analysis
import cartography.models.gcp as gcp_models
import cartography.models.github as github_models
import cartography.models.introspection as introspection
import cartography.models.lastpass as lastpass_models
from cartography.analysis.ontology.analysis import DNS_RECORD_LINKING_JOBS
from cartography.graph.analysis import AddRelationship
from cartography.graph.analysis import AnalysisJob
from cartography.graph.analysis import AnalysisStatement
from cartography.graph.analysis import SetProperty
from cartography.graph.analysis import SetRelationshipPropertyIfMissing
from cartography.models.aws.ec2.instances import EC2InstanceSchema
from cartography.models.bigfix.bigfix_computer import BigfixComputerSchema
from cartography.models.core.common import PropertyRef
from cartography.models.core.nodes import CartographyNodeProperties
from cartography.models.core.nodes import CartographyNodeSchema
from cartography.models.core.nodes import ExtraNodeLabel
from cartography.models.core.nodes import ExtraNodeLabels
from cartography.models.core.relationships import CartographyRelProperties
from cartography.models.core.relationships import CartographyRelSchema
from cartography.models.core.relationships import LinkDirection
from cartography.models.core.relationships import make_source_node_matcher
from cartography.models.core.relationships import make_target_node_matcher
from cartography.models.core.relationships import OtherRelationships
from cartography.models.core.relationships import SourceNodeMatcher
from cartography.models.core.relationships import TargetNodeMatcher
from cartography.models.gcp.artifact_registry.image import (
    GCPArtifactRegistryImageSchema,
)
from cartography.models.gcp.artifact_registry.image_layer import (
    GCPArtifactRegistryImageLayerSchema,
)
from cartography.models.gcp.artifact_registry.repository_image import (
    GCPArtifactRegistryRepositoryImageSchema,
)
from cartography.models.introspection import _build_ontology_expected_edges
from cartography.models.introspection import AnalysisJobDefinition
from cartography.models.introspection import build_data_model
from cartography.models.introspection import DataModel
from cartography.models.introspection import inspect_data_model
from cartography.models.introspection import iter_analysis_jobs
from cartography.models.introspection import iter_model_classes
from cartography.models.introspection import iter_permission_relationships
from cartography.models.introspection import iter_relationship_catalog
from cartography.models.introspection import Node
from cartography.models.introspection import OntologyRelationshipConstraint
from cartography.models.introspection import OntologySemanticLabel
from cartography.models.introspection import PermissionRelationshipDefinition
from cartography.models.introspection import Relationship
from cartography.models.introspection import TargetPreconditionDefinition
from cartography.models.jamf.computer import JamfComputerSchema
from cartography.models.schema_docs import render_module_schema
from cartography.models.semgrep.dependencies import SemgrepGoLibrarySchema
from cartography.models.semgrep.dependencies import SemgrepNpmLibrarySchema


@dataclass(frozen=True)
class SampleNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef("Id")
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)
    email: PropertyRef = PropertyRef(
        "Email",
        extra_index=True,
        description="Primary email address.",
    )


@dataclass(frozen=True)
class SampleRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class SampleNodeToTenantRel(CartographyRelSchema):
    """The tenant contains the sample node."""

    target_node_label: str = "SampleTenant"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("TENANT_ID", set_in_kwargs=True)}
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "RESOURCE"
    properties: SampleRelProperties = SampleRelProperties()


@dataclass(frozen=True)
class SampleNodeToTargetRel(CartographyRelSchema):
    """The sample node points to its target."""

    target_node_label: str = "SampleTarget"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("TargetId")}
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "POINTS_TO"
    properties: SampleRelProperties = SampleRelProperties()


@dataclass(frozen=True)
class SampleNodeSchema(CartographyNodeSchema):
    """A node used to verify runtime model introspection."""

    label: str = "SampleNode"
    properties: SampleNodeProperties = SampleNodeProperties()
    extra_node_labels: ExtraNodeLabels = ExtraNodeLabels(
        [
            ExtraNodeLabel(
                label="Sample",
                description="A sample shared graph interface.",
            ),
            ExtraNodeLabel(
                label="ActiveSample",
                description="An active sample shared graph interface.",
            ).when(active="true"),
        ]
    )
    sub_resource_relationship: SampleNodeToTenantRel = SampleNodeToTenantRel()
    other_relationships: OtherRelationships = OtherRelationships(
        [SampleNodeToTargetRel()]
    )


@dataclass(frozen=True)
class IntrospectionExcludedSampleSchema(CartographyNodeSchema):
    """A runtime-only schema template."""

    __cartography_introspection_exclude__: ClassVar[bool] = True
    label: str = "ExcludedSample"
    properties: SampleNodeProperties = SampleNodeProperties()


@dataclass(frozen=True)
class SampleMatchLink(CartographyRelSchema):
    """Links an existing sample node to an existing peer."""

    source_node_label: str = "SampleNode"
    source_node_matcher: SourceNodeMatcher = make_source_node_matcher(
        {"id": PropertyRef("SourceId")}
    )
    target_node_label: str = "SamplePeer"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("PeerId")}
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "PEERS_WITH"
    properties: SampleRelProperties = SampleRelProperties()


@dataclass(frozen=True)
class BroadTargetMatchLink(CartographyRelSchema):
    source_node_label: str = "OtherConcreteSource"
    source_node_matcher: SourceNodeMatcher = make_source_node_matcher(
        {"id": PropertyRef("SourceId")}
    )
    target_node_label: str = "SharedOntologyLabel"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher({})
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "CROSS_PROVIDER"
    properties: SampleRelProperties = SampleRelProperties()


SAMPLE_ANALYSIS_JOB = AnalysisJob(
    name="Sample model analysis",
    short_name="sample_model_analysis",
    statements=(
        AnalysisStatement(
            match="MATCH (sample:SampleNode)-[peer:PEERS_WITH]->(:SamplePeer)",
            effects=(
                SetProperty(
                    "sample",
                    "analyzed",
                    True,
                    label="SampleNode",
                ),
                SetRelationshipPropertyIfMissing(
                    "peer",
                    "confidence",
                    1,
                    source_label="SampleNode",
                    rel_label="PEERS_WITH",
                    target_label="SamplePeer",
                ),
                AddRelationship(
                    "sample",
                    "ANALYZED_AS",
                    "peer",
                    source_label="SampleNode",
                    target_label="SamplePeer",
                    properties={"method": "sample"},
                ),
                AddRelationship(
                    "sample",
                    "MATCHES",
                    "peer",
                    source_label="SampleNode",
                    target_label="SamplePeer",
                    undirected=True,
                ),
            ),
        ),
    ),
)
SAMPLE_ANALYSIS_DEFINITION = AnalysisJobDefinition(
    job=SAMPLE_ANALYSIS_JOB,
    module="sample",
    qualified_name="sample.analysis.SAMPLE_ANALYSIS_JOB",
)


def test_build_data_model_introspects_nodes_properties_and_relationships():
    # Arrange
    model_classes = [
        SampleNodeSchema,
        SampleNodeToTenantRel,
        SampleNodeToTargetRel,
        SampleMatchLink,
    ]

    # Act
    model = build_data_model(model_classes)

    # Assert
    node = model.get_node("SampleNode")
    assert node is not None
    assert node.descriptions == ("A node used to verify runtime model introspection.",)
    assert node.extra_labels == ("Sample",)
    assert tuple(label.label for label in node.conditional_labels) == ("ActiveSample",)
    assert {
        (definition.label, definition.description, definition.conditions)
        for definition in node.label_definitions
    } == {
        ("Sample", "A sample shared graph interface.", ()),
        (
            "ActiveSample",
            "An active sample shared graph interface.",
            (("active", "true"),),
        ),
    }

    email = node.get_property("email")
    assert email is not None
    assert email.source_names == ("Email",)
    assert email.descriptions == ("Primary email address.",)
    assert email.indexed
    assert not email.ontology
    assert len(email.provenance) == 1
    assert email.provenance[0].module == (
        "tests.unit.cartography.models.test_introspection"
    )
    assert email.provenance[0].description == "Primary email address."

    firstseen = node.get_property("firstseen")
    assert firstseen is not None
    assert not firstseen.ontology
    assert firstseen.generated_by == ("querybuilder",)

    relationships = {
        (
            relationship.source_label,
            relationship.label,
            relationship.target_label,
        ): relationship
        for relationship in model.relationships
    }
    assert ("SampleTenant", "RESOURCE", "SampleNode") in relationships
    assert ("SampleNode", "POINTS_TO", "SampleTarget") in relationships
    assert ("SampleNode", "PEERS_WITH", "SamplePeer") in relationships
    assert relationships[("SampleNode", "PEERS_WITH", "SamplePeer")].origins == (
        "matchlink",
    )


def test_build_data_model_skips_runtime_only_schema_templates():
    model = build_data_model([SampleNodeSchema, IntrospectionExcludedSampleSchema])

    assert model.get_node("SampleNode") is not None
    assert model.get_node("ExcludedSample") is None


def test_build_data_model_classifies_semantic_labels_without_normalized_fields():
    model = build_data_model(
        [
            GCPArtifactRegistryImageSchema,
            GCPArtifactRegistryImageLayerSchema,
            GCPArtifactRegistryRepositoryImageSchema,
        ]
    )

    image = model.get_node("GCPArtifactRegistryImage")
    layer = model.get_node("GCPArtifactRegistryImageLayer")
    tag = model.get_node("GCPArtifactRegistryRepositoryImage")
    assert image is not None
    assert layer is not None
    assert tag is not None
    assert {"ImageAttestation", "ImageManifestList"} <= set(image.ontology_labels)
    assert "ImageLayer" in layer.ontology_labels
    assert "ImageTag" in tag.ontology_labels


def test_gcp_composite_nodes_preserve_partial_label_provenance():
    model = inspect_data_model(gcp_models)

    label = model.get_node("GCPLabel")
    subnet = model.get_node("GCPSubnet")
    assert label is not None
    assert subnet is not None
    assert label.extra_labels == ("GCPBucketLabel", "Label", "Tag")
    assert label.partial_extra_labels == ("GCPBucketLabel", "Tag")
    assert subnet.extra_labels == ("Subnet",)
    assert subnet.partial_extra_labels == ("Subnet",)


def test_build_data_model_introspects_typed_analysis_effects():
    # Act
    model = build_data_model(
        [SampleNodeSchema, SampleMatchLink],
        [SAMPLE_ANALYSIS_DEFINITION],
    )

    # Assert
    node = model.get_node("SampleNode")
    assert node is not None
    analyzed = node.get_property("analyzed")
    assert analyzed is not None
    assert analyzed.generated_by == ("analysis:sample_model_analysis",)
    assert analyzed.analysis_jobs == (SAMPLE_ANALYSIS_DEFINITION,)

    relationships = {
        (
            relationship.source_label,
            relationship.label,
            relationship.target_label,
        ): relationship
        for relationship in model.relationships
    }
    analyzed_as = relationships[("SampleNode", "ANALYZED_AS", "SamplePeer")]
    assert analyzed_as.origins == ("analysis",)
    assert analyzed_as.direction == LinkDirection.OUTWARD
    assert analyzed_as.analysis_jobs == (SAMPLE_ANALYSIS_DEFINITION,)
    assert {prop.name for prop in analyzed_as.properties} == {
        "firstseen",
        "lastupdated",
        "method",
    }

    peers_with = relationships[("SampleNode", "PEERS_WITH", "SamplePeer")]
    assert peers_with.origins == ("analysis", "matchlink")
    assert {prop.name for prop in peers_with.properties} == {
        "confidence",
        "firstseen",
        "lastupdated",
    }
    assert relationships[("SampleNode", "MATCHES", "SamplePeer")].direction is None


def test_build_data_model_adds_generated_ontology_properties():
    # Act
    model = build_data_model([EC2InstanceSchema])

    # Assert
    node = model.get_node("AWSEC2Instance")
    assert node is not None
    ontology_name = node.get_property("_ont_name")
    assert ontology_name is not None
    assert ontology_name.ontology
    assert ontology_name.generated_by == ("ontology",)
    assert ontology_name.indexed
    assert ontology_name.source_names == ("instanceid",)
    ontology_source = node.get_property("_ont_source")
    assert ontology_source is not None
    assert ontology_source.ontology
    assert ontology_source.generated_by == ("ontology",)
    assert node.ontology_labels == ("ComputeInstance",)


def test_build_data_model_exposes_ontology_catalog_metadata():
    # Act
    model = build_data_model([EC2InstanceSchema])

    # Assert
    semantic_labels = {
        semantic_label.label: semantic_label
        for semantic_label in model.ontology_semantic_labels
    }
    compute_instance = semantic_labels["ComputeInstance"]
    assert "AWSEC2Instance" in compute_instance.concrete_node_labels
    assert compute_instance.descriptions == (
        "A cross-provider ComputeInstance resource in Cartography's ontology.",
    )
    assert {prop.name for prop in compute_instance.properties} >= {
        "_ont_name",
        "_ont_public_ip_address",
        "_ont_source",
    }
    assert semantic_labels["ImageTag"].mapping_group is None

    constraints = {
        (
            constraint.source_label,
            constraint.label,
            constraint.target_label,
        )
        for constraint in model.ontology_relationship_constraints
    }
    assert len(constraints) == 62
    assert ("ComputePod", "USES_SECRET", "Secret") in constraints
    assert ("SecurityIssue", "AFFECTS", "ObjectStorage") in constraints
    assert ("SecurityIssue", "AFFECTS", "APIKey") in constraints
    assert ("Container", "RESOLVED_IMAGE", "Image") in constraints
    assert ("Container", "SCANNED_AS", "FilesystemSnapshot") in constraints
    assert ("ComputeInstance", "SCANNED_AS", "FilesystemSnapshot") in constraints
    assert ("CVE", "AFFECTS", "FilesystemSnapshot") in constraints
    assert ("FilesystemSnapshot", "SNAPSHOT_OF", "CodeRepository") in constraints
    assert ("FilesystemSnapshot", "SNAPSHOT_OF", "BlockStorage") in constraints
    assert ("PackageVersion", "DEPLOYED", "FilesystemSnapshot") in constraints
    assert ("CVE", "AFFECTS", "PackageVersion") in constraints
    assert ("CVE", "AFFECTS", "Device") in constraints
    assert ("LoadBalancer", "EXPOSE", "ComputeInstance") in constraints


def test_ontology_expected_edges_are_materialized_not_validation_only():
    model = inspect_data_model()

    expected = {
        (edge.source_label, edge.label, edge.target_label): edge
        for edge in model.ontology_expected_edges
    }
    resolved = expected[("Container", "RESOLVED_IMAGE", "Image")]
    assert resolved.constrained
    assert "analysis" in resolved.origins
    assert resolved.analysis_jobs

    assert ("ServiceAccount", "HAS_ROLE", "PermissionRole") not in expected
    assert ("Container", "SCANNED_AS", "FilesystemSnapshot") not in expected

    constraints = {
        (
            constraint.source_label,
            constraint.label,
            constraint.target_label,
        )
        for constraint in model.ontology_relationship_constraints
    }
    assert ("ServiceAccount", "HAS_ROLE", "PermissionRole") in constraints
    assert ("Container", "SCANNED_AS", "FilesystemSnapshot") in constraints


def test_relationships_for_node_inherits_materialized_ontology_edges():
    model = inspect_data_model()

    container_views = model.relationships_for_node("AWSECSContainer")
    resolved_from_container = [
        view for view in container_views if view.label == "RESOLVED_IMAGE"
    ]
    assert [
        (view.other_label, view.direction, view.inherited)
        for view in resolved_from_container
    ] == [("Image", LinkDirection.OUTWARD, True)]

    image_views = model.relationships_for_node("AWSECRImage")
    resolved_from_image = {
        (view.other_label, view.direction, view.inherited)
        for view in image_views
        if view.label == "RESOLVED_IMAGE"
    }
    assert ("Container", LinkDirection.INWARD, True) in resolved_from_image
    assert ("Function", LinkDirection.INWARD, True) in resolved_from_image
    assert not any(
        other_label.startswith("AWS") for other_label, _, _ in resolved_from_image
    )


@pytest.mark.parametrize(
    "module,label",
    [
        ("aws", "AWSECSContainer"),
        ("kubernetes", "KubernetesContainer"),
        ("railway", "RailwayDeployment"),
    ],
)
def test_for_module_keeps_inherited_ontology_edges_with_one_semantic_endpoint(
    module,
    label,
):
    """Modules that carry Container but not Image still see RESOLVED_IMAGE."""
    model = inspect_data_model()
    scoped = model.for_module(module)

    assert ("Container", "RESOLVED_IMAGE", "Image") in {
        (
            relationship.source_label,
            relationship.label,
            relationship.target_label,
        )
        for relationship in scoped.relationships
    }
    assert [
        (view.other_label, view.direction, view.inherited)
        for view in scoped.relationships_for_node(label)
        if view.label == "RESOLVED_IMAGE"
    ] == [("Image", LinkDirection.OUTWARD, True)]


def test_relationships_for_node_excludes_validation_only_constraints():
    model = inspect_data_model()

    service_account_views = model.relationships_for_node("OpenAIServiceAccount")
    assert not any(
        view.label == "HAS_ROLE" and view.other_label == "PermissionRole"
        for view in service_account_views
    )

    container_views = model.relationships_for_node("AWSECSContainer")
    assert not any(view.label == "SCANNED_AS" for view in container_views)


def test_relationships_for_node_ignores_compatibility_extra_labels():
    node = Node(
        label="AWSECSContainer",
        descriptions=(),
        extra_labels=("ECSContainer", "CompatAlias"),
        conditional_labels=(),
        properties=(),
        modules=("aws",),
        schemas=(),
        ontology_labels=("Container",),
    )
    relationships = (
        Relationship(
            source_label="CompatAlias",
            label="ALIAS_ONLY",
            target_label="Something",
            direction=LinkDirection.OUTWARD,
            descriptions=(),
            properties=(),
            modules=("aws",),
            origins=("node_schema",),
            schemas=(),
            analysis_jobs=(),
        ),
        Relationship(
            source_label="Container",
            label="RESOLVED_IMAGE",
            target_label="Image",
            direction=LinkDirection.OUTWARD,
            descriptions=(),
            properties=(),
            modules=("ontology",),
            origins=("analysis",),
            schemas=(),
            analysis_jobs=(),
        ),
    )
    model = DataModel(nodes=(node,), relationships=relationships)

    views = model.relationships_for_node("AWSECSContainer")
    assert [("RESOLVED_IMAGE", "Image", True)] == [
        (view.label, view.other_label, view.inherited) for view in views
    ]


def test_undirected_ontology_edges_are_not_marked_constrained():
    relationships = (
        Relationship(
            source_label="User",
            label="HAS_ACCOUNT",
            target_label="UserAccount",
            direction=None,
            descriptions=(),
            properties=(),
            modules=("ontology",),
            origins=("analysis",),
            schemas=(),
            analysis_jobs=(),
        ),
        Relationship(
            source_label="User",
            label="HAS_ACCOUNT",
            target_label="UserAccount",
            direction=LinkDirection.OUTWARD,
            descriptions=(),
            properties=(),
            modules=("ontology",),
            origins=("node_schema",),
            schemas=(),
            analysis_jobs=(),
        ),
    )
    semantic_labels = (
        OntologySemanticLabel(
            label="UserAccount",
            mapping_group=None,
            descriptions=(),
            properties=(),
            concrete_node_labels=("LastpassUser",),
        ),
    )
    nodes = (
        Node(
            label="User",
            descriptions=(),
            extra_labels=(),
            conditional_labels=(),
            properties=(),
            modules=("ontology",),
            schemas=(),
        ),
    )
    constraints = (
        OntologyRelationshipConstraint(
            source_label="User",
            label="HAS_ACCOUNT",
            target_label="UserAccount",
        ),
    )

    expected = {
        (edge.direction is LinkDirection.OUTWARD): edge.constrained
        for edge in _build_ontology_expected_edges(
            relationships,
            semantic_labels,
            nodes,
            constraints,
        )
        if edge.source_label == "User"
        and edge.label == "HAS_ACCOUNT"
        and edge.target_label == "UserAccount"
    }
    assert expected[True] is True
    assert expected[False] is False


def test_build_data_model_distinguishes_canonical_ontology_projections():
    # Act
    model = build_data_model([JamfComputerSchema])

    # Assert
    node = model.get_node("JamfComputer")
    assert node is not None
    assert node.ontology_projections == ("Device",)
    assert not any(prop.name.startswith("_ont_") for prop in node.properties)


def test_build_data_model_only_projects_eligible_ontology_sources():
    model = build_data_model([BigfixComputerSchema, JamfComputerSchema])

    eligible_node = model.get_node("JamfComputer")
    ineligible_node = model.get_node("BigfixComputer")
    assert eligible_node is not None
    assert ineligible_node is not None
    assert eligible_node.ontology_projections == ("Device",)
    assert ineligible_node.ontology_projections == ()


def test_build_data_model_projects_nodes_through_additional_labels():
    # Act
    model = build_data_model([SemgrepGoLibrarySchema, SemgrepNpmLibrarySchema])

    # Assert
    for node_label in ("SemgrepGoLibrary", "SemgrepNpmLibrary"):
        node = model.get_node(node_label)
        assert node is not None
        assert node.ontology_projections == ("PackageVersion",)


def test_iter_model_classes_discovers_each_defined_model_once():
    # Act
    model_classes = list(iter_model_classes(lastpass_models))

    # Assert
    qualified_names = [
        f"{model_class.__module__}.{model_class.__qualname__}"
        for model_class in model_classes
    ]
    assert qualified_names == sorted(set(qualified_names))
    assert any(
        model_class.__name__ == "LastpassUserSchema" for model_class in model_classes
    )


def test_iter_model_classes_skips_private_schemas():
    # Act
    model_class_names = {
        model_class.__name__ for model_class in iter_model_classes(github_models)
    }

    # Assert
    # The collaborator schema is instantiated per permission at runtime, so it stays
    # private and its edges are documented through the relationship catalog instead.
    assert "_GitHubCollaboratorSchema" not in model_class_names
    assert "GitHubRepositorySchema" in model_class_names


def test_iter_analysis_jobs_discovers_each_defined_job_once():
    # Act
    definitions = list(iter_analysis_jobs(gsuite_analysis))

    # Assert
    assert [definition.qualified_name for definition in definitions] == [
        "cartography.analysis.gsuite.analysis.GSUITE_HUMAN_LINK"
    ]
    assert definitions[0].module == "gsuite"


def test_iter_analysis_jobs_discovers_jobs_stored_in_tuples():
    # Act
    definitions = list(iter_analysis_jobs(ontology_analysis))

    # Assert
    discovered_job_ids = {id(definition.job) for definition in definitions}
    assert {id(job) for job in DNS_RECORD_LINKING_JOBS} <= discovered_job_ids
    assert len(discovered_job_ids) == len(definitions)


def test_iter_permission_relationships_discovers_provider_yaml_definitions():
    # Act
    definitions = list(iter_permission_relationships())

    # Assert
    assert (
        PermissionRelationshipDefinition(
            provider="aws",
            source_label="AWSPrincipal",
            target_label="AWSS3Bucket",
            relationship_name="CAN_READ",
            permissions=("S3:GetObject",),
            config_path="cartography/data/permission_relationships.yaml",
        )
        in definitions
    )
    azure_sql_sources = {
        definition.source_label
        for definition in definitions
        if definition.provider == "azure"
        and definition.target_label == "AzureSQLServer"
        and definition.relationship_name == "CAN_READ"
    }
    assert azure_sql_sources == {
        "EntraUser",
        "EntraGroup",
        "EntraServicePrincipal",
    }


def test_build_data_model_adds_permission_evaluation_relationships():
    # Arrange
    definition = PermissionRelationshipDefinition(
        provider="gcp",
        source_label="GCPPrincipal",
        target_label="GCPBucket",
        relationship_name="CAN_READ",
        permissions=("storage.objects.get",),
        config_path="cartography/data/gcp_permission_relationships.yaml",
    )

    # Act
    model = build_data_model([], permission_relationships=(definition,))

    # Assert
    relationship = model.relationships[0]
    assert relationship.source_label == "GCPPrincipal"
    assert relationship.target_label == "GCPBucket"
    assert relationship.label == "CAN_READ"
    assert relationship.direction is LinkDirection.OUTWARD
    assert relationship.modules == ("gcp",)
    assert relationship.origins == ("permission_evaluation",)
    assert relationship.permission_relationships == (definition,)
    assert {prop.name for prop in relationship.properties} == {
        "firstseen",
        "lastupdated",
        "has_condition",
        "condition_title",
        "condition_expression",
    }
    assert model.permission_relationships == (definition,)


def test_permission_relationships_preserve_and_render_target_preconditions():
    definitions = list(iter_permission_relationships())
    definition = next(
        item
        for item in definitions
        if item.provider == "aws" and item.relationship_name == "CAN_START_SESSION"
    )

    assert definition.target_precondition == TargetPreconditionDefinition(
        related_label="AWSSSMInstanceInformation",
        relationship="HAS_INFORMATION",
        direction="outgoing",
    )

    model = build_data_model(
        [EC2InstanceSchema],
        permission_relationships=(definition,),
    )
    rendered = render_module_schema(model, "aws")
    assert (
        "Target precondition: "
        "`(:AWSEC2Instance)-[:HAS_INFORMATION]->"
        "(:AWSSSMInstanceInformation)` must exist"
    ) in rendered


def test_aws_tagging_catalog_exposes_concrete_runtime_relationships():
    catalog = tuple(iter_relationship_catalog())

    model = build_data_model(
        [EC2InstanceSchema],
        catalog_relationships=catalog,
    )
    relationship = next(
        item
        for item in model.relationships
        if item.source_label == "AWSEC2Instance"
        and item.label == "TAGGED"
        and item.target_label == "AWSTag"
    )

    assert relationship.modules == ("aws",)
    assert relationship.origins == ("runtime_catalog",)
    assert {prop.name for prop in relationship.properties} == {
        "firstseen",
        "lastupdated",
    }
    assert relationship.catalog_relationships
    assert model.get_node("AWSTag") is None
    rendered = render_module_schema(model, "aws")
    assert "(:AWSEC2Instance)-[:TAGGED]->(:AWSTag)" in rendered
    assert "Source:" not in rendered
    tagged = [item for item in catalog if item.relationship_name == "TAGGED"]
    assert len({item.source_label for item in tagged}) == len(tagged)


def test_rendering_excludes_cross_provider_edges_on_a_shared_label():
    aws_node = Node(
        label="AWSConcreteNode",
        descriptions=(),
        extra_labels=("SharedOntologyLabel",),
        conditional_labels=(),
        properties=(),
        modules=("aws",),
        schemas=(),
    )
    relationship = Relationship(
        source_label="OtherConcreteSource",
        label="CROSS_PROVIDER",
        target_label="SharedOntologyLabel",
        direction=LinkDirection.OUTWARD,
        descriptions=(),
        properties=(),
        modules=("other",),
        origins=("matchlink",),
        schemas=(BroadTargetMatchLink(),),
        analysis_jobs=(),
    )

    rendered = render_module_schema(
        DataModel(nodes=(aws_node,), relationships=(relationship,)),
        "aws",
    )

    assert "CROSS_PROVIDER" not in rendered


def test_rendering_keeps_cross_module_edges_reaching_a_concrete_node():
    aws_node = Node(
        label="AWSConcreteNode",
        descriptions=(),
        extra_labels=("SharedOntologyLabel",),
        conditional_labels=(),
        properties=(),
        modules=("aws",),
        schemas=(),
    )
    relationship = Relationship(
        source_label="OtherConcreteSource",
        label="CONNECTS_TO_AWS",
        target_label="AWSConcreteNode",
        direction=LinkDirection.OUTWARD,
        descriptions=(),
        properties=(),
        modules=("other",),
        origins=("analysis",),
        schemas=(),
        analysis_jobs=(),
    )

    rendered = render_module_schema(
        DataModel(nodes=(aws_node,), relationships=(relationship,)),
        "aws",
    )

    assert "CONNECTS_TO_AWS" in rendered


def test_public_surface_is_declared():
    """__all__ is the contract downstream consumers rely on; keep it exhaustive."""
    # Act
    undeclared = {
        name
        for name in dir(introspection)
        if not name.startswith("_")
        and getattr(getattr(introspection, name), "__module__", None)
        == introspection.__name__
    } - set(introspection.__all__)

    # Assert
    assert undeclared == set()
    assert all(hasattr(introspection, name) for name in introspection.__all__)


def test_catalog_definitions_expose_their_declaration_site():
    # Act
    definition = next(
        item
        for item in iter_relationship_catalog()
        if item.source_label == "AWSEC2Instance"
    )

    # Assert
    assert definition.module == "aws"
    assert definition.relationship_name == "TAGGED"
    assert definition.target_label == "AWSTag"
    assert (
        definition.catalog_path
        == "cartography.models.aws_tagging.AWS_TAGGABLE_RESOURCES"
    )


def test_semantic_labels_expose_their_mapping_group():
    # Arrange
    model = inspect_data_model()

    # Act
    groups = {
        label.label: label.mapping_group for label in model.ontology_semantic_labels
    }

    # Assert
    assert groups["Tenant"] == "tenants"
    assert groups["UserAccount"] == "useraccounts"
    # Labels without normalized fields belong to no mapping group.
    assert groups["ImageTag"] is None


def test_property_descriptions_are_not_truncated():
    # Arrange
    # Descriptions migrated out of the hand-written schema tables were cut at the first
    # escaped pipe, which left a dangling backslash and an unterminated code span in the
    # generated docs. Pipes are escaped at render time, so descriptions hold raw text.
    model = inspect_data_model()

    # Act
    truncated = [
        f"{node.label}.{prop.name}: {description!r}"
        for node in model.nodes
        for prop in node.properties
        for description in prop.descriptions
        if description.rstrip().endswith("\\") or description.count("`") % 2
    ]

    # Assert
    assert truncated == []


def test_diagnostics_report_what_could_not_be_introspected():
    # Act
    model = inspect_data_model()

    # Assert
    assert isinstance(model.diagnostics, tuple)
    assert all(isinstance(entry, str) for entry in model.diagnostics)
    assert model.diagnostics == ()


def test_for_module_scopes_properties_of_a_shared_node():
    # Arrange
    model = inspect_data_model()

    # Act
    azure_tenant = model.for_module("azure").get_node("AzureTenant")
    microsoft_tenant = model.for_module("microsoft").get_node("AzureTenant")

    # Assert
    assert azure_tenant is not None and microsoft_tenant is not None
    assert microsoft_tenant.get_property("display_name") is not None
    assert azure_tenant.get_property("display_name") is None
    assert azure_tenant.modules == ("azure",)


def test_for_module_keeps_cross_module_relationships_touching_the_module():
    # Arrange
    model = inspect_data_model()

    # Act
    scoped = model.for_module("microsoft")
    foreign = tuple(
        relationship
        for relationship in scoped.relationships
        if "microsoft" not in relationship.modules
    )

    # Assert
    assert foreign, "cross-module edges reaching microsoft nodes must stay in scope"
    # Every edge in scope must land on a label one of the module's nodes answers to,
    # counting extra and ontology labels. Only one endpoint has to match: tightening
    # that to both endpoints would change page content, see the broad-match rule.
    carried = {node.label for node in scoped.nodes}
    for node in scoped.nodes:
        carried |= set(node.extra_labels) | set(node.ontology_labels)
        carried |= {label.label for label in node.conditional_labels}
    assert all(
        relationship.source_label in carried or relationship.target_label in carried
        for relationship in foreign
    )
