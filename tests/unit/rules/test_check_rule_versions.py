import pytest

from tests.check_rule_versions import find_problems


def _rule(version="0.1.0", query="MATCH (n) RETURN n", previous_ids=(), **facts):
    return {
        "version": version,
        "previous_ids": list(previous_ids),
        "facts": {"fact": [query, ["id"], "Asset", "id"], **facts},
    }


@pytest.mark.parametrize(
    "after",
    [
        {"rule": _rule(query="MATCH (m) RETURN m")},
        {"rule": _rule(new_fact=["MATCH (n) RETURN n", ["id"], "Asset", "id"])},
        {"rule": _rule(query="MATCH (m) RETURN m", version="0.0.9")},
        {"new": _rule(query="MATCH (m) RETURN m", previous_ids=["rule"])},
    ],
    ids=["query", "added-fact", "lowered-version", "renamed"],
)
def test_a_changed_rule_needs_a_higher_version(after):
    (problem,) = find_problems({"rule": _rule()}, after)
    assert "Raise it above 0.1.0" in problem


@pytest.mark.parametrize(
    "after",
    [
        {"rule": _rule()},
        {"rule": _rule(query="MATCH (m) RETURN m", version="0.1.1")},
        {"new": _rule(previous_ids=["rule"])},
        {},
    ],
    ids=["unchanged", "bumped", "only-renamed", "removed"],
)
def test_an_explained_change_passes(after):
    assert find_problems({"rule": _rule()}, after) == []


def test_versions_compare_as_numbers():
    before = {"rule": _rule(version="0.9.0")}
    after = {"rule": _rule(version="0.10.0", query="MATCH (m) RETURN m")}
    assert find_problems(before, after) == []


def test_a_previous_id_cannot_be_dropped():
    (problem,) = find_problems({"rule": _rule(previous_ids=["old"])}, {"rule": _rule()})
    assert "old" in problem
