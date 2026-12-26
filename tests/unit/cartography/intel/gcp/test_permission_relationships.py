import logging
from typing import Any
from unittest.mock import MagicMock
from unittest.mock import patch

import pytest
import yaml

from cartography.intel.gcp import permission_relationships

TEST_PROJECT_ID = "project-abc"
TEST_UPDATE_TAG = 123456789
COMMON_JOB_PARAMS = {
    "UPDATE_TAG": TEST_UPDATE_TAG,
    "ORG_RESOURCE_NAME": "organizations/1337",
    "PROJECT_ID": TEST_PROJECT_ID,
    "gcp_permission_relationships_file": "dummy_path",
}


def _build_policy_bindings(
    permissions: list[str],
    scope: str,
) -> dict[str, dict[str, object]]:
    return {
        "binding-1": {
            "permissions": permission_relationships.compile_permissions(
                {
                    "permissions": permissions,
                    "denied_permissions": [],
                }
            ),
            "scope": permission_relationships.compile_gcp_regex(scope),
        }
    }


def _normalize_principals(principals: dict[str, Any]) -> dict[str, Any]:
    normalized: dict[str, Any] = {}
    for principal_email, bindings in principals.items():
        normalized[principal_email] = {}
        for binding_id, binding_data in bindings.items():
            normalized[principal_email][binding_id] = {
                "permissions": [
                    pattern.pattern
                    for pattern in binding_data["permissions"]["permissions"]
                ],
                "denied_permissions": [
                    pattern.pattern
                    for pattern in binding_data["permissions"]["denied_permissions"]
                ],
                "scope": binding_data["scope"].pattern,
            }
    return normalized


def test_build_principals_from_policy_bindings_uses_in_memory_role_permissions():
    policy_bindings = [
        {
            "id": "binding-1",
            "role": "roles/storage.objectViewer",
            "resource": "//cloudresourcemanager.googleapis.com/projects/project-abc",
            "members": ["alice@example.com"],
            "has_condition": False,
        },
        {
            "id": "binding-2",
            "role": "roles/storage.objectViewer",
            "resource": "//storage.googleapis.com/buckets/bucket-2",
            "members": ["bob@example.com"],
            "has_condition": False,
        },
        {
            "id": "binding-3",
            "role": "roles/storage.objectCreator",
            "resource": "//storage.googleapis.com/buckets/bucket-3",
            "members": ["alice@example.com"],
            "has_condition": False,
        },
    ]
    role_permissions_by_name = {
        "roles/storage.objectViewer": ["storage.objects.get"],
        "roles/storage.objectCreator": ["storage.objects.create"],
    }

    principals = permission_relationships.build_principals_from_policy_bindings(
        policy_bindings,
        role_permissions_by_name,
        TEST_PROJECT_ID,
    )

    assert _normalize_principals(principals) == {
        "alice@example.com": {
            "binding-1": {
                "permissions": ["storage\\.objects\\.get"],
                "denied_permissions": [],
                "scope": "project/project-abc/.*",
            },
            "binding-3": {
                "permissions": ["storage\\.objects\\.create"],
                "denied_permissions": [],
                "scope": "project/project-abc/resource/buckets/bucket-3",
            },
        },
        "bob@example.com": {
            "binding-2": {
                "permissions": ["storage\\.objects\\.get"],
                "denied_permissions": [],
                "scope": "project/project-abc/resource/buckets/bucket-2",
            },
        },
    }


def test_build_principals_from_policy_bindings_logs_context_diagnostics(caplog):
    policy_bindings = [
        {
            "id": "binding-1",
            "role": "roles/storage.objectViewer",
            "resource": "//cloudresourcemanager.googleapis.com/projects/project-abc",
            "members": ["alice@example.com"],
            "has_condition": False,
        },
        {
            "id": "binding-2",
            "role": "roles/storage.objectViewer",
            "resource": "//storage.googleapis.com/buckets/bucket-2",
            "members": ["bob@example.com"],
            "has_condition": False,
        },
        {
            "id": "binding-3",
            "role": "roles/storage.objectViewer",
            "resource": "//storage.googleapis.com/buckets/bucket-3",
            "members": ["alice@example.com"],
            "has_condition": True,
            "condition_title": "business-hours",
            "condition_expression": "request.time.getHours() < 18",
        },
        {
            "id": "binding-4",
            "role": "roles/missing",
            "resource": "//storage.googleapis.com/buckets/bucket-4",
            "members": ["carol@example.com"],
            "has_condition": False,
        },
    ]
    with caplog.at_level(logging.DEBUG):
        principals = permission_relationships.build_principals_from_policy_bindings(
            policy_bindings,
            {"roles/storage.objectViewer": ["storage.objects.get"]},
            TEST_PROJECT_ID,
        )

    # Conditional bindings (binding-3) are now retained, not dropped.
    assert _normalize_principals(principals) == {
        "alice@example.com": {
            "binding-1": {
                "permissions": ["storage\\.objects\\.get"],
                "denied_permissions": [],
                "scope": "project/project-abc/.*",
            },
            "binding-3": {
                "permissions": ["storage\\.objects\\.get"],
                "denied_permissions": [],
                "scope": "project/project-abc/resource/buckets/bucket-3",
            },
        },
        "bob@example.com": {
            "binding-2": {
                "permissions": ["storage\\.objects\\.get"],
                "denied_permissions": [],
                "scope": "project/project-abc/resource/buckets/bucket-2",
            },
        },
    }
    # binding-3 carries its condition metadata onto the compiled assignment.
    assert principals["alice@example.com"]["binding-3"]["has_condition"] is True
    assert (
        principals["alice@example.com"]["binding-3"]["condition_title"]
        == "business-hours"
    )
    assert principals["alice@example.com"]["binding-1"]["has_condition"] is False
    assert any(
        "usable_bindings=3" in record.message
        and "member_assignments=3" in record.message
        and "principals=2" in record.message
        and "conditional_bindings=1" in record.message
        and "skipped_missing_roles=1" in record.message
        for record in caplog.records
        if record.levelno == logging.INFO
    )


def _build_assignment(
    permissions: list[str],
    scope: str,
    has_condition: bool = False,
    condition_title: str | None = None,
    condition_expression: str | None = None,
) -> dict[str, Any]:
    return {
        "permissions": permission_relationships.compile_permissions(
            {"permissions": permissions, "denied_permissions": []}
        ),
        "scope": permission_relationships.compile_gcp_regex(scope),
        "has_condition": has_condition,
        "condition_title": condition_title,
        "condition_expression": condition_expression,
    }


def test_collect_binding_conditions_unconditional():
    policy_bindings = {
        "binding-1": _build_assignment(
            ["storage.objects.get"], "project/project-abc/*"
        ),
    }
    result = permission_relationships.collect_binding_conditions(
        policy_bindings,
        "project/project-abc/resource/buckets/bucket-1",
        ["storage.objects.get"],
    )
    assert result == {
        "has_condition": False,
        "condition_title": None,
        "condition_expression": None,
    }


def test_collect_binding_conditions_conditional():
    policy_bindings = {
        "binding-1": _build_assignment(
            ["storage.objects.get"],
            "project/project-abc/*",
            has_condition=True,
            condition_title="business-hours",
            condition_expression="request.time.getHours() < 18",
        ),
    }
    result = permission_relationships.collect_binding_conditions(
        policy_bindings,
        "project/project-abc/resource/buckets/bucket-1",
        ["storage.objects.get"],
    )
    assert result == {
        "has_condition": True,
        "condition_title": "business-hours",
        "condition_expression": "request.time.getHours() < 18",
    }


def test_collect_binding_conditions_unconditional_wins():
    # A conditional and an unconditional binding both grant access; the edge is
    # effectively unconditional.
    policy_bindings = {
        "conditional": _build_assignment(
            ["storage.objects.get"],
            "project/project-abc/*",
            has_condition=True,
            condition_title="business-hours",
        ),
        "unconditional": _build_assignment(
            ["storage.objects.get"], "project/project-abc/*"
        ),
    }
    result = permission_relationships.collect_binding_conditions(
        policy_bindings,
        "project/project-abc/resource/buckets/bucket-1",
        ["storage.objects.get"],
    )
    assert result["has_condition"] is False


def test_build_principals_from_policy_bindings_returns_empty_without_policy_bindings():
    principals = permission_relationships.build_principals_from_policy_bindings(
        [],
        {},
        TEST_PROJECT_ID,
    )

    assert principals == {}


def test_build_principals_from_policy_bindings_reuses_compiled_assignments_per_binding():
    policy_bindings = [
        {
            "id": "binding-1",
            "role": "roles/storage.objectViewer",
            "resource": "//storage.googleapis.com/buckets/shared-bucket",
            "members": ["alice@example.com", "bob@example.com"],
            "has_condition": False,
        },
    ]
    compiled_permissions = {"permissions": ["compiled"], "denied_permissions": []}
    compiled_scope = MagicMock()

    with (
        patch.object(
            permission_relationships,
            "compile_permissions_from_role",
            return_value=compiled_permissions,
        ) as mock_compile_permissions,
        patch.object(
            permission_relationships,
            "resolve_gcp_scope",
            return_value="project/project-abc/resource/buckets/shared-bucket",
        ),
        patch.object(
            permission_relationships,
            "compile_gcp_regex",
            return_value=compiled_scope,
        ) as mock_compile_scope,
    ):
        principals = permission_relationships.build_principals_from_policy_bindings(
            policy_bindings,
            {"roles/storage.objectViewer": ["storage.objects.get"]},
            TEST_PROJECT_ID,
        )

    mock_compile_permissions.assert_called_once_with(["storage.objects.get"])
    mock_compile_scope.assert_called_once_with(
        "project/project-abc/resource/buckets/shared-bucket"
    )
    assert (
        principals["alice@example.com"]["binding-1"]["permissions"]
        is compiled_permissions
    )
    assert (
        principals["bob@example.com"]["binding-1"]["permissions"]
        is compiled_permissions
    )
    assert principals["alice@example.com"]["binding-1"]["scope"] is compiled_scope
    assert principals["bob@example.com"]["binding-1"]["scope"] is compiled_scope


@pytest.mark.parametrize(
    "target_label,resource_id,expected",
    [
        # Default: id is already the path used in IAM scope strings.
        (
            "GCPCryptoKey",
            "projects/p/locations/us/keyRings/kr/cryptoKeys/k",
            "projects/p/locations/us/keyRings/kr/cryptoKeys/k",
        ),
        # GCS buckets: bare name needs a "buckets/" prefix.
        ("GCPBucket", "my-bucket", "buckets/my-bucket"),
        # BigQuery dataset: legacy "project:dataset" -> path form.
        (
            "GCPBigQueryDataset",
            "my-project:analytics",
            "projects/my-project/datasets/analytics",
        ),
        # BigQuery table: legacy "project:dataset.table" -> path form.
        (
            "GCPBigQueryTable",
            "my-project:analytics.events",
            "projects/my-project/datasets/analytics/tables/events",
        ),
        # BigQuery dataset with no ":" (defensive: leave as-is).
        ("GCPBigQueryDataset", "already-fine", "already-fine"),
    ],
)
def test_canonical_resource_path(target_label, resource_id, expected):
    assert (
        permission_relationships._canonical_resource_path(target_label, resource_id)
        == expected
    )


def test_iter_permission_relationship_batches_preserves_matches():
    principals = {
        "alice@example.com": _build_policy_bindings(
            ["storage.objects.get"],
            "project/project-abc/resource/*",
        ),
        "bob@example.com": _build_policy_bindings(
            ["storage.objects.get"],
            "project/project-abc/resource/buckets/bucket-2",
        ),
    }
    resource_dict = {
        "bucket-1": "project/project-abc/resource/buckets/bucket-1",
        "bucket-2": "project/project-abc/resource/buckets/bucket-2",
        "bucket-3": "project/project-abc/resource/buckets/bucket-3",
    }
    permissions = ["storage.objects.get"]

    batches = list(
        permission_relationships.iter_permission_relationship_batches(
            principals,
            resource_dict,
            permissions,
            batch_size=2,
        )
    )
    flattened = [mapping for batch in batches for mapping in batch]

    assert all(len(batch) <= 2 for batch in batches)
    assert {
        (mapping["principal_email"], mapping["resource_id"]) for mapping in flattened
    } == {
        ("alice@example.com", "bucket-1"),
        ("alice@example.com", "bucket-2"),
        ("alice@example.com", "bucket-3"),
        ("bob@example.com", "bucket-2"),
    }
    # These bindings carry no condition, so edges are flagged unconditional.
    assert all(mapping["has_condition"] is False for mapping in flattened)


def test_filter_bigquery_table_broad_scope_bindings():
    """
    Only bindings placed directly on a table survive. Project scope (which org and
    folder scopes resolve to) and dataset scope are dropped whether or not they
    carry a condition: the GCPBigQueryDataset relationship covers them and the
    tables are one HAS_TABLE hop away.
    """
    # Arrange
    principals = {
        "project-viewer@example.com": _build_policy_bindings(
            ["bigquery.tables.getData"],
            "project/project-abc/*",
        ),
        "dataset-viewer@example.com": _build_policy_bindings(
            ["bigquery.tables.getData"],
            "project/project-abc/resource/projects/project-abc/datasets/analytics",
        ),
        "table-viewer@example.com": _build_policy_bindings(
            ["bigquery.tables.getData"],
            "project/project-abc/resource/projects/project-abc/datasets/analytics/tables/events",
        ),
        # Conditional broad grants follow the same rule as unconditional ones.
        "conditional-project-viewer@example.com": {
            "binding-1": _build_assignment(
                ["bigquery.tables.getData"],
                "project/project-abc/*",
                has_condition=True,
                condition_title="business-hours",
            ),
        },
        "conditional-dataset-viewer@example.com": {
            "binding-1": _build_assignment(
                ["bigquery.tables.getData"],
                "project/project-abc/resource/projects/project-abc/datasets/analytics",
                has_condition=True,
                condition_title="business-hours",
            ),
        },
        # Holds the permission through a different verb only.
        "writer@example.com": _build_policy_bindings(
            ["bigquery.tables.updateData"],
            "project/project-abc/resource/projects/project-abc/datasets/analytics/tables/events",
        ),
    }
    # A project-wide principal that ALSO holds a direct table binding must keep it:
    # that surgical access is the whole point of the table-level relationship.
    principals["project-viewer@example.com"]["binding-exact-table"] = (
        _build_policy_bindings(
            ["bigquery.tables.getData"],
            "project/project-abc/resource/projects/project-abc/datasets/analytics"
            "/tables/events",
        )["binding-1"]
    )

    # Act
    direct_principals = (
        permission_relationships.filter_bigquery_table_broad_scope_bindings(
            principals,
            ["bigquery.tables.getData"],
            TEST_PROJECT_ID,
        )
    )

    # Assert
    assert set(direct_principals) == {
        "project-viewer@example.com",
        "table-viewer@example.com",
    }
    assert set(direct_principals["project-viewer@example.com"]) == {
        "binding-exact-table",
    }
    assert set(direct_principals["table-viewer@example.com"]) == {"binding-1"}


def test_filter_bigquery_table_broad_scope_bindings_drops_org_and_folder_scope():
    """
    Organization- and folder-level grants resolve to the project scope pattern
    (resolve_gcp_scope), so they are dropped like any other project-wide grant.
    """
    # Arrange
    org_scope = permission_relationships.resolve_gcp_scope(
        "//cloudresourcemanager.googleapis.com/organizations/1337",
        TEST_PROJECT_ID,
    )
    folder_scope = permission_relationships.resolve_gcp_scope(
        "//cloudresourcemanager.googleapis.com/folders/42",
        TEST_PROJECT_ID,
    )
    principals = {
        "org-viewer@example.com": _build_policy_bindings(
            ["bigquery.tables.getData"],
            org_scope,
        ),
        "folder-viewer@example.com": _build_policy_bindings(
            ["bigquery.tables.getData"],
            folder_scope,
        ),
    }

    # Act
    direct_principals = (
        permission_relationships.filter_bigquery_table_broad_scope_bindings(
            principals,
            ["bigquery.tables.getData"],
            TEST_PROJECT_ID,
        )
    )

    # Assert
    assert direct_principals == {}


def test_load_permission_relationships_cartesian_product_uses_core_cartesian_product_loader():
    # Arrange
    matchlink_schema = permission_relationships.GCPPermissionMatchLink(
        source_node_label="GCPPrincipal",
        target_node_label="GCPBigQueryTable",
        rel_label="CAN_READ",
    )
    neo4j_session = MagicMock()

    # Act
    with patch.object(
        permission_relationships,
        "load_matchlinks_cartesian_product",
        return_value=4,
    ) as mock_load_cartesian_product:
        loaded_count = (
            permission_relationships.load_permission_relationships_cartesian_product(
                neo4j_session,
                matchlink_schema,
                {"zara@example.com", "alice@example.com"},
                ["project-abc:logs.audit", "project-abc:analytics.events"],
                TEST_UPDATE_TAG,
                TEST_PROJECT_ID,
                "project project-abc",
                principal_batch_size=7,
                resource_batch_size=11,
            )
        )

    # Assert
    assert loaded_count == 4
    mock_load_cartesian_product.assert_called_once_with(
        neo4j_session,
        matchlink_schema,
        ["alice@example.com", "zara@example.com"],
        ["project-abc:analytics.events", "project-abc:logs.audit"],
        source_batch_size=7,
        target_batch_size=11,
        progress_description=(
            "CAN_READ GCPBigQueryTable permissions for project project-abc"
        ),
        lastupdated=TEST_UPDATE_TAG,
        has_condition=False,
        condition_title=None,
        condition_expression=None,
        _sub_resource_label="GCPProject",
        _sub_resource_id=TEST_PROJECT_ID,
    )


def test_scope_aware_loader_uses_cartesian_product_for_project_scope():
    # Arrange
    principals = {
        f"user-{i}@example.com": _build_policy_bindings(
            ["storage.objects.get"],
            "project/project-abc/*",
        )
        for i in range(100)
    }
    resource_dict = {
        f"bucket-{i}": f"project/project-abc/resource/buckets/bucket-{i}"
        for i in range(2000)
    }
    matchlink_schema = permission_relationships.GCPPermissionMatchLink(
        source_node_label="GCPPrincipal",
        target_node_label="GCPBucket",
        rel_label="CAN_READ",
    )
    neo4j_session = MagicMock()

    # Act
    with (
        patch.object(
            permission_relationships,
            "load_permission_relationships_cartesian_product",
            return_value=200000,
        ) as mock_bulk_load,
        patch.object(
            permission_relationships,
            "calculate_permission_relationships_for_resource",
        ) as mock_calculate,
    ):
        loaded_count = permission_relationships.evaluate_and_load_scope_aware_permission_relationships(
            neo4j_session,
            principals,
            resource_dict,
            ["storage.objects.get"],
            matchlink_schema,
            TEST_UPDATE_TAG,
            TEST_PROJECT_ID,
        )

    # Assert
    assert loaded_count == 200000
    mock_bulk_load.assert_called_once_with(
        neo4j_session,
        matchlink_schema,
        set(principals),
        list(resource_dict),
        TEST_UPDATE_TAG,
        TEST_PROJECT_ID,
        "project project-abc",
    )
    mock_calculate.assert_not_called()


def test_bigquery_table_loader_writes_direct_bindings_only():
    """
    The GCPBigQueryTable label never uses the bulk Cartesian path: a project-wide
    grant writes nothing, and only the direct table binding is loaded row by row.
    """
    # Arrange
    principals = {
        "project-viewer@example.com": _build_policy_bindings(
            ["bigquery.tables.getData"],
            "project/project-abc/*",
        ),
        "dataset-viewer@example.com": _build_policy_bindings(
            ["bigquery.tables.getData"],
            "project/project-abc/resource/projects/project-abc/datasets/analytics",
        ),
        "table-viewer@example.com": _build_policy_bindings(
            ["bigquery.tables.getData"],
            "project/project-abc/resource/projects/project-abc/datasets/analytics/tables/events",
        ),
    }
    resource_dict = {
        "project-abc:analytics.events": (
            "project/project-abc/resource/projects/project-abc/datasets/analytics/tables/events"
        ),
        "project-abc:analytics.orders": (
            "project/project-abc/resource/projects/project-abc/datasets/analytics/tables/orders"
        ),
    }
    matchlink_schema = permission_relationships.GCPPermissionMatchLink(
        source_node_label="GCPPrincipal",
        target_node_label="GCPBigQueryTable",
        rel_label="CAN_READ",
    )
    neo4j_session = MagicMock()

    # Act
    with (
        patch.object(
            permission_relationships,
            "load_permission_relationships_cartesian_product",
            return_value=2,
        ) as mock_bulk_load,
        patch.object(
            permission_relationships,
            "load_principal_mappings",
        ) as mock_load_principal_mappings,
    ):
        loaded_count = permission_relationships.evaluate_and_load_scope_aware_permission_relationships(
            neo4j_session,
            principals,
            resource_dict,
            ["bigquery.tables.getData"],
            matchlink_schema,
            TEST_UPDATE_TAG,
            TEST_PROJECT_ID,
        )

    # Assert
    assert loaded_count == 1
    mock_bulk_load.assert_not_called()
    mock_load_principal_mappings.assert_called_once()
    assert mock_load_principal_mappings.call_args.args[1] == [
        {
            "principal_email": "table-viewer@example.com",
            "resource_id": "project-abc:analytics.events",
            "has_condition": False,
            "condition_title": None,
            "condition_expression": None,
        },
    ]


def test_sync_loads_permission_relationships_in_multiple_batches(monkeypatch):
    principals = {
        "alice@example.com": _build_policy_bindings(
            ["storage.objects.get"],
            "project/project-abc/resource/*",
        ),
    }
    resource_dict = {
        "bucket-1": "project/project-abc/resource/buckets/bucket-1",
        "bucket-2": "project/project-abc/resource/buckets/bucket-2",
        "bucket-3": "project/project-abc/resource/buckets/bucket-3",
    }
    relationship_mapping = [
        {
            "permissions": ["storage.objects.get"],
            "relationship_name": "CAN_READ",
            "target_label": "GCPBucket",
        }
    ]
    neo4j_session = MagicMock()

    monkeypatch.setattr(
        permission_relationships,
        "GCP_PERMISSION_RELATIONSHIP_BATCH_SIZE",
        2,
    )

    with (
        patch.object(
            permission_relationships,
            "parse_permission_relationships_file",
            return_value=relationship_mapping,
        ),
        patch.object(
            permission_relationships,
            "get_resource_ids",
            return_value=resource_dict,
        ),
        patch.object(
            permission_relationships,
            "load_principal_mappings",
        ) as mock_load_principal_mappings,
        patch.object(
            permission_relationships,
            "cleanup_rpr",
        ) as mock_cleanup_rpr,
    ):
        permission_relationships.sync(
            neo4j_session,
            TEST_PROJECT_ID,
            TEST_UPDATE_TAG,
            COMMON_JOB_PARAMS,
            principals,
        )

    assert mock_load_principal_mappings.call_count == 2
    assert [
        len(call.args[1]) for call in mock_load_principal_mappings.call_args_list
    ] == [
        2,
        1,
    ]
    mock_cleanup_rpr.assert_called_once()


def test_sync_skips_cleanup_when_batch_load_fails(monkeypatch):
    principals = {
        "alice@example.com": _build_policy_bindings(
            ["storage.objects.get"],
            "project/project-abc/resource/*",
        ),
    }
    resource_dict = {
        "bucket-1": "project/project-abc/resource/buckets/bucket-1",
        "bucket-2": "project/project-abc/resource/buckets/bucket-2",
    }
    relationship_mapping = [
        {
            "permissions": ["storage.objects.get"],
            "relationship_name": "CAN_READ",
            "target_label": "GCPBucket",
        }
    ]
    neo4j_session = MagicMock()

    monkeypatch.setattr(
        permission_relationships,
        "GCP_PERMISSION_RELATIONSHIP_BATCH_SIZE",
        2,
    )

    with (
        patch.object(
            permission_relationships,
            "parse_permission_relationships_file",
            return_value=relationship_mapping,
        ),
        patch.object(
            permission_relationships,
            "get_resource_ids",
            return_value=resource_dict,
        ),
        patch.object(
            permission_relationships,
            "load_principal_mappings",
            side_effect=RuntimeError("boom"),
        ),
        patch.object(
            permission_relationships,
            "cleanup_rpr",
        ) as mock_cleanup_rpr,
    ):
        with pytest.raises(RuntimeError, match="boom"):
            permission_relationships.sync(
                neo4j_session,
                TEST_PROJECT_ID,
                TEST_UPDATE_TAG,
                COMMON_JOB_PARAMS,
                principals,
            )

    mock_cleanup_rpr.assert_not_called()


def test_parse_permission_relationships_file_loads_custom_mapping(tmp_path):
    mapping_file = tmp_path / "custom.yaml"
    mapping_file.write_text(
        """
- target_label: GCPBucket
  permissions:
  - storage.objects.get
  relationship_name: CAN_READ
""",
    )

    mapping = permission_relationships.parse_permission_relationships_file(
        str(mapping_file),
    )

    assert mapping == [
        {
            "target_label": "GCPBucket",
            "permissions": ["storage.objects.get"],
            "relationship_name": "CAN_READ",
        },
    ]


def test_parse_permission_relationships_file_rejects_python_tags(tmp_path):
    mapping_file = tmp_path / "python_tag.yaml"
    mapping_file.write_text(
        """
- target_label: GCPBucket
  permissions: !!python/tuple [storage.objects.get]
  relationship_name: CAN_READ
""",
    )

    with pytest.raises(yaml.constructor.ConstructorError, match="python/tuple"):
        permission_relationships.parse_permission_relationships_file(
            str(mapping_file),
        )
