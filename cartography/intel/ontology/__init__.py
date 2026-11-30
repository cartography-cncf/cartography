import logging

import neo4j

import cartography.intel.ontology.devices
import cartography.intel.ontology.dnsrecords
import cartography.intel.ontology.packages
import cartography.intel.ontology.publicips
import cartography.intel.ontology.users
from cartography.analysis.aibom.analysis import AIBOM_RUNS_ON_CONTAINER
from cartography.analysis.ontology.analysis import BBOT_IP_MATCHES_PUBLIC_IP
from cartography.analysis.ontology.analysis import CODEBUILD_IMAGE_PACKAGED_FROM
from cartography.analysis.ontology.analysis import CVE_AFFECTS_LINKING_JOBS
from cartography.analysis.ontology.analysis import RESOLVED_IMAGE_JOBS
from cartography.analysis.ontology.analysis import TAILSCALE_DEVICE_INSTANCE_LINKING
from cartography.analysis.ontology.analysis import WORKLOAD_HAS_RUNTIME_IMAGE
from cartography.config import Config
from cartography.intel.ontology.deprecated_indexes import (
    drop_deprecated_ontology_indexes,
)
from cartography.util import run_analysis_job
from cartography.util import run_typed_analysis_job
from cartography.util import timeit

logger = logging.getLogger(__name__)


@timeit
def run(neo4j_session: neo4j.Session, config: Config) -> None:
    common_job_parameters = {
        "UPDATE_TAG": config.update_tag,
    }

    # DEPRECATED: drop _ont_ RANGE indexes left over from before the indexed=False opt-out (#2845)
    # on graphs synced with older cartography versions. Remove in v1.0.0.
    drop_deprecated_ontology_indexes(neo4j_session)

    # Get source of truth from config
    if config.ontology_users_source:
        users_source_of_truth = [
            source.strip() for source in config.ontology_users_source.split(",")
        ]
    else:
        users_source_of_truth = []
    if config.ontology_devices_source:
        computers_source_of_truth = [
            source.strip() for source in config.ontology_devices_source.split(",")
        ]
    else:
        computers_source_of_truth = []

    cartography.intel.ontology.users.sync(
        neo4j_session,
        users_source_of_truth,
        config.update_tag,
        common_job_parameters,
    )
    cartography.intel.ontology.devices.sync(
        neo4j_session,
        computers_source_of_truth,
        config.update_tag,
        common_job_parameters,
    )
    cartography.intel.ontology.dnsrecords.sync(
        neo4j_session,
        config.update_tag,
        common_job_parameters,
    )
    # DEPRECATED: Package -> PackageVersion rename migration. Remove in v1.0.0.
    # Runs before the packages sync so the relabel happens while no version-independent
    # :Package node exists yet, which keeps the `version IS NOT NULL` guard unambiguous.
    run_analysis_job(
        "ontology_package_version_rename_migration.json",
        neo4j_session,
        common_job_parameters,
    )
    cartography.intel.ontology.packages.sync(
        neo4j_session,
        config.update_tag,
        common_job_parameters,
    )
    cartography.intel.ontology.publicips.sync(
        neo4j_session,
        config.update_tag,
        common_job_parameters,
    )
    # Give each per-vulnerability :CVE node the AFFECTS edges that its findings name.
    # Runs after the devices and packages syncs, whose jobs link findings to :Device
    # and :PackageVersion.
    for job in CVE_AFFECTS_LINKING_JOBS:
        run_typed_analysis_job(job, neo4j_session, common_job_parameters)
    run_typed_analysis_job(
        BBOT_IP_MATCHES_PUBLIC_IP,
        neo4j_session,
        common_job_parameters,
    )
    # Link Tailscale endpoint devices to the cloud compute instances they identify as.
    # Runs after provider syncs so EC2/GCP ComputeInstance nodes are available.
    run_typed_analysis_job(
        TAILSCALE_DEVICE_INSTANCE_LINKING,
        neo4j_session,
        common_job_parameters,
    )
    # Derive Image PACKAGED_FROM code repository from CodeBuild PACKAGED_BY edges.
    # Runs after the GitHub, GitLab and CircleCI supply-chain syncs so their stronger
    # matches take precedence.
    run_typed_analysis_job(
        CODEBUILD_IMAGE_PACKAGED_FROM,
        neo4j_session,
        common_job_parameters,
    )
    # Create RESOLVED_IMAGE edges from :Container to the concrete single-platform :Image they are running.
    # Runs last so the :Container / :Image semantic labels and HAS_IMAGE edges from every provider are in place.
    for job in RESOLVED_IMAGE_JOBS:
        run_typed_analysis_job(job, neo4j_session, common_job_parameters)
    # Materialize the (:ComputeService)-[:HAS_RUNTIME_IMAGE]->(:Image) runtime inventory by collapsing
    # running containers up the WORKLOAD_PARENT chain to their owning ComputeService controller.
    # Runs after RESOLVED_IMAGE_JOBS (needs the RESOLVED_IMAGE edges) and after the exposure
    # analysis jobs (needs the per-replica exposed_internet property it denormalizes onto the edge).
    run_typed_analysis_job(
        WORKLOAD_HAS_RUNTIME_IMAGE,
        neo4j_session,
        common_job_parameters,
    )
    # Create RUNS_ON shortcut edges from :AIBOMSource to :Container by joining through the shared :Image.
    # Runs after resolved_image_analysis so all semantic labels and HAS_IMAGE edges are in place.
    run_typed_analysis_job(
        AIBOM_RUNS_ON_CONTAINER,
        neo4j_session,
        common_job_parameters,
    )
    # Strip stale _ont_status values left on nodes whose status mapping was
    # de-scoped (SpaceliftStack run-phase, AzureTenant geographic state). The
    # load statement no longer sets them, but existing values persist until removed.
    run_analysis_job(
        "ontology_removed_status_cleanup.json",
        neo4j_session,
        common_job_parameters,
    )
