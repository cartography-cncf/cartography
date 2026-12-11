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


INSPECTOR_SOURCE, INSPECTOR_JOB = next(
    (source, job)
    for source, job in zip(CVE_FINDING_SOURCES, CVE_AFFECTS_LINKING_JOBS)
    if source.vulnerability_label == "AWSInspectorVulnerability"
)


def _add_finding(
    neo4j_session,
    vulnerability_labels,
    finding_label,
    asset_label,
    suffix,
    holder_path="",
):
    # A finding shared through sets reaches the asset through its set's holder, which
    # names that set as its current one.
    neo4j_session.run(
        f"""
        CREATE (v:{vulnerability_labels} {{id: 'vulnerability-{suffix}'}})
               <-[:HAS_VULNERABILITY]-(f:{finding_label} {{id: 'finding-{suffix}'}})
               {holder_path}-[:AFFECTS]->(a:{asset_label} {{id: 'asset-{suffix}'}})
        """
        + (
            f"SET finding_set.id = 'set-{suffix}', "
            f"holder.finding_set_id = 'set-{suffix}'"
            if holder_path
            else ""
        ),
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
        source.holder_path,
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


def test_inspector_cve_affects_only_the_assets_whose_current_set_reports_it(
    neo4j_session,
):
    # Arrange: an instance whose findings moved to a new set that no longer reports
    # the vulnerability, before cleanup removed its previous set.
    _clear(neo4j_session)
    _add_finding(
        neo4j_session,
        "CVE:AWSInspectorVulnerability",
        INSPECTOR_SOURCE.finding_label,
        "ComputeInstance",
        "1",
        INSPECTOR_SOURCE.holder_path,
    )
    neo4j_session.run(
        "MATCH (holder {finding_set_id: 'set-1'}) SET holder.finding_set_id = 'set-2'"
    )

    # Act
    run_typed_analysis_job(
        INSPECTOR_JOB, neo4j_session, {"UPDATE_TAG": TEST_UPDATE_TAG}
    )

    # Assert
    assert (
        check_rels(
            neo4j_session,
            "AWSInspectorVulnerability",
            "id",
            "ComputeInstance",
            "id",
            "AFFECTS",
        )
        == set()
    )
