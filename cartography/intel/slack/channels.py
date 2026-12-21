import logging
from typing import Any

import neo4j
from slack_sdk import WebClient
from slack_sdk.errors import SlackApiError

from cartography.client.core.tx import load
from cartography.graph.job import GraphJob
from cartography.intel.slack.utils import slack_paginate
from cartography.models.slack.channels import SlackChannelSchema
from cartography.util import timeit

logger = logging.getLogger(__name__)
# conversations.list is rate-limited per call (Tier 2, about 20 a minute) and
# defaults to 100 channels a page, so a large workspace would spend that budget
# on pagination alone.
CONVERSATIONS_PAGE_LIMIT = 1000


@timeit
def sync(
    neo4j_session: neo4j.Session,
    slack_client: WebClient,
    team_id: str,
    update_tag: int,
    common_job_parameters: dict[str, Any],
) -> None:
    channels = get(slack_client, team_id, common_job_parameters["CHANNELS_MEMBERSHIPS"])
    load_channels(neo4j_session, channels, team_id, update_tag)
    cleanup(neo4j_session, common_job_parameters)


@timeit
def get(
    slack_client: WebClient, team_id: str, get_memberships: bool
) -> list[dict[str, Any]]:
    channels: list[dict[str, Any]] = []
    try:
        channel_data = slack_paginate(
            slack_client,
            "conversations_list",
            "channels",
            team_id=team_id,
            exclude_archived=True,
            limit=CONVERSATIONS_PAGE_LIMIT,
            types="public_channel,private_channel",
        )
    except SlackApiError as error:
        error_code = error.response.get("error")
        if error_code not in {"invalid_types", "missing_scope"}:
            raise
        logger.warning(
            "Slack token cannot list private channels (%s); syncing public channels only.",
            error_code,
        )
        channel_data = slack_paginate(
            slack_client,
            "conversations_list",
            "channels",
            team_id=team_id,
            exclude_archived=True,
            limit=CONVERSATIONS_PAGE_LIMIT,
            types="public_channel",
        )

    for channel in channel_data:
        if get_memberships:
            for member in slack_paginate(
                slack_client,
                "conversations_members",
                "members",
                channel=channel["id"],
            ):
                channel_m = channel.copy()
                channel_m["member_id"] = member
                channels.append(channel_m)
        else:
            channels.append(channel)
    return channels


@timeit
def load_channels(
    neo4j_session: neo4j.Session,
    data: list[dict[str, Any]],
    team_id: str,
    update_tag: int,
) -> None:
    load(
        neo4j_session,
        SlackChannelSchema(),
        data,
        lastupdated=update_tag,
        TEAM_ID=team_id,
    )


@timeit
def cleanup(
    neo4j_session: neo4j.Session, common_job_parameters: dict[str, Any]
) -> None:
    GraphJob.from_node_schema(SlackChannelSchema(), common_job_parameters).run(
        neo4j_session
    )
