import asyncio
from typing import Any
from unittest.mock import AsyncMock
from unittest.mock import MagicMock

import httpx
import pytest
from msgraph.generated.models.group import Group
from msgraph.generated.models.group_collection_response import GroupCollectionResponse
from msgraph.generated.models.o_data_errors.main_error import MainError
from msgraph.generated.models.o_data_errors.o_data_error import ODataError

from cartography.intel.microsoft import credentials
from cartography.intel.microsoft.entra import groups


def _sync_groups(
    monkeypatch, group_list, member_pages_by_group, get_owners=None
) -> list[list[Any]]:
    async def get_groups(client):
        for group in group_list:
            yield group

    async def get_member_pages(client, group_id):
        for page in member_pages_by_group.get(group_id, []):
            yield page

    load_calls: list[list[Any]] = []
    monkeypatch.setattr(credentials, "make_credential", MagicMock())
    monkeypatch.setattr(groups, "GraphServiceClient", MagicMock())
    monkeypatch.setattr(groups, "get_entra_groups", get_groups)
    monkeypatch.setattr(
        groups, "get_group_owners", get_owners or AsyncMock(return_value=["owner"])
    )
    monkeypatch.setattr(groups, "get_group_member_pages", get_member_pages)
    monkeypatch.setattr(
        groups,
        "load_groups",
        lambda session, rows, update_tag, tenant_id: load_calls.append(rows),
    )
    monkeypatch.setattr(groups, "cleanup_groups", MagicMock())

    asyncio.run(
        groups.sync_entra_groups(
            MagicMock(),
            "tenant-id",
            "client-id",
            "client-secret",
            123,
            {"UPDATE_TAG": 123, "TENANT_ID": "tenant-id"},
        )
    )
    return load_calls


def test_large_group_membership_is_loaded_across_bounded_flushes(monkeypatch) -> None:
    # Arrange
    monkeypatch.setattr(groups, "PENDING_MEMBERSHIP_LIMIT", 5)
    big = MagicMock(id="big", display_name="Everyone")
    small = MagicMock(id="small", display_name="Admins")
    big_pages: list[tuple[list[str], list[str]]] = [
        ([f"user-{page}-{i}" for i in range(3)], []) for page in range(4)
    ]
    member_pages = {
        "big": big_pages,
        "small": [(["admin"], ["big"])],
    }

    # Act
    load_calls = _sync_groups(monkeypatch, [big, small], member_pages)

    # Assert
    assert len(load_calls) > 1
    for rows in load_calls:
        pending = sum(
            len(row["member_ids"]) + len(row["member_group_ids"]) for row in rows
        )
        assert pending <= 5 + 3
    loaded_members = {
        (row["id"], member)
        for rows in load_calls
        for row in rows
        for member in row["member_ids"] + row["member_group_ids"]
    }
    expected = {("big", user) for users, _ in big_pages for user in users}
    expected |= {("small", "admin"), ("small", "big")}
    assert loaded_members == expected
    assert {row["id"] for row in load_calls[0]} == {"big", "small"}
    assert all(row["owner_ids"] == [] for row in load_calls[0])
    loaded_owners = [
        (row["id"], owner)
        for rows in load_calls[1:]
        for row in rows
        for owner in row["owner_ids"]
    ]
    assert sorted(loaded_owners) == [("big", "owner"), ("small", "owner")]


def test_group_without_members_is_still_loaded(monkeypatch) -> None:
    # Arrange
    empty = MagicMock(id="empty", display_name="Empty")

    # Act
    load_calls = _sync_groups(monkeypatch, [empty], {})

    # Assert
    (node_row,), (owner_row,) = load_calls
    assert node_row["id"] == owner_row["id"] == "empty"
    assert owner_row["member_ids"] == []
    assert owner_row["member_group_ids"] == []
    assert owner_row["owner_ids"] == ["owner"]


def test_every_group_node_loads_before_any_membership(monkeypatch) -> None:
    # Arrange: Graph lists the parent before the group nested in it.
    monkeypatch.setattr(groups, "PENDING_MEMBERSHIP_LIMIT", 1)
    parent = MagicMock(id="parent", display_name="Parent")
    child = MagicMock(id="child", display_name="Child")
    member_pages = {
        "parent": [(["user-a"], ["child"])],
        "child": [(["user-b"], [])],
    }

    # Act
    load_calls = _sync_groups(monkeypatch, [parent, child], member_pages)

    # Assert
    node_rows, *membership_loads = load_calls
    assert {row["id"] for row in node_rows} == {"parent", "child"}
    assert all(
        not row["member_ids"] and not row["member_group_ids"] for row in node_rows
    )
    assert ("parent", ["child"]) in [
        (row["id"], row["member_group_ids"])
        for rows in membership_loads
        for row in rows
    ]


def test_group_details_are_fetched_concurrently_up_to_the_limit(monkeypatch) -> None:
    # Arrange
    monkeypatch.setattr(groups, "GROUP_DETAIL_CONCURRENCY", 3)
    group_list = [MagicMock(id=f"group-{i}", display_name=str(i)) for i in range(10)]
    in_flight = 0
    peak = 0

    async def get_owners(client, group_id):
        nonlocal in_flight, peak
        in_flight += 1
        peak = max(peak, in_flight)
        await asyncio.sleep(0)
        in_flight -= 1
        return ["owner"]

    # Act
    load_calls = _sync_groups(monkeypatch, group_list, {}, get_owners=get_owners)

    # Assert
    assert peak == 3
    assert {row["id"] for rows in load_calls[1:] for row in rows} == {
        group.id for group in group_list
    }


def _graph_client_serving(*responses: Any) -> MagicMock:
    """A Graph client whose group list calls return, or raise, ``responses`` in order."""
    queue = list(responses)

    async def next_response() -> GroupCollectionResponse:
        response = queue.pop(0)
        if isinstance(response, Exception):
            raise response
        return response

    client = MagicMock()
    client.groups.get.side_effect = lambda **_: next_response()
    client.groups.with_url.return_value.get.side_effect = next_response
    return client


def _page(*group_ids: str, next_link: str | None = None) -> GroupCollectionResponse:
    return GroupCollectionResponse(
        value=[Group(id=group_id) for group_id in group_ids],
        odata_next_link=next_link,
    )


def _list_group_ids(client: MagicMock) -> list[str]:
    async def collect() -> list[str]:
        return [group.id async for group in groups.get_entra_groups(client)]

    return asyncio.run(collect())


def test_group_listing_survives_a_dropped_connection_between_pages(
    monkeypatch,
) -> None:
    monkeypatch.setattr(asyncio, "sleep", AsyncMock())
    client = _graph_client_serving(
        _page("g1", next_link="page-2"),
        httpx.RemoteProtocolError("ConnectionTerminated"),
        _page("g2"),
    )

    assert _list_group_ids(client) == ["g1", "g2"]


@pytest.mark.parametrize(
    "graph_error",
    [
        MainError(code="Directory_ExpiredPageToken"),
        MainError(code="Request_BadRequest", message="The page token is not valid."),
    ],
    ids=["expired", "invalid"],
)
def test_group_listing_yields_each_group_once_when_a_page_token_is_refused(
    graph_error,
):
    expired_page_token = ODataError(error=graph_error)
    expired_page_token.response_status_code = 400
    client = _graph_client_serving(
        _page("g1", next_link="page-2"),
        expired_page_token,
        _page("g1", next_link="page-2"),
        _page("g2"),
    )

    assert _list_group_ids(client) == ["g1", "g2"]


def test_group_listing_does_not_restart_on_other_bad_requests() -> None:
    bad_request = ODataError(
        error=MainError(code="Request_BadRequest", message="Invalid filter clause."),
    )
    bad_request.response_status_code = 400
    client = _graph_client_serving(_page("g1", next_link="page-2"), bad_request)

    with pytest.raises(ODataError) as raised:
        _list_group_ids(client)

    assert raised.value is bad_request
