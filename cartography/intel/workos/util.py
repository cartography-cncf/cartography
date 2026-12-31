import logging
from typing import Any
from typing import Callable
from typing import Dict
from typing import List
from typing import TypeVar

from workos import NotFoundError

logger = logging.getLogger(__name__)

T = TypeVar("T")

# WorkOS does not bound free-text names, and self-serve signup lets any user
# set them. Ontology labels copy `name` into a RANGE-indexed `_ont_name`, and
# Neo4j rejects any index entry over ~8 KB, failing the whole sync. 1000
# characters stays under that limit even at 4 bytes per character.
MAX_INDEXED_NAME_LENGTH = 1000


def truncate_indexed_name(name: str | None) -> str | None:
    return name[:MAX_INDEXED_NAME_LENGTH] if name is not None else None


def paginated_list(list_func: Callable, **kwargs: Any) -> List[Dict[str, Any]]:
    """
    Helper to handle WorkOS cursor-based pagination.

    Args:
        list_func: The SDK list function to call
        **kwargs: Additional arguments for the list function

    Returns:
        List of all results across all pages
    """
    results = []
    after = None

    while True:
        # Call the list function with pagination parameters
        if after:
            response = list_func(after=after, **kwargs)
        else:
            response = list_func(**kwargs)

        # Add data from this page
        if hasattr(response, "data"):
            results.extend(response.data)
        else:
            # Handle case where response is already a list
            results.extend(response if isinstance(response, list) else [response])

        # Check if there's another page
        if not hasattr(response, "list_metadata"):
            break
        after = response.list_metadata.after
        if not after:
            break

    logger.debug("Fetched %d items from WorkOS API", len(results))
    return results


def fetch_per_parent(
    parent_type: str,
    parent_ids: list[str],
    fetch: Callable[[str], T],
) -> dict[str, T]:
    """
    Call fetch for each parent ID and return the results by parent ID.

    Parents are listed at the start of the sync, so on a busy environment one can
    be deleted before its children are fetched. WorkOS then answers 404. Leave that
    parent out instead of failing the sync; any other error still raises.
    """
    results: dict[str, T] = {}
    for parent_id in parent_ids:
        try:
            results[parent_id] = fetch(parent_id)
        except NotFoundError:
            logger.warning(
                "WorkOS %s %s was deleted during sync; skipping it",
                parent_type,
                parent_id,
            )
    return results
