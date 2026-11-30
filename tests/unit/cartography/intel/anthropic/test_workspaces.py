from cartography.intel.anthropic.workspaces import transform


def test_transform_flattens_unrestricted_geos_and_missing_efs():
    [workspace] = transform(
        [
            {
                "id": "wrkspc_test",
                "data_residency": {
                    "allowed_inference_geos": "unrestricted",
                    "default_inference_geo": "global",
                    "workspace_geo": "us",
                },
                "external_key_id": None,
            }
        ]
    )

    assert workspace["allowed_inference_geos"] == ["unrestricted"]
    assert workspace["default_inference_geo"] == "global"
    assert workspace["human_review"] is None
    assert workspace["safeguards_storage"] is None
    assert workspace["transcripts_storage"] is None
