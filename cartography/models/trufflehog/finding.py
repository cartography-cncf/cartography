from dataclasses import dataclass

from cartography.models.core.common import PropertyRef
from cartography.models.core.nodes import CartographyNodeProperties
from cartography.models.core.nodes import CartographyNodeSchema
from cartography.models.core.nodes import ExtraNodeLabels
from cartography.models.core.relationships import CartographyRelProperties
from cartography.models.core.relationships import CartographyRelSchema
from cartography.models.core.relationships import LinkDirection
from cartography.models.core.relationships import make_target_node_matcher
from cartography.models.core.relationships import OtherRelationships
from cartography.models.core.relationships import TargetNodeMatcher
from cartography.models.ontology.labels import SECURITY_ISSUE


@dataclass(frozen=True)
class TruffleHogFindingNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef(
        "id",
        description=(
            "Synthetic finding identifier. TruffleHog does not emit a stable "
            "finding ID, so this is a hash of the image digest, layer, file, "
            "detector, decoder, redacted identifier, and the finding's position "
            "among results that share all of those. No secret value is part of it."
        ),
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)
    title: PropertyRef = PropertyRef(
        "title",
        description="Short title naming the kind of credential, such as `AWS credential`.",
    )
    detector_name: PropertyRef = PropertyRef(
        "detector_name",
        extra_index=True,
        description="Name of the TruffleHog detector that matched, such as `AWS` or `Github`.",
    )
    detector_type: PropertyRef = PropertyRef(
        "detector_type",
        description="Numeric TruffleHog detector type.",
    )
    detector_description: PropertyRef = PropertyRef(
        "detector_description",
        description="TruffleHog's description of the service the credential belongs to.",
    )
    decoder_name: PropertyRef = PropertyRef(
        "decoder_name",
        description=(
            "Decoder that exposed the secret, such as `PLAIN` or `BASE64`. A "
            "value other than `PLAIN` means the secret was encoded in the file."
        ),
    )
    verified: PropertyRef = PropertyRef(
        "verified",
        extra_index=True,
        description=(
            "Whether TruffleHog confirmed with the provider that the credential "
            "works. `false` when verification was off, the provider rejected the "
            "credential, or verification failed with an error."
        ),
    )
    verification_error: PropertyRef = PropertyRef(
        "verification_error",
        description=(
            "Error TruffleHog hit while verifying the credential. When set, "
            "TruffleHog could not tell whether the credential works."
        ),
    )
    redacted: PropertyRef = PropertyRef(
        "redacted",
        description=(
            "Display-safe identifier TruffleHog reports for the secret, such as "
            "an AWS access key ID or a URI with its password masked. Empty for "
            "detectors that have no safe identifier. Raw secret values are never "
            "stored."
        ),
    )
    file_path: PropertyRef = PropertyRef(
        "file_path",
        description=(
            "Path of the file inside the image layer that contains the secret. "
            "Secrets found in the image build history use a synthetic path such "
            "as `image-metadata:history:3:created-by`."
        ),
    )
    layer_digest: PropertyRef = PropertyRef(
        "layer_digest",
        description=(
            "Digest of the image layer that contains the secret. The secret "
            "stays in the image even when a later layer deletes the file."
        ),
    )
    image_digest: PropertyRef = PropertyRef(
        "image_digest",
        extra_index=True,
        description="Manifest digest of the scanned image.",
    )
    image: PropertyRef = PropertyRef(
        "image",
        description="Repository of the scanned image, as TruffleHog reported it.",
    )
    aws_access_key_id: PropertyRef = PropertyRef(
        "aws_access_key_id",
        extra_index=True,
        description="AWS access key ID of the exposed credential. Set only for AWS findings.",
    )
    account: PropertyRef = PropertyRef(
        "account",
        description=(
            "Provider account the credential belongs to, when TruffleHog can "
            "tell. For AWS this is the account ID decoded from the access key ID."
        ),
    )
    arn: PropertyRef = PropertyRef(
        "arn",
        description="ARN of the principal the credential authenticates as. Set only after successful AWS verification.",
    )
    resource_type: PropertyRef = PropertyRef(
        "resource_type",
        description="Kind of credential TruffleHog matched, such as `Access key`.",
    )
    is_canary: PropertyRef = PropertyRef(
        "is_canary",
        description="Whether TruffleHog recognized the credential as a known canary token.",
    )
    rotation_guide: PropertyRef = PropertyRef(
        "rotation_guide",
        description="Link to instructions for rotating this kind of credential.",
    )


@dataclass(frozen=True)
class TruffleHogFindingToImageRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
# (:TruffleHogFinding)-[:AFFECTS]->(:Image)
class TruffleHogFindingToImageRel(CartographyRelSchema):
    """Links a TruffleHog finding to the ontology image it was found in."""

    target_node_label: str = "Image"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"_ont_digest": PropertyRef("image_digest")},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "AFFECTS"
    properties: TruffleHogFindingToImageRelProperties = (
        TruffleHogFindingToImageRelProperties()
    )


@dataclass(frozen=True)
class TruffleHogFindingToAccessKeyRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
# (:TruffleHogFinding)-[:AFFECTS]->(:AWSAccountAccessKey)
class TruffleHogFindingToAccessKeyRel(CartographyRelSchema):
    """
    Links an AWS finding to the IAM access key it leaks, which is the asset the
    finding affects.

    The match uses the access key ID alone, so it holds whether or not
    TruffleHog verified the key, and it resolves only when the AWS module has
    ingested the account that owns the key.
    """

    target_node_label: str = "AWSAccountAccessKey"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"accesskeyid": PropertyRef("aws_access_key_id")},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "AFFECTS"
    properties: TruffleHogFindingToAccessKeyRelProperties = (
        TruffleHogFindingToAccessKeyRelProperties()
    )


@dataclass(frozen=True)
class TruffleHogFindingSchema(CartographyNodeSchema):
    """
    A secret that TruffleHog found in a container image.

    One finding exists per image, layer, file, and secret, so the same
    credential baked into several images yields one finding per image.
    TruffleHog reports are ingested from files rather than by running the
    binary, so there is no tenant-like node to scope cleanup to. Stale findings
    are removed across the graph, and only when every report was read, so a run
    must include a report for each image whose findings should stay.
    """

    label: str = "TruffleHogFinding"
    scoped_cleanup: bool = False
    extra_node_labels: ExtraNodeLabels = ExtraNodeLabels([SECURITY_ISSUE])
    properties: TruffleHogFindingNodeProperties = TruffleHogFindingNodeProperties()
    other_relationships: OtherRelationships = OtherRelationships(
        [
            TruffleHogFindingToImageRel(),
            TruffleHogFindingToAccessKeyRel(),
        ],
    )
