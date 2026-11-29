import inspect

from cloudflare.resources.rulesets.rulesets import RulesetsResource


def test_sdk_rulesets_list_is_a_typed_paginator():
    # get_rulesets() iterates client.rulesets.list() and calls .to_dict() on each
    # item. cloudflare-python 5.10.0 changed the method to return the raw,
    # unwrapped `result` list (plain dicts, no pagination cursor), which crashes
    # the whole Cloudflare sync with AttributeError. pyproject caps the SDK below
    # 5.10.0; this fails if the cap is lifted before get_rulesets() is adapted.
    return_annotation = str(inspect.signature(RulesetsResource.list).return_annotation)
    assert "SyncCursorPagination" in return_annotation
