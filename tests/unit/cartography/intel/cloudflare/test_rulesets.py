import inspect
import logging
from unittest.mock import MagicMock

import pytest
from cloudflare import NotFoundError
from cloudflare import PermissionDeniedError
from cloudflare.resources.rulesets.rulesets import RulesetsResource

import cartography.intel.cloudflare.rulesets


def test_sdk_rulesets_list_is_a_typed_paginator():
    # get_rulesets() iterates client.rulesets.list() and calls .to_dict() on each
    # item. cloudflare-python 5.10.0 changed the method to return the raw,
    # unwrapped `result` list (plain dicts, no pagination cursor), which crashes
    # the whole Cloudflare sync with AttributeError. pyproject caps the SDK below
    # 5.10.0; this fails if the cap is lifted before get_rulesets() is adapted.
    return_annotation = str(inspect.signature(RulesetsResource.list).return_annotation)
    assert "SyncCursorPagination" in return_annotation


def test_get_ruleset_rules_skips_a_ruleset_the_token_may_not_read(caplog):
    # Each ruleset phase has its own permission group: a token can list a zone's
    # rulesets yet be refused one of them. That must not abort the sync.
    client = MagicMock()
    client.rulesets.get.side_effect = PermissionDeniedError(
        "request is not authorized", response=MagicMock(), body=None
    )
    ruleset = {
        "id": "rs-1",
        "kind": "zone",
        "name": "default",
        "phase": "http_log_custom_fields",
    }

    with caplog.at_level(logging.WARNING):
        rules = cartography.intel.cloudflare.rulesets.get_ruleset_rules(
            client, "account-id", "zone-id", ruleset
        )

    assert rules == []
    client.rulesets.get.assert_called_once_with("rs-1", zone_id="zone-id")
    assert "http_log_custom_fields" in caplog.text


def test_get_ruleset_rules_still_raises_other_api_errors():
    client = MagicMock()
    client.rulesets.get.side_effect = NotFoundError(
        "not found", response=MagicMock(), body=None
    )

    with pytest.raises(NotFoundError):
        cartography.intel.cloudflare.rulesets.get_ruleset_rules(
            client, "account-id", None, {"id": "rs-1"}
        )
