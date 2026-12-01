import pytest

from cartography.analysis.ontology.analysis import CVE_AFFECTS_LINKING_JOBS
from cartography.analysis.ontology.analysis import CVE_FINDING_SOURCES
from cartography.util import run_typed_analysis_job
from tests.integration.util import check_rels

TEST_UPDATE_TAG = 123456789

SWEET_SOURCE, SWEET_JOB = next(
    (source, job)
    for source, job in zip(CVE_FINDING_SOURCES, CVE_AFFECTS_LINKING_JOBS)
    if source.vulnerability_label == "SweetVulnerability"
)


def _clear(neo4j_session):
    neo4j_session.run("MATCH (n) DETACH DELETE n")


def _add_finding(
    neo4j_session, vulnerability_labels, finding_label, asset_label, suffix
):
    neo4j_session.run(
        f"""
        MERGE (v:{vulnerability_labels} {{id: 'vulnerability-{suffix}'}})
        MERGE (f:{finding_label} {{id: 'finding-{suffix}'}})
        MERGE (a:{asset_label} {{id: 'asset-{suffix}'}})
        MERGE (v)<-[:HAS_VULNERABILITY]-(f)-[:AFFECTS]->(a)
        """,
    )


@pytest.mark.parametrize(
    ("source", "job", "asset_label"),
    [
        pytest.param(
            source,
            job,
            asset_label,
            id=f"{source.vulnerability_label}-{asset_label}",
        )
        for source, job in zip(CVE_FINDING_SOURCES, CVE_AFFECTS_LINKING_JOBS)
        for asset_label in source.asset_labels
    ],
)
def test_cve_affects_the_asset_its_finding_affects(
    neo4j_session,
    source,
    job,
    asset_label,
):
    # Arrange
    _clear(neo4j_session)
    _add_finding(
        neo4j_session,
        f"CVE:{source.vulnerability_label}",
        source.finding_label,
        asset_label,
        "1",
    )

    # Act
    run_typed_analysis_job(job, neo4j_session, {"UPDATE_TAG": TEST_UPDATE_TAG})

    # Assert
    assert check_rels(
        neo4j_session,
        source.vulnerability_label,
        "id",
        asset_label,
        "id",
        "AFFECTS",
    ) == {("vulnerability-1", "asset-1")}


def test_vulnerability_without_a_cve_is_not_linked(neo4j_session):
    # Arrange
    _clear(neo4j_session)
    _add_finding(
        neo4j_session, "SweetVulnerability", "SweetFindingContent", "Image", "1"
    )

    # Act
    run_typed_analysis_job(SWEET_JOB, neo4j_session, {"UPDATE_TAG": TEST_UPDATE_TAG})

    # Assert
    assert (
        check_rels(
            neo4j_session,
            "SweetVulnerability",
            "id",
            "Image",
            "id",
            "AFFECTS",
        )
        == set()
    )


def test_link_is_removed_once_no_finding_affects_the_asset(neo4j_session):
    # Arrange
    _clear(neo4j_session)
    _add_finding(
        neo4j_session,
        "CVE:SweetVulnerability",
        "SweetFindingContent",
        "Image",
        "1",
    )
    run_typed_analysis_job(SWEET_JOB, neo4j_session, {"UPDATE_TAG": TEST_UPDATE_TAG})
    neo4j_session.run("MATCH (:SweetFindingContent)-[r:AFFECTS]->(:Image) DELETE r")

    # Act
    run_typed_analysis_job(
        SWEET_JOB,
        neo4j_session,
        {"UPDATE_TAG": TEST_UPDATE_TAG + 1},
    )

    # Assert
    assert (
        check_rels(
            neo4j_session,
            "SweetVulnerability",
            "id",
            "Image",
            "id",
            "AFFECTS",
        )
        == set()
    )
