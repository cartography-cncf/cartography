import logging
import time
import weakref
from functools import partial
from itertools import chain
from typing import Any
from typing import Callable
from typing import Dict
from typing import Iterable
from typing import Iterator
from typing import List
from typing import Optional
from typing import Tuple
from typing import TypeVar
from typing import Union

import backoff
import neo4j
import neo4j.exceptions

from cartography.graph.querybuilder import build_create_index_queries
from cartography.graph.querybuilder import build_create_index_queries_for_matchlink
from cartography.graph.querybuilder import build_ingestion_query
from cartography.graph.querybuilder import build_matchlink_cartesian_product_query
from cartography.graph.querybuilder import build_matchlink_query
from cartography.helpers import backoff_handler
from cartography.helpers import batch
from cartography.models.core.nodes import CartographyNodeSchema
from cartography.models.core.relationships import CartographyRelSchema
from cartography.stats import get_stats_client

logger = logging.getLogger(__name__)
stat_handler = get_stats_client(__name__)

T = TypeVar("T")


def _nonempty_iterable(items: Iterable[T]) -> Iterator[T] | None:
    """
    Return a lazy iterator over ``items`` if it contains at least one element.

    Distinguishes empty lists from empty generators without calling ``len()``.
    Consumes only the first item; the rest stay unevaluated.
    """
    iterator = iter(items)
    try:
        first = next(iterator)
    except StopIteration:
        return None
    return chain((first,), iterator)


_MAX_NETWORK_RETRIES = 5
_MAX_NETWORK_WAIT_SECONDS = 30
_AUTOCOMMIT_OUTAGE_RETRY_SECONDS = 300
# Longer than the driver's default 60 seconds to acquire a connection, so an attempt that
# fails after this long had reached a server.
_MAX_CONNECT_SECONDS = 120
_MAX_DEADLOCK_RETRIES = 10
_MAX_DEADLOCK_WAIT_SECONDS = 30
_DEADLOCK_CODE = "Neo.TransientError.Transaction.DeadlockDetected"
_MAX_ENTITY_NOT_FOUND_RETRIES = 5
_MAX_BUFFER_ERROR_RETRIES = 5
_NETWORK_EXCEPTIONS: tuple[type[BaseException], ...] = (
    ConnectionResetError,
    neo4j.exceptions.ServiceUnavailable,
    neo4j.exceptions.SessionExpired,
    neo4j.exceptions.TransientError,
)


def _is_retryable_network_error(exc: Exception) -> bool:
    """
    Determine if an error means the database was briefly unreachable.

    Besides connection failures, this covers a DatabaseError naming
    FileIsNotMappedException. A cluster member raises it for a query that was reading
    the store when the member stopped its copy of the database, as in a rolling restart
    or a role change. The driver does not retry DatabaseErrors, but the same query
    succeeds once a member serves the database again.

    :param exc: The exception to check
    :return: True if the operation should be retried with the network error budget
    """
    if isinstance(exc, _NETWORK_EXCEPTIONS):
        return True
    return isinstance(exc, neo4j.exceptions.DatabaseError) and (
        "FileIsNotMappedException" in exc.message
    )


def _is_outage(exc: Exception) -> bool:
    """
    Determine if a retryable network error means no server could take the query.

    A cluster that is electing a writer, or a restarting server, raises these until it
    is back. Other TransientErrors, such as a full memory pool, come from a server that
    is up and that a long series of retries would only load further.

    :param exc: An exception that _is_retryable_network_error accepts
    :return: True if the operation can succeed once a server is available again
    """
    return not isinstance(exc, neo4j.exceptions.TransientError) or isinstance(
        exc,
        (
            neo4j.exceptions.DatabaseUnavailable,
            neo4j.exceptions.ForbiddenOnReadOnlyDatabase,
            neo4j.exceptions.NotALeader,
        ),
    )


def _is_deadlock(exc: Exception) -> bool:
    """
    Determine if the database rolled the transaction back to break a deadlock.

    Writers that take the same locks in a different order, such as two syncs that MERGE
    the same nodes, cannot all proceed. The database picks one, rolls it back, and
    expects it to run again once the others have finished.

    :param exc: The exception to check
    :return: True if the operation should be retried with the deadlock budget
    """
    return (
        isinstance(exc, neo4j.exceptions.TransientError) and exc.code == _DEADLOCK_CODE
    )


def _is_retryable_client_error(exc: Exception) -> bool:
    """
    Determine if a ClientError should be retried.

    EntityNotFound during concurrent write operations is a known transient error in Neo4j
    that occurs due to the database's query execution pipeline design. When multiple threads
    run concurrent MERGE/DELETE operations, one thread can delete an entity that another
    thread has already referenced but hasn't locked yet.

    Neo4j maintainers explicitly recommend retrying EntityNotFound errors during
    multi-threaded operations, even though the driver classifies it as a non-retryable
    ClientError. See: https://github.com/neo4j/neo4j/issues/6823

    This is particularly common in Cartography when:
    - Multiple providers sync concurrently (e.g., AWS + GCP + Okta)
    - Large batch sizes (10,000 nodes per transaction) are used
    - Page cache evictions occur under memory pressure (especially in Aura)
    - Concurrent MERGE and DETACH DELETE operations overlap

    :param exc: The exception to check
    :return: True if this is a retryable ClientError (EntityNotFound), False otherwise
    """
    if not isinstance(exc, neo4j.exceptions.ClientError):
        return False

    # Only retry EntityNotFound errors - all other ClientErrors are permanent failures
    # Note: exc.code can be None for locally-created errors (per neo4j driver docs)
    code = exc.code
    if code is None:
        return False
    return code == "Neo.ClientError.Statement.EntityNotFound"


def _is_retryable_buffer_error(exc: Exception) -> bool:
    """
    Determine if a BufferError should be retried.

    BufferError with "cannot be re-sized" occurs during multi-threaded Neo4j
    operations when the underlying buffer is accessed concurrently. This is a
    known transient error that can happen when multiple threads interact with
    the Neo4j driver's internal buffer management.

    :param exc: The exception to check
    :return: True if this is a retryable BufferError, False otherwise
    """
    if not isinstance(exc, BufferError):
        return False
    return "cannot be re-sized" in str(exc)


def _entity_not_found_backoff_handler(details: Dict) -> None:
    """
    Custom backoff handler that provides enhanced logging for EntityNotFound retries.

    This handler logs additional context when retrying EntityNotFound errors to help
    diagnose concurrent write issues and page cache pressure in Neo4j.

    :param details: Backoff details dict containing 'exception', 'wait', 'tries', 'target'
    """
    exc = details.get("exception")
    if isinstance(exc, Exception) and _is_retryable_client_error(exc):
        wait = details.get("wait")
        wait_str = f"{wait:0.1f}" if wait is not None else "unknown"
        tries = details.get("tries", 0)

        if tries == 1:
            log_msg = (
                f"Encountered EntityNotFound error (attempt 1/{_MAX_ENTITY_NOT_FOUND_RETRIES}). "
                f"This is expected during concurrent write operations. "
                f"Retrying after {wait_str} seconds backoff. "
                f"Function: {details.get('target')}. Error: {details.get('exception')}"
            )
        else:
            log_msg = (
                f"EntityNotFound retry {tries}/{_MAX_ENTITY_NOT_FOUND_RETRIES}. "
                f"Backing off {wait_str} seconds before next attempt. "
                f"Function: {details.get('target')}. Error: {details.get('exception')}"
            )

        logger.warning(log_msg)
    else:
        # Fall back to standard backoff handler for other errors
        backoff_handler(details)


def _buffer_error_backoff_handler(details: Dict) -> None:
    """
    Custom backoff handler that provides enhanced logging for BufferError retries.

    This handler logs additional context when retrying BufferError to help
    diagnose concurrent multi-threaded operation issues.

    :param details: Backoff details dict containing 'exception', 'wait', 'tries', 'target'
    """
    exc = details.get("exception")
    if isinstance(exc, Exception) and _is_retryable_buffer_error(exc):
        wait = details.get("wait")
        wait_str = f"{wait:0.1f}" if wait is not None else "unknown"
        tries = details.get("tries", 0)

        if tries == 1:
            log_msg = (
                f"Encountered BufferError (attempt 1/{_MAX_BUFFER_ERROR_RETRIES}). "
                f"This can occur during concurrent multi-threaded Neo4j operations. "
                f"Retrying after {wait_str} seconds backoff. "
                f"Function: {details.get('target')}. Error: {details.get('exception')}"
            )
        else:
            log_msg = (
                f"BufferError retry {tries}/{_MAX_BUFFER_ERROR_RETRIES}. "
                f"Backing off {wait_str} seconds before next attempt. "
                f"Function: {details.get('target')}. Error: {details.get('exception')}"
            )

        logger.warning(log_msg)
    else:
        # Fall back to standard backoff handler for other errors
        backoff_handler(details)


def _expo_wait(max_value: float | None = None) -> Iterator[float]:
    wait = backoff.expo(max_value=max_value)
    # backoff's wait generators yield once before their first delay, to absorb the
    # send(None) its decorators prime them with. Advance past it ourselves.
    next(wait)
    return wait


# What the driver raises for a transaction that already failed: reading one of its
# results, or running another query in it.
_FAILED_TRANSACTION_ERRORS = (
    neo4j.exceptions.ResultFailedError,
    neo4j.exceptions.TransactionError,
)


def _hidden_server_failure(
    exc: neo4j.exceptions.ResultFailedError,
) -> neo4j.exceptions.Neo4jError | None:
    """
    Return the server's failure that the driver raised this failed result in place of.

    None unless every error the transaction was failing for leads back to that one
    failure. A transaction function that caught it and raised its own error made a
    decision that a retry must not overrule, and so did a caller that was already
    handling another error. Errors the driver raises on the way for the same failure,
    such as when cleanup reads an earlier result or runs another query, do not count.
    """
    cause = exc.__cause__
    if not isinstance(cause, neo4j.exceptions.Neo4jError):
        return None
    seen = {id(exc)}
    failing_for = exc.__context__
    while failing_for is not None and failing_for is not cause:
        if (
            id(failing_for) in seen
            or not isinstance(failing_for, _FAILED_TRANSACTION_ERRORS)
            or failing_for.__cause__ is not cause
        ):
            return None
        seen.add(id(failing_for))
        failing_for = failing_for.__context__
    return cause


def _call_raising_server_failure(operation: Callable[[], T]) -> T:
    """
    Call the operation and raise the server's failure when the driver hides it.

    When a query fails as it starts, the driver rolls the managed transaction back, and
    reading the failed result during that rollback raises a ResultFailedError in place
    of the server's error. The driver does not retry a ResultFailedError, so a deadlock
    that arrives this way would end the sync on its first occurrence.
    """
    try:
        return operation()
    except neo4j.exceptions.ResultFailedError as exc:
        server_failure = _hidden_server_failure(exc)
        if server_failure is None:
            raise
        raise server_failure


def _run_with_retry(
    operation: Callable[[], T],
    target: str,
    outage_retry_seconds: float = 0,
) -> T:
    """
    Execute the supplied callable with retry logic for deadlocks, transient network
    errors, EntityNotFound ClientErrors, and BufferErrors.

    :param operation: The callable to execute
    :param target: The name of the operation, for logs
    :param outage_retry_seconds: How long to keep retrying each time the database becomes
        unavailable. The network error budget applies as a minimum, and also limits how
        many separate failures are retried, so a query that brings the server down every
        time it runs still fails.
    :return: The return value of the operation
    """
    network_attempts = 0
    network_failures = 0
    deadlock_attempts = 0
    entity_attempts = 0
    buffer_attempts = 0
    network_wait = _expo_wait(max_value=_MAX_NETWORK_WAIT_SECONDS)
    outage_deadline: float | None = None
    deadlock_wait = _expo_wait(max_value=_MAX_DEADLOCK_WAIT_SECONDS)
    entity_wait = _expo_wait()
    buffer_wait = _expo_wait()

    while True:
        attempt_started = time.monotonic()
        # Any other error means the server is back, so only an outage keeps its deadline.
        current_deadline, outage_deadline = outage_deadline, None
        try:
            result = _call_raising_server_failure(operation)
            # Log success if we recovered from errors
            if network_attempts > 0:
                logger.info(
                    f"Successfully recovered from network error after {network_attempts} "
                    f"{'retry' if network_attempts == 1 else 'retries'}. Function: {target}"
                )
            if deadlock_attempts > 0:
                logger.info(
                    f"Successfully recovered from deadlock after {deadlock_attempts} "
                    f"{'retry' if deadlock_attempts == 1 else 'retries'}. Function: {target}"
                )
            if entity_attempts > 0:
                logger.info(
                    f"Successfully recovered from EntityNotFound error after {entity_attempts} "
                    f"{'retry' if entity_attempts == 1 else 'retries'}. Function: {target}"
                )
            if buffer_attempts > 0:
                logger.info(
                    f"Successfully recovered from BufferError after {buffer_attempts} "
                    f"{'retry' if buffer_attempts == 1 else 'retries'}. Function: {target}"
                )
            return result
        except (*_NETWORK_EXCEPTIONS, neo4j.exceptions.DatabaseError) as exc:
            if _is_deadlock(exc):
                # A deadlock clears once the other writer commits, so it gets more
                # attempts than an unreachable database. The wait is random because
                # writers that back off in step meet at the same locks again.
                if deadlock_attempts >= _MAX_DEADLOCK_RETRIES - 1:
                    raise
                deadlock_attempts += 1
                wait = backoff.full_jitter(next(deadlock_wait))
                backoff_handler(
                    {
                        "exception": exc,
                        "target": target,
                        "tries": deadlock_attempts,
                        "wait": wait,
                    }
                )
                time.sleep(wait)
                continue
            if not _is_retryable_network_error(exc):
                raise
            now = time.monotonic()
            is_outage = outage_retry_seconds > 0 and _is_outage(exc)
            if (
                is_outage
                and current_deadline is not None
                and now - attempt_started < _MAX_CONNECT_SECONDS
            ):
                if (
                    now >= current_deadline
                    and network_attempts >= _MAX_NETWORK_RETRIES - 1
                ):
                    raise
                outage_deadline = current_deadline
            else:
                if network_failures >= _MAX_NETWORK_RETRIES - 1:
                    raise
                network_failures += 1
                if is_outage:
                    outage_deadline = now + outage_retry_seconds
            network_attempts += 1
            wait = next(network_wait)
            backoff_handler(
                {
                    "exception": exc,
                    "target": target,
                    "tries": network_attempts,
                    "wait": wait,
                }
            )
            time.sleep(wait)
            continue
        except neo4j.exceptions.ClientError as exc:
            if not _is_retryable_client_error(exc):
                raise
            if entity_attempts >= _MAX_ENTITY_NOT_FOUND_RETRIES - 1:
                raise
            entity_attempts += 1
            wait = next(entity_wait)
            _entity_not_found_backoff_handler(
                {
                    "exception": exc,
                    "target": target,
                    "tries": entity_attempts,
                    "wait": wait,
                }
            )
            time.sleep(wait)
            continue
        except BufferError as exc:
            if not _is_retryable_buffer_error(exc):
                raise
            if buffer_attempts >= _MAX_BUFFER_ERROR_RETRIES - 1:
                raise
            buffer_attempts += 1
            wait = next(buffer_wait)
            _buffer_error_backoff_handler(
                {
                    "exception": exc,
                    "target": target,
                    "tries": buffer_attempts,
                    "wait": wait,
                }
            )
            time.sleep(wait)
            continue


@backoff.on_exception(  # type: ignore
    backoff.expo,
    (
        ConnectionResetError,
        neo4j.exceptions.ServiceUnavailable,
        neo4j.exceptions.SessionExpired,
        neo4j.exceptions.TransientError,
    ),
    max_tries=5,
    on_backoff=backoff_handler,
)
def _run_index_query_with_retry(neo4j_session: neo4j.Session, query: str) -> None:
    """
    Execute an index creation query with retry logic.
    Index creation requires autocommit transactions and can experience transient errors.

    Handles the EquivalentSchemaRuleAlreadyExists error that can occur when multiple
    parallel sync operations attempt to create the same index simultaneously. Even though
    we use CREATE INDEX IF NOT EXISTS, Neo4j has a race condition where concurrent
    index creation can fail if another session creates the index between the existence
    check and the actual creation.
    """
    try:
        # Consume inside the retry boundary: auto-commit errors surface lazily.
        neo4j_session.run(query).consume()
    except neo4j.exceptions.ClientError as e:
        # EquivalentSchemaRuleAlreadyExists means another parallel sync already created
        # this index, which is the desired end state. Safe to ignore.
        if e.code == "Neo.ClientError.Schema.EquivalentSchemaRuleAlreadyExists":
            logger.debug(
                f"Index already exists (likely created by parallel sync): {query}"
            )
            return
        raise


def execute_write_with_retry(
    neo4j_session: neo4j.Session,
    tx_func: Any,
    *args: Any,
    **kwargs: Any,
) -> Any:
    """
    Execute a custom transaction function with retry logic for transient errors.

    This is a generic wrapper for any custom transaction function that needs retry logic
    for EntityNotFound and other transient errors. Use this when you have complex
    transaction logic that doesn't fit the standard load_graph_data pattern.

    Example usage::

        def my_custom_tx(tx, data_list, update_tag):
            for item in data_list:
                tx.run(query, **item).consume()

        execute_write_with_retry(
            neo4j_session,
            my_custom_tx,
            data_list,
            update_tag
        )

    :param neo4j_session: The Neo4j session
    :param tx_func: The transaction function to execute (takes neo4j.Transaction as first arg)
    :param args: Positional arguments to pass to tx_func
    :param kwargs: Keyword arguments to pass to tx_func
    :return: The return value of tx_func
    """

    target = getattr(tx_func, "__qualname__", repr(tx_func))
    operation = partial(neo4j_session.execute_write, tx_func, *args, **kwargs)
    return _run_with_retry(operation, target)


def run_write_query(
    neo4j_session: neo4j.Session, query: str, **parameters: Any
) -> None:
    """
    Execute a write query inside a managed transaction with retry logic.

    This function now includes retry logic for:
    - Network errors (ConnectionResetError)
    - Service unavailability (ServiceUnavailable, SessionExpired)
    - Transient database errors (TransientError)
    - A cluster member stopping the database under the query (FileIsNotMappedException)
    - EntityNotFound errors during concurrent operations (specific ClientError)
    - BufferError with "cannot be re-sized" during concurrent multi-threaded operations

    Used by intel modules that run manual transactions (e.g., GCP firewalls, AWS resources).

    :param neo4j_session: The Neo4j session
    :param query: The Cypher query to execute
    :param parameters: Parameters to pass to the query
    :return: None
    """

    def _run_query_tx(tx: neo4j.Transaction) -> None:
        tx.run(query, **parameters).consume()

    def _operation() -> None:
        neo4j_session.execute_write(_run_query_tx)

    _run_with_retry(_operation, _run_query_tx.__qualname__)


def run_autocommit_query_with_retry(
    neo4j_session: neo4j.Session,
    query: str,
    parameters: Dict[str, Any],
) -> neo4j.ResultSummary:
    """
    Execute a query in an auto-commit transaction with the same retries as run_write_query.

    Neo4j only runs `CALL { ... } IN TRANSACTIONS` in an auto-commit transaction, so such
    queries cannot go through execute_write. A retry reruns the whole query after any batches
    it already committed, so only use this for queries that are safe to run twice.

    The driver retries a managed transaction on its own while the database is unavailable,
    but never an auto-commit one, so this waits out an outage here instead.

    :param neo4j_session: The Neo4j session
    :param query: The Cypher query to execute
    :param parameters: Parameters to pass to the query
    :return: The summary of the attempt that succeeded; its counters leave out batches an
        earlier, failed attempt committed
    """

    def _operation() -> neo4j.ResultSummary:
        return neo4j_session.run(query, parameters).consume()

    return _run_with_retry(
        _operation,
        "run_autocommit_query_with_retry",
        outage_retry_seconds=_AUTOCOMMIT_OUTAGE_RETRY_SECONDS,
    )


def read_list_of_values_tx(
    tx: neo4j.Transaction,
    query: str,
    **kwargs,
) -> List[Union[str, int]]:
    """
    Execute a Neo4j query and return a list of single values.

    This function is designed for queries that return a single field per record.
    It extracts the value from each record and returns them as a list.

    Args:
        tx (neo4j.Transaction): A Neo4j read transaction object.
        query (str): A Neo4j query string that returns single values per record.
            Supported: ``MATCH (a:TestNode) RETURN a.name ORDER BY a.name``
            Not supported: ``MATCH (a:TestNode) RETURN a.name, a.age, a.x``
        **kwargs: Additional keyword arguments passed to ``tx.run()``.

    Returns:
        List[Union[str, int]]: A list of string or integer values from the query results.

    Examples:
        >>> query = "MATCH (a:TestNode) RETURN a.name ORDER BY a.name"
        >>> values = neo4j_session.execute_read(read_list_of_values_tx, query)
        >>> print(values)
        ['Alice', 'Bob', 'Charlie']

    Warning:
        If the query returns multiple fields per record, only the value of the first
        field will be returned. This is not a supported use case - ensure your query
        returns only one field per record.
    """
    result: neo4j.BoltStatementResult = tx.run(query, kwargs)
    values = [n.value() for n in result]
    result.consume()
    return values


def read_single_value_tx(
    tx: neo4j.Transaction,
    query: str,
    **kwargs,
) -> Optional[Union[str, int]]:
    """
    Execute a Neo4j query and return a single value.

    This function is designed for queries that return exactly one value (string, integer, or None).
    It's useful for retrieving specific attributes from unique nodes.

    Args:
        tx (neo4j.Transaction): A Neo4j read transaction object.
        query (str): A Neo4j query string that returns a single value. The query should
            match exactly one record with one field.
        **kwargs: Additional keyword arguments passed to ``tx.run()``.

    Returns:
        Optional[Union[str, int]]: The single value returned by the query, or None if
            no record was found.

    Examples:
        >>> query = '''MATCH (a:TestNode{name: "Lisa"}) RETURN a.age'''
        >>> value = neo4j_session.execute_read(read_single_value_tx, query)
        >>> print(value)
        8

    Warning:
        - If the query matches multiple records, only the first value will be returned.
        - If the query returns complex objects or dictionaries, the behavior is undefined.
        - Ensure your query is specific enough to match exactly one record.

    See Also:
        For complex return types, use ``read_single_dict_tx()`` or ``read_list_of_dicts_tx()``.
    """
    result: neo4j.BoltStatementResult = tx.run(query, kwargs)
    record: neo4j.Record = result.single()

    value = record.value() if record else None

    result.consume()
    return value


def read_list_of_dicts_tx(
    tx: neo4j.Transaction,
    query: str,
    **kwargs,
) -> List[Dict[str, Any]]:
    """
    Execute a Neo4j query and return results as a list of dictionaries.

    This function converts each record from the query result into a dictionary,
    making it easy to work with structured data from Neo4j.

    Args:
        tx (neo4j.Transaction): A Neo4j read transaction object.
        query (str): A Neo4j query string that returns one or more fields per record.
        **kwargs: Additional keyword arguments passed to ``tx.run()``.

    Returns:
        List[Dict[str, Any]]: A list of dictionaries, where each dictionary represents
            one record from the query result. Keys are the field names from the RETURN
            clause, and values are the corresponding data.

    Examples:
        >>> query = "MATCH (a:TestNode) RETURN a.name AS name, a.age AS age ORDER BY age"
        >>> data = neo4j_session.execute_read(read_list_of_dicts_tx, query)
        >>> print(data)
        [{'name': 'Lisa', 'age': 8}, {'name': 'Homer', 'age': 39}]

        >>> # Easy iteration over structured data
        >>> for person in data:
        ...     print(f"{person['name']} is {person['age']} years old")
        Lisa is 8 years old
        Homer is 39 years old
    """
    result: neo4j.BoltStatementResult = tx.run(query, kwargs)
    values = [n.data() for n in result]
    result.consume()
    return values


def read_list_of_tuples_tx(
    tx: neo4j.Transaction,
    query: str,
    **kwargs,
) -> List[Tuple[Any, ...]]:
    """
    Execute a Neo4j query and return results as a list of tuples.

    This function converts each record from the query result into a tuple,
    which is useful for unpacking values during iteration and can be more
    memory-efficient than dictionaries.

    Args:
        tx (neo4j.Transaction): A Neo4j read transaction object.
        query (str): A Neo4j query string that returns one or more fields per record.
        **kwargs: Additional keyword arguments passed to ``tx.run()``.

    Returns:
        List[Tuple[Any, ...]]: A list of tuples, where each tuple represents one
            record from the query result. Values are ordered according to the
            RETURN clause in the query.

    Examples:
        >>> query = "MATCH (a:TestNode) RETURN a.name AS name, a.age AS age ORDER BY age"
        >>> data = neo4j_session.execute_read(read_list_of_tuples_tx, query)
        >>> print(data)
        [('Lisa', 8), ('Homer', 39)]

        >>> # Easy unpacking during iteration
        >>> for name, age in data:
        ...     print(f"{name} is {age} years old")
        Lisa is 8 years old
        Homer is 39 years old

    Note:
        The advantage of this function over ``read_list_of_dicts_tx()`` is that tuples
        allow for easy unpacking during iteration and use less memory than dictionaries.
    """
    result: neo4j.BoltStatementResult = tx.run(query, kwargs)
    values: List[Any] = result.values()
    result.consume()
    # All neo4j APIs return List type- https://neo4j.com/docs/api/python-driver/current/api.html#result - so we do this:
    return [tuple(val) for val in values]


def read_single_dict_tx(tx: neo4j.Transaction, query: str, **kwargs) -> Any:
    """
    Execute a Neo4j query and return a single dictionary result.

    This function is designed for queries that return exactly one record with
    multiple fields, converting the result into a dictionary.

    Args:
        tx (neo4j.Transaction): A Neo4j read transaction object.
        query (str): A Neo4j query string that returns a single record with one or
            more fields. The query should match exactly one record.
        **kwargs: Additional keyword arguments passed to ``tx.run()``.

    Returns:
        Any: A dictionary representing the single record from the query result,
            or None if no record was found. Keys are field names from the RETURN
            clause, and values are the corresponding data.

    Examples:
        >>> query = '''MATCH (a:TestNode{name: "Homer"}) RETURN a.name AS name, a.age AS age'''
        >>> result = neo4j_session.execute_read(read_single_dict_tx, query)
        >>> print(result)
        {'name': 'Homer', 'age': 39}

    Warning:
        - If the query matches multiple records, only the first record will be returned.
        - For multiple records, use ``read_list_of_dicts_tx()`` instead.
        - Ensure your query is specific enough to match exactly one record.
    """
    result: neo4j.BoltStatementResult = tx.run(query, kwargs)
    record: neo4j.Record = result.single()

    value = record.data() if record else None

    result.consume()
    return value


def write_list_of_dicts_tx(
    tx: neo4j.Transaction,
    query: str,
    **kwargs,
) -> None:
    """
    Execute a Neo4j write query with a list of dictionaries.

    This function is designed to work with queries that process batches of data
    using the UNWIND clause, allowing efficient bulk operations on Neo4j.

    Args:
        tx (neo4j.Transaction): A Neo4j write transaction object.
        query (str): A Neo4j write query string that typically uses UNWIND to process
            the ``$DictList`` parameter. The query should contain data manipulation
            operations like MERGE, CREATE, or SET.
        **kwargs: Additional keyword arguments passed to the Neo4j query, including
            the ``DictList`` parameter containing the data to process.

    Examples:
        >>> import neo4j
        >>> dict_list = [
        ...     {'id': 1, 'name': 'Alice', 'age': 30},
        ...     {'id': 2, 'name': 'Bob', 'age': 25}
        ... ]
        >>>
        >>> neo4j_session.execute_write(
        ...     write_list_of_dicts_tx,
        ...     '''
        ...     UNWIND $DictList as data
        ...         MERGE (a:Person{id: data.id})
        ...         SET
        ...             a.name = data.name,
        ...             a.age = data.age,
        ...             a.updated_at = $timestamp
        ...     ''',
        ...     DictList=dict_list,
        ...     timestamp=datetime.now()
        ... )

    Note:
        This function is typically used internally by higher-level functions like
        ``load_graph_data()`` rather than being called directly by user code.
    """
    tx.run(query, kwargs).consume()


def write_matchlink_cartesian_product_tx(
    tx: neo4j.Transaction,
    query: str,
    **kwargs: Any,
) -> int:
    """
    Execute a MatchLink Cartesian product write and return matched relationships.

    The generated query returns ``count(r)`` so callers can log actual matched
    relationships, which may differ from attempted pairs when endpoint nodes
    are missing or matcher properties are not unique.
    """
    result: neo4j.BoltStatementResult = tx.run(query, kwargs)
    record = result.single()
    rel_count = int(record["rel_count"]) if record else 0
    result.consume()
    return rel_count


def load_graph_data(
    neo4j_session: neo4j.Session,
    query: str,
    dict_list: Iterable[Dict[str, Any]],
    batch_size: int = 10000,
    **kwargs,
) -> int:
    """
    Load data to the graph using batched operations.

    This function processes large datasets by splitting them into manageable batches
    and executing write transactions for each batch. This approach prevents memory
    issues and improves performance for large data loads.

    This function handles retries for:
    - Network errors (ConnectionResetError)
    - Service unavailability (ServiceUnavailable, SessionExpired)
    - Transient database errors (TransientError)
    - EntityNotFound errors during concurrent operations (ClientError with specific code)
    - BufferError with "cannot be re-sized" during concurrent multi-threaded operations

    EntityNotFound errors are retried because they commonly occur during concurrent
    write operations when multiple threads access the same node space. This is expected
    behavior in Neo4j's query execution pipeline, not a permanent failure.

    Args:
        neo4j_session (neo4j.Session): The Neo4j session for database operations.
        query (str): The Neo4j write query to execute. This query should be generated
            using ``cartography.graph.querybuilder.build_ingestion_query()`` rather
            than being handwritten to ensure proper formatting and security.
        dict_list (Iterable[Dict[str, Any]]): The data to load to the graph, represented
            as an iterable of dictionaries. Each dictionary represents one record to
            process. Lists and generators are both accepted.
        batch_size (int): The number of items to process per transaction. Defaults to 10000.
        **kwargs: Additional keyword arguments passed to the Neo4j query.

    Examples:
        >>> # Generated query from querybuilder
        >>> query = build_ingestion_query(node_schema)
        >>> data = [
        ...     {'id': 'user1', 'name': 'Alice', 'email': 'alice@example.com'},
        ...     {'id': 'user2', 'name': 'Bob', 'email': 'bob@example.com'}
        ... ]
        >>> load_graph_data(session, query, data, lastupdated=current_time)

    Note:
        - Data is processed in batches of 10,000 records to optimize memory usage
          and transaction performance.
        - Returns the number of records written, counted while batching so callers
          do not need ``len()`` on the input iterable.
        - This function is typically called by higher-level functions like ``load()``
          rather than directly by user code.
    """
    if batch_size <= 0:
        raise ValueError(f"batch_size must be greater than 0, got {batch_size}")

    loaded = 0
    for data_batch in batch(dict_list, size=batch_size):
        execute_write_with_retry(
            neo4j_session,
            write_list_of_dicts_tx,
            query,
            DictList=data_batch,
            **kwargs,
        )
        loaded += len(data_batch)
    return loaded


# Index queries already run on each session. `CREATE INDEX IF NOT EXISTS` is idempotent, but
# every call is still a schema round trip, and `load()` / `load_matchlinks()` issue them on every
# call, so a sync that loads one schema per region or account would otherwise repeat them
# hundreds of times. Keyed weakly by session so the cache goes away with the session.
_indexes_ensured_by_session: "weakref.WeakKeyDictionary[neo4j.Session, set[str]]" = (
    weakref.WeakKeyDictionary()
)


def _run_index_queries(neo4j_session: neo4j.Session, queries: list[str]) -> None:
    ensured = _indexes_ensured_by_session.setdefault(neo4j_session, set())
    for query in queries:
        if query in ensured:
            continue
        _run_index_query_with_retry(neo4j_session, query)
        ensured.add(query)


def ensure_indexes(
    neo4j_session: neo4j.Session,
    node_schema: CartographyNodeSchema,
) -> None:
    """
    Create indexes for efficient node and relationship matching.

    This function creates indexes for the given CartographyNodeSchema object,
    including indexes for all relationships defined in its ``other_relationships``
    and ``sub_resource_relationship`` fields. This operation is idempotent and
    safe to run multiple times.

    Args:
        neo4j_session (neo4j.Session): The Neo4j session for database operations.
        node_schema (CartographyNodeSchema): The node schema object to create
            indexes for. This defines which properties need indexing.

    Raises:
        ValueError: If any generated query doesn't start with "CREATE INDEX IF NOT EXISTS",
            indicating a potential security issue with the query generation.

    Examples:
        >>> node_schema = CartographyNodeSchema(
        ...     label='AWSUser',
        ...     properties={'id': PropertyRef('UserId'), 'name': PropertyRef('UserName')},
        ...     sub_resource_relationship=make_target_node_matcher({'account_id': PropertyRef('AccountId')})
        ... )
        >>> ensure_indexes(session, node_schema)

    Note:
        - This ensures that every MATCH operation on nodes will be indexed, making
          relationship creation and queries fast.
        - The ``id`` and ``lastupdated`` properties automatically have indexes created.
        - All properties included in target node matchers automatically have indexes created.
        - This function should be called before performing any data loading operations.
    """
    queries = build_create_index_queries(node_schema)

    for query in queries:
        if not query.startswith("CREATE INDEX IF NOT EXISTS"):
            raise ValueError(
                'Query provided to `ensure_indexes()` does not start with "CREATE INDEX IF NOT EXISTS".',
            )
    _run_index_queries(neo4j_session, queries)


def ensure_indexes_for_matchlinks(
    neo4j_session: neo4j.Session,
    rel_schema: CartographyRelSchema,
) -> None:
    """
    Create indexes for efficient relationship matching between existing nodes.

    This function creates indexes for node fields referenced in the given
    CartographyRelSchema object. It's specifically designed for matchlink operations
    where relationships are created between existing nodes.

    Args:
        neo4j_session (neo4j.Session): The Neo4j session for database operations.
        rel_schema (CartographyRelSchema): The relationship schema object to create
            indexes for. This defines which node properties need indexing for
            efficient relationship matching.

    Raises:
        ValueError: If any generated query doesn't start with "CREATE INDEX IF NOT EXISTS",
            indicating a potential security issue with the query generation.

    Note:
        - This function is only used for ``load_matchlinks()`` operations where
          we match and connect existing nodes.
        - It's not used for CartographyNodeSchema objects - use ``ensure_indexes()``
          for those instead.
    """
    queries = build_create_index_queries_for_matchlink(rel_schema)
    logger.debug(f"CREATE INDEX queries for {rel_schema.rel_label}: {queries}")
    for query in queries:
        if not query.startswith("CREATE INDEX IF NOT EXISTS"):
            raise ValueError(
                'Query provided to `ensure_indexes_for_matchlinks()` does not start with "CREATE INDEX IF NOT EXISTS".',
            )
    _run_index_queries(neo4j_session, queries)


def load(
    neo4j_session: neo4j.Session,
    node_schema: CartographyNodeSchema,
    dict_list: Iterable[Dict[str, Any]],
    batch_size: int = 10000,
    **kwargs,
) -> None:
    """
    Load node data to the graph with automatic indexing.

    This is the main entry point for intel modules to write node data to the graph.
    It automatically ensures that required indexes exist before performing the load
    operation, optimizing performance and maintaining data integrity.

    Args:
        neo4j_session (neo4j.Session): The Neo4j session for database operations.
        node_schema (CartographyNodeSchema): The node schema object that defines
            the structure of the data being loaded and generates the ingestion query.
        dict_list (Iterable[Dict[str, Any]]): The data to load to the graph,
            represented as an iterable of dictionaries. Each dictionary represents
            one node to create or update. Lists and generators are both accepted.
        batch_size (int): The number of items to process per transaction. Defaults to 10000.
        **kwargs: Additional keyword arguments passed to the Neo4j query, such as
            timestamps, update tags, or other metadata.

    Examples:
        >>> node_schema = CartographyNodeSchema(
        ...     label='AWSUser',
        ...     properties={
        ...         'id': PropertyRef('UserId'),
        ...         'name': PropertyRef('UserName'),
        ...         'email': PropertyRef('Email')
        ...     }
        ... )
        >>> users_data = [
        ...     {'UserId': 'user1', 'UserName': 'Alice', 'Email': 'alice@example.com'},
        ...     {'UserId': 'user2', 'UserName': 'Bob', 'Email': 'bob@example.com'}
        ... ]
        >>> load(session, node_schema, users_data, lastupdated=current_time)

    Note:
        - If ``dict_list`` is empty, the function returns early to save processing time.
          Empty generators are treated the same as empty lists.
        - The function automatically creates necessary indexes before loading data.
        - The ingestion query is generated automatically from the node schema.
        - Data is processed in batches for optimal performance.
    """
    if batch_size <= 0:
        raise ValueError(f"batch_size must be greater than 0, got {batch_size}")
    rows = _nonempty_iterable(dict_list)
    if rows is None:
        # If there is no data to load, save some time.
        return
    ensure_indexes(neo4j_session, node_schema)
    ingestion_query = build_ingestion_query(node_schema)
    node_count = load_graph_data(
        neo4j_session, ingestion_query, rows, batch_size=batch_size, **kwargs
    )

    # Emit metrics for loaded nodes
    stat_handler.incr(f"node.{node_schema.label.lower()}.loaded", node_count)
    logger.info("Loaded %d %s nodes", node_count, node_schema.label)


def load_matchlinks(
    neo4j_session: neo4j.Session,
    rel_schema: CartographyRelSchema,
    dict_list: Iterable[dict[str, Any]],
    batch_size: int = 10000,
    **kwargs,
) -> None:
    """
    Create relationships between existing nodes in the graph.

    This is the main entry point for intel modules to write relationships between
    two existing nodes. It ensures proper indexing and executes the relationship
    creation query.

    Args:
        neo4j_session (neo4j.Session): The Neo4j session for database operations.
        rel_schema (CartographyRelSchema): The relationship schema object used to
            generate the query and define the relationship structure.
        dict_list (Iterable[dict[str, Any]]): The data for creating relationships,
            represented as an iterable of dictionaries. Each dictionary must contain
            the source and target node identifiers. Lists and generators are both
            accepted.
        batch_size (int): The number of items to process per transaction. Defaults to 10000.
        **kwargs: Additional keyword arguments passed to the Neo4j query.
            Must include ``_sub_resource_label`` and ``_sub_resource_id`` for
            cleanup queries.

    Raises:
        ValueError: If required kwargs ``_sub_resource_label`` or ``_sub_resource_id``
            are not provided. These are needed for cleanup queries.

    Note:
        - If ``dict_list`` is empty, the function returns early to save processing time.
          Empty generators are treated the same as empty lists.
        - The function automatically ensures that required indexes exist for efficient
          relationship creation.
    """
    if batch_size <= 0:
        raise ValueError(f"batch_size must be greater than 0, got {batch_size}")
    rows = _nonempty_iterable(dict_list)
    if rows is None:
        # If there is no data to load, save some time.
        return

    # Validate that required kwargs are provided for cleanup queries
    if "_sub_resource_label" not in kwargs:
        raise ValueError(
            f"Required kwarg '_sub_resource_label' not provided for {rel_schema.rel_label}. "
            "This is needed for cleanup queries."
        )
    if "_sub_resource_id" not in kwargs:
        raise ValueError(
            f"Required kwarg '_sub_resource_id' not provided for {rel_schema.rel_label}. "
            "This is needed for cleanup queries."
        )

    ensure_indexes_for_matchlinks(neo4j_session, rel_schema)
    matchlink_query = build_matchlink_query(rel_schema)
    logger.debug(f"Matchlink query: {matchlink_query}")
    rel_count = load_graph_data(
        neo4j_session, matchlink_query, rows, batch_size=batch_size, **kwargs
    )
    src_label = (rel_schema.source_node_label or "unknown").lower()
    tgt_label = rel_schema.target_node_label.lower()
    stat_handler.incr(
        f"relationship.{src_label}.{rel_schema.rel_label.lower()}.{tgt_label}.loaded",
        rel_count,
    )
    logger.info(
        "Loaded %d (%s)-[%s]->(%s) relationships",
        rel_count,
        rel_schema.source_node_label,
        rel_schema.rel_label,
        rel_schema.target_node_label,
    )


def load_matchlinks_cartesian_product(
    neo4j_session: neo4j.Session,
    rel_schema: CartographyRelSchema,
    source_values: list[Any],
    target_values: list[Any],
    source_batch_size: int = 100,
    target_batch_size: int = 1000,
    progress_description: str | None = None,
    **kwargs: Any,
) -> int:
    """
    Create every relationship between two batches of existing nodes.

    Use this when the input means "each source should link to each target" and
    all relationship properties are constant kwargs. For row-specific mappings
    or relationship properties, use ``load_matchlinks()`` instead.

    The function keeps writes serial and splits the source and target value sets
    into bounded chunks, avoiding a large Python-side list of relationship rows.
    The defaults cap each transaction at up to 100,000 input pairs; tune them
    down if Neo4j transaction latency or memory pressure is high, and tune them
    up only after confirming the target database handles larger writes well.
    Accurate pair accounting assumes each matcher value resolves to at most one
    source node and at most one target node.

    Args:
        neo4j_session: The Neo4j session for database operations.
        rel_schema: A simple MatchLink schema with one source matcher key and
            one target matcher key.
        source_values: Values for the source matcher property.
        target_values: Values for the target matcher property.
        source_batch_size: Number of source values per write transaction.
        target_batch_size: Number of target values per write transaction.
        progress_description: Optional text used in per-batch progress logs.
        **kwargs: Query kwargs for relationship properties. Must include
            ``_sub_resource_label`` and ``_sub_resource_id`` for cleanup.

    Returns:
        The actual number of relationships matched and merged by Neo4j.
    """
    if source_batch_size <= 0:
        raise ValueError(
            f"source_batch_size must be greater than 0, got {source_batch_size}"
        )
    if target_batch_size <= 0:
        raise ValueError(
            f"target_batch_size must be greater than 0, got {target_batch_size}"
        )

    # Preserve input order for predictable batching while avoiding repeated
    # attempts for duplicated source or target values.
    unique_source_values = list(dict.fromkeys(source_values))
    unique_target_values = list(dict.fromkeys(target_values))
    if len(unique_source_values) == 0 or len(unique_target_values) == 0:
        return 0

    # MatchLink cleanup is scoped by these relationship properties via
    # GraphJob.from_matchlink(), so loaders must always populate them.
    if "_sub_resource_label" not in kwargs:
        raise ValueError(
            f"Required kwarg '_sub_resource_label' not provided for {rel_schema.rel_label}. "
            "This is needed for cleanup queries."
        )
    if "_sub_resource_id" not in kwargs:
        raise ValueError(
            f"Required kwarg '_sub_resource_id' not provided for {rel_schema.rel_label}. "
            "This is needed for cleanup queries."
        )

    ensure_indexes_for_matchlinks(neo4j_session, rel_schema)
    matchlink_query = build_matchlink_cartesian_product_query(rel_schema)
    logger.debug(f"Matchlink Cartesian product query: {matchlink_query}")

    # Bound both sides of the Cartesian product. This keeps each write transaction
    # controlled without parallelizing Neo4j writes.
    source_batches = list(batch(unique_source_values, size=source_batch_size))
    target_batches = list(batch(unique_target_values, size=target_batch_size))
    total_batches = len(source_batches) * len(target_batches)
    total_attempted_pairs = len(unique_source_values) * len(unique_target_values)
    description = (
        progress_description
        or f"{rel_schema.source_node_label} {rel_schema.rel_label} {rel_schema.target_node_label}"
    )

    relationships_loaded = 0
    attempted_pairs = 0
    batch_number = 0
    for source_batch in source_batches:
        for target_batch in target_batches:
            batch_number += 1
            batch_attempted_pairs = len(source_batch) * len(target_batch)
            started_at = time.monotonic()
            rel_count = execute_write_with_retry(
                neo4j_session,
                write_matchlink_cartesian_product_tx,
                matchlink_query,
                SourceValues=source_batch,
                TargetValues=target_batch,
                **kwargs,
            )
            relationships_loaded += rel_count
            attempted_pairs += batch_attempted_pairs
            logger.info(
                "Loaded %s batch %d/%d: source_batch_size=%d target_batch_size=%d "
                "matched_relationships=%d attempted_pairs=%d elapsed=%.2fs "
                "cumulative_relationships=%d cumulative_attempted_pairs=%d/%d.",
                description,
                batch_number,
                total_batches,
                len(source_batch),
                len(target_batch),
                rel_count,
                batch_attempted_pairs,
                time.monotonic() - started_at,
                relationships_loaded,
                attempted_pairs,
                total_attempted_pairs,
            )

    if relationships_loaded < total_attempted_pairs:
        logger.warning(
            "Loaded %d relationships for %d attempted %s pairs. Some source or target "
            "nodes were not matched.",
            relationships_loaded,
            total_attempted_pairs,
            description,
        )
    elif relationships_loaded > total_attempted_pairs:
        logger.warning(
            "Loaded %d relationships for only %d attempted %s pairs. A matcher key "
            "likely resolved to multiple nodes; relationship counts are unreliable.",
            relationships_loaded,
            total_attempted_pairs,
            description,
        )

    src_label = (rel_schema.source_node_label or "unknown").lower()
    tgt_label = rel_schema.target_node_label.lower()
    stat_handler.incr(
        f"relationship.{src_label}.{rel_schema.rel_label.lower()}.{tgt_label}.loaded",
        relationships_loaded,
    )
    logger.info(
        "Loaded %d (%s)-[%s]->(%s) relationships",
        relationships_loaded,
        rel_schema.source_node_label,
        rel_schema.rel_label,
        rel_schema.target_node_label,
    )
    return relationships_loaded
