import pytest

from cartography.intel.github.container_image_attestations import _extract_provenance

REPO_URL = "https://github.com/simpsoncorp/sample_repo"


def _statement(workflow_repository: str | None, dependency_uri: str | None) -> dict:
    external = {}
    if workflow_repository:
        external["workflow"] = {"repository": workflow_repository}
    dependencies = [{"uri": dependency_uri}] if dependency_uri else []
    return {
        "predicate": {
            "buildDefinition": {
                "externalParameters": external,
                "resolvedDependencies": dependencies,
            },
        },
    }


@pytest.mark.parametrize(
    "workflow_repository, dependency_uri, expected",
    [
        (REPO_URL, None, REPO_URL),
        (f"{REPO_URL}.git", None, REPO_URL),
        (None, f"git+{REPO_URL}@refs/heads/main", REPO_URL),
        (None, f"git+{REPO_URL}.git@refs/tags/v1.2.3", REPO_URL),
        (None, f"git+{REPO_URL}", REPO_URL),
        (
            None,
            "git+ssh://git@github.com/simpsoncorp/sample_repo.git@refs/heads/main",
            REPO_URL,
        ),
        (None, "pkg:docker/library/python@3.12", "pkg:docker/library/python@3.12"),
        (None, None, None),
    ],
)
def test_extract_provenance_normalizes_source_uri(
    workflow_repository, dependency_uri, expected
):
    provenance = _extract_provenance(_statement(workflow_repository, dependency_uri))
    assert provenance["source_uri"] == expected
