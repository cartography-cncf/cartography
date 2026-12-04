import neo4j

from cartography.client.core.tx import read_list_of_dicts_tx
from cartography.util import timeit

# Workload labels that reference an image by `image_tag_uri`. The label is
# interpolated into the query, so only these values are accepted.
TAG_REFERENCING_WORKLOAD_LABELS = frozenset(
    {"AzureContainerAppContainer", "AzureContainerInstance", "AzureFunctionApp"},
)


@timeit
def get_tag_referenced_images(
    neo4j_session: neo4j.Session,
    tenant_id: str,
    workload_label: str,
) -> list[dict[str, str]]:
    """
    Pair each workload in the tenant that references an image by tag with the
    digest that Azure Container Registry tag points to in the graph. Tags kept
    from earlier syncs of a registry this run could not read are included.
    """
    if workload_label not in TAG_REFERENCING_WORKLOAD_LABELS:
        raise ValueError(f"Unsupported workload label: {workload_label}")
    query = f"""
    MATCH (:AzureTenant {{id: $tenant_id}})-[:RESOURCE]->(:AzureSubscription)
        -[:RESOURCE]->(workload:{workload_label})
    WHERE workload.image_tag_uri IS NOT NULL
    MATCH (tag:AzureContainerRegistryImageTag {{id: workload.image_tag_uri}})
    WHERE tag.digest IS NOT NULL
    RETURN DISTINCT workload.id AS workload_id, tag.digest AS digest
    """
    return neo4j_session.execute_read(read_list_of_dicts_tx, query, tenant_id=tenant_id)
