import cartography.models
from cartography.analysis.ontology.analysis import CVE_FINDING_SOURCES
from cartography.graph.analysis import AddRelationship
from cartography.models.core.relationships import LinkDirection
from cartography.models.introspection import iter_analysis_jobs
from cartography.models.ontology.constraints import ONTOLOGY_REL_CONSTRAINTS
from tests.utils import is_node_schema
from tests.utils import load_models
from tests.utils import node_schema_labels

CVE_ASSET_LABELS = frozenset(
    constraint.dst
    for constraint in ONTOLOGY_REL_CONSTRAINTS
    if constraint.src == "CVE" and constraint.label == "AFFECTS"
)


def _outward_rels_by_finding() -> dict[str, list]:
    """Map each node label to the outward relationships its schemas declare."""
    rels: dict[str, list] = {}
    for _module_name, element in load_models(cartography.models):
        if is_node_schema(element) and isinstance(getattr(element, "label", None), str):
            schema = element()
            declared = (
                schema.other_relationships.rels if schema.other_relationships else []
            )
            rels.setdefault(schema.label, []).extend(
                rel for rel in declared if rel.direction == LinkDirection.OUTWARD
            )
    return rels


def _labels_by_node() -> dict[str, set[str]]:
    labels: dict[str, set[str]] = {}
    for _module_name, element in load_models(cartography.models):
        primary = getattr(element, "label", None)
        if is_node_schema(element) and isinstance(primary, str):
            labels.setdefault(primary, set()).update(node_schema_labels(element))
    return labels


def _assets_affected_by_finding() -> dict[str, set[str]]:
    """Map each node label to the CVE asset labels that it AFFECTS.

    Covers edges declared on node schemas and edges that analysis jobs derive, such
    as SentinelOne findings that reach a Device through the agent that observed it.
    """
    labels = _labels_by_node()
    assets: dict[str, set[str]] = {}
    for finding, rels in _outward_rels_by_finding().items():
        for rel in rels:
            if rel.rel_label == "AFFECTS":
                target_labels = labels.get(
                    rel.target_node_label, {rel.target_node_label}
                )
                assets.setdefault(finding, set()).update(
                    target_labels & CVE_ASSET_LABELS
                )
    for definition in iter_analysis_jobs():
        for statement in definition.job.statements:
            for effect in statement.effects or ():
                if (
                    isinstance(effect, AddRelationship)
                    and effect.rel == "AFFECTS"
                    and effect.source_label
                    and effect.target_label in CVE_ASSET_LABELS
                ):
                    assets.setdefault(effect.source_label, set()).add(
                        effect.target_label
                    )
    return assets


def test_every_asset_a_cve_finding_affects_is_linked_to_the_cve():
    # When a scanner moves :CVE from its finding onto a per-vulnerability node, the
    # finding keeps the asset. Without a CVE_FINDING_SOURCES entry the scanner's
    # (:CVE)-[:AFFECTS]->(asset) edge disappears, and every reader of it loses that
    # scanner's CVEs.
    labels = _labels_by_node()
    assets = _assets_affected_by_finding()
    covered = {
        (source.vulnerability_label, source.finding_label, asset)
        for source in CVE_FINDING_SOURCES
        for asset in source.asset_labels
    }
    uncovered = {
        (rel.target_node_label, finding, asset)
        for finding, rels in _outward_rels_by_finding().items()
        for rel in rels
        if rel.rel_label == "HAS_VULNERABILITY"
        and "CVE" in labels.get(rel.target_node_label, set())
        for asset in assets.get(finding, set())
    } - covered

    assert uncovered == set()


def test_every_cve_finding_source_names_a_vulnerability_link_that_exists():
    rels = _outward_rels_by_finding()
    links = {
        (rel.target_node_label, finding)
        for finding, finding_rels in rels.items()
        for rel in finding_rels
        if rel.rel_label == "HAS_VULNERABILITY"
    }

    assert {
        (source.vulnerability_label, source.finding_label)
        for source in CVE_FINDING_SOURCES
    } <= links
