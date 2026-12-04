from tests.data.azure.container_instances import TEST_GROUP_CONTAINER_DIGEST

TEST_REGISTRY_ID = "/subscriptions/00-00-00-00/resourceGroups/TestRG/providers/Microsoft.ContainerRegistry/registries/myregistry"
TEST_LOGIN_SERVER = "myregistry.azurecr.io"

# The container instance in tests.data.azure.container_instances runs
# myregistry.azurecr.io/myimage pinned to this manifest list.
TEST_MANIFEST_LIST_DIGEST = TEST_GROUP_CONTAINER_DIGEST
TEST_AMD64_DIGEST = (
    "sha256:1111111111111111111111111111111111111111111111111111111111111111"
)
TEST_ARM64_DIGEST = (
    "sha256:2222222222222222222222222222222222222222222222222222222222222222"
)
TEST_BASE_DIGEST = (
    "sha256:3333333333333333333333333333333333333333333333333333333333333333"
)

# ContainerRegistryManagementClient.registries.list(), as_dict()
MOCK_REGISTRIES = [
    {
        "id": TEST_REGISTRY_ID,
        "name": "myregistry",
        "location": "eastus",
        "tags": {"env": "prod"},
        "sku": {"name": "Premium", "tier": "Premium"},
        "properties": {
            "loginServer": TEST_LOGIN_SERVER,
            "creationDate": "2026-01-15T10:00:00Z",
            "provisioningState": "Succeeded",
            "adminUserEnabled": True,
            "anonymousPullEnabled": False,
            "publicNetworkAccess": "Enabled",
            "networkRuleSet": {"defaultAction": "Allow"},
            "networkRuleBypassOptions": "AzureServices",
            "dataEndpointEnabled": False,
            "zoneRedundancy": "Disabled",
            "encryption": {"status": "disabled"},
            "policies": {"exportPolicy": {"status": "enabled"}},
        },
    },
]

# get_repositories(): each manifest is the registry's generated manifest
# attributes, as_dict().
MOCK_REPOSITORIES = [
    {
        "name": "myimage",
        "manifests": [
            {
                "digest": TEST_MANIFEST_LIST_DIGEST,
                "size": 1024,
                "created_on": "2026-11-01T00:00:00.000Z",
                "last_updated_on": "2026-11-01T00:00:00.000Z",
                "related_artifacts": [
                    {
                        "digest": TEST_AMD64_DIGEST,
                        "architecture": "amd64",
                        "operating_system": "linux",
                    },
                    {
                        "digest": TEST_ARM64_DIGEST,
                        "architecture": "arm64",
                        "operating_system": "linux",
                    },
                ],
                "tags": ["latest", "v1"],
            },
            {
                "digest": TEST_AMD64_DIGEST,
                "size": 52428800,
                "created_on": "2026-11-01T00:00:00.000Z",
                "last_updated_on": "2026-11-01T00:00:00.000Z",
                "architecture": "amd64",
                "operating_system": "linux",
            },
            {
                "digest": TEST_ARM64_DIGEST,
                "size": 51380224,
                "created_on": "2026-11-01T00:00:00.000Z",
                "last_updated_on": "2026-11-01T00:00:00.000Z",
                "architecture": "arm64",
                "operating_system": "linux",
            },
        ],
    },
    {
        "name": "tools/base",
        "manifests": [
            {
                "digest": TEST_BASE_DIGEST,
                "size": 31457280,
                "created_on": "2026-10-01T00:00:00.000Z",
                "last_updated_on": "2026-10-01T00:00:00.000Z",
                "architecture": "amd64",
                "operating_system": "linux",
                "tags": ["1.0"],
            },
        ],
    },
]
