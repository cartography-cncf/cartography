import neo4j

from cartography.client.core.tx import read_list_of_tuples_tx
from cartography.util import timeit


@timeit
def get_oci_registry_images(neo4j_session: neo4j.Session) -> list[tuple[str, str]]:
    """Return (repository uri, digest) for every OCI registry image."""
    query = """
    MATCH (img:OCIRegistryImage)
    WHERE img.uri IS NOT NULL AND img.digest IS NOT NULL
    RETURN img.uri AS uri, img.digest AS digest
    """
    return neo4j_session.execute_read(read_list_of_tuples_tx, query)


@timeit
def get_oci_registry_tags(
    neo4j_session: neo4j.Session,
) -> list[tuple[str, str, str]]:
    """
    Return (tag uri, repository uri, digest) for every OCI registry image tag: one
    row for the digest the tag points to and one for each platform image of a
    manifest list, since a scanner pulls a platform image by its own digest.
    """
    query = """
    MATCH (tag:OCIRegistryImageTag)-[:IMAGE]->(img:OCIRegistryImage)
    WHERE tag.uri IS NOT NULL
    OPTIONAL MATCH (img)-[:CONTAINS_IMAGE]->(child:OCIRegistryImage)
    WITH tag, img, collect(child.digest) AS child_digests
    WITH tag, [img.digest] + child_digests AS digests
    UNWIND digests AS digest
    RETURN DISTINCT tag.uri AS uri, tag.repository_uri AS repository_uri, digest
    """
    return neo4j_session.execute_read(read_list_of_tuples_tx, query)
