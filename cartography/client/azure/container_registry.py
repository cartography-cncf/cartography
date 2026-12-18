import neo4j

from cartography.client.core.tx import read_list_of_tuples_tx
from cartography.util import timeit


@timeit
def get_azure_container_registry_images(
    neo4j_session: neo4j.Session,
) -> list[tuple[str, str]]:
    """
    Return (repository uri, digest) for every Azure Container Registry image,
    including the platform images of a manifest list. An image node is keyed by
    digest alone, so its own uri names only one of the repositories holding it.
    """
    query = """
    MATCH (repo:AzureContainerRegistryRepository)-[:CONTAINS]->(:AzureContainerRegistryImage)
          -[:CONTAINS_IMAGE*0..1]->(img:AzureContainerRegistryImage)
    WHERE repo.uri IS NOT NULL AND img.digest IS NOT NULL
    RETURN DISTINCT repo.uri AS uri, img.digest AS digest
    """
    return neo4j_session.execute_read(read_list_of_tuples_tx, query)
