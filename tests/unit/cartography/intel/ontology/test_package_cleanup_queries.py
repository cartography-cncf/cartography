from cartography.graph.cleanupbuilder import build_cleanup_queries
from cartography.models.ontology.package import PackageSchema
from cartography.models.ontology.package_version import PackageVersionSchema


def test_package_version_cleanup_queries_cover_derived_relationships():
    queries = build_cleanup_queries(PackageVersionSchema())

    expected_rel_clauses = [
        "MATCH (n)-[r:DETECTED_AS]->(:TrivyPackage)",
        "MATCH (n)-[r:DETECTED_AS]->(:SyftPackage)",
        "MATCH (n)-[r:DEPLOYED]->(:Image)",
        "MATCH (n)-[r:SHOULD_UPDATE_TO]->(:TrivyFix)",
        "MATCH (n)-[r:DEPENDS_ON]->(:PackageVersion)",
        "MATCH (n)<-[r:AFFECTS]-(:TrivyImageFinding)",
        "MATCH (n)-[r:DETECTED_AS]->(:HarborPackage)",
        "MATCH (n)-[r:SHOULD_UPDATE_TO]->(:HarborFix)",
        "MATCH (n)<-[r:AFFECTS]-(:HarborImageFinding)",
    ]

    for clause in expected_rel_clauses:
        assert any(
            clause in query for query in queries
        ), f"Missing cleanup query for package version relationship clause: {clause}"


def test_package_cleanup_queries_cover_has_version():
    queries = build_cleanup_queries(PackageSchema())

    clause = "MATCH (n)-[r:HAS_VERSION]->(:PackageVersion)"
    assert any(
        clause in query for query in queries
    ), f"Missing cleanup query for package relationship clause: {clause}"
