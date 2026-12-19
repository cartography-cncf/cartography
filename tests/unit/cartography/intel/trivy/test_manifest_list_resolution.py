from unittest.mock import MagicMock

from cartography.intel.trivy.scanner import _report_platform
from cartography.intel.trivy.scanner import resolve_manifest_list_digest

INDEX_DIGEST = "sha256:" + "a" * 64
CHILD_DIGEST = "sha256:" + "b" * 64


def _report(architecture=None, os_name=None):
    config = {}
    if architecture is not None:
        config["architecture"] = architecture
    if os_name is not None:
        config["os"] = os_name
    return {"Metadata": {"ImageConfig": config}}


def _session_returning(children):
    session = MagicMock()
    session.execute_read.return_value = children
    return session


def test_report_platform_normalizes_the_architecture():
    # Act and assert
    assert _report_platform(_report("x86_64", "Linux")) == ("amd64", "linux")
    assert _report_platform(_report("aarch64")) == ("arm64", None)


def test_report_platform_without_image_config_is_unknown():
    # Act and assert
    assert _report_platform({"Metadata": {}}) == (None, None)
    assert _report_platform(_report("not-an-arch", "linux")) == (None, "linux")


def test_resolve_returns_the_one_matching_child():
    # Arrange
    session = _session_returning([CHILD_DIGEST])

    # Act
    resolved = resolve_manifest_list_digest(
        session,
        _report("amd64", "linux"),
        INDEX_DIGEST,
    )

    # Assert: the query gets the report digest and the normalized platform.
    assert resolved == CHILD_DIGEST
    kwargs = session.execute_read.call_args.kwargs
    assert kwargs["digest"] == INDEX_DIGEST
    assert kwargs["architecture"] == "amd64"
    assert kwargs["os"] == "linux"


def test_resolve_keeps_the_digest_when_no_child_or_several_children_match():
    # Act and assert
    assert (
        resolve_manifest_list_digest(
            _session_returning([]), _report("amd64"), INDEX_DIGEST
        )
        == INDEX_DIGEST
    )
    assert (
        resolve_manifest_list_digest(
            _session_returning([CHILD_DIGEST, "sha256:" + "c" * 64]),
            _report("amd64"),
            INDEX_DIGEST,
        )
        == INDEX_DIGEST
    )


def test_resolve_skips_the_graph_read_when_the_report_has_no_architecture():
    # Arrange
    session = _session_returning([CHILD_DIGEST])

    # Act
    resolved = resolve_manifest_list_digest(session, {"Metadata": {}}, INDEX_DIGEST)

    # Assert
    assert resolved == INDEX_DIGEST
    session.execute_read.assert_not_called()
