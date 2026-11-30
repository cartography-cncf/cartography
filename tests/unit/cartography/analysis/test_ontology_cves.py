import cartography.models
from cartography.analysis.ontology.analysis import CVE_FINDING_SOURCES
from cartography.models.core.relationships import LinkDirection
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


def test_every_asset_a_cve_finding_affects_is_linked_to_the_cve():
    # When a scanner moves :CVE from its finding onto a per-vulnerability node, the
    # finding keeps the asset. Without a CVE_FINDING_SOURCES entry the scanner's
    # (:CVE)-[:AFFECTS]->(asset) edge disappears, and every reader of it loses that
    # scanner's CVEs.
    labels = _labels_by_node()
    covered = {
        (source.vulnerability_label, source.finding_label, asset)
        for source in CVE_FINDING_SOURCES
        for asset in source.asset_labels
    }
    uncovered = set()
    for finding, rels in _outward_rels_by_finding().items():
        vulnerabilities = [
            rel.target_node_label
            for rel in rels
            if rel.rel_label == "HAS_VULNERABILITY"
            and "CVE" in labels.get(rel.target_node_label, set())
        ]
        for rel in rels:
            if rel.rel_label != "AFFECTS":
                continue
            target_labels = labels.get(rel.target_node_label, {rel.target_node_label})
            for asset in target_labels & CVE_ASSET_LABELS:
                for vulnerability in vulnerabilities:
                    if (vulnerability, finding, asset) not in covered:
                        uncovered.add((vulnerability, finding, asset))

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
