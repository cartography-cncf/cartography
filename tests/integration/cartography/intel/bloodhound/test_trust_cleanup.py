"""Direct trust edges have one standard MatchLink cleanup owner."""

import pytest

from cartography.intel.bloodhound import sync
from cartography.intel.common.object_store import LocalReportReader
from tests.data.bloodhound import collection as fixture


def _sync(session, path, data, tag, methods=fixture.ALL_METHODS):
    archive = fixture.write_zip(path, data, methods=methods)
    sync(session, LocalReportReader(str(archive)), tag)


def _settings(session, kind):
    return {
        (row["source"], row["target"]): {
            key: value for key, value in row["settings"].items() if key != "lastupdated"
        }
        for row in session.run(
            f"MATCH (a:ADDomain)-[r:{kind}]->(b:ADDomain) "
            "RETURN a.id AS source, b.id AS target, properties(r) AS settings"
        )
    }


@pytest.mark.parametrize("direction", ["Outbound", "Bidirectional"])
@pytest.mark.parametrize("trust_type", ["Forest", "ParentChild"])
@pytest.mark.parametrize(
    "reverse", [False, True], ids=["outbound-first", "inbound-first"]
)
@pytest.mark.parametrize(
    "withdraw_outbound", [False, True], ids=["withdraw-inbound", "withdraw-outbound"]
)
def test_trusting_domain_owns_edge_cleanup_and_inbound_fields_refresh(
    neo4j_session, tmp_path, trust_type, reverse, withdraw_outbound, direction
):
    # Arrange
    neo4j_session.run("MATCH (n) DETACH DELETE n").consume()
    outbound, inbound = fixture.trust_collections(trust_type, direction)
    collections = [outbound, inbound]
    if reverse:
        collections.reverse()
    for index, data in enumerate(collections):
        _sync(neo4j_session, tmp_path / f"initial{index}.zip", data, index + 1)
    withdrawn, remaining = (
        (outbound, inbound) if withdraw_outbound else (inbound, outbound)
    )
    withdrawn["domains"][0]["Trusts"] = []
    kind = "CROSS_FOREST_TRUST" if trust_type == "Forest" else "SAME_FOREST_TRUST"
    endpoints = (fixture.DOMAIN_SID, fixture.PARTNER_SID)

    # Act
    _sync(neo4j_session, tmp_path / "withdrawn.zip", withdrawn, 3)

    # Assert
    settings = _settings(neo4j_session, kind)
    if direction == "Outbound" and withdraw_outbound:
        assert settings == {}
    else:
        source, target = endpoints[::-1] if withdraw_outbound else endpoints
        assert settings.keys() == {(source, target)}
        edge = settings[source, target]
        record = remaining["domains"][0]["Trusts"][0]
        assert edge["_sub_resource_id"] == source
        assert edge["trust_type"] == trust_type
        assert edge["transitive"] is True
        assert edge["sid_filtering_enabled"] is record["SidFilteringEnabled"]
        assert edge["spoof_sid_history_blocked"] is record["SidFilteringEnabled"]
        assert edge["trust_attributes_outbound"] == record["TrustAttributes"]
        assert "tgt_delegation" not in edge
        assert "trust_attributes_inbound" not in edge

    # Arrange: the remaining side did not collect Trusts on its next run.
    remaining["domains"][0]["Trusts"] = []
    without_trusts = fixture.ALL_METHODS & ~32

    # Act
    _sync(neo4j_session, tmp_path / "not-collected.zip", remaining, 4, without_trusts)

    # Assert
    assert _settings(neo4j_session, kind) == settings

    # Act: a subsequent complete trust collection withdraws the remaining side.
    _sync(neo4j_session, tmp_path / "last-withdrawn.zip", remaining, 5)

    # Assert
    assert _settings(neo4j_session, kind) == {}


def test_refresh_keeps_other_domains_trust_edges(neo4j_session, tmp_path):
    # Arrange
    neo4j_session.run("MATCH (n) DETACH DELETE n").consume()
    outbound, inbound = fixture.trust_collections()
    for index, data in enumerate((outbound, inbound)):
        _sync(neo4j_session, tmp_path / f"initial{index}.zip", data, index + 1)
    before = _settings(neo4j_session, "CROSS_FOREST_TRUST")
    edge = before[fixture.DOMAIN_SID, fixture.PARTNER_SID]
    assert "initial0.zip!" in edge["source_uri"]
    assert edge["tgt_delegation"] is True
    unrelated = {
        "domains": [
            {
                "ObjectIdentifier": "S-1-5-21-300-301-302",
                "Properties": {
                    "name": "OTHER.TEST",
                    "domainsid": "S-1-5-21-300-301-302",
                },
                "Trusts": [],
            }
        ],
        "users": [],
        "groups": [],
        "computers": [],
    }

    # Act
    _sync(neo4j_session, tmp_path / "unrelated.zip", unrelated, 3)

    # Assert
    assert _settings(neo4j_session, "CROSS_FOREST_TRUST") == before
    assert {
        row["owner"]
        for row in neo4j_session.run(
            "MATCH (:ADDomain)-[r:CROSS_FOREST_TRUST]->(:ADDomain) "
            "RETURN r._sub_resource_id AS owner"
        )
    } == {fixture.DOMAIN_SID}


def test_inbound_only_edge_expires_with_its_reporting_domain(neo4j_session, tmp_path):
    # Arrange: no outbound snapshot has claimed this edge yet.
    neo4j_session.run("MATCH (n) DETACH DELETE n").consume()
    _, inbound = fixture.trust_collections()
    _sync(neo4j_session, tmp_path / "initial.zip", inbound, 1)
    edge = _settings(neo4j_session, "CROSS_FOREST_TRUST")
    assert edge[fixture.DOMAIN_SID, fixture.PARTNER_SID]["tgt_delegation"] is True
    assert (
        edge[fixture.DOMAIN_SID, fixture.PARTNER_SID]["_sub_resource_id"]
        == fixture.PARTNER_SID
    )
    inbound["domains"][0]["Trusts"] = []

    # Act
    _sync(neo4j_session, tmp_path / "withdrawn.zip", inbound, 2)

    # Assert
    assert _settings(neo4j_session, "CROSS_FOREST_TRUST") == {}


@pytest.mark.parametrize("combined", [False, True])
def test_inbound_data_cannot_override_current_outbound_absence(
    neo4j_session, tmp_path, combined
):
    # Arrange
    neo4j_session.run("MATCH (n) DETACH DELETE n").consume()
    outbound, inbound = fixture.trust_collections()
    outbound["domains"][0]["Trusts"] = []

    # Act
    if combined:
        data = {kind: outbound[kind] + inbound[kind] for kind in outbound}
        _sync(neo4j_session, tmp_path / "combined.zip", data, 1)
    else:
        _sync(neo4j_session, tmp_path / "inbound.zip", inbound, 1)
        _sync(neo4j_session, tmp_path / "outbound.zip", outbound, 2)

    # Assert
    assert _settings(neo4j_session, "CROSS_FOREST_TRUST") == {}
