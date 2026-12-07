from cartography.graph.analysis import AddRelationship
from cartography.graph.analysis import AnalysisJob
from cartography.graph.analysis import AnalysisStatement
from cartography.graph.analysisbuilder import to_graph_job

FINDINGS_PER_PAIR = 200
UPDATE_TAG = 1

VULNERABILITY_AFFECTS_ASSET = AnalysisJob(
    name="Vulnerability affects asset",
    short_name="batched_vulnerability_affects_asset",
    statements=(
        AnalysisStatement(
            match=(
                "MATCH (v:BatchedVulnerability)<-[:HAS_VULNERABILITY]-"
                "(:BatchedFinding)-[:AFFECTS]->(a:BatchedAsset)"
            ),
            effects=(
                AddRelationship(
                    "v",
                    "AFFECTS",
                    "a",
                    source_label="BatchedVulnerability",
                    target_label="BatchedAsset",
                ),
            ),
            batched_transactions=True,
            iterationsize=1,
        ),
    ),
)


def test_batched_run_writes_each_pair_once_however_many_paths_reach_it(
    neo4j_session,
):
    # Arrange: three pairs, each reached through more findings than one run scans.
    neo4j_session.run(
        "MATCH (n) WHERE n:BatchedVulnerability OR n:BatchedFinding OR n:BatchedAsset "
        "DETACH DELETE n"
    )
    neo4j_session.run(
        """
        UNWIND range(1, 3) AS pair
        CREATE (v:BatchedVulnerability {id: pair})
        CREATE (a:BatchedAsset {id: pair})
        WITH v, a
        UNWIND range(1, $findings) AS i
        CREATE (v)<-[:HAS_VULNERABILITY]-(:BatchedFinding)-[:AFFECTS]->(a)
        """,
        findings=FINDINGS_PER_PAIR,
    )
    statement = to_graph_job(VULNERABILITY_AFFECTS_ASSET).statements[0]

    # Act: one run of the batched loop.
    summary = neo4j_session.run(
        statement.query, {**statement.parameters, "UPDATE_TAG": UPDATE_TAG}
    ).consume()

    # Assert: the run covers every pair, setting firstseen and lastupdated once each.
    assert summary.counters.relationships_created == 3
    assert summary.counters.properties_set == 6
