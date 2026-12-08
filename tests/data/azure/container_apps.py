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
                    "transport": "Auto",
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


# Recorded from the Azure Container Apps REST API (api-version 2026-07-01) for
# apps in a VNet-internal environment, with identifiers replaced and each app's
# outbound IP list trimmed to three. app-tag-multi runs an Azure Container
# Registry index by tag with an init container by tag, app-digest-index pins the
# index by digest, and app-external-registry runs an image from another registry.
REST_CONTAINER_APPS_LIST = {
    "value": [
        {
            "id": "/subscriptions/00-00-00-00/resourceGroups/TestRG/providers/Microsoft.App/containerapps/app-tag-multi",
            "identity": {
                "principalId": "00000001-0000-0000-0000-000000000001",
                "tenantId": "00000000-0000-0000-0000-000000000000",
                "type": "SystemAssigned, UserAssigned",
                "userAssignedIdentities": {
                    "/subscriptions/00-00-00-00/resourcegroups/TestRG/providers/Microsoft.ManagedIdentity/userAssignedIdentities/test-uami": {
                        "clientId": "00000002-0000-0000-0000-000000000002",
                        "principalId": "00000003-0000-0000-0000-000000000003",
                    }
                },
            },
            "location": "East US",
            "name": "app-tag-multi",
            "properties": {
                "configuration": {
                    "activeRevisionsMode": "Single",
                    "dapr": None,
                    "identitySettings": [],
                    "ingress": {
                        "additionalPortMappings": None,
                        "allowInsecure": False,
                        "clientCertificateMode": None,
                        "corsPolicy": None,
                        "customDomains": None,
                        "exposedPort": 0,
                        "external": False,
                        "fqdn": "app-tag-multi.internal.test-env-0000.eastus.azurecontainerapps.io",
                        "ipSecurityRestrictions": None,
                        "stickySessions": None,
                        "targetPort": 80,
                        "traffic": [{"latestRevision": True, "weight": 100}],
                        "transport": "Auto",
                    },
                    "maxInactiveRevisions": 100,
                    "registries": [
                        {
                            "identity": "/subscriptions/00-00-00-00/resourcegroups/TestRG/providers/Microsoft.ManagedIdentity/userAssignedIdentities/test-uami",
                            "passwordSecretRef": "",
                            "server": "testregistry.azurecr.io",
                            "username": "",
                        }
                    ],
                    "runtime": None,
                    "secrets": None,
                    "service": None,
                },
                "customDomainVerificationId": "228751CCA864CBE19E748B402FFA9378C7EA3F05FE9861BCCE97B4BA65CBC949",
                "delegatedIdentities": [],
                "environmentId": "/subscriptions/00-00-00-00/resourceGroups/TestRG/providers/Microsoft.App/managedEnvironments/test-env",
                "eventStreamEndpoint": "https://eastus.azurecontainerapps.dev/subscriptions/00-00-00-00/resourceGroups/TestRG/containerApps/app-tag-multi/eventstream",
                "latestReadyRevisionName": "app-tag-multi--vt3pxqf",
                "latestRevisionFqdn": "app-tag-multi--vt3pxqf.internal.test-env-0000.eastus.azurecontainerapps.io",
                "latestRevisionName": "app-tag-multi--vt3pxqf",
                "managedEnvironmentId": "/subscriptions/00-00-00-00/resourceGroups/TestRG/providers/Microsoft.App/managedEnvironments/test-env",
                "networking": None,
                "outboundIpAddresses": ["203.0.113.10", "203.0.113.11", "203.0.113.12"],
                "provisioningState": "Succeeded",
                "runningStatus": "Running",
                "template": {
                    "containers": [
                        {
                            "image": "testregistry.azurecr.io/web:1.27-alpine",
                            "name": "web",
                            "resources": {
                                "cpu": 0.25,
                                "ephemeralStorage": "1Gi",
                                "memory": "0.5Gi",
                            },
                        }
                    ],
                    "initContainers": [
                        {
                            "command": ["/bin/true"],
                            "image": "testregistry.azurecr.io/web-amd64:1",
                            "name": "init",
                            "resources": {
                                "cpu": 0.25,
                                "ephemeralStorage": "1Gi",
                                "memory": "0.5Gi",
                            },
                        }
                    ],
                    "revisionSuffix": "",
                    "scale": {
                        "cooldownPeriod": 300,
                        "maxReplicas": 1,
                        "minReplicas": 0,
                        "pollingInterval": 30,
                        "rules": None,
                    },
                    "serviceBinds": None,
                    "terminationGracePeriodSeconds": None,
                    "volumes": None,
                },
                "workloadProfileName": "Consumption",
            },
            "systemData": {
                "createdAt": "2026-12-04T23:05:30.972435",
                "createdBy": "user@example.com",
                "createdByType": "User",
                "lastModifiedAt": "2026-12-04T23:05:30.972435",
                "lastModifiedBy": "user@example.com",
                "lastModifiedByType": "User",
            },
            "tags": {"env": "uat"},
            "type": "Microsoft.App/containerApps",
        },
        {
            "id": "/subscriptions/00-00-00-00/resourceGroups/TestRG/providers/Microsoft.App/containerapps/app-digest-index",
            "identity": {
                "principalId": "00000004-0000-0000-0000-000000000004",
                "tenantId": "00000000-0000-0000-0000-000000000000",
                "type": "SystemAssigned, UserAssigned",
                "userAssignedIdentities": {
                    "/subscriptions/00-00-00-00/resourcegroups/TestRG/providers/Microsoft.ManagedIdentity/userAssignedIdentities/test-uami": {
                        "clientId": "00000002-0000-0000-0000-000000000002",
                        "principalId": "00000003-0000-0000-0000-000000000003",
                    }
                },
            },
            "location": "East US",
            "name": "app-digest-index",
            "properties": {
                "configuration": {
                    "activeRevisionsMode": "Single",
                    "dapr": None,
                    "identitySettings": [],
                    "ingress": {
                        "additionalPortMappings": None,
                        "allowInsecure": False,
                        "clientCertificateMode": None,
                        "corsPolicy": None,
                        "customDomains": None,
                        "exposedPort": 0,
                        "external": False,
                        "fqdn": "app-digest-index.internal.test-env-0000.eastus.azurecontainerapps.io",
                        "ipSecurityRestrictions": None,
                        "stickySessions": None,
                        "targetPort": 80,
                        "traffic": [{"latestRevision": True, "weight": 100}],
                        "transport": "Auto",
                    },
                    "maxInactiveRevisions": 100,
                    "registries": [
                        {
                            "identity": "/subscriptions/00-00-00-00/resourcegroups/TestRG/providers/Microsoft.ManagedIdentity/userAssignedIdentities/test-uami",
                            "passwordSecretRef": "",
                            "server": "testregistry.azurecr.io",
                            "username": "",
                        }
                    ],
                    "runtime": None,
                    "secrets": None,
                    "service": None,
                },
                "customDomainVerificationId": "228751CCA864CBE19E748B402FFA9378C7EA3F05FE9861BCCE97B4BA65CBC949",
                "delegatedIdentities": [],
                "environmentId": "/subscriptions/00-00-00-00/resourceGroups/TestRG/providers/Microsoft.App/managedEnvironments/test-env",
                "eventStreamEndpoint": "https://eastus.azurecontainerapps.dev/subscriptions/00-00-00-00/resourceGroups/TestRG/containerApps/app-digest-index/eventstream",
                "latestReadyRevisionName": "app-digest-index--23v9pic",
                "latestRevisionFqdn": "app-digest-index--23v9pic.internal.test-env-0000.eastus.azurecontainerapps.io",
                "latestRevisionName": "app-digest-index--23v9pic",
                "managedEnvironmentId": "/subscriptions/00-00-00-00/resourceGroups/TestRG/providers/Microsoft.App/managedEnvironments/test-env",
                "networking": None,
                "outboundIpAddresses": ["203.0.113.10", "203.0.113.11", "203.0.113.12"],
                "provisioningState": "Succeeded",
                "runningStatus": "Running",
                "template": {
                    "containers": [
                        {
                            "image": "testregistry.azurecr.io/web@sha256:65645c7bb6a0661892a8b03b89d0743208a18dd2f3f17a54ef4b76fb8e2f2a10",
                            "name": "web",
                            "resources": {
                                "cpu": 0.25,
                                "ephemeralStorage": "1Gi",
                                "memory": "0.5Gi",
                            },
                        }
                    ],
                    "initContainers": None,
                    "revisionSuffix": "",
                    "scale": {
                        "cooldownPeriod": 300,
                        "maxReplicas": 1,
                        "minReplicas": 0,
                        "pollingInterval": 30,
                        "rules": None,
                    },
                    "serviceBinds": None,
                    "terminationGracePeriodSeconds": None,
                    "volumes": None,
                },
                "workloadProfileName": "Consumption",
            },
            "systemData": {
                "createdAt": "2026-12-04T23:05:49.3987311",
                "createdBy": "user@example.com",
                "createdByType": "User",
                "lastModifiedAt": "2026-12-04T23:05:49.3987311",
                "lastModifiedBy": "user@example.com",
                "lastModifiedByType": "User",
            },
            "tags": {"env": "uat"},
            "type": "Microsoft.App/containerApps",
        },
        {
            "id": "/subscriptions/00-00-00-00/resourceGroups/TestRG/providers/Microsoft.App/containerapps/app-external-registry",
            "identity": {
                "principalId": "00000008-0000-0000-0000-000000000008",
                "tenantId": "00000000-0000-0000-0000-000000000000",
                "type": "SystemAssigned, UserAssigned",
                "userAssignedIdentities": {
                    "/subscriptions/00-00-00-00/resourcegroups/TestRG/providers/Microsoft.ManagedIdentity/userAssignedIdentities/test-uami": {
                        "clientId": "00000002-0000-0000-0000-000000000002",
                        "principalId": "00000003-0000-0000-0000-000000000003",
                    }
                },
            },
            "location": "East US",
            "name": "app-external-registry",
            "properties": {
                "configuration": {
                    "activeRevisionsMode": "Single",
                    "dapr": None,
                    "identitySettings": [],
                    "ingress": {
                        "additionalPortMappings": None,
                        "allowInsecure": False,
                        "clientCertificateMode": None,
                        "corsPolicy": None,
                        "customDomains": None,
                        "exposedPort": 0,
                        "external": False,
                        "fqdn": "app-external-registry.internal.test-env-0000.eastus.azurecontainerapps.io",
                        "ipSecurityRestrictions": None,
                        "stickySessions": None,
                        "targetPort": 80,
                        "traffic": [{"latestRevision": True, "weight": 100}],
                        "transport": "Auto",
                    },
                    "maxInactiveRevisions": 100,
                    "registries": None,
                    "runtime": None,
                    "secrets": None,
                    "service": None,
                },
                "customDomainVerificationId": "228751CCA864CBE19E748B402FFA9378C7EA3F05FE9861BCCE97B4BA65CBC949",
                "delegatedIdentities": [],
                "environmentId": "/subscriptions/00-00-00-00/resourceGroups/TestRG/providers/Microsoft.App/managedEnvironments/test-env",
                "eventStreamEndpoint": "https://eastus.azurecontainerapps.dev/subscriptions/00-00-00-00/resourceGroups/TestRG/containerApps/app-external-registry/eventstream",
                "latestReadyRevisionName": "app-external-registry--abjqr0d",
                "latestRevisionFqdn": "app-external-registry--abjqr0d.internal.test-env-0000.eastus.azurecontainerapps.io",
                "latestRevisionName": "app-external-registry--abjqr0d",
                "managedEnvironmentId": "/subscriptions/00-00-00-00/resourceGroups/TestRG/providers/Microsoft.App/managedEnvironments/test-env",
                "networking": None,
                "outboundIpAddresses": ["203.0.113.10", "203.0.113.11", "203.0.113.12"],
                "provisioningState": "Succeeded",
                "runningStatus": "Running",
                "template": {
                    "containers": [
                        {
                            "image": "mcr.microsoft.com/k8se/quickstart:latest",
                            "name": "quickstart",
                            "resources": {
                                "cpu": 0.25,
                                "ephemeralStorage": "1Gi",
                                "memory": "0.5Gi",
                            },
                        }
                    ],
                    "initContainers": None,
                    "revisionSuffix": "",
                    "scale": {
                        "cooldownPeriod": 300,
                        "maxReplicas": 1,
                        "minReplicas": 0,
                        "pollingInterval": 30,
                        "rules": None,
                    },
                    "serviceBinds": None,
                    "terminationGracePeriodSeconds": None,
                    "volumes": None,
                },
                "workloadProfileName": "Consumption",
            },
            "systemData": {
                "createdAt": "2026-12-04T23:06:52.4240701",
                "createdBy": "user@example.com",
                "createdByType": "User",
                "lastModifiedAt": "2026-12-04T23:06:52.4240701",
                "lastModifiedBy": "user@example.com",
                "lastModifiedByType": "User",
            },
            "tags": {"env": "uat"},
            "type": "Microsoft.App/containerApps",
        },
    ]
}

REST_MANAGED_ENVIRONMENTS_LIST = {
    "value": [
        {
            "id": "/subscriptions/00-00-00-00/resourceGroups/TestRG/providers/Microsoft.App/managedEnvironments/test-env",
            "location": "East US",
            "name": "test-env",
            "properties": {
                "appInsightsConfiguration": None,
                "appLogsConfiguration": {
                    "destination": None,
                    "logAnalyticsConfiguration": None,
                },
                "customDomainConfiguration": {
                    "certificateKeyVaultProperties": None,
                    "certificatePassword": None,
                    "certificateValue": None,
                    "customDomainVerificationId": "228751CCA864CBE19E748B402FFA9378C7EA3F05FE9861BCCE97B4BA65CBC949",
                    "dnsSuffix": None,
                    "expirationDate": None,
                    "subjectName": None,
                    "thumbprint": None,
                },
                "daprAIConnectionString": None,
                "daprAIInstrumentationKey": None,
                "daprConfiguration": {"version": "1.16.4-msft.15"},
                "defaultDomain": "test-env-0000.eastus.azurecontainerapps.io",
                "environmentMode": "WorkloadProfiles",
                "eventStreamEndpoint": "https://eastus.azurecontainerapps.dev/subscriptions/00-00-00-00/resourceGroups/TestRG/managedEnvironments/test-env/eventstream",
                "infrastructureResourceGroup": "ME_test-env_TestRG_eastus",
                "ingressConfiguration": None,
                "kedaConfiguration": {"version": "2.20.2"},
                "openTelemetryConfiguration": None,
                "peerAuthentication": {"mtls": {"enabled": False}},
                "peerTrafficConfiguration": {"encryption": {"enabled": False}},
                "provisioningState": "Succeeded",
                "publicNetworkAccess": "Disabled",
                "staticIp": "10.80.0.26",
                "vnetConfiguration": {
                    "dockerBridgeCidr": None,
                    "infrastructureSubnetId": "/subscriptions/00-00-00-00/resourceGroups/TestRG/providers/Microsoft.Network/virtualNetworks/test-vnet/subnets/aca",
                    "internal": True,
                    "platformReservedCidr": None,
                    "platformReservedDnsIP": None,
                },
                "workloadProfiles": [
                    {
                        "enableFips": False,
                        "name": "Consumption",
                        "workloadProfileType": "Consumption",
                    }
                ],
                "zoneRedundant": False,
            },
            "systemData": {
                "createdAt": "2026-12-04T22:57:23.7903573",
                "createdBy": "user@example.com",
                "createdByType": "User",
                "lastModifiedAt": "2026-12-04T22:57:23.7903573",
                "lastModifiedBy": "user@example.com",
                "lastModifiedByType": "User",
            },
            "tags": {"env": "uat"},
            "type": "Microsoft.App/managedEnvironments",
        }
    ]
}
