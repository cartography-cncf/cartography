TEST_GROUP_CONTAINER_DIGEST = (
    "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
)
TEST_CONTAINER_GROUP_ID = "/subscriptions/00-00-00-00/resourceGroups/TestRG/providers/Microsoft.ContainerInstance/containerGroups/my-test-aci"

MOCK_CONTAINER_GROUP_WITH_CONTAINERS = [
    {
        "id": TEST_CONTAINER_GROUP_ID,
        "name": "my-test-aci",
        "location": "eastus",
        "type": "Microsoft.ContainerInstance/containerGroups",
        "provisioning_state": "Succeeded",
        "os_type": "Linux",
        "containers": [
            {
                "name": "my-container",
                "image": f"myregistry.azurecr.io/myimage@{TEST_GROUP_CONTAINER_DIGEST}",
                "resources": {
                    "requests": {"cpu": 1.0, "memory_in_gb": 1.5},
                    "limits": {"cpu": 2.0, "memory_in_gb": 3.0},
                },
                "instance_view": {
                    "current_state": {
                        "state": "Running",
                    },
                },
            },
        ],
    },
]

MOCK_CONTAINER_GROUPS = [
    {
        "id": "/subscriptions/00-00-00-00/resourceGroups/TestRG/providers/Microsoft.ContainerInstance/containerGroups/my-test-aci",
        "name": "my-test-aci",
        "location": "eastus",
        "type": "Microsoft.ContainerInstance/containerGroups",
        "provisioning_state": "Succeeded",
        "ip_address": {
            "ip": "20.245.100.1",
            "type": "Public",
        },
        "os_type": "Linux",
        "tags": {"env": "prod", "service": "container-instance"},
    },
    {
        "id": "/subscriptions/00-00-00-00/resourceGroups/TestRG/providers/Microsoft.ContainerInstance/containerGroups/my-private-aci",
        "name": "my-private-aci",
        "location": "eastus",
        "type": "Microsoft.ContainerInstance/containerGroups",
        "provisioning_state": "Succeeded",
        "ip_address": {
            "ip": "10.0.1.5",
            "type": "Private",
        },
        "os_type": "Linux",
        "subnet_ids": [
            {
                "id": "/subscriptions/00-00-00-00/resourceGroups/TestRG/providers/Microsoft.Network/virtualNetworks/my-test-vnet/subnets/my-test-subnet",
            },
        ],
        "tags": {"env": "prod", "service": "container-instance"},
    },
]


# Recorded from the Azure Container Instances REST API (api-version 2023-05-01)
# for a container group running an Azure Container Registry image by tag, with
# identifiers replaced. The subscription-wide list leaves out each container's
# instance view; reading the group returns it with the runtime state.
REST_CONTAINER_GROUP_NAME = "aci-tag"
REST_CONTAINER_GROUP_ID = "/subscriptions/00-00-00-00/resourceGroups/TestRG/providers/Microsoft.ContainerInstance/containerGroups/aci-tag"
REST_CONTAINER_GROUPS_LIST = {
    "value": [
        {
            "id": "/subscriptions/00-00-00-00/resourceGroups/TestRG/providers/Microsoft.ContainerInstance/containerGroups/aci-tag",
            "identity": {
                "tenantId": "00000000-0000-0000-0000-000000000000",
                "type": "UserAssigned",
                "userAssignedIdentities": {
                    "/subscriptions/00-00-00-00/resourcegroups/TestRG/providers/Microsoft.ManagedIdentity/userAssignedIdentities/test-uami": {
                        "clientId": "00000001-0000-0000-0000-000000000001",
                        "principalId": "00000002-0000-0000-0000-000000000002",
                    }
                },
            },
            "location": "eastus",
            "name": "aci-tag",
            "properties": {
                "containers": [
                    {
                        "name": "aci-tag",
                        "properties": {
                            "configMap": {"keyValuePairs": {}},
                            "environmentVariables": [],
                            "image": "testregistry.azurecr.io/hello:latest",
                            "ports": [],
                            "resources": {"requests": {"cpu": 0.5, "memoryInGB": 0.5}},
                        },
                    }
                ],
                "imageRegistryCredentials": [
                    {
                        "identity": "/subscriptions/00-00-00-00/resourcegroups/TestRG/providers/Microsoft.ManagedIdentity/userAssignedIdentities/test-uami",
                        "isDelegatedIdentity": False,
                        "server": "testregistry.azurecr.io",
                    }
                ],
                "initContainers": [],
                "isCreatedFromStandbyPool": False,
                "isCustomProvisioningTimeout": False,
                "osType": "Linux",
                "provisioningState": "Succeeded",
                "provisioningTimeoutInSeconds": 1800,
                "restartPolicy": "Never",
                "sku": "Standard",
            },
            "tags": {"env": "uat"},
            "type": "Microsoft.ContainerInstance/containerGroups",
        }
    ]
}

REST_CONTAINER_GROUP_GET = {
    "id": "/subscriptions/00-00-00-00/resourceGroups/TestRG/providers/Microsoft.ContainerInstance/containerGroups/aci-tag",
    "identity": {
        "tenantId": "00000000-0000-0000-0000-000000000000",
        "type": "UserAssigned",
        "userAssignedIdentities": {
            "/subscriptions/00-00-00-00/resourcegroups/TestRG/providers/Microsoft.ManagedIdentity/userAssignedIdentities/test-uami": {
                "clientId": "00000001-0000-0000-0000-000000000001",
                "principalId": "00000002-0000-0000-0000-000000000002",
            }
        },
    },
    "location": "eastus",
    "name": "aci-tag",
    "properties": {
        "containers": [
            {
                "name": "aci-tag",
                "properties": {
                    "configMap": {"keyValuePairs": {}},
                    "environmentVariables": [],
                    "image": "testregistry.azurecr.io/hello:latest",
                    "instanceView": {
                        "currentState": {
                            "detailStatus": "",
                            "startTime": "2026-12-04T23:06:36.997Z",
                            "state": "Running",
                        },
                        "events": [
                            {
                                "count": 1,
                                "firstTimestamp": "2026-12-04T23:06:20Z",
                                "lastTimestamp": "2026-12-04T23:06:20Z",
                                "message": 'pulling image "testregistry.azurecr.io/hello@sha256:b9cec4d6b50c6bf25e3f7f93bdc1628e5dca972cf132d38ed8f5bc955bb179c3"',
                                "name": "Pulling",
                                "type": "Normal",
                            },
                            {
                                "count": 1,
                                "firstTimestamp": "2026-12-04T23:06:26Z",
                                "lastTimestamp": "2026-12-04T23:06:26Z",
                                "message": 'Successfully pulled image "testregistry.azurecr.io/hello@sha256:b9cec4d6b50c6bf25e3f7f93bdc1628e5dca972cf132d38ed8f5bc955bb179c3"',
                                "name": "Pulled",
                                "type": "Normal",
                            },
                            {
                                "count": 1,
                                "firstTimestamp": "2026-12-04T23:06:36Z",
                                "lastTimestamp": "2026-12-04T23:06:36Z",
                                "message": "Started container",
                                "name": "Started",
                                "type": "Normal",
                            },
                        ],
                        "restartCount": 0,
                    },
                    "ports": [],
                    "resources": {"requests": {"cpu": 0.5, "memoryInGB": 0.5}},
                },
            }
        ],
        "imageRegistryCredentials": [
            {
                "identity": "/subscriptions/00-00-00-00/resourcegroups/TestRG/providers/Microsoft.ManagedIdentity/userAssignedIdentities/test-uami",
                "isDelegatedIdentity": False,
                "server": "testregistry.azurecr.io",
            }
        ],
        "initContainers": [],
        "instanceView": {"events": [], "state": "Running"},
        "isCreatedFromStandbyPool": False,
        "isCustomProvisioningTimeout": False,
        "osType": "Linux",
        "provisioningState": "Succeeded",
        "provisioningTimeoutInSeconds": 1800,
        "restartPolicy": "Never",
        "sku": "Standard",
    },
    "tags": {"env": "uat"},
    "type": "Microsoft.ContainerInstance/containerGroups",
}
