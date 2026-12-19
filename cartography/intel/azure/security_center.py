import logging
from collections.abc import Iterable
from typing import Any

import neo4j
from azure.core.exceptions import HttpResponseError
from azure.mgmt.security import SecurityCenter
from azure.mgmt.security.models import SecurityAssessmentResponse

from cartography.client.core.tx import load
from cartography.graph.job import GraphJob
from cartography.helpers import batch
from cartography.intel.azure.util.tag import transform_tags
from cartography.models.azure.security_center import AzureSecurityAssessmentSchema
from cartography.models.azure.tags.security_assessment_tag import (
    AzureSecurityAssessmentTagsSchema,
)
from cartography.util import timeit

from .util.credentials import Credentials

logger = logging.getLogger(__name__)
_sdk_serializer_logger = logging.getLogger("azure.mgmt.security._serialization")

# A subscription with Defender for Containers can hold hundreds of thousands of
# assessments, one per vulnerable package per image, so they are loaded a page
# at a time instead of held in memory.
ASSESSMENT_BATCH_SIZE = 10000


def _drop_missing_resource_details_source(record: logging.LogRecord) -> bool:
    """
    Drop the SDK warning logged for each assessment without resourceDetails.source.

    The SDK falls back to the base ResourceDetails class, and Cartography reads no
    field that depends on the subclass. Other serializer messages still pass.
    """
    return not record.getMessage().startswith(
        "Discriminator source is absent or null, use base class ResourceDetails",
    )


def get_assessments(
    client: SecurityCenter,
    subscription_id: str,
) -> Iterable[SecurityAssessmentResponse]:
    """
    Page through the Security Assessments of the given Azure subscription.

    The pages are fetched lazily, so a failed request raises HttpResponseError
    while iterating, not here.
    """
    # Adding the same filter again is a no-op.
    _sdk_serializer_logger.addFilter(_drop_missing_resource_details_source)
    return client.assessments.list(f"subscriptions/{subscription_id}")


def transform_assessment(assessment: SecurityAssessmentResponse) -> dict[str, Any]:
    """
    Read the fields the model expects from one SDK assessment.

    Reading the SDK object directly avoids building the full as_dict() of every
    assessment, most of which Cartography does not store. The API returns tags
    outside the SDK schema, so they are in additional_properties.
    """
    metadata = assessment.metadata
    extra = assessment.additional_properties or {}
    return {
        "id": assessment.id,
        "name": assessment.name,
        "display_name": assessment.display_name,
        "description": metadata.description if metadata else None,
        "remediation_description": (
            metadata.remediation_description if metadata else None
        ),
        "tags": extra.get("tags"),
    }


@timeit
def load_assessments(
    neo4j_session: neo4j.Session,
    data: list[dict[str, Any]],
    subscription_id: str,
    update_tag: int,
) -> None:
    """
    Load the transformed Azure Security Assessment data to Neo4j.
    """
    load(
        neo4j_session,
        AzureSecurityAssessmentSchema(),
        data,
        lastupdated=update_tag,
        AZURE_SUBSCRIPTION_ID=subscription_id,
    )


@timeit
def load_assessment_tags(
    neo4j_session: neo4j.Session,
    subscription_id: str,
    assessments: list[dict],
    update_tag: int,
) -> None:
    """
    Loads tags for Security Assessments.
    """
    tags = transform_tags(assessments, subscription_id)
    load(
        neo4j_session,
        AzureSecurityAssessmentTagsSchema(),
        tags,
        lastupdated=update_tag,
        AZURE_SUBSCRIPTION_ID=subscription_id,
    )


@timeit
def cleanup_assessments(
    neo4j_session: neo4j.Session, common_job_parameters: dict
) -> None:
    """
    Run the cleanup job for Azure Security Assessments.
    """
    GraphJob.from_node_schema(
        AzureSecurityAssessmentSchema(), common_job_parameters
    ).run(neo4j_session)


@timeit
def cleanup_assessment_tags(
    neo4j_session: neo4j.Session, common_job_parameters: dict
) -> None:
    """
    Runs cleanup job for Azure Security Assessment tags.
    """
    GraphJob.from_node_schema(
        AzureSecurityAssessmentTagsSchema(), common_job_parameters
    ).run(neo4j_session)


@timeit
def sync(
    neo4j_session: neo4j.Session,
    credentials: Credentials,
    subscription_id: str,
    update_tag: int,
    common_job_parameters: dict,
) -> None:
    """
    The main sync function for Azure Security Center.
    """
    logger.info(
        f"Syncing Azure Security Center Assessments for subscription {subscription_id}."
    )
    client = SecurityCenter(credentials.credential, subscription_id)
    try:
        for page in batch(
            get_assessments(client, subscription_id),
            size=ASSESSMENT_BATCH_SIZE,
        ):
            transformed_assessments = [transform_assessment(a) for a in page]
            load_assessments(
                neo4j_session, transformed_assessments, subscription_id, update_tag
            )
            load_assessment_tags(
                neo4j_session, subscription_id, transformed_assessments, update_tag
            )
    except HttpResponseError:
        # Cleaning up after a partial read would delete every assessment the
        # failed pages still hold, so the previous sync's nodes stay instead.
        logger.warning(
            "Failed to get Security Assessments for subscription %s; skipping cleanup.",
            subscription_id,
            exc_info=True,
        )
        return
    cleanup_assessments(neo4j_session, common_job_parameters)
    cleanup_assessment_tags(neo4j_session, common_job_parameters)
