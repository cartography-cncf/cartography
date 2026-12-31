from dataclasses import dataclass

from cartography.models.bloodhound.common import AD_OBJECT
from cartography.models.bloodhound.common import ADObjectNodeProperties
from cartography.models.core.common import PropertyRef
from cartography.models.core.nodes import CartographyNodeSchema
from cartography.models.core.nodes import ExtraNodeLabels
from cartography.models.ontology.labels import TENANT


@dataclass(frozen=True)
class ADDomainNodeProperties(ADObjectNodeProperties):
    functionallevel: PropertyRef = PropertyRef(
        "functionallevel",
        description="Domain functional level, such as `2016`.",
    )
    forest_root_id: PropertyRef = PropertyRef(
        "forest_root_id",
        description="SID of the forest root domain.",
    )
    collected: PropertyRef = PropertyRef(
        "collected",
        description=(
            "True when the domain itself was in the imported output. False for a "
            "placeholder created only because an imported domain trusts it."
        ),
    )


@dataclass(frozen=True)
class ADDomainSchema(CartographyNodeSchema):
    """An Active Directory domain, keyed by domain SID.

    The domain is the tenant for every AD object imported from it. A domain that
    appears only as the target of a trust is kept as a placeholder with
    `collected` set to false.

    Every AD object is keyed by its stable directory identifier, so later imports,
    and other sources of AD data, update the same nodes:

    | Node | BloodHound kind | Identifier | Ontology |
    |---|---|---|---|
    | `ADDomain` | `Domain` | Domain SID | `Tenant` |
    | `ADUser` | `User` | SID | `UserAccount` |
    | `ADGroup` | `Group` | SID | `UserGroup` |
    | `ADComputer` | `Computer` | SID | Linked to a canonical `Device` by host name when the ontology module runs |
    | `ADOU` | `OU` | GUID | |
    | `ADGPO` | `GPO` | GUID | |
    | `ADContainer` | `Container` | GUID | |

    Every node also carries the `ADObject` label, the counterpart of BloodHound's
    `Base`, and an `objectid` property equal to `id`. `ADDomain` is the tenant:
    each object hangs off its domain through a `RESOURCE` relationship. Built-in
    principals keep the domain-prefixed identifiers SharpHound emits, such as
    `EXAMPLE.LOCAL-S-1-5-32-544` for the domain's Administrators group.

    Object properties holding times, such as `whencreated` and
    `lastlogontimestamp`, are stored as UTC datetimes; SharpHound's "never" values
    are left empty.

    `MEMBER_OF` includes primary group membership: `is_primary_group` is `true`
    for a user's or computer's primary group and `false` for a group's member-list
    entries. Trust relationships run from
    the trusting domain to the trusted domain, as in BloodHound CE:
    `SAME_FOREST_TRUST` for `ParentChild`, `TreeRoot` and `CrossLink` trusts and
    `CROSS_FOREST_TRUST` for every other trust type. A domain that only appears as
    a trust target is kept as a placeholder `ADDomain` with `collected` set to
    `false` until its own data is imported.

    Trust settings belong to the domain that reported them. On `A -> B` (A trusts
    B), `sid_filtering_enabled` and `spoof_sid_history_blocked` both record A's
    SID filtering (the AD and BloodHound names for the same value), and
    `trust_attributes_outbound` records A's AD trust attributes. `tgt_delegation`
    and `trust_attributes_inbound` come from B's record. Both records report
    `trust_type` and `transitive`. Importing either domain preserves the other
    side's settings, regardless of import order.

    Once A collects Trusts, A is the sub-resource for cleanup of A's outgoing
    edges. Until then, an inbound-only record from B uses B as the sub-resource.
    """

    label: str = "ADDomain"
    extra_node_labels: ExtraNodeLabels = ExtraNodeLabels([TENANT, AD_OBJECT])
    properties: ADDomainNodeProperties = ADDomainNodeProperties()
