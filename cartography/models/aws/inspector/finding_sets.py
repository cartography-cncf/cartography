"""Inspector findings, stored once per distinct content.

Instances launched from the same AMI, images built on the same base layers, and
functions that share a runtime report nearly the same findings, so storing one node per
(resource, finding) repeats the same data for every resource. Here each distinct finding
is an `AWSInspectorFindingContent`, each distinct group of contents that some resource
has is an `AWSInspectorFindingSet`, and each resource has one findings node, whose
`HAS_FINDING_SET` relationship holds the IDs and times of its own findings: an
`AWSInspectorInstanceFindings` for an EC2 instance, an `AWSInspectorImageFindings` for an
ECR image in one repository, an `AWSInspectorFunctionFindings` for a Lambda function, and
an `AWSInspectorResourceFindings` for any other resource.
"""

from dataclasses import dataclass

from cartography.models.core.common import PropertyRef
from cartography.models.core.nodes import CartographyNodeProperties
from cartography.models.core.nodes import CartographyNodeSchema
from cartography.models.core.nodes import ExtraNodeLabels
from cartography.models.core.relationships import CartographyRelProperties
from cartography.models.core.relationships import CartographyRelSchema
from cartography.models.core.relationships import LinkDirection
from cartography.models.core.relationships import make_source_node_matcher
from cartography.models.core.relationships import make_target_node_matcher
from cartography.models.core.relationships import OtherRelationships
from cartography.models.core.relationships import SourceNodeMatcher
from cartography.models.core.relationships import TargetNodeMatcher
from cartography.models.extra_labels import RISK
from cartography.models.ontology.labels import SECURITY_ISSUE


@dataclass(frozen=True)
class AWSInspectorFindingContentNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef(
        "id",
        description=(
            "Hash of the finding data that does not depend on the affected resource."
        ),
    )
    name: PropertyRef = PropertyRef("title", description="Title of the finding.")
    type: PropertyRef = PropertyRef(
        "type",
        description=(
            "Finding type: `PACKAGE_VULNERABILITY`, `NETWORK_REACHABILITY`, or "
            "`CODE_VULNERABILITY`."
        ),
    )
    status: PropertyRef = PropertyRef(
        "status", description="Finding status: `ACTIVE` or `SUPPRESSED`."
    )
    severity: PropertyRef = PropertyRef(
        "severity", description="Inspector severity assigned to the finding."
    )
    cvssscore: PropertyRef = PropertyRef(
        "cvssscore",
        extra_index=True,
        description=(
            "Inspector score, the CVSS score adjusted for the affected resource's "
            "network reachability and exploitability."
        ),
    )
    cvssvector: PropertyRef = PropertyRef(
        "cvssvector", description="CVSS vector of the Inspector score."
    )
    vulnerabilityid: PropertyRef = PropertyRef(
        "vulnerabilityid",
        description="Identifier of the finding's `AWSInspectorVulnerability`. Package findings only.",
    )
    cve_id: PropertyRef = PropertyRef(
        "cve_id",
        extra_index=True,
        description="CVE identifier of the finding's vulnerability. Unset when the identifier is not a CVE.",
    )
    vendorseverity: PropertyRef = PropertyRef(
        "vendorseverity",
        description="Severity that the affected package's vendor assigned to the vulnerability.",
    )
    vulnerablepackageids: PropertyRef = PropertyRef(
        "vulnerablepackageids",
        description="Identifiers of the `AWSInspectorPackage` nodes the finding affects.",
    )
    fixavailable: PropertyRef = PropertyRef(
        "fixavailable",
        description="Whether a fix is available through a version update: `YES`, `NO`, or `PARTIAL`.",
    )
    exploitavailable: PropertyRef = PropertyRef(
        "exploitavailable",
        description="Whether an exploit is available for the finding: `YES` or `NO`.",
    )
    lastknownexploitat: PropertyRef = PropertyRef(
        "lastknownexploitat",
        description="Timestamp of the last known exploit associated with the finding.",
    )
    epss_score_inspector: PropertyRef = PropertyRef(
        "epss_score_inspector",
        description="Exploit Prediction Scoring System (EPSS) score, as reported by Inspector.",
    )
    protocol: PropertyRef = PropertyRef(
        "protocol",
        description="Protocol of the open port range. Network reachability findings only.",
    )
    portrangebegin: PropertyRef = PropertyRef(
        "portrangebegin",
        description="First port of the open port range. Network reachability findings only.",
    )
    portrangeend: PropertyRef = PropertyRef(
        "portrangeend",
        description="Last port of the open port range. Network reachability findings only.",
    )
    portrange: PropertyRef = PropertyRef(
        "portrange",
        description="Open port range as `<begin>-<end>`. Network reachability findings only.",
    )
    networkpath: PropertyRef = PropertyRef(
        "networkpath",
        description=(
            "IDs of the components on the network path, such as the internet gateway, "
            "route table, network ACL, and security group, without the network "
            "interface and instance. Network reachability findings only."
        ),
    )
    description: PropertyRef = PropertyRef(
        "description",
        description="Description of the finding. Code vulnerability findings only.",
    )
    detectorname: PropertyRef = PropertyRef(
        "detectorname",
        description="Name of the detector that found the code vulnerability.",
    )
    ruleid: PropertyRef = PropertyRef(
        "ruleid",
        description="ID of the detector rule that found the code vulnerability.",
    )
    cwes: PropertyRef = PropertyRef(
        "cwes",
        description="Common Weakness Enumeration (CWE) IDs of the code vulnerability.",
    )
    filepath: PropertyRef = PropertyRef(
        "filepath",
        description="Path of the file that has the code vulnerability.",
    )
    startline: PropertyRef = PropertyRef(
        "startline",
        description="First line of the code vulnerability in the file.",
    )
    endline: PropertyRef = PropertyRef(
        "endline",
        description="Last line of the code vulnerability in the file.",
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class InspectorFindingContentToAWSAccountRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class InspectorFindingContentToAWSAccountRel(CartographyRelSchema):
    """Scopes each finding content to the AWS account that synced it."""

    target_node_label: str = "AWSAccount"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("AWS_ID", set_in_kwargs=True)},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "RESOURCE"
    properties: InspectorFindingContentToAWSAccountRelProperties = (
        InspectorFindingContentToAWSAccountRelProperties()
    )


@dataclass(frozen=True)
class InspectorFindingContentToVulnerabilityRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class InspectorFindingContentToVulnerabilityRel(CartographyRelSchema):
    """Links a finding content to the vulnerability it reports."""

    target_node_label: str = "AWSInspectorVulnerability"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("vulnerabilityid")},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "HAS_VULNERABILITY"
    properties: InspectorFindingContentToVulnerabilityRelProperties = (
        InspectorFindingContentToVulnerabilityRelProperties()
    )


@dataclass(frozen=True)
class AWSInspectorFindingContentSchema(CartographyNodeSchema):
    """A finding that AWS [Inspector](https://docs.aws.amazon.com/inspector/v2/APIReference/API_Finding.html) reports on one or more resources.

    Holds everything in the finding that does not depend on which resource it was
    reported for. A resource reaches it through its findings node, such as
    `AWSInspectorInstanceFindings`, then its `AWSInspectorFindingSet`.
    `NETWORK_REACHABILITY` contents are labeled `:SecurityIssue`. A
    `PACKAGE_VULNERABILITY` content is not itself labeled [`CVE`](#ontology-cve): the
    `AWSInspectorVulnerability` it links to carries that label, so each CVE is one node.
    """

    label: str = "AWSInspectorFindingContent"
    properties: AWSInspectorFindingContentNodeProperties = (
        AWSInspectorFindingContentNodeProperties()
    )
    extra_node_labels: ExtraNodeLabels = ExtraNodeLabels(
        [RISK, SECURITY_ISSUE.when(type="NETWORK_REACHABILITY")],
    )
    sub_resource_relationship: InspectorFindingContentToAWSAccountRel = (
        InspectorFindingContentToAWSAccountRel()
    )
    other_relationships: OtherRelationships = OtherRelationships(
        [InspectorFindingContentToVulnerabilityRel()],
    )


@dataclass(frozen=True)
class InspectorFindingContentToPackageRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)
    _sub_resource_label: PropertyRef = PropertyRef(
        "_sub_resource_label", set_in_kwargs=True
    )
    _sub_resource_id: PropertyRef = PropertyRef("_sub_resource_id", set_in_kwargs=True)
    # These come from the finding's vulnerablePackages, and are kept on the
    # relationship so each package is one node.
    filepath: PropertyRef = PropertyRef(
        "filePath",
        description="Path of the vulnerable file associated with this relationship.",
    )
    fixedinversion: PropertyRef = PropertyRef(
        "fixedInVersion",
        description="Package version that fixes the vulnerability represented by this relationship.",
    )
    remediation: PropertyRef = PropertyRef(
        "remediation",
        description="Recommended remediation for the finding in this relationship.",
    )
    sourcelambdalayerarn: PropertyRef = PropertyRef(
        "sourceLambdaLayerArn",
        description="ARN of the Lambda layer from which this relationship originated.",
    )


@dataclass(frozen=True)
class InspectorFindingContentToPackageMatchLink(CartographyRelSchema):
    """Links a finding content to the vulnerable packages it reports."""

    target_node_label: str = "AWSInspectorPackage"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("packageid")},
    )
    source_node_label: str = "AWSInspectorFindingContent"
    source_node_matcher: SourceNodeMatcher = make_source_node_matcher(
        {"id": PropertyRef("contentid")},
    )
    properties: InspectorFindingContentToPackageRelProperties = (
        InspectorFindingContentToPackageRelProperties()
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "HAS"


@dataclass(frozen=True)
class AWSInspectorFindingSetNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef("id", description="Hash of the set's `content_ids`.")
    content_ids: PropertyRef = PropertyRef(
        "content_ids",
        description=(
            "Sorted IDs of the `AWSInspectorFindingContent` nodes in the set, one entry "
            "per finding, so a content that two of a resource's findings report is "
            "listed twice. Entry k is the content of slot k."
        ),
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class InspectorFindingSetToAWSAccountRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class InspectorFindingSetToAWSAccountRel(CartographyRelSchema):
    """Scopes each finding set to the AWS account that synced it."""

    target_node_label: str = "AWSAccount"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("AWS_ID", set_in_kwargs=True)},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "RESOURCE"
    properties: InspectorFindingSetToAWSAccountRelProperties = (
        InspectorFindingSetToAWSAccountRelProperties()
    )


@dataclass(frozen=True)
class InspectorFindingSetToContentRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)
    _sub_resource_label: PropertyRef = PropertyRef(
        "_sub_resource_label", set_in_kwargs=True
    )
    _sub_resource_id: PropertyRef = PropertyRef("_sub_resource_id", set_in_kwargs=True)
    slots: PropertyRef = PropertyRef(
        "slots",
        description=(
            "Positions of this content in the set. For a resource on the set, entry k "
            "of each list on its `HAS_FINDING_SET` relationship belongs to slot k."
        ),
    )


@dataclass(frozen=True)
class InspectorFindingSetToContentMatchLink(CartographyRelSchema):
    """Links a finding set to each finding content in it, at the content's slots."""

    target_node_label: str = "AWSInspectorFindingContent"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("contentid")},
    )
    source_node_label: str = "AWSInspectorFindingSet"
    source_node_matcher: SourceNodeMatcher = make_source_node_matcher(
        {"id": PropertyRef("setid")},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "CONTAINS"
    properties: InspectorFindingSetToContentRelProperties = (
        InspectorFindingSetToContentRelProperties()
    )


@dataclass(frozen=True)
class AWSInspectorFindingSetSchema(CartographyNodeSchema):
    """A distinct group of `AWSInspectorFindingContent` nodes that one or more resources report.

    Instances launched from the same AMI, and builds of an image whose layers did not
    change, usually share a set, so a new instance or image links to an existing set
    instead of adding a node per finding.
    """

    label: str = "AWSInspectorFindingSet"
    properties: AWSInspectorFindingSetNodeProperties = (
        AWSInspectorFindingSetNodeProperties()
    )
    sub_resource_relationship: InspectorFindingSetToAWSAccountRel = (
        InspectorFindingSetToAWSAccountRel()
    )


@dataclass(frozen=True)
class InspectorResourceFindingsRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class InspectorResourceFindingsToAWSAccountRel(CartographyRelSchema):
    """Scopes a resource's findings to the AWS account that synced them."""

    target_node_label: str = "AWSAccount"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("AWS_ID", set_in_kwargs=True)},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "RESOURCE"
    properties: InspectorResourceFindingsRelProperties = (
        InspectorResourceFindingsRelProperties()
    )


@dataclass(frozen=True)
class InspectorResourceFindingsToMemberAccountRel(CartographyRelSchema):
    """Links a resource's findings to the AWS account that owns the resource."""

    target_node_label: str = "AWSAccount"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("awsaccount")},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "MEMBER"
    properties: InspectorResourceFindingsRelProperties = (
        InspectorResourceFindingsRelProperties()
    )


@dataclass(frozen=True)
class InspectorResourceFindingsToSetRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)
    finding_arn_prefix: PropertyRef = PropertyRef(
        "finding_arn_prefix",
        description=(
            "ARN of the resource's findings up to the finding ID, such as "
            "`arn:aws:inspector2:<region>:<account>:finding/`. Appending an entry of "
            "`finding_ids` gives that finding's ARN."
        ),
    )
    finding_ids: PropertyRef = PropertyRef(
        "finding_ids",
        description="Inspector finding IDs. Entry k is the finding in slot k of the set.",
    )
    first_observed_at_ms: PropertyRef = PropertyRef(
        "first_observed_at_ms",
        description="When Inspector first observed each finding, in epoch milliseconds.",
    )
    last_observed_at_ms: PropertyRef = PropertyRef(
        "last_observed_at_ms",
        description="When Inspector last observed each finding, in epoch milliseconds.",
    )
    updated_at_ms: PropertyRef = PropertyRef(
        "updated_at_ms",
        description="When Inspector last updated each finding, in epoch milliseconds.",
    )


@dataclass(frozen=True)
class InspectorResourceFindingsToSetRel(CartographyRelSchema):
    """Links a resource's findings to the finding set they share with other resources.

    Holds the resource's own finding IDs and times, so a previous set that cleanup has
    not removed yet still reads with the findings it had.
    """

    target_node_label: str = "AWSInspectorFindingSet"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("finding_set_id")},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "HAS_FINDING_SET"
    properties: InspectorResourceFindingsToSetRelProperties = (
        InspectorResourceFindingsToSetRelProperties()
    )


@dataclass(frozen=True)
class InspectorImageFindingsToSetRelProperties(
    InspectorResourceFindingsToSetRelProperties
):
    source_layer_hashes: PropertyRef = PropertyRef(
        "source_layer_hashes",
        description=(
            "Hashes of the image layers that hold each finding's vulnerable packages, "
            "comma-separated, or an empty string when Inspector reports none."
        ),
    )


@dataclass(frozen=True)
class InspectorImageFindingsToSetRel(InspectorResourceFindingsToSetRel):
    """Links an image's findings to their finding set, with each finding's image layers.

    The layer is specific to the image, so it is kept here rather than on the shared
    `AWSInspectorFindingContent`.
    """

    properties: InspectorImageFindingsToSetRelProperties = (
        InspectorImageFindingsToSetRelProperties()
    )


_FINDING_SET_ID_DESCRIPTION = (
    "ID of the resource's current `AWSInspectorFindingSet`. Match it on the set when "
    "reading `HAS_FINDING_SET`: until cleanup runs, a resource whose findings changed "
    "also keeps its previous set."
)


@dataclass(frozen=True)
class AWSInspectorInstanceFindingsNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef("id", description="ID of the EC2 instance.")
    instanceid: PropertyRef = PropertyRef(
        "instanceid", extra_index=True, description="ID of the EC2 instance."
    )
    awsaccount: PropertyRef = PropertyRef(
        "awsaccount", description="AWS account ID that owns the instance."
    )
    imageid: PropertyRef = PropertyRef(
        "imageid", description="ID of the AMI the instance was launched from."
    )
    finding_set_id: PropertyRef = PropertyRef(
        "finding_set_id", description=_FINDING_SET_ID_DESCRIPTION
    )
    region: PropertyRef = PropertyRef(
        "Region", set_in_kwargs=True, description="AWS Region of the instance."
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class InspectorInstanceFindingsToEC2InstanceRel(CartographyRelSchema):
    """Links an instance's findings to the EC2 instance they affect."""

    target_node_label: str = "AWSEC2Instance"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("instanceid")},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "AFFECTS"
    properties: InspectorResourceFindingsRelProperties = (
        InspectorResourceFindingsRelProperties()
    )


@dataclass(frozen=True)
class AWSInspectorInstanceFindingsSchema(CartographyNodeSchema):
    """The Inspector package vulnerability and network reachability findings of one EC2 instance.

    Exists for every instance Inspector reports findings on, whether or not Cartography
    has synced the instance itself, and links to its `AWSEC2Instance` when that node exists.
    """

    label: str = "AWSInspectorInstanceFindings"
    properties: AWSInspectorInstanceFindingsNodeProperties = (
        AWSInspectorInstanceFindingsNodeProperties()
    )
    sub_resource_relationship: InspectorResourceFindingsToAWSAccountRel = (
        InspectorResourceFindingsToAWSAccountRel()
    )
    other_relationships: OtherRelationships = OtherRelationships(
        [
            InspectorResourceFindingsToMemberAccountRel(),
            InspectorInstanceFindingsToEC2InstanceRel(),
            InspectorResourceFindingsToSetRel(),
        ],
    )


@dataclass(frozen=True)
class AWSInspectorImageFindingsNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef(
        "id",
        description=(
            "Inspector's ID of the image in its repository, such as "
            "`arn:aws:ecr:<region>:<account>:repository/<repository>/sha256:<digest>`."
        ),
    )
    imagedigest: PropertyRef = PropertyRef(
        "imagedigest", extra_index=True, description="Digest of the ECR image."
    )
    repositoryname: PropertyRef = PropertyRef(
        "repositoryname", description="Name of the ECR repository that holds the image."
    )
    repositoryarn: PropertyRef = PropertyRef(
        "repositoryarn", description="ARN of the ECR repository that holds the image."
    )
    awsaccount: PropertyRef = PropertyRef(
        "awsaccount", description="AWS account ID that owns the repository."
    )
    finding_set_id: PropertyRef = PropertyRef(
        "finding_set_id", description=_FINDING_SET_ID_DESCRIPTION
    )
    region: PropertyRef = PropertyRef(
        "Region", set_in_kwargs=True, description="AWS Region of the repository."
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class InspectorImageFindingsToECRImageRel(CartographyRelSchema):
    """Links an image's findings to the ECR image they affect, matched on its digest."""

    target_node_label: str = "AWSECRImage"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("imagedigest")},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "AFFECTS"
    properties: InspectorResourceFindingsRelProperties = (
        InspectorResourceFindingsRelProperties()
    )


@dataclass(frozen=True)
class InspectorImageFindingsToECRRepositoryRel(CartographyRelSchema):
    """Links an image's findings to the ECR repository that holds the image."""

    target_node_label: str = "AWSECRRepository"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("repositoryarn")},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "AFFECTS"
    properties: InspectorResourceFindingsRelProperties = (
        InspectorResourceFindingsRelProperties()
    )


@dataclass(frozen=True)
class AWSInspectorImageFindingsSchema(CartographyNodeSchema):
    """The Inspector package vulnerability findings of one ECR image in one repository.

    Exists for every image Inspector reports findings on, whether or not Cartography has
    synced the image itself, and links to its `AWSECRImage` and `AWSECRRepository` when
    those nodes exist. An image pushed to two repositories has one node per repository.
    """

    label: str = "AWSInspectorImageFindings"
    properties: AWSInspectorImageFindingsNodeProperties = (
        AWSInspectorImageFindingsNodeProperties()
    )
    sub_resource_relationship: InspectorResourceFindingsToAWSAccountRel = (
        InspectorResourceFindingsToAWSAccountRel()
    )
    other_relationships: OtherRelationships = OtherRelationships(
        [
            InspectorResourceFindingsToMemberAccountRel(),
            InspectorImageFindingsToECRImageRel(),
            InspectorImageFindingsToECRRepositoryRel(),
            InspectorImageFindingsToSetRel(),
        ],
    )


@dataclass(frozen=True)
class AWSInspectorFunctionFindingsNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef(
        "id",
        description=(
            "Inspector's ID of the function, its ARN, which can end with a version or "
            "alias."
        ),
    )
    functionarn: PropertyRef = PropertyRef(
        "functionarn",
        extra_index=True,
        description="ARN of the Lambda function without a version or alias.",
    )
    functionname: PropertyRef = PropertyRef(
        "functionname", description="Name of the Lambda function."
    )
    awsaccount: PropertyRef = PropertyRef(
        "awsaccount", description="AWS account ID that owns the function."
    )
    finding_set_id: PropertyRef = PropertyRef(
        "finding_set_id", description=_FINDING_SET_ID_DESCRIPTION
    )
    region: PropertyRef = PropertyRef(
        "Region", set_in_kwargs=True, description="AWS Region of the function."
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class InspectorFunctionFindingsToLambdaRel(CartographyRelSchema):
    """Links a function's findings to the Lambda function they affect."""

    target_node_label: str = "AWSLambda"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("functionarn")},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "AFFECTS"
    properties: InspectorResourceFindingsRelProperties = (
        InspectorResourceFindingsRelProperties()
    )


@dataclass(frozen=True)
class AWSInspectorFunctionFindingsSchema(CartographyNodeSchema):
    """The Inspector package and code vulnerability findings of one Lambda function.

    Exists for every function Inspector reports findings on, whether or not Cartography
    has synced the function itself, and links to its `AWSLambda` when that node exists.
    """

    label: str = "AWSInspectorFunctionFindings"
    properties: AWSInspectorFunctionFindingsNodeProperties = (
        AWSInspectorFunctionFindingsNodeProperties()
    )
    sub_resource_relationship: InspectorResourceFindingsToAWSAccountRel = (
        InspectorResourceFindingsToAWSAccountRel()
    )
    other_relationships: OtherRelationships = OtherRelationships(
        [
            InspectorResourceFindingsToMemberAccountRel(),
            InspectorFunctionFindingsToLambdaRel(),
            InspectorResourceFindingsToSetRel(),
        ],
    )


@dataclass(frozen=True)
class AWSInspectorResourceFindingsNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef("id", description="Inspector's ID of the resource.")
    resourcetype: PropertyRef = PropertyRef(
        "resourcetype",
        extra_index=True,
        description="Inspector's type of the resource, such as `CODE_REPOSITORY`.",
    )
    ecrrepositoryarn: PropertyRef = PropertyRef(
        "ecrrepositoryarn",
        description="ARN of the ECR repository. `AWS_ECR_REPOSITORY` resources only.",
    )
    awsaccount: PropertyRef = PropertyRef(
        "awsaccount", description="AWS account ID that owns the resource."
    )
    finding_set_id: PropertyRef = PropertyRef(
        "finding_set_id", description=_FINDING_SET_ID_DESCRIPTION
    )
    region: PropertyRef = PropertyRef(
        "Region", set_in_kwargs=True, description="AWS Region of the resource."
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class InspectorResourceFindingsToECRRepositoryRel(CartographyRelSchema):
    """Links an ECR repository's findings to the repository."""

    target_node_label: str = "AWSECRRepository"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("ecrrepositoryarn")},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "AFFECTS"
    properties: InspectorResourceFindingsRelProperties = (
        InspectorResourceFindingsRelProperties()
    )


@dataclass(frozen=True)
class AWSInspectorResourceFindingsSchema(CartographyNodeSchema):
    """The Inspector findings of one resource that is not an EC2 instance, ECR image, or Lambda function.

    Covers ECR repositories, code repositories, and resource types Inspector adds later.
    """

    label: str = "AWSInspectorResourceFindings"
    properties: AWSInspectorResourceFindingsNodeProperties = (
        AWSInspectorResourceFindingsNodeProperties()
    )
    sub_resource_relationship: InspectorResourceFindingsToAWSAccountRel = (
        InspectorResourceFindingsToAWSAccountRel()
    )
    other_relationships: OtherRelationships = OtherRelationships(
        [
            InspectorResourceFindingsToMemberAccountRel(),
            InspectorResourceFindingsToECRRepositoryRel(),
            InspectorResourceFindingsToSetRel(),
        ],
    )
