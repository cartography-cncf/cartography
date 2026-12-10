ANTHROPIC_WORKSPACES = [
    {
        "id": "wrkspc_01JwQvzr7rXLA5AGx3HKfFUJ",
        "type": "workspace",
        "name": "Springfield Nuclear Power Plant",
        "created_at": "2024-10-30T23:58:27.427722Z",
        "archived_at": "2024-11-01T23:59:27.427722Z",
        "display_color": "#6C5BB9",
        "data_residency": {
            "allowed_inference_geos": ["us"],
            "default_inference_geo": "us",
            "workspace_geo": "us",
        },
        "external_key_id": "ekey_01SDCCSbTxrXDpWc1phhtcfK",
        "user_profile_id": None,
        "tags": {"team": "reactor"},
        "inference_data_privacy": {
            "human_review": {"type": "disabled"},
            "safeguards_storage": {
                "type": "external",
                "external_storage_id": "estrg_01SDCCSbTxrXDpWc1phhtcfK",
            },
            "transcripts_storage": {"type": "internal"},
        },
    }
]

ANTHROPIC_WORKSPACES_MEMBERS = [
    {
        "type": "workspace_member",
        "user_id": "user_EneequohSheesh3Ohtaefu8we2aite",
        "workspace_id": "wrkspc_01JwQvzr7rXLA5AGx3HKfFUJ",
        "workspace_role": "workspace_admin",
    },
    {
        "type": "workspace_member",
        "user_id": "user_Oov3aYewo6ZuoGh8thaiV1uNoy1aXe",
        "workspace_id": "wrkspc_01JwQvzr7rXLA5AGx3HKfFUJ",
        "workspace_role": "workspace_user",
    },
]
