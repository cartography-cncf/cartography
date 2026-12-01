import inspect
import logging
from unittest.mock import create_autospec
from unittest.mock import MagicMock

import pytest
from cloudflare import Cloudflare
from cloudflare import NotFoundError
from cloudflare import PermissionDeniedError
from cloudflare.resources.rulesets.rulesets import RulesetsResource

import cartography.intel.cloudflare.rulesets


def _autospec_client() -> Cloudflare:
    # Autospeccing the SDK resource makes a renamed or removed `rulesets.get`
    # argument fail here instead of at sync time.
    client = create_autospec(Cloudflare, instance=True)
    client.rulesets = create_autospec(RulesetsResource, instance=True)
    return client


def test_sdk_rulesets_list_is_a_typed_paginator():
    # get_rulesets() iterates client.rulesets.list() and calls .to_dict() on each
    # item. cloudflare-python 5.10.0 changed the method to return the raw,
    # unwrapped `result` list (plain dicts, no pagination cursor), which crashes
    # the whole Cloudflare sync with AttributeError. pyproject caps the SDK below
    # 5.10.0; this fails if the cap is lifted before get_rulesets() is adapted.
    return_annotation = str(inspect.signature(RulesetsResource.list).return_annotation)
    assert "SyncCursorPagination" in return_annotation


@pytest.mark.parametrize(
    "zone_id, scope_kwargs",
    [("zone-id", {"zone_id": "zone-id"}), (None, {"account_id": "account-id"})],
)
def test_get_ruleset_rules_reads_the_ruleset_in_its_scope(zone_id, scope_kwargs):
    client = _autospec_client()
    rule = MagicMock()
    rule.to_dict.return_value = {"id": "rule-1"}
    client.rulesets.get.return_value.rules = [rule]

    rules = cartography.intel.cloudflare.rulesets.get_ruleset_rules(
        client, "account-id", zone_id, {"id": "rs-1"}
    )

    assert rules == [{"id": "rule-1"}]
    client.rulesets.get.assert_called_once_with("rs-1", **scope_kwargs)


def test_get_ruleset_rules_reports_a_ruleset_the_token_may_not_read(caplog):
    # Each ruleset phase has its own permission group: a token can list a zone's
    # rulesets yet be refused one of them. That must not abort the sync, and the
    # refusal must be told apart from a ruleset without rules (None, not []) so
    # the caller can hold back the cleanup.
    client = _autospec_client()
    client.rulesets.get.side_effect = PermissionDeniedError(
        "request is not authorized", response=MagicMock(), body=None
    )
    ruleset = {
        "id": "rs-1",
        "kind": "zone",
        "name": "default",
        "phase": "http_request_sanitize",
    }

    with caplog.at_level(logging.WARNING):
        rules = cartography.intel.cloudflare.rulesets.get_ruleset_rules(
            client, "account-id", "zone-id", ruleset
        )

    assert rules is None
    client.rulesets.get.assert_called_once_with("rs-1", zone_id="zone-id")
    assert "http_request_sanitize" in caplog.text


def test_get_ruleset_rules_still_raises_other_api_errors():
    client = _autospec_client()
    client.rulesets.get.side_effect = NotFoundError(
        "not found", response=MagicMock(), body=None
    )

    with pytest.raises(NotFoundError):
        cartography.intel.cloudflare.rulesets.get_ruleset_rules(
            client, "account-id", None, {"id": "rs-1"}
        )
