TEST_SUBSCRIPTION_ID = "00-00-00-00"
TEST_ENVIRONMENT_ID = (
    "/subscriptions/00-00-00-00/resourceGroups/TestRG/providers/"
    "Microsoft.App/managedEnvironments/test-env"
)
TEST_APP_ID = (
    "/subscriptions/00-00-00-00/resourceGroups/TestRG/providers/"
    "Microsoft.App/containerApps/test-api"
)
TEST_WORKER_APP_ID = (
    "/subscriptions/00-00-00-00/resourceGroups/TestRG/providers/"
    "Microsoft.App/containerApps/test-worker"
)
TEST_IMAGE_DIGEST = (
    "sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
)
TEST_PRINCIPAL_ID = "11111111-1111-1111-1111-111111111111"

# Shaped like ContainerApp.as_dict() from azure-mgmt-appcontainers 5.x, which
# returns the ARM wire format: camelCase keys nested under "properties".
MOCK_CONTAINER_APPS = [
    {
        "id": TEST_APP_ID,
        "name": "test-api",
        "type": "Microsoft.App/containerApps",
        "location": "eastus",
        "tags": {"env": "uat"},
        "identity": {"type": "SystemAssigned", "principalId": TEST_PRINCIPAL_ID},
        "properties": {
            "provisioningState": "Succeeded",
            "runningStatus": "Running",
            # ARM may return a referenced ID in a different case.
            "managedEnvironmentId": TEST_ENVIRONMENT_ID.upper(),
            "workloadProfileName": "Consumption",
            "latestRevisionName": "test-api--rev2",
            "latestReadyRevisionName": "test-api--rev2",
            "outboundIpAddresses": ["20.1.2.3"],
            "configuration": {
                "ingress": {
                    "external": True,
                    "fqdn": "test-api.example-123.eastus.azurecontainerapps.io",
                    "targetPort": 8080,
                    "transport": "auto",
                    "allowInsecure": False,
                    "customDomains": [{"name": "API.example.com."}],
                },
            },
            "template": {
                "containers": [
                    {
                        "name": "api",
                        "image": f"testregistry.azurecr.io/api@{TEST_IMAGE_DIGEST}",
                        "resources": {"cpu": 0.5, "memory": "1Gi"},
                    },
                ],
                "initContainers": [
                    {
                        "name": "migrate",
                        "image": "testregistry.azurecr.io/migrate:1.4",
                        "resources": {"cpu": 0.25, "memory": "0.5Gi"},
                    },
                ],
            },
        },
    },
    {
        "id": TEST_WORKER_APP_ID,
        "name": "test-worker",
        "type": "Microsoft.App/containerApps",
        "location": "eastus",
        "properties": {
            "provisioningState": "Succeeded",
            "runningStatus": "Running",
            "managedEnvironmentId": TEST_ENVIRONMENT_ID,
            "configuration": {},
            "template": {
                "containers": [
                    {
                        "name": "worker",
                        "image": "testregistry.azurecr.io/worker:2.0",
                        "resources": {"cpu": 1.0, "memory": "2Gi"},
                    },
                ],
            },
        },
    },
]

MOCK_MANAGED_ENVIRONMENTS = [
    {
        "id": TEST_ENVIRONMENT_ID,
        "name": "test-env",
        "location": "eastus",
        "properties": {"vnetConfiguration": {"internal": False}},
    },
]
