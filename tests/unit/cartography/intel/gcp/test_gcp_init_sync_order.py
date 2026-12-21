import importlib
import inspect
import pkgutil
from unittest.mock import MagicMock
from unittest.mock import patch

import pytest

import cartography.intel.gcp
from cartography.analysis.gcp.analysis import GCP_COMPUTE_CLOUDRUN_EXPOSURE
from cartography.analysis.gcp.analysis import GCP_COMPUTE_FIREWALL_INGRESS
from cartography.analysis.gcp.analysis import GCP_COMPUTE_FORWARDING_RULE_EXPOSURE
from cartography.analysis.gcp.analysis import GCP_COMPUTE_INSTANCE_EXPOSURE
from cartography.analysis.gcp.analysis import GCP_LB_EXPOSURE
from cartography.intel.gcp.artifact_registry.artifact import (
    ArtifactRegistryArtifactSyncResult,
)
from cartography.intel.gcp.artifact_registry.repository import (
    ArtifactRegistryRepositorySyncResult,
)
from cartography.models.core.nodes import CartographyNodeSchema


def _make_serviceusage_client(enabled_services: list[str]) -> MagicMock:
    client = MagicMock()
    request = MagicMock()
    request.execute.return_value = {
        "services": [{"config": {"name": name}} for name in enabled_services]
    }
    client.services.return_value.list.return_value = request
    client.services.return_value.list_next.return_value = None
    return client


def test_iam_syncs_before_compute_so_runs_as_can_match():
    """
    Within a project sync, IAM must run before Compute so that the
    GCPServiceAccount nodes exist when Compute creates the
    GCPInstance-[:RUNS_AS]->GCPServiceAccount edge (which matches on the
    service account email). This guards the ordering in _sync_project_resources.
    """
    common_job_parameters = {"UPDATE_TAG": 123}
    credentials = MagicMock()
    neo4j_session = MagicMock()

    serviceusage_client = _make_serviceusage_client(
        ["compute.googleapis.com", "iam.googleapis.com"]
    )

    def _build_client(service_name, version, credentials):
        if service_name == "serviceusage":
            return serviceusage_client
        # The compute/iam clients are not exercised here because we patch the
        # corresponding sync() functions below.
        return MagicMock()

    call_order: list[str] = []

    def _record_iam_sync(*args, **kwargs):
        call_order.append("iam")
        return []

    def _record_compute_sync(*args, **kwargs):
        call_order.append("compute")

    with (
        patch("cartography.intel.gcp.build_client", side_effect=_build_client),
        patch.object(cartography.intel.gcp.iam, "sync", side_effect=_record_iam_sync),
        patch.object(
            cartography.intel.gcp.iam,
            "build_role_permissions_by_name",
            return_value={},
        ),
        patch.object(cartography.intel.gcp.workload_identity, "sync"),
        patch.object(
            cartography.intel.gcp.compute, "sync", side_effect=_record_compute_sync
        ),
        patch.object(cartography.intel.gcp.iam, "cleanup_service_account_keys"),
        patch.object(cartography.intel.gcp.iam, "cleanup_service_accounts"),
        patch.object(cartography.intel.gcp.iam, "cleanup_project_roles"),
        patch.object(cartography.intel.gcp, "run_typed_analysis_job"),
    ):
        cartography.intel.gcp._sync_project_resources(
            neo4j_session,
            [{"projectId": "test-project"}],
            123,
            common_job_parameters,
            credentials,
            requested_syncs={"compute", "iam"},
        )

    assert call_order == ["iam", "compute"]


@pytest.mark.parametrize(
    "requested_syncs, expected_jobs",
    [
        pytest.param(
            {"cloud_run"},
            [GCP_COMPUTE_CLOUDRUN_EXPOSURE],
            id="cloud_run_only",
        ),
        pytest.param(
            {"compute"},
            [
                GCP_COMPUTE_FORWARDING_RULE_EXPOSURE,
                GCP_COMPUTE_FIREWALL_INGRESS,
                GCP_COMPUTE_INSTANCE_EXPOSURE,
                GCP_LB_EXPOSURE,
            ],
            id="compute_only",
        ),
    ],
)
def test_exposure_jobs_follow_the_sync_that_feeds_them(requested_syncs, expected_jobs):
    """
    Exposure flags survive ingestion, so each exposure job must run whenever its
    input data is refreshed. Cloud Run exposure reads only Cloud Run services.
    """
    serviceusage_client = _make_serviceusage_client([])

    with (
        patch("cartography.intel.gcp.build_client", return_value=serviceusage_client),
        patch.object(cartography.intel.gcp, "run_typed_analysis_job") as run_job,
    ):
        cartography.intel.gcp._sync_project_resources(
            MagicMock(),
            [{"projectId": "test-project"}],
            123,
            {"UPDATE_TAG": 123},
            MagicMock(),
            requested_syncs=requested_syncs,
        )

    assert [call.args[0] for call in run_job.call_args_list] == expected_jobs


@pytest.mark.parametrize(
    "requested_syncs, layer_graph",
    [
        pytest.param(
            {"artifact_registry", "artifact_registry_image_layers"},
            True,
            id="layers_requested",
        ),
        pytest.param({"artifact_registry"}, False, id="layers_not_requested"),
    ],
)
@pytest.mark.parametrize(
    "docker_images",
    [
        [{"name": "image", "uri": "us-docker.pkg.dev/p/r/i@sha256:abc"}],
        # A project whose last image is gone still cleans up its layer links.
        [],
    ],
    ids=["images", "no_images"],
)
def test_artifact_registry_layer_graph_follows_requested_syncs(
    requested_syncs, layer_graph, docker_images
):
    """
    The layer graph costs far more than the Artifact Registry inventory on large
    registries, so it loads only when artifact_registry_image_layers is requested.
    Build provenance and parent images load either way.
    """
    gar = cartography.intel.gcp.artifact_registry
    serviceusage_client = _make_serviceusage_client(["artifactregistry.googleapis.com"])

    with (
        patch("cartography.intel.gcp.build_client", return_value=serviceusage_client),
        patch.object(gar, "build_artifact_registry_client"),
        patch.object(
            gar,
            "sync_artifact_registry_repositories",
            return_value=ArtifactRegistryRepositorySyncResult([], True),
        ),
        patch.object(
            gar,
            "sync_artifact_registry_artifacts",
            return_value=ArtifactRegistryArtifactSyncResult([], docker_images, True),
        ),
        patch.object(gar, "sync_manifests"),
        patch.object(gar, "run_scoped_analysis_job"),
        patch.object(gar, "sync_supply_chain") as sync_supply_chain,
    ):
        cartography.intel.gcp._sync_project_resources(
            MagicMock(),
            [{"projectId": "test-project"}],
            123,
            {"UPDATE_TAG": 123},
            MagicMock(),
            requested_syncs=requested_syncs,
        )

    assert sync_supply_chain.call_args.kwargs["sync_layer_graph"] is layer_graph


def _project_scoped_labels(package_name: str) -> set[str]:
    package = importlib.import_module(package_name)
    modules = [package]
    if hasattr(package, "__path__"):
        modules += [
            importlib.import_module(info.name)
            for info in pkgutil.walk_packages(package.__path__, f"{package_name}.")
        ]
    labels = set()
    for module in modules:
        for _, schema_class in inspect.getmembers(module, inspect.isclass):
            if (
                issubclass(schema_class, CartographyNodeSchema)
                and schema_class.__module__ == module.__name__
            ):
                sub_resource = schema_class().sub_resource_relationship
                if sub_resource and sub_resource.target_node_label == "GCPProject":
                    labels.add(schema_class().label)
    return labels


@pytest.mark.parametrize(
    ("package_name", "services"),
    [
        ("cartography.models.gcp.compute", ["compute"]),
        ("cartography.models.gcp.storage", ["storage"]),
        ("cartography.models.gcp.gke", ["gke"]),
        ("cartography.models.gcp.dns", ["dns"]),
        ("cartography.models.gcp.kms", ["kms"]),
        ("cartography.models.gcp.bigtable", ["bigtable"]),
        ("cartography.models.gcp.vertex", ["aiplatform"]),
        ("cartography.models.gcp.cloudsql", ["cloud_sql"]),
        ("cartography.models.gcp.gcf", ["gcf"]),
        ("cartography.models.gcp.secretsmanager", ["secretsmanager"]),
        ("cartography.models.gcp.cloudrun", ["cloud_run"]),
        ("cartography.models.gcp.bigquery", ["bigquery", "bigquery_connection"]),
        ("cartography.models.gcp.apikeys", ["apikeys"]),
    ],
)
def test_disabled_service_cleanup_gate_covers_every_project_scoped_label(
    package_name,
    services,
):
    gated = set()
    for service in services:
        gated |= cartography.intel.gcp._DISABLED_SERVICE_CLEANUPS[
            getattr(cartography.intel.gcp.service_names, service)
        ].labels

    assert gated == _project_scoped_labels(package_name)
