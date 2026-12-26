import random
from dataclasses import dataclass
from functools import partial
from unittest.mock import MagicMock
from unittest.mock import patch

import neo4j.exceptions
import pytest

from cartography.client.core.tx import _buffer_error_backoff_handler
from cartography.client.core.tx import _entity_not_found_backoff_handler
from cartography.client.core.tx import _is_retryable_buffer_error
from cartography.client.core.tx import _is_retryable_client_error
from cartography.client.core.tx import _run_index_queries
from cartography.client.core.tx import _run_index_query_with_retry
from cartography.client.core.tx import _run_with_retry
from cartography.client.core.tx import ensure_indexes_for_matchlinks
from cartography.client.core.tx import execute_write_with_retry
from cartography.client.core.tx import load_matchlinks_cartesian_product
from cartography.client.core.tx import run_autocommit_query_with_retry
from cartography.models.core.common import PropertyRef
from cartography.models.core.relationships import CartographyRelProperties
from cartography.models.core.relationships import CartographyRelSchema
from cartography.models.core.relationships import LinkDirection
from cartography.models.core.relationships import make_source_node_matcher
from cartography.models.core.relationships import make_target_node_matcher
from cartography.models.core.relationships import SourceNodeMatcher
from cartography.models.core.relationships import TargetNodeMatcher


@dataclass(frozen=True)
class BulkAccessRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)
    _sub_resource_label: PropertyRef = PropertyRef(
        "_sub_resource_label", set_in_kwargs=True
    )
    _sub_resource_id: PropertyRef = PropertyRef("_sub_resource_id", set_in_kwargs=True)


@dataclass(frozen=True)
class PrincipalToS3BucketCartesianProductRel(CartographyRelSchema):
    source_node_label: str = "AWSPrincipal"
    source_node_matcher: SourceNodeMatcher = make_source_node_matcher(
        {"principal_arn": PropertyRef("principal_arn")},
    )
    target_node_label: str = "AWSS3Bucket"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"name": PropertyRef("BucketName")},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "CAN_BULK_ACCESS"
    properties: BulkAccessRelProperties = BulkAccessRelProperties()


def _create_client_error(
    code: str, message: str = "Test error"
) -> neo4j.exceptions.ClientError:
    """Helper to create a ClientError with a specific code."""
    exc = neo4j.exceptions.ClientError(message)
    # Set the code attribute (this is how Neo4j driver sets it internally)
    object.__setattr__(exc, "_neo4j_code", code)
    return exc


def _create_database_error(message: str) -> neo4j.exceptions.DatabaseError:
    exc = neo4j.exceptions.DatabaseError(message)
    object.__setattr__(
        exc, "_neo4j_code", "Neo.DatabaseError.Statement.ExecutionFailed"
    )
    object.__setattr__(exc, "_message", message)
    return exc


def _create_deadlock_error() -> neo4j.exceptions.TransientError:
    exc = neo4j.exceptions.TransientError("deadlock detected")
    object.__setattr__(
        exc, "_neo4j_code", "Neo.TransientError.Transaction.DeadlockDetected"
    )
    return exc


def _failed_result() -> neo4j.exceptions.ResultFailedError:
    return neo4j.exceptions.ResultFailedError(MagicMock(), "The result has failed.")


def _failing_once(fail):
    """A write whose first attempt fails the way ``fail`` does and whose second succeeds."""
    attempts = []

    def write():
        attempts.append("attempt")
        if len(attempts) == 1:
            fail()
        return "success"

    write.attempts = attempts
    return write


def _driver_rolls_back(transaction_function, server_failure):
    """
    Run a transaction function the way the driver's managed transaction does.

    The driver rolls back when the function raises, and the rollback reads the result
    that failed with ``server_failure``, which raises a failed result in its place.
    """
    try:
        transaction_function()
    except Exception:
        raise _failed_result() from server_failure


def _cartesian_product_rel_schema() -> PrincipalToS3BucketCartesianProductRel:
    return PrincipalToS3BucketCartesianProductRel()


# Tests for _is_retryable_client_error


def test_entity_not_found_is_retryable():
    """EntityNotFound errors should be retryable."""
    exc = _create_client_error("Neo.ClientError.Statement.EntityNotFound")
    assert _is_retryable_client_error(exc) is True


def test_other_client_errors_not_retryable():
    """Other ClientErrors should NOT be retryable."""
    exc = _create_client_error("Neo.ClientError.Statement.SyntaxError")
    assert _is_retryable_client_error(exc) is False


def test_non_client_error_not_retryable():
    """Non-ClientError exceptions should NOT be retryable."""
    exc = ValueError("some error")
    assert _is_retryable_client_error(exc) is False


# Tests for _entity_not_found_backoff_handler


@patch("cartography.client.core.tx.logger")
def test_logs_entity_not_found_with_valid_wait(mock_logger):
    """Should log warning for EntityNotFound with valid wait time."""
    exc = _create_client_error("Neo.ClientError.Statement.EntityNotFound")
    details = {
        "exception": exc,
        "tries": 2,
        "wait": 1.5,
        "target": "test_function",
    }
    _entity_not_found_backoff_handler(details)

    mock_logger.warning.assert_called_once()
    call_args = mock_logger.warning.call_args[0][0]
    assert "EntityNotFound retry 2/5" in call_args
    assert "1.5" in call_args


@patch("cartography.client.core.tx.logger")
def test_logs_entity_not_found_first_encounter(mock_logger):
    """Should log clear message on first EntityNotFound encounter."""
    exc = _create_client_error("Neo.ClientError.Statement.EntityNotFound")
    details = {
        "exception": exc,
        "tries": 1,
        "wait": 1.0,
        "target": "test_function",
    }
    _entity_not_found_backoff_handler(details)

    mock_logger.warning.assert_called_once()
    call_args = mock_logger.warning.call_args[0][0]
    assert "Encountered EntityNotFound error (attempt 1/5)" in call_args
    assert "This is expected during concurrent write operations" in call_args


@patch("cartography.client.core.tx.logger")
def test_logs_entity_not_found_with_none_wait(mock_logger):
    """Should handle None wait gracefully and log 'unknown'."""
    exc = _create_client_error("Neo.ClientError.Statement.EntityNotFound")
    details = {
        "exception": exc,
        "tries": 2,
        "wait": None,
        "target": "test_function",
    }
    _entity_not_found_backoff_handler(details)

    mock_logger.warning.assert_called_once()
    call_args = mock_logger.warning.call_args[0][0]
    assert "unknown" in call_args


@patch("cartography.client.core.tx.backoff_handler")
@patch("cartography.client.core.tx.logger")
def test_falls_back_to_standard_handler_for_other_errors(
    mock_logger, mock_backoff_handler
):
    """Should use standard backoff handler for non-EntityNotFound errors."""
    exc = ValueError("some error")
    details = {
        "exception": exc,
        "tries": 2,
        "wait": 1.5,
        "target": "test_function",
    }
    _entity_not_found_backoff_handler(details)

    # Should not log EntityNotFound warning
    mock_logger.warning.assert_not_called()
    # Should call standard backoff handler
    mock_backoff_handler.assert_called_once_with(details)


# Tests for _run_with_retry


def test_succeeds_on_first_try():
    """Should return result immediately if operation succeeds."""
    operation = MagicMock(return_value="success")
    result = _run_with_retry(operation, "test_target")

    assert result == "success"
    operation.assert_called_once()


@patch("cartography.client.core.tx.logger")
@patch("cartography.client.core.tx.time.sleep")
def test_retries_entity_not_found_error(mock_sleep, mock_logger):
    """Should retry EntityNotFound errors up to MAX_RETRIES times."""
    operation = MagicMock()
    # Fail twice with EntityNotFound, then succeed
    operation.side_effect = [
        _create_client_error("Neo.ClientError.Statement.EntityNotFound"),
        _create_client_error("Neo.ClientError.Statement.EntityNotFound"),
        "success",
    ]

    result = _run_with_retry(operation, "test_target")

    assert result == "success"
    assert operation.call_count == 3
    assert mock_sleep.call_count == 2

    # Should log success after recovery
    success_logs = [
        call
        for call in mock_logger.info.call_args_list
        if "Successfully recovered from EntityNotFound" in str(call)
    ]
    assert len(success_logs) == 1


@pytest.mark.parametrize(
    "error",
    [
        _create_client_error("Neo.ClientError.Statement.SyntaxError"),
        _create_database_error(
            "The database neo4j is in read-only mode on this Neo4j server"
        ),
    ],
    ids=["syntax-error", "read-only-database"],
)
def test_raises_non_retryable_error_immediately(error):
    """Should raise errors that a retry cannot fix without retrying."""
    operation = MagicMock()
    operation.side_effect = error

    with pytest.raises(type(error)):
        _run_with_retry(operation, "test_target")

    # Should only be called once (no retries)
    operation.assert_called_once()


@patch("cartography.client.core.tx.time.sleep")
def test_raises_after_max_entity_not_found_retries(mock_sleep):
    """Should raise EntityNotFound error after MAX_RETRIES attempts."""
    operation = MagicMock()
    # Fail all attempts with EntityNotFound
    operation.side_effect = _create_client_error(
        "Neo.ClientError.Statement.EntityNotFound"
    )

    with pytest.raises(neo4j.exceptions.ClientError):
        _run_with_retry(operation, "test_target")

    # Should try MAX_ENTITY_NOT_FOUND_RETRIES (5) times
    assert operation.call_count == 5


@pytest.mark.parametrize(
    "error",
    [
        neo4j.exceptions.ServiceUnavailable("Connection lost"),
        _create_database_error(
            "org.neo4j.io.pagecache.impl.FileIsNotMappedException: "
            "File has been unmapped: /data/databases/neo4j/schema/index/range-1.0/1/index-1"
        ),
    ],
    ids=["service-unavailable", "store-file-unmapped"],
)
@patch("cartography.client.core.tx.time.sleep")
def test_retries_network_errors(mock_sleep, error):
    """Should retry errors raised while the database is briefly unreachable."""
    operation = MagicMock()
    operation.side_effect = [error, "success"]

    result = _run_with_retry(operation, "test_target")

    assert result == "success"
    assert operation.call_count == 2
    mock_sleep.assert_called_once()


@patch("cartography.client.core.tx.time.sleep")
def test_recovers_after_more_deadlocks_than_the_network_budget_allows(mock_sleep):
    operation = MagicMock()
    operation.side_effect = [_create_deadlock_error()] * 9 + ["success"]

    assert _run_with_retry(operation, "test_target") == "success"


@patch("cartography.client.core.tx.time.sleep")
def test_gives_up_after_ten_deadlocks(mock_sleep):
    operation = MagicMock()
    operation.side_effect = _create_deadlock_error()

    with pytest.raises(neo4j.exceptions.TransientError):
        _run_with_retry(operation, "test_target")

    assert operation.call_count == 10


@patch("cartography.client.core.tx.time.sleep")
def test_transient_error_that_is_not_a_deadlock_keeps_the_network_budget(mock_sleep):
    operation = MagicMock()
    operation.side_effect = neo4j.exceptions.TransientError("database is busy")

    with pytest.raises(neo4j.exceptions.TransientError):
        _run_with_retry(operation, "test_target")

    assert operation.call_count == 5


@pytest.fixture
def seeded_random():
    state = random.getstate()
    random.seed(0)
    yield
    random.setstate(state)


@patch("cartography.client.core.tx.time.sleep")
def test_waits_a_random_time_under_a_capped_ceiling_after_each_deadlock(
    mock_sleep, seeded_random
):
    operation = MagicMock()
    operation.side_effect = [_create_deadlock_error()] * 9 + ["success"]

    _run_with_retry(operation, "test_target")

    # The ceilings are 1, 2, 4, 8, 16, then 30 for every later wait.
    assert [call.args[0] for call in mock_sleep.call_args_list] == pytest.approx(
        [0.844, 1.516, 1.682, 2.071, 8.180, 12.148, 23.514, 9.099, 14.298],
        abs=0.001,
    )


@patch("cartography.client.core.tx.time.sleep")
def test_deadlocks_do_not_spend_the_network_budget(mock_sleep):
    network_error = neo4j.exceptions.ServiceUnavailable("Connection lost")
    operation = MagicMock()
    operation.side_effect = [
        *[_create_deadlock_error()] * 5,
        *[network_error] * 4,
        *[_create_deadlock_error()] * 4,
        "success",
    ]

    assert _run_with_retry(operation, "test_target") == "success"


@patch("cartography.client.core.tx.time.sleep")
def test_deadlocks_do_not_refill_the_network_budget(mock_sleep):
    network_error = neo4j.exceptions.ServiceUnavailable("Connection lost")
    operation = MagicMock()
    operation.side_effect = [
        *[network_error] * 4,
        *[_create_deadlock_error()] * 9,
        network_error,
    ]

    with pytest.raises(neo4j.exceptions.ServiceUnavailable):
        _run_with_retry(operation, "test_target")

    assert operation.call_count == 14


@patch("cartography.client.core.tx.time.sleep")
def test_network_errors_do_not_refill_the_deadlock_budget(mock_sleep):
    network_error = neo4j.exceptions.ServiceUnavailable("Connection lost")
    operation = MagicMock()
    operation.side_effect = [
        *[_create_deadlock_error()] * 9,
        *[network_error] * 4,
        _create_deadlock_error(),
    ]

    with pytest.raises(neo4j.exceptions.TransientError):
        _run_with_retry(operation, "test_target")

    assert operation.call_count == 14


def _query_fails_as_it_starts(server_failure):
    def transaction_function():
        raise server_failure

    _driver_rolls_back(transaction_function, server_failure)


def _cleanup_reads_the_failed_result(server_failure):
    def transaction_function():
        try:
            raise server_failure
        finally:
            raise _failed_result() from server_failure

    _driver_rolls_back(transaction_function, server_failure)


def _cleanup_runs_another_query(server_failure):
    def transaction_function():
        try:
            raise server_failure
        finally:
            raise neo4j.exceptions.TransactionError(
                MagicMock(), "Transaction failed"
            ) from server_failure

    _driver_rolls_back(transaction_function, server_failure)


def _failed_result_is_read_later(server_failure):
    raise _failed_result() from server_failure


@pytest.mark.parametrize(
    ("fail", "server_failure"),
    [
        (_query_fails_as_it_starts, _create_deadlock_error()),
        (
            _query_fails_as_it_starts,
            _create_client_error("Neo.ClientError.Statement.EntityNotFound"),
        ),
        (_cleanup_reads_the_failed_result, _create_deadlock_error()),
        (_cleanup_runs_another_query, _create_deadlock_error()),
        (_failed_result_is_read_later, _create_deadlock_error()),
    ],
    ids=[
        "deadlock-as-the-query-starts",
        "entity-not-found-as-the-query-starts",
        "cleanup-reads-the-failed-result",
        "cleanup-runs-another-query",
        "failed-result-read-later",
    ],
)
@patch("cartography.client.core.tx.time.sleep")
def test_retries_server_failure_the_driver_raises_as_a_failed_result(
    mock_sleep, fail, server_failure
):
    write = _failing_once(partial(fail, server_failure))

    assert _run_with_retry(write, "test_target") == "success"
    assert len(write.attempts) == 2


def _transaction_function_raises_its_own_error(server_failure):
    def transaction_function():
        try:
            raise server_failure
        except neo4j.exceptions.Neo4jError:
            raise ValueError("abort this operation")

    _driver_rolls_back(transaction_function, server_failure)


def _transaction_function_raises_its_own_error_from_the_failure(server_failure):
    def transaction_function():
        try:
            raise server_failure
        except neo4j.exceptions.Neo4jError as failure:
            raise ValueError("abort this operation") from failure

    _driver_rolls_back(transaction_function, server_failure)


def _transaction_function_raises_a_driver_error_from_the_failure(server_failure):
    def transaction_function():
        try:
            raise server_failure
        except neo4j.exceptions.Neo4jError as failure:
            raise neo4j.exceptions.ConfigurationError("ingestion aborted") from failure

    _driver_rolls_back(transaction_function, server_failure)


def _cleanup_reads_a_result_that_failed_for_another_reason(server_failure):
    def transaction_function():
        try:
            raise server_failure
        finally:
            raise _failed_result() from _create_client_error(
                "Neo.ClientError.Statement.SyntaxError"
            )

    _driver_rolls_back(transaction_function, server_failure)


def _failed_result_is_its_own_context(server_failure):
    failed_result = _failed_result()
    failed_result.__cause__ = server_failure
    failed_result.__context__ = failed_result
    raise failed_result


@pytest.mark.parametrize(
    ("fail", "failure"),
    [
        (_transaction_function_raises_its_own_error, _create_deadlock_error()),
        (
            _transaction_function_raises_its_own_error_from_the_failure,
            _create_deadlock_error(),
        ),
        (
            _transaction_function_raises_a_driver_error_from_the_failure,
            _create_deadlock_error(),
        ),
        (
            _cleanup_reads_a_result_that_failed_for_another_reason,
            _create_deadlock_error(),
        ),
        (_failed_result_is_its_own_context, _create_deadlock_error()),
        (_failed_result_is_read_later, KeyError("not a server failure")),
        (_failed_result_is_read_later, None),
    ],
    ids=[
        "transaction-function-raised-its-own-error",
        "transaction-function-raised-its-own-error-from-the-failure",
        "transaction-function-raised-a-driver-error-from-the-failure",
        "cleanup-read-a-result-that-failed-for-another-reason",
        "failed-result-is-its-own-context",
        "failure-outside-the-server",
        "no-failure-behind-it",
    ],
)
def test_does_not_retry_a_failed_result_that_hides_no_single_server_failure(
    fail, failure
):
    write = _failing_once(partial(fail, failure))

    with pytest.raises(neo4j.exceptions.ResultFailedError):
        _run_with_retry(write, "test_target")

    assert len(write.attempts) == 1


def test_raises_the_server_failure_a_retry_cannot_fix_in_place_of_the_failed_result():
    syntax_error = _create_client_error("Neo.ClientError.Statement.SyntaxError")
    write = _failing_once(partial(_query_fails_as_it_starts, syntax_error))

    with pytest.raises(neo4j.exceptions.ClientError):
        _run_with_retry(write, "test_target")

    assert len(write.attempts) == 1


# Tests for execute_write_with_retry


@patch("cartography.client.core.tx._run_with_retry")
def test_execute_write_with_retry_calls_run_with_retry(mock_run_with_retry):
    """Should call _run_with_retry with correct arguments."""
    mock_session = MagicMock()
    mock_tx_func = MagicMock()
    mock_run_with_retry.return_value = "result"

    result = execute_write_with_retry(
        mock_session,
        mock_tx_func,
        "arg1",
        "arg2",
        kwarg1="value1",
    )

    assert result == "result"
    mock_run_with_retry.assert_called_once()
    # Verify the operation function was created correctly
    operation_func = mock_run_with_retry.call_args[0][0]

    # Execute the operation to verify it calls execute_write correctly
    operation_func()
    mock_session.execute_write.assert_called_once_with(
        mock_tx_func,
        "arg1",
        "arg2",
        kwarg1="value1",
    )


def test_load_matchlinks_cartesian_product_empty_input_short_circuits():
    # Arrange
    rel_schema = _cartesian_product_rel_schema()
    mock_session = MagicMock()

    # Act
    with patch(
        "cartography.client.core.tx.ensure_indexes_for_matchlinks"
    ) as mock_ensure:
        result = load_matchlinks_cartesian_product(
            mock_session,
            rel_schema,
            [],
            ["bucket-1"],
        )

    # Assert
    assert result == 0
    mock_ensure.assert_not_called()


def test_load_matchlinks_cartesian_product_rejects_invalid_batch_sizes():
    # Arrange
    rel_schema = _cartesian_product_rel_schema()
    mock_session = MagicMock()

    # Act and assert
    with pytest.raises(ValueError, match="source_batch_size must be greater than 0"):
        load_matchlinks_cartesian_product(
            mock_session,
            rel_schema,
            ["principal-1"],
            ["bucket-1"],
            source_batch_size=0,
            lastupdated=1,
            _sub_resource_label="AWSAccount",
            _sub_resource_id="1234",
        )

    # Act and assert
    with pytest.raises(ValueError, match="target_batch_size must be greater than 0"):
        load_matchlinks_cartesian_product(
            mock_session,
            rel_schema,
            ["principal-1"],
            ["bucket-1"],
            target_batch_size=0,
            lastupdated=1,
            _sub_resource_label="AWSAccount",
            _sub_resource_id="1234",
        )


def test_load_matchlinks_cartesian_product_requires_cleanup_kwargs():
    # Arrange
    rel_schema = _cartesian_product_rel_schema()
    mock_session = MagicMock()

    # Act and assert
    with pytest.raises(
        ValueError, match="Required kwarg '_sub_resource_label' not provided"
    ):
        load_matchlinks_cartesian_product(
            mock_session,
            rel_schema,
            ["principal-1"],
            ["bucket-1"],
            lastupdated=1,
            _sub_resource_id="1234",
        )

    # Act and assert
    with pytest.raises(
        ValueError, match="Required kwarg '_sub_resource_id' not provided"
    ):
        load_matchlinks_cartesian_product(
            mock_session,
            rel_schema,
            ["principal-1"],
            ["bucket-1"],
            lastupdated=1,
            _sub_resource_label="AWSAccount",
        )


def test_load_matchlinks_cartesian_product_batches_and_records_metrics(caplog):
    # Arrange
    rel_schema = _cartesian_product_rel_schema()
    mock_session = MagicMock()

    def fake_execute_write(_session, _tx_func, _query, **kwargs):
        return len(kwargs["SourceValues"]) * len(kwargs["TargetValues"])

    # Act
    with (
        patch(
            "cartography.client.core.tx.ensure_indexes_for_matchlinks"
        ) as mock_ensure,
        patch(
            "cartography.client.core.tx.build_matchlink_cartesian_product_query",
            return_value="QUERY",
        ) as mock_build_query,
        patch(
            "cartography.client.core.tx.execute_write_with_retry",
            side_effect=fake_execute_write,
        ) as mock_execute_write,
        patch("cartography.client.core.tx.stat_handler") as mock_stat_handler,
        caplog.at_level("INFO"),
    ):
        result = load_matchlinks_cartesian_product(
            mock_session,
            rel_schema,
            ["principal-1", "principal-2", "principal-1", "principal-3"],
            ["bucket-1", "bucket-2", "bucket-3", "bucket-4"],
            source_batch_size=2,
            target_batch_size=3,
            progress_description="bulk permission test",
            lastupdated=1,
            _sub_resource_label="AWSAccount",
            _sub_resource_id="1234",
        )

    # Assert
    assert result == 12
    mock_ensure.assert_called_once_with(mock_session, rel_schema)
    mock_build_query.assert_called_once_with(rel_schema)
    assert mock_execute_write.call_count == 4
    assert mock_execute_write.call_args_list[0].kwargs["SourceValues"] == [
        "principal-1",
        "principal-2",
    ]
    assert mock_execute_write.call_args_list[0].kwargs["TargetValues"] == [
        "bucket-1",
        "bucket-2",
        "bucket-3",
    ]
    mock_stat_handler.incr.assert_called_once_with(
        "relationship.awsprincipal.can_bulk_access.awss3bucket.loaded",
        12,
    )
    assert any(
        "Loaded bulk permission test batch 4/4" in r.message for r in caplog.records
    )


def test_load_matchlinks_cartesian_product_warns_when_nodes_do_not_match(caplog):
    # Arrange
    rel_schema = _cartesian_product_rel_schema()
    mock_session = MagicMock()

    # Act
    with (
        patch("cartography.client.core.tx.ensure_indexes_for_matchlinks"),
        patch(
            "cartography.client.core.tx.build_matchlink_cartesian_product_query",
            return_value="QUERY",
        ),
        patch("cartography.client.core.tx.execute_write_with_retry", return_value=3),
        patch("cartography.client.core.tx.stat_handler"),
        caplog.at_level("WARNING"),
    ):
        result = load_matchlinks_cartesian_product(
            mock_session,
            rel_schema,
            ["principal-1", "principal-2"],
            ["bucket-1", "bucket-2"],
            progress_description="partial bulk permission test",
            lastupdated=1,
            _sub_resource_label="AWSAccount",
            _sub_resource_id="1234",
        )

    # Assert
    assert result == 3
    warning_records = [
        r
        for r in caplog.records
        if "Some source or target nodes were not matched" in r.message
    ]
    assert len(warning_records) == 1


def test_load_matchlinks_cartesian_product_warns_when_matcher_values_are_not_unique(
    caplog,
):
    # Arrange
    rel_schema = _cartesian_product_rel_schema()
    mock_session = MagicMock()

    # Act
    with (
        patch("cartography.client.core.tx.ensure_indexes_for_matchlinks"),
        patch(
            "cartography.client.core.tx.build_matchlink_cartesian_product_query",
            return_value="QUERY",
        ),
        patch("cartography.client.core.tx.execute_write_with_retry", return_value=5),
        patch("cartography.client.core.tx.stat_handler"),
        caplog.at_level("WARNING"),
    ):
        result = load_matchlinks_cartesian_product(
            mock_session,
            rel_schema,
            ["principal-1", "principal-2"],
            ["bucket-1", "bucket-2"],
            progress_description="duplicate matcher test",
            lastupdated=1,
            _sub_resource_label="AWSAccount",
            _sub_resource_id="1234",
        )

    # Assert
    assert result == 5
    warning_records = [
        r
        for r in caplog.records
        if "A matcher key likely resolved to multiple nodes" in r.message
    ]
    assert len(warning_records) == 1


# Integration tests simulating real-world concurrent write scenarios


@patch("cartography.client.core.tx.time.sleep")
def test_simulates_concurrent_gcp_firewall_write_conflict(mock_sleep):
    """
    Simulates the scenario from the bug report where GCP firewall ingestion
    encounters EntityNotFound due to concurrent writes.

    This happens when:
    1. Thread A references a VPC node
    2. Thread B deletes that VPC node
    3. Thread A tries to use the VPC reference and gets EntityNotFound

    See: https://github.com/neo4j/neo4j/issues/6823
    """
    mock_session = MagicMock()

    # Simulate the transaction function that failed in production
    def _load_gcp_ingress_firewalls_tx(tx, fw_list, update_tag):
        # Simulate tx.run() that encounters EntityNotFound on first try
        # due to concurrent deletion of a VPC node
        if not hasattr(tx, "_attempt_count"):
            tx._attempt_count = 0
        tx._attempt_count += 1

        if tx._attempt_count == 1:
            # First attempt: EntityNotFound (concurrent thread deleted VPC)
            raise _create_client_error(
                "Neo.ClientError.Statement.EntityNotFound",
                "Unable to load NODE 4:f6d9b629-13b2-4228-a20f-26750e73c219:352103.",
            )
        else:
            # Second attempt: success (VPC recreated or transaction retried)
            return "success"

    # Setup mock transaction
    mock_tx = MagicMock()
    mock_tx._attempt_count = 0
    mock_session.execute_write.side_effect = lambda func, *args, **kwargs: func(
        mock_tx, *args, **kwargs
    )

    # Execute with retry
    result = execute_write_with_retry(
        mock_session,
        _load_gcp_ingress_firewalls_tx,
        [{"id": "fw-123"}],
        12345,
    )

    # Should succeed after retry
    assert result == "success"
    assert mock_session.execute_write.call_count == 2
    mock_sleep.assert_called_once()  # Should have backed off once


@patch("cartography.client.core.tx.time.sleep")
def test_retries_with_exponential_backoff(mock_sleep):
    """Verify that retries use exponential backoff delays."""
    mock_session = MagicMock()

    call_count = 0

    def failing_tx(tx):
        nonlocal call_count
        call_count += 1
        if call_count < 4:
            raise _create_client_error("Neo.ClientError.Statement.EntityNotFound")
        return "success"

    mock_session.execute_write.side_effect = failing_tx

    result = execute_write_with_retry(mock_session, lambda tx: failing_tx(tx))

    assert result == "success"
    assert [call.args[0] for call in mock_sleep.call_args_list] == [1, 2, 4]


def test_client_error_with_none_code():
    """Should handle ClientError with None code gracefully."""
    # Create a ClientError without setting the code (simulates locally-created error)
    exc = neo4j.exceptions.ClientError("Test error")
    # Don't set _neo4j_code, so it defaults to None

    # Should return False (not retryable)
    assert _is_retryable_client_error(exc) is False


@patch("cartography.client.core.tx.time.sleep")
def test_network_errors_max_retries(mock_sleep):
    """Should raise network error after MAX_RETRIES attempts."""
    operation = MagicMock()
    # Fail all attempts with network error
    operation.side_effect = neo4j.exceptions.ServiceUnavailable("Connection lost")

    with pytest.raises(neo4j.exceptions.ServiceUnavailable):
        _run_with_retry(operation, "test_target")

    # Should try MAX_NETWORK_RETRIES (5) times
    assert operation.call_count == 5


class _FakeClock:
    def __init__(self):
        self.now = 0.0
        self.waits = []

    def monotonic(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds
        self.waits.append(seconds)


@pytest.fixture
def clock():
    fake = _FakeClock()
    with patch("cartography.client.core.tx.time", fake):
        yield fake


def _no_writer_error():
    return neo4j.exceptions.SessionExpired(
        "Failed to obtain connection towards 'WRITE' server."
    )


def test_autocommit_query_waits_out_a_two_minute_writer_outage(clock):
    summary = MagicMock()

    def run(query, parameters):
        if clock.now < 120:
            raise _no_writer_error()
        return MagicMock(consume=MagicMock(return_value=summary))

    session = MagicMock(run=run)

    assert run_autocommit_query_with_retry(session, "RETURN 1", {}) is summary
    # The capped wait keeps the query from sitting idle long after the writer is back.
    assert max(clock.waits) == 30


def test_autocommit_query_gives_up_on_a_writer_outage_after_five_minutes(clock):
    session = MagicMock()
    session.run.side_effect = _no_writer_error()

    with pytest.raises(neo4j.exceptions.SessionExpired):
        run_autocommit_query_with_retry(session, "RETURN 1", {})

    assert 300 <= clock.now <= 330


def test_autocommit_query_retries_when_connections_drop_after_long_runs(clock):
    summary = MagicMock()
    runs = 0

    def run(query, parameters):
        nonlocal runs
        runs += 1
        clock.now += 400
        if runs < 5:
            raise neo4j.exceptions.SessionExpired("Connection lost")
        return MagicMock(consume=MagicMock(return_value=summary))

    session = MagicMock(run=run)

    assert run_autocommit_query_with_retry(session, "RETURN 1", {}) is summary


@pytest.mark.parametrize(
    "earlier_error",
    [
        neo4j.exceptions.TransientError("memory pool is full"),
        neo4j.exceptions.SessionExpired("Connection lost"),
    ],
    ids=["memory_error", "dropped_connection"],
)
def test_autocommit_query_waits_out_an_outage_long_after_an_earlier_error(
    clock, earlier_error
):
    summary = MagicMock()
    runs = 0
    outage_started = None

    def run(query, parameters):
        nonlocal runs, outage_started
        runs += 1
        if runs == 1:
            raise earlier_error
        if runs == 2:
            clock.now += 400
            outage_started = clock.now
            raise neo4j.exceptions.SessionExpired("Connection lost")
        if clock.now < outage_started + 120:
            raise _no_writer_error()
        return MagicMock(consume=MagicMock(return_value=summary))

    session = MagicMock(run=run)

    assert run_autocommit_query_with_retry(session, "RETURN 1", {}) is summary


def test_managed_write_keeps_five_attempts_when_long_and_short_failures_mix(clock):
    # The driver retries a managed write itself, so one attempt can take five minutes.
    durations = iter([300, 0, 300, 0, 300, 0, 300, 0, 300])

    def write():
        clock.now += next(durations)
        raise _no_writer_error()

    operation = MagicMock(side_effect=write)

    with pytest.raises(neo4j.exceptions.SessionExpired):
        _run_with_retry(operation, "test_target")

    assert operation.call_count == 5


def test_autocommit_query_gives_up_when_every_long_run_loses_its_connection(clock):
    session = MagicMock()

    def run(query, parameters):
        clock.now += 400
        raise neo4j.exceptions.SessionExpired("Connection lost")

    session.run.side_effect = run

    with pytest.raises(neo4j.exceptions.SessionExpired):
        run_autocommit_query_with_retry(session, "RETURN 1", {})

    assert session.run.call_count == 5


def test_autocommit_query_does_not_keep_retrying_a_server_that_is_up(clock):
    session = MagicMock()
    session.run.side_effect = neo4j.exceptions.TransientError("memory pool is full")

    with pytest.raises(neo4j.exceptions.TransientError):
        run_autocommit_query_with_retry(session, "RETURN 1", {})

    assert session.run.call_count == 5


@patch("cartography.client.core.tx.logger")
@patch("cartography.client.core.tx.time.sleep")
def test_network_error_recovery_logging(mock_sleep, mock_logger):
    """Should log successful recovery from network errors."""
    operation = MagicMock()
    # Fail twice with network error, then succeed
    operation.side_effect = [
        neo4j.exceptions.ServiceUnavailable("Connection lost"),
        neo4j.exceptions.ServiceUnavailable("Connection lost"),
        "success",
    ]

    result = _run_with_retry(operation, "test_target")

    assert result == "success"
    assert operation.call_count == 3
    assert mock_sleep.call_count == 2

    # Should log success after recovery from network errors
    success_logs = [
        call
        for call in mock_logger.info.call_args_list
        if "Successfully recovered from network error" in str(call)
    ]
    assert len(success_logs) == 1


# Tests for _run_index_query_with_retry


@patch("cartography.client.core.tx.logger")
def test_run_index_query_ignores_equivalent_schema_rule_already_exists(mock_logger):
    """
    Should ignore EquivalentSchemaRuleAlreadyExists errors during parallel sync.

    This error occurs when multiple parallel sync operations attempt to create
    the same index simultaneously. Even though we use CREATE INDEX IF NOT EXISTS,
    Neo4j has a race condition where concurrent index creation can fail if another
    session creates the index between the existence check and the actual creation.
    """
    mock_session = MagicMock()
    mock_session.run.side_effect = _create_client_error(
        "Neo.ClientError.Schema.EquivalentSchemaRuleAlreadyExists",
        "An equivalent index already exists, 'Index( id=619, name='index_164cdc93', "
        "type='RANGE', schema=(:GCPPolicyBinding {id}), indexProvider='range-1.0' )'.",
    )

    # Should NOT raise an exception
    _run_index_query_with_retry(mock_session, "CREATE INDEX IF NOT EXISTS ...")

    # Should log at debug level
    mock_logger.debug.assert_called_once()
    call_args = mock_logger.debug.call_args[0][0]
    assert "Index already exists" in call_args
    assert "parallel sync" in call_args


def test_run_index_query_raises_other_client_errors():
    """Should raise other ClientErrors that are not EquivalentSchemaRuleAlreadyExists."""
    mock_session = MagicMock()
    mock_session.run.side_effect = _create_client_error(
        "Neo.ClientError.Statement.SyntaxError",
        "Invalid syntax",
    )

    with pytest.raises(neo4j.exceptions.ClientError) as exc_info:
        _run_index_query_with_retry(mock_session, "CREATE INDEX IF NOT EXISTS ...")

    assert exc_info.value.code == "Neo.ClientError.Statement.SyntaxError"


def test_run_index_query_succeeds_normally():
    """Should execute index query successfully when no error occurs."""
    mock_session = MagicMock()
    mock_session.run.return_value = MagicMock()

    # Should NOT raise an exception
    _run_index_query_with_retry(mock_session, "CREATE INDEX IF NOT EXISTS ...")

    mock_session.run.assert_called_once_with("CREATE INDEX IF NOT EXISTS ...")
    mock_session.run.return_value.consume.assert_called_once_with()


def test_run_index_query_handles_errors_raised_on_consume():
    # Arrange: auto-commit errors can surface on consume, so they must stay inside
    # the retry.
    already_exists = MagicMock()
    already_exists.consume.side_effect = _create_client_error(
        "Neo.ClientError.Schema.EquivalentSchemaRuleAlreadyExists",
        "An equivalent index already exists.",
    )
    mock_session = MagicMock()
    mock_session.run.return_value = already_exists

    # Act
    _run_index_query_with_retry(mock_session, "CREATE INDEX IF NOT EXISTS ...")

    # Assert
    mock_session.run.assert_called_once_with("CREATE INDEX IF NOT EXISTS ...")
    already_exists.consume.assert_called_once_with()


@patch("time.sleep")
def test_run_index_query_retries_transient_error_raised_on_consume(mock_sleep):
    # Arrange
    transient = MagicMock()
    transient.consume.side_effect = neo4j.exceptions.TransientError("busy")
    mock_session = MagicMock()
    mock_session.run.side_effect = [transient, MagicMock()]

    # Act
    _run_index_query_with_retry(mock_session, "CREATE INDEX IF NOT EXISTS ...")

    # Assert
    assert mock_session.run.call_count == 2


def test_run_index_query_does_not_retry_client_error_raised_on_consume():
    # Arrange
    failing = MagicMock()
    failing.consume.side_effect = _create_client_error(
        "Neo.ClientError.Statement.SyntaxError",
        "Invalid syntax",
    )
    mock_session = MagicMock()
    mock_session.run.return_value = failing

    # Act
    with pytest.raises(neo4j.exceptions.ClientError):
        _run_index_query_with_retry(mock_session, "CREATE INDEX IF NOT EXISTS ...")

    # Assert
    assert mock_session.run.call_count == 1


@patch("time.sleep")
def test_run_index_query_gives_up_after_bounded_retries(mock_sleep):
    # Arrange
    transient = MagicMock()
    transient.consume.side_effect = neo4j.exceptions.TransientError("busy")
    mock_session = MagicMock()
    mock_session.run.return_value = transient

    # Act
    with pytest.raises(neo4j.exceptions.TransientError):
        _run_index_query_with_retry(mock_session, "CREATE INDEX IF NOT EXISTS ...")

    # Assert
    assert mock_session.run.call_count == 5
    assert mock_sleep.call_count == 4


# Tests for ensure_indexes_for_matchlinks / _run_index_queries


def test_index_queries_run_once_per_session():
    # Arrange
    session = MagicMock()
    other_session = MagicMock()
    rel_schema = PrincipalToS3BucketCartesianProductRel()

    # Act
    ensure_indexes_for_matchlinks(session, rel_schema)
    ensure_indexes_for_matchlinks(session, rel_schema)
    ensure_indexes_for_matchlinks(other_session, rel_schema)

    # Assert: a second call on the same session issues nothing; a new session does.
    queries = [call.args[0] for call in session.run.call_args_list]
    assert queries
    assert len(queries) == len(set(queries))
    assert [call.args[0] for call in other_session.run.call_args_list] == queries


def test_failed_index_query_is_retried_on_next_call():
    # Arrange
    session = MagicMock()
    session.run.side_effect = [
        _create_client_error("Neo.ClientError.Statement.SyntaxError", "boom"),
        MagicMock(),
    ]

    # Act
    with pytest.raises(neo4j.exceptions.ClientError):
        _run_index_queries(session, ["CREATE INDEX IF NOT EXISTS q"])
    _run_index_queries(session, ["CREATE INDEX IF NOT EXISTS q"])

    # Assert: the failure was not cached as done.
    assert session.run.call_count == 2


def test_index_query_failing_on_consume_is_not_cached():
    # Arrange
    failing = MagicMock()
    failing.consume.side_effect = _create_client_error(
        "Neo.ClientError.Statement.SyntaxError", "boom"
    )
    session = MagicMock()
    session.run.side_effect = [failing, MagicMock()]

    # Act
    with pytest.raises(neo4j.exceptions.ClientError):
        _run_index_queries(session, ["CREATE INDEX IF NOT EXISTS q"])
    _run_index_queries(session, ["CREATE INDEX IF NOT EXISTS q"])

    # Assert: an error that only surfaces on consume keeps the query uncached.
    assert session.run.call_count == 2


# Tests for _is_retryable_buffer_error


def test_buffer_error_with_cannot_be_resized_is_retryable():
    """BufferError with 'cannot be re-sized' should be retryable."""
    exc = BufferError("Existing exports of data: object cannot be re-sized")
    assert _is_retryable_buffer_error(exc) is True


def test_buffer_error_without_cannot_be_resized_not_retryable():
    """BufferError without 'cannot be re-sized' should NOT be retryable."""
    exc = BufferError("some other buffer error")
    assert _is_retryable_buffer_error(exc) is False


def test_non_buffer_error_not_retryable_for_buffer_check():
    """Non-BufferError exceptions should NOT be retryable for buffer error check."""
    exc = ValueError("some error")
    assert _is_retryable_buffer_error(exc) is False


# Tests for _buffer_error_backoff_handler


@patch("cartography.client.core.tx.logger")
def test_logs_buffer_error_with_valid_wait(mock_logger):
    """Should log warning for BufferError with valid wait time."""
    exc = BufferError("Existing exports of data: object cannot be re-sized")
    details = {
        "exception": exc,
        "tries": 2,
        "wait": 1.5,
        "target": "test_function",
    }
    _buffer_error_backoff_handler(details)

    mock_logger.warning.assert_called_once()
    call_args = mock_logger.warning.call_args[0][0]
    assert "BufferError retry 2/5" in call_args
    assert "1.5" in call_args


@patch("cartography.client.core.tx.logger")
def test_logs_buffer_error_first_encounter(mock_logger):
    """Should log clear message on first BufferError encounter."""
    exc = BufferError("Existing exports of data: object cannot be re-sized")
    details = {
        "exception": exc,
        "tries": 1,
        "wait": 1.0,
        "target": "test_function",
    }
    _buffer_error_backoff_handler(details)

    mock_logger.warning.assert_called_once()
    call_args = mock_logger.warning.call_args[0][0]
    assert "Encountered BufferError (attempt 1/5)" in call_args
    assert "concurrent multi-threaded Neo4j operations" in call_args


@patch("cartography.client.core.tx.logger")
def test_logs_buffer_error_with_none_wait(mock_logger):
    """Should handle None wait gracefully and log 'unknown'."""
    exc = BufferError("Existing exports of data: object cannot be re-sized")
    details = {
        "exception": exc,
        "tries": 2,
        "wait": None,
        "target": "test_function",
    }
    _buffer_error_backoff_handler(details)

    mock_logger.warning.assert_called_once()
    call_args = mock_logger.warning.call_args[0][0]
    assert "unknown" in call_args


@patch("cartography.client.core.tx.backoff_handler")
@patch("cartography.client.core.tx.logger")
def test_buffer_handler_falls_back_to_standard_handler_for_other_errors(
    mock_logger, mock_backoff_handler
):
    """Should use standard backoff handler for non-BufferError errors."""
    exc = ValueError("some error")
    details = {
        "exception": exc,
        "tries": 2,
        "wait": 1.5,
        "target": "test_function",
    }
    _buffer_error_backoff_handler(details)

    # Should not log BufferError warning
    mock_logger.warning.assert_not_called()
    # Should call standard backoff handler
    mock_backoff_handler.assert_called_once_with(details)


# Tests for _run_with_retry with BufferError


@patch("cartography.client.core.tx.logger")
@patch("cartography.client.core.tx.time.sleep")
def test_retries_buffer_error(mock_sleep, mock_logger):
    """Should retry BufferError up to MAX_RETRIES times."""
    operation = MagicMock()
    # Fail twice with BufferError, then succeed
    operation.side_effect = [
        BufferError("Existing exports of data: object cannot be re-sized"),
        BufferError("Existing exports of data: object cannot be re-sized"),
        "success",
    ]

    result = _run_with_retry(operation, "test_target")

    assert result == "success"
    assert operation.call_count == 3
    assert mock_sleep.call_count == 2

    # Should log success after recovery
    success_logs = [
        call
        for call in mock_logger.info.call_args_list
        if "Successfully recovered from BufferError" in str(call)
    ]
    assert len(success_logs) == 1


def test_raises_non_retryable_buffer_error_immediately():
    """Should raise non-retryable BufferErrors immediately without retry."""
    operation = MagicMock()
    operation.side_effect = BufferError("some other buffer error")

    with pytest.raises(BufferError):
        _run_with_retry(operation, "test_target")

    # Should only be called once (no retries)
    operation.assert_called_once()


@patch("cartography.client.core.tx.time.sleep")
def test_raises_after_max_buffer_error_retries(mock_sleep):
    """Should raise BufferError after MAX_RETRIES attempts."""
    operation = MagicMock()
    # Fail all attempts with BufferError
    operation.side_effect = BufferError(
        "Existing exports of data: object cannot be re-sized"
    )

    with pytest.raises(BufferError):
        _run_with_retry(operation, "test_target")

    # Should try MAX_BUFFER_ERROR_RETRIES (5) times
    assert operation.call_count == 5


# Tests for metrics in load() and load_matchlinks()


@patch("cartography.client.core.tx.load_graph_data")
@patch("cartography.client.core.tx.ensure_indexes")
@patch("cartography.client.core.tx.build_ingestion_query")
@patch("cartography.client.core.tx.stat_handler")
@patch("cartography.client.core.tx.logger")
def test_load_emits_metrics_and_logs(
    mock_logger,
    mock_stat_handler,
    mock_build_query,
    mock_ensure_indexes,
    mock_load_graph_data,
):
    """load() should emit a metric and log the count of loaded nodes."""
    from cartography.client.core.tx import load

    # Setup mocks
    mock_session = MagicMock()
    mock_node_schema = MagicMock()
    mock_node_schema.label = "TestNode"
    mock_build_query.return_value = "UNWIND ..."
    mock_load_graph_data.return_value = 3

    test_data = [{"id": "1"}, {"id": "2"}, {"id": "3"}]

    load(mock_session, mock_node_schema, test_data, lastupdated=12345)

    # Verify metric was emitted with correct count
    mock_stat_handler.incr.assert_called_once_with("node.testnode.loaded", 3)

    # Verify info log was emitted
    mock_logger.info.assert_called_once_with("Loaded %d %s nodes", 3, "TestNode")


@patch("cartography.client.core.tx.load_graph_data")
@patch("cartography.client.core.tx.ensure_indexes")
@patch("cartography.client.core.tx.build_ingestion_query")
@patch("cartography.client.core.tx.stat_handler")
@patch("cartography.client.core.tx.logger")
def test_load_no_metrics_for_empty_data(
    mock_logger,
    mock_stat_handler,
    mock_build_query,
    mock_ensure_indexes,
    mock_load_graph_data,
):
    """load() should not emit metrics when there's no data to load."""
    from cartography.client.core.tx import load

    mock_session = MagicMock()
    mock_node_schema = MagicMock()
    mock_node_schema.label = "TestNode"

    load(mock_session, mock_node_schema, [], lastupdated=12345)

    # Verify no metric was emitted (function returns early for empty data)
    mock_stat_handler.incr.assert_not_called()
    mock_logger.info.assert_not_called()
    mock_ensure_indexes.assert_not_called()
    mock_load_graph_data.assert_not_called()


@patch("cartography.client.core.tx.load_graph_data")
@patch("cartography.client.core.tx.ensure_indexes_for_matchlinks")
@patch("cartography.client.core.tx.build_matchlink_query")
@patch("cartography.client.core.tx.stat_handler")
@patch("cartography.client.core.tx.logger")
def test_load_matchlinks_emits_metrics_and_logs(
    mock_logger,
    mock_stat_handler,
    mock_build_query,
    mock_ensure_indexes,
    mock_load_graph_data,
):
    """load_matchlinks() should emit a metric and log the count of loaded relationships."""
    from cartography.client.core.tx import load_matchlinks

    # Setup mocks
    mock_session = MagicMock()
    mock_rel_schema = MagicMock()
    mock_rel_schema.rel_label = "CONNECTED_TO"
    mock_rel_schema.source_node_label = "AWSEC2Instance"
    mock_rel_schema.target_node_label = "AWSVpc"
    mock_build_query.return_value = "UNWIND ..."
    mock_load_graph_data.return_value = 2

    test_data = [
        {"source_id": "1", "target_id": "a"},
        {"source_id": "2", "target_id": "b"},
    ]

    load_matchlinks(
        mock_session,
        mock_rel_schema,
        test_data,
        lastupdated=12345,
        _sub_resource_label="AWSAccount",
        _sub_resource_id="123456",
    )

    # Verify metric includes source and target labels for disambiguation
    mock_stat_handler.incr.assert_called_once_with(
        "relationship.awsec2instance.connected_to.awsvpc.loaded", 2
    )

    # Verify info log was emitted
    mock_logger.info.assert_called_once_with(
        "Loaded %d (%s)-[%s]->(%s) relationships",
        2,
        "AWSEC2Instance",
        "CONNECTED_TO",
        "AWSVpc",
    )


@patch("cartography.client.core.tx.load_graph_data")
@patch("cartography.client.core.tx.ensure_indexes_for_matchlinks")
@patch("cartography.client.core.tx.build_matchlink_query")
@patch("cartography.client.core.tx.stat_handler")
@patch("cartography.client.core.tx.logger")
def test_load_matchlinks_no_metrics_for_empty_data(
    mock_logger,
    mock_stat_handler,
    mock_build_query,
    mock_ensure_indexes,
    mock_load_graph_data,
):
    """load_matchlinks() should not emit metrics when there's no data to load."""
    from cartography.client.core.tx import load_matchlinks

    mock_session = MagicMock()
    mock_rel_schema = MagicMock()
    mock_rel_schema.rel_label = "CONNECTED_TO"

    load_matchlinks(
        mock_session,
        mock_rel_schema,
        [],
        lastupdated=12345,
        _sub_resource_label="AWSAccount",
        _sub_resource_id="123456",
    )

    # Verify no metric was emitted (function returns early for empty data)
    mock_stat_handler.incr.assert_not_called()
    mock_logger.info.assert_not_called()
    mock_ensure_indexes.assert_not_called()
    mock_load_graph_data.assert_not_called()


@patch("cartography.client.core.tx.load_graph_data")
@patch("cartography.client.core.tx.ensure_indexes")
@patch("cartography.client.core.tx.build_ingestion_query")
@patch("cartography.client.core.tx.stat_handler")
@patch("cartography.client.core.tx.logger")
def test_load_accepts_generator(
    mock_logger,
    mock_stat_handler,
    mock_build_query,
    mock_ensure_indexes,
    mock_load_graph_data,
):
    """load() should stream a generator without calling len()."""
    from cartography.client.core.tx import load

    mock_session = MagicMock()
    mock_node_schema = MagicMock()
    mock_node_schema.label = "TestNode"
    mock_build_query.return_value = "UNWIND ..."
    mock_load_graph_data.return_value = 3

    test_data = ({"id": str(i)} for i in range(3))

    load(mock_session, mock_node_schema, test_data, lastupdated=12345)

    mock_ensure_indexes.assert_called_once()
    passed = mock_load_graph_data.call_args.args[2]
    assert list(passed) == [{"id": "0"}, {"id": "1"}, {"id": "2"}]
    mock_stat_handler.incr.assert_called_once_with("node.testnode.loaded", 3)


@patch("cartography.client.core.tx.load_graph_data")
@patch("cartography.client.core.tx.ensure_indexes")
@patch("cartography.client.core.tx.build_ingestion_query")
@patch("cartography.client.core.tx.stat_handler")
@patch("cartography.client.core.tx.logger")
def test_load_no_metrics_for_empty_generator(
    mock_logger,
    mock_stat_handler,
    mock_build_query,
    mock_ensure_indexes,
    mock_load_graph_data,
):
    """load() should treat an empty generator like an empty list."""
    from cartography.client.core.tx import load

    mock_session = MagicMock()
    mock_node_schema = MagicMock()
    mock_node_schema.label = "TestNode"

    load(mock_session, mock_node_schema, iter(()), lastupdated=12345)

    mock_stat_handler.incr.assert_not_called()
    mock_logger.info.assert_not_called()
    mock_ensure_indexes.assert_not_called()
    mock_load_graph_data.assert_not_called()


@patch("cartography.client.core.tx.load_graph_data")
@patch("cartography.client.core.tx.ensure_indexes_for_matchlinks")
@patch("cartography.client.core.tx.build_matchlink_query")
@patch("cartography.client.core.tx.stat_handler")
@patch("cartography.client.core.tx.logger")
def test_load_matchlinks_accepts_generator(
    mock_logger,
    mock_stat_handler,
    mock_build_query,
    mock_ensure_indexes,
    mock_load_graph_data,
):
    """load_matchlinks() should stream a generator without calling len()."""
    from cartography.client.core.tx import load_matchlinks

    mock_session = MagicMock()
    mock_rel_schema = MagicMock()
    mock_rel_schema.rel_label = "CONNECTED_TO"
    mock_rel_schema.source_node_label = "AWSEC2Instance"
    mock_rel_schema.target_node_label = "AWSVpc"
    mock_build_query.return_value = "UNWIND ..."
    mock_load_graph_data.return_value = 2

    test_data = (
        {"source_id": "1", "target_id": "a"},
        {"source_id": "2", "target_id": "b"},
    )

    load_matchlinks(
        mock_session,
        mock_rel_schema,
        (row for row in test_data),
        lastupdated=12345,
        _sub_resource_label="AWSAccount",
        _sub_resource_id="123456",
    )

    passed = mock_load_graph_data.call_args.args[2]
    assert list(passed) == list(test_data)
    mock_stat_handler.incr.assert_called_once_with(
        "relationship.awsec2instance.connected_to.awsvpc.loaded",
        2,
    )


@patch("cartography.client.core.tx.execute_write_with_retry")
def test_load_graph_data_counts_generator_items(mock_execute):
    """load_graph_data() should count items while batching a generator."""
    from cartography.client.core.tx import load_graph_data

    mock_session = MagicMock()
    data = ({"id": str(i)} for i in range(5))

    count = load_graph_data(mock_session, "UNWIND ...", data, batch_size=2)

    assert count == 5
    assert mock_execute.call_count == 3
