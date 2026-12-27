from cartography.client.core.tx import read_list_of_dicts_tx
from cartography.rules.data.rules.subimage_coverage import (
    subimage_module_not_configured,
)


def test_reports_a_vendor_with_several_apps_once_per_source(neo4j_session) -> None:
    neo4j_session.run("MATCH (n) DETACH DELETE n")
    neo4j_session.run(
        """
        CREATE (:SubImageModule {id: 'workos', is_configured: false})
        CREATE (:SubImageModule {id: 'slack', is_configured: true})
        CREATE (:ThirdPartyApp {id: 'client-1', _ont_name: 'WorkOS', _ont_source: 'googleworkspace'})
        CREATE (:ThirdPartyApp {id: 'client-2', _ont_name: 'WorkOS', _ont_source: 'googleworkspace'})
        CREATE (:ThirdPartyApp {id: 'client-3', _ont_name: 'WorkOS', _ont_source: 'okta'})
        CREATE (:ThirdPartyApp {id: 'client-4', _ont_name: 'Slack', _ont_source: 'okta'})
        """
    )

    findings = neo4j_session.execute_read(
        read_list_of_dicts_tx,
        subimage_module_not_configured.facts[0].cypher_query,
    )

    assert [(f["module_id"], f["app_name"], f["app_source"]) for f in findings] == [
        ("workos", "WorkOS", "googleworkspace"),
        ("workos", "WorkOS", "okta"),
    ]
