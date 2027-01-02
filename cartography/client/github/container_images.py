from typing import Any

import neo4j

from cartography.client.core.tx import read_list_of_dicts_tx
from cartography.util import timeit


@timeit
def get_ghcr_enriched_attestations(
    neo4j_session: neo4j.Session,
    org_url: str,
) -> list[dict[str, Any]]:
    """
    Return the stored attestations of every GHCR image that already holds the source
    of one of its attestations, in the shape GitHubContainerImageAttestationSchema loads.

    The image has to hold its attestation's source, not just any source: an OCI label
    sets source_uri first, and the higher-priority attestation must still be read.

    If an image's source_uri isn't a plain repository URL, such as
    "git+https://github.com/acme/api.git" instead of "https://github.com/acme/api",
    it matches no repository. This query leaves that image out, so the sync reads
    its attestations again and stores the normalized URL.

    :param neo4j_session: The neo4j session object.
    :param org_url: The GitHub organization URL that scopes the attestations.
    :return: One dict per attestation node.
    """
    query = """
    MATCH (org:GitHubOrganization {id: $org_url})-[:RESOURCE]->(att:GitHubContainerImageAttestation)
    WHERE att.source_uri IS NOT NULL
    MATCH (org)-[:RESOURCE]->(img:GitHubContainerImage {digest: att.attests_digest})
    WHERE img.source_uri = att.source_uri
      AND NOT att.source_uri STARTS WITH 'git+'
      AND NOT att.source_uri ENDS WITH '.git'
    WITH DISTINCT org, att.attests_digest AS digest
    MATCH (org)-[:RESOURCE]->(enriched:GitHubContainerImageAttestation {attests_digest: digest})
    RETURN enriched.id AS id, enriched.bundle_id AS bundle_id,
           enriched.predicate_type AS predicate_type,
           enriched.attests_digest AS attests_digest,
           enriched.source_uri AS source_uri,
           enriched.source_revision AS source_revision,
           enriched.source_file AS source_file
    """
    return neo4j_session.execute_read(
        read_list_of_dicts_tx,
        query,
        org_url=org_url,
    )


@timeit
def get_ghcr_attestations_for_digests(
    neo4j_session: neo4j.Session,
    org_url: str,
    digests: list[str],
) -> list[dict[str, Any]]:
    """
    Return the stored attestations of the given image digests, in the shape
    GitHubContainerImageAttestationSchema loads.

    :param neo4j_session: The neo4j session object.
    :param org_url: The GitHub organization URL that scopes the attestations.
    :param digests: The image digests whose attestations to return.
    :return: One dict per attestation node.
    """
    query = """
    MATCH (:GitHubOrganization {id: $org_url})-[:RESOURCE]->(att:GitHubContainerImageAttestation)
    WHERE att.attests_digest IN $digests
    RETURN att.id AS id, att.bundle_id AS bundle_id,
           att.predicate_type AS predicate_type,
           att.attests_digest AS attests_digest,
           att.source_uri AS source_uri,
           att.source_revision AS source_revision,
           att.source_file AS source_file
    """
    return neo4j_session.execute_read(
        read_list_of_dicts_tx,
        query,
        org_url=org_url,
        digests=digests,
    )
