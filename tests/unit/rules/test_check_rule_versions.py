import pytest

from tests.check_rule_versions import find_problems

QUERY = ["MATCH (n) RETURN n"]
COUNT = ["MATCH (n) RETURN count(n)"]
FACT = [QUERY, COUNT, ["id"], "Asset", "id"]
CHANGED = [["MATCH (m) RETURN m"], *FACT[1:]]


def _rule(version="0.1.0", previous_ids=(), **facts):
    return {
        "version": version,
        "previous_ids": list(previous_ids),
        "facts": facts or {"fact": FACT},
    }


@pytest.mark.parametrize(
    "after",
    [
        {"rule": _rule(fact=CHANGED)},
        {"rule": _rule(fact=FACT, new_fact=FACT)},
        {"rule": _rule(other_fact=FACT)},
        {"rule": _rule(fact=CHANGED, version="0.0.9")},
        {"new": _rule(fact=CHANGED, previous_ids=["rule"])},
    ],
    ids=["query", "added-fact", "replaced-fact", "lowered-version", "renamed"],
)
def test_a_changed_rule_needs_a_higher_version(after):
    (problem,) = find_problems({"rule": _rule()}, after)
    assert "Raise it above 0.1.0" in problem


@pytest.mark.parametrize(
    "after",
    [
        {"rule": _rule()},
        {"rule": _rule(fact=CHANGED, version="0.1.1")},
        {"new": _rule(previous_ids=["rule"])},
        {},
    ],
    ids=["unchanged", "bumped", "only-renamed", "removed"],
)
def test_an_explained_change_passes(after):
    assert find_problems({"rule": _rule()}, after) == []


def test_versions_compare_as_numbers():
    before = {"rule": _rule(version="0.9.0")}
    after = {"rule": _rule(version="0.10.0", fact=CHANGED)}
    assert find_problems(before, after) == []


def test_a_previous_id_cannot_be_dropped():
    (problem,) = find_problems({"rule": _rule(previous_ids=["old"])}, {"rule": _rule()})
    assert "old" in problem
