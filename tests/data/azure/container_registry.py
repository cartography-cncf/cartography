# Recorded from a live registry and sanitized: the subscription, resource group
# and registry names are replaced, and nothing else is edited.

# ContainerRegistryManagementClient.registries.list(), as_dict(), without systemData.
MOCK_REGISTRIES = [
    {
        "sku": {"name": "Basic", "tier": "Basic"},
        "type": "Microsoft.ContainerRegistry/registries",
        "id": "/subscriptions/00-00-00-00/resourceGroups/TestRG/providers/Microsoft.ContainerRegistry/registries/myregistry",
        "name": "myregistry",
        "location": "eastus",
        "tags": {"env": "prod"},
        "properties": {
            "loginServer": "myregistry.azurecr.io",
            "creationDate": "2026-12-04T19:30:39.5038768Z",
            "provisioningState": "Succeeded",
            "adminUserEnabled": False,
            "policies": {
                "quarantinePolicy": {"status": "disabled"},
                "trustPolicy": {"type": "Notary", "status": "disabled"},
                "retentionPolicy": {
                    "days": 7,
                    "lastUpdatedTime": "2026-12-04T19:46:39.663157+00:00",
                    "status": "disabled",
                },
                "exportPolicy": {"status": "enabled"},
                "azureADAuthenticationAsArmPolicy": {"status": "disabled"},
            },
            "encryption": {"status": "disabled"},
            "dataEndpointEnabled": False,
            "regionalEndpoints": "Disabled",
            "dataEndpointHostNames": [],
            "regionalEndpointHostNames": [],
            "endpointProtocol": "IPv4",
            "privateEndpointConnections": [],
            "publicNetworkAccess": "Enabled",
            "networkRuleBypassOptions": "AzureServices",
            "networkRuleBypassAllowedForTasks": False,
            "zoneRedundancy": "Disabled",
            "anonymousPullEnabled": False,
            "roleAssignmentMode": "LegacyRegistryPermissions",
        },
    }
]

# get_repositories(): the manifest listing, plus the media type and content of
# each manifest the listing reports no platform for.
MOCK_REPOSITORIES = [
    {
        "name": "base/azurelinux",
        "manifests": [
            {
                "digest": "sha256:d0364d7a968b9f88631fd0c84b007339d9598b5fcdb2e9bfda0a8c898f7ba742",
                "size": 63866192,
                "created_on": "2026-12-04T19:31:52.061103Z",
                "last_updated_on": "2026-12-04T19:31:52.061103Z",
                "tags": ["3.0"],
                "changeable_attributes": {
                    "can_delete": True,
                    "can_write": True,
                    "can_list": True,
                    "can_read": True,
                },
                "media_type": "application/vnd.docker.distribution.manifest.list.v2+json",
                "manifest": {
                    "schemaVersion": 2,
                    "mediaType": "application/vnd.docker.distribution.manifest.list.v2+json",
                    "manifests": [
                        {
                            "mediaType": "application/vnd.docker.distribution.manifest.v2+json",
                            "size": 528,
                            "digest": "sha256:e90e757923d20c24e1ad482fba163840398be02048165a115bc8df3b0b9e82a4",
                            "platform": {
                                "architecture": "amd64",
                                "os": "linux",
                                "os.version": "azurelinux-3.0",
                            },
                        },
                        {
                            "mediaType": "application/vnd.docker.distribution.manifest.v2+json",
                            "size": 528,
                            "digest": "sha256:efbda78d15e30f3bf94daa87ef4c423fc8a9526a32dd208f482c1c5c74fa94df",
                            "platform": {
                                "architecture": "arm64",
                                "os": "linux",
                                "os.version": "azurelinux-3.0",
                                "variant": "v8",
                            },
                        },
                    ],
                },
            },
            {
                "digest": "sha256:e90e757923d20c24e1ad482fba163840398be02048165a115bc8df3b0b9e82a4",
                "size": 33057715,
                "created_on": "2026-12-04T19:31:54.110967Z",
                "last_updated_on": "2026-12-04T19:31:54.110967Z",
                "architecture": "amd64",
                "operating_system": "linux",
                "changeable_attributes": {
                    "can_delete": True,
                    "can_write": True,
                    "can_list": True,
                    "can_read": True,
                },
            },
            {
                "digest": "sha256:efbda78d15e30f3bf94daa87ef4c423fc8a9526a32dd208f482c1c5c74fa94df",
                "size": 30807619,
                "created_on": "2026-12-04T19:31:54.217169Z",
                "last_updated_on": "2026-12-04T19:31:54.217169Z",
                "architecture": "arm64",
                "operating_system": "linux",
                "changeable_attributes": {
                    "can_delete": True,
                    "can_write": True,
                    "can_list": True,
                    "can_read": True,
                },
            },
        ],
    },
    {
        "name": "team/api",
        "manifests": [
            {
                "digest": "sha256:a50e8b109e18d0be9437cfe5456ad37992a0468664bdee01c73cb84b45e1f8ee",
                "size": 1873258,
                "created_on": "2026-12-04T19:43:03.158018Z",
                "last_updated_on": "2026-12-04T19:43:03.314516Z",
                "architecture": "amd64",
                "operating_system": "linux",
                "changeable_attributes": {
                    "can_delete": True,
                    "can_write": True,
                    "can_list": True,
                    "can_read": True,
                },
            },
            {
                "digest": "sha256:acf5853dc3651b91bdbf3aee1e5383e689452f6637bd9bf74c9537771cafa6c2",
                "size": 0,
                "created_on": "2026-12-04T19:43:03.506073Z",
                "last_updated_on": "2026-12-04T19:43:03.53924Z",
                "tags": ["v1"],
                "changeable_attributes": {
                    "can_delete": True,
                    "can_write": True,
                    "can_list": True,
                    "can_read": True,
                },
                "media_type": "application/vnd.docker.distribution.manifest.list.v2+json",
                "manifest": {
                    "schemaVersion": 2,
                    "mediaType": "application/vnd.docker.distribution.manifest.list.v2+json",
                    "manifests": [
                        {
                            "mediaType": "application/vnd.docker.distribution.manifest.v2+json",
                            "size": 527,
                            "digest": "sha256:a50e8b109e18d0be9437cfe5456ad37992a0468664bdee01c73cb84b45e1f8ee",
                            "platform": {
                                "architecture": "amd64",
                                "os": "linux",
                                "os.version": "azurelinux-3.0",
                            },
                        },
                        {
                            "mediaType": "application/vnd.docker.distribution.manifest.v2+json",
                            "size": 527,
                            "digest": "sha256:cb8c7d15556731b37a403f32b10f9aa6beae1556cccda4f8bc27e00e085b1e5a",
                            "platform": {
                                "architecture": "arm64",
                                "os": "linux",
                                "os.version": "azurelinux-3.0",
                                "variant": "v8",
                            },
                        },
                    ],
                },
            },
            {
                "digest": "sha256:cb8c7d15556731b37a403f32b10f9aa6beae1556cccda4f8bc27e00e085b1e5a",
                "size": 1872986,
                "created_on": "2026-12-04T19:43:03.102583Z",
                "last_updated_on": "2026-12-04T19:43:03.185276Z",
                "architecture": "arm64",
                "operating_system": "linux",
                "changeable_attributes": {
                    "can_delete": True,
                    "can_write": True,
                    "can_list": True,
                    "can_read": True,
                },
            },
            {
                "digest": "sha256:d0364d7a968b9f88631fd0c84b007339d9598b5fcdb2e9bfda0a8c898f7ba742",
                "size": 0,
                "created_on": "2026-12-04T19:43:00.399258Z",
                "last_updated_on": "2026-12-04T19:43:00.431088Z",
                "changeable_attributes": {
                    "can_delete": True,
                    "can_write": True,
                    "can_list": True,
                    "can_read": True,
                },
                "media_type": "application/vnd.docker.distribution.manifest.list.v2+json",
                "manifest": {
                    "schemaVersion": 2,
                    "mediaType": "application/vnd.docker.distribution.manifest.list.v2+json",
                    "manifests": [
                        {
                            "mediaType": "application/vnd.docker.distribution.manifest.v2+json",
                            "size": 528,
                            "digest": "sha256:e90e757923d20c24e1ad482fba163840398be02048165a115bc8df3b0b9e82a4",
                            "platform": {
                                "architecture": "amd64",
                                "os": "linux",
                                "os.version": "azurelinux-3.0",
                            },
                        },
                        {
                            "mediaType": "application/vnd.docker.distribution.manifest.v2+json",
                            "size": 528,
                            "digest": "sha256:efbda78d15e30f3bf94daa87ef4c423fc8a9526a32dd208f482c1c5c74fa94df",
                            "platform": {
                                "architecture": "arm64",
                                "os": "linux",
                                "os.version": "azurelinux-3.0",
                                "variant": "v8",
                            },
                        },
                    ],
                },
            },
            {
                "digest": "sha256:e90e757923d20c24e1ad482fba163840398be02048165a115bc8df3b0b9e82a4",
                "size": 33056584,
                "created_on": "2026-12-04T19:42:59.97307Z",
                "last_updated_on": "2026-12-04T19:43:00.111354Z",
                "architecture": "amd64",
                "operating_system": "linux",
                "changeable_attributes": {
                    "can_delete": True,
                    "can_write": True,
                    "can_list": True,
                    "can_read": True,
                },
            },
            {
                "digest": "sha256:efbda78d15e30f3bf94daa87ef4c423fc8a9526a32dd208f482c1c5c74fa94df",
                "size": 30806488,
                "created_on": "2026-12-04T19:42:59.920666Z",
                "last_updated_on": "2026-12-04T19:42:59.987445Z",
                "architecture": "arm64",
                "operating_system": "linux",
                "changeable_attributes": {
                    "can_delete": True,
                    "can_write": True,
                    "can_list": True,
                    "can_read": True,
                },
            },
        ],
    },
    {
        "name": "base/nanoserver",
        "manifests": [
            {
                "digest": "sha256:076562f66717cad7b814e9665a95d1d773fcb073de511aa1929601dab50e8b58",
                "size": 122431342,
                "created_on": "2026-12-04T19:32:09.389105Z",
                "last_updated_on": "2026-12-04T19:32:09.389105Z",
                "architecture": "amd64",
                "operating_system": "windows",
                "changeable_attributes": {
                    "can_delete": True,
                    "can_write": True,
                    "can_list": True,
                    "can_read": True,
                },
            },
            {
                "digest": "sha256:0b85b25c76e25efeb8e5f772d1d44bc24a54e0a8e4917385bc810a847952cdea",
                "size": 122431692,
                "created_on": "2026-12-04T19:32:02.247963Z",
                "last_updated_on": "2026-12-04T19:32:02.247963Z",
                "tags": ["ltsc2022"],
                "changeable_attributes": {
                    "can_delete": True,
                    "can_write": True,
                    "can_list": True,
                    "can_read": True,
                },
                "media_type": "application/vnd.docker.distribution.manifest.list.v2+json",
                "manifest": {
                    "schemaVersion": 2,
                    "mediaType": "application/vnd.docker.distribution.manifest.list.v2+json",
                    "manifests": [
                        {
                            "mediaType": "application/vnd.docker.distribution.manifest.v2+json",
                            "size": 429,
                            "digest": "sha256:076562f66717cad7b814e9665a95d1d773fcb073de511aa1929601dab50e8b58",
                            "platform": {
                                "architecture": "amd64",
                                "os": "windows",
                                "os.version": "10.0.20348.5873",
                            },
                        }
                    ],
                },
            },
        ],
    },
    {
        "name": "charts/validation-chart",
        "manifests": [
            {
                "digest": "sha256:e0f406320061809411111048930c818ffd4887bd026a3f1dcf8ffa50ee452dab",
                "size": 4930,
                "created_on": "2026-12-04T19:33:54.542525Z",
                "last_updated_on": "2026-12-04T19:33:54.618068Z",
                "tags": ["0.1.0"],
                "changeable_attributes": {
                    "can_delete": True,
                    "can_write": True,
                    "can_list": True,
                    "can_read": True,
                },
                "media_type": "application/vnd.oci.image.manifest.v1+json",
                "manifest": {
                    "schemaVersion": 2,
                    "config": {
                        "mediaType": "application/vnd.cncf.helm.config.v1+json",
                        "digest": "sha256:69a1fffa9dc9f0fc73e12232f34e40cd82436ef231ba50aa75c47fb04daee3b8",
                        "size": 150,
                    },
                    "layers": [
                        {
                            "mediaType": "application/vnd.cncf.helm.chart.content.v1.tar+gzip",
                            "digest": "sha256:6a35aaec964676d1ea7dcd23d6a7ed60da44437aa3ba54ffe2d985225ad3ed58",
                            "size": 4930,
                        }
                    ],
                    "annotations": {
                        "org.opencontainers.image.created": "2026-12-04T11:32:07-08:00",
                        "org.opencontainers.image.description": "A "
                        "Helm "
                        "chart "
                        "for "
                        "Kubernetes",
                        "org.opencontainers.image.title": "validation-chart",
                        "org.opencontainers.image.version": "0.1.0",
                    },
                },
            }
        ],
    },
    {
        "name": "aci-helloworld",
        "manifests": [
            {
                "digest": "sha256:3af01ee2d97dd3ec875ea71d31616cac4ca8c75c1b282644b27d947da569fbd1",
                "size": 2009,
                "created_on": "2026-04-10T17:25:58.883807Z",
                "last_updated_on": "2026-04-10T17:25:58.883807Z",
                "architecture": "unknown",
                "operating_system": "unknown",
                "changeable_attributes": {
                    "can_delete": True,
                    "can_write": True,
                    "can_list": True,
                    "can_read": True,
                },
            },
            {
                "digest": "sha256:456a1150aa41340a14c7be1342deda2cde9e6e7df9fde6b8a69de0ae04f92fad",
                "size": 54885688,
                "created_on": "2026-04-10T17:25:58.639717Z",
                "last_updated_on": "2026-04-10T17:25:58.639717Z",
                "tags": ["latest"],
                "changeable_attributes": {
                    "can_delete": True,
                    "can_write": True,
                    "can_list": True,
                    "can_read": True,
                },
                "media_type": "application/vnd.oci.image.index.v1+json",
                "manifest": {
                    "schemaVersion": 2,
                    "mediaType": "application/vnd.oci.image.index.v1+json",
                    "manifests": [
                        {
                            "mediaType": "application/vnd.oci.image.manifest.v1+json",
                            "digest": "sha256:b9cec4d6b50c6bf25e3f7f93bdc1628e5dca972cf132d38ed8f5bc955bb179c3",
                            "size": 1809,
                            "platform": {"architecture": "amd64", "os": "linux"},
                        },
                        {
                            "mediaType": "application/vnd.oci.image.manifest.v1+json",
                            "digest": "sha256:3af01ee2d97dd3ec875ea71d31616cac4ca8c75c1b282644b27d947da569fbd1",
                            "size": 566,
                            "annotations": {
                                "vnd.docker.reference.digest": "sha256:b9cec4d6b50c6bf25e3f7f93bdc1628e5dca972cf132d38ed8f5bc955bb179c3",
                                "vnd.docker.reference.type": "attestation-manifest",
                            },
                            "platform": {"architecture": "unknown", "os": "unknown"},
                        },
                    ],
                },
            },
            {
                "digest": "sha256:b9cec4d6b50c6bf25e3f7f93bdc1628e5dca972cf132d38ed8f5bc955bb179c3",
                "size": 54882823,
                "created_on": "2026-04-10T17:25:59.59801Z",
                "last_updated_on": "2026-04-10T17:25:59.59801Z",
                "architecture": "amd64",
                "operating_system": "linux",
                "changeable_attributes": {
                    "can_delete": True,
                    "can_write": True,
                    "can_list": True,
                    "can_read": True,
                },
            },
        ],
    },
]

# aci-helloworld after `latest` moved from the multi-platform index to its amd64
# image. The registry keeps the index, untagged.
MOCK_REPOSITORIES_LATEST_MOVED = [
    {
        "name": "aci-helloworld",
        "manifests": [
            {
                "digest": "sha256:3af01ee2d97dd3ec875ea71d31616cac4ca8c75c1b282644b27d947da569fbd1",
                "size": 2009,
                "created_on": "2026-04-10T17:25:58.883807Z",
                "last_updated_on": "2026-04-10T17:25:58.883807Z",
                "architecture": "unknown",
                "operating_system": "unknown",
                "changeable_attributes": {
                    "can_delete": True,
                    "can_write": True,
                    "can_list": True,
                    "can_read": True,
                },
            },
            {
                "digest": "sha256:456a1150aa41340a14c7be1342deda2cde9e6e7df9fde6b8a69de0ae04f92fad",
                "size": 54885688,
                "created_on": "2026-04-10T17:25:58.639717Z",
                "last_updated_on": "2026-04-10T17:25:58.639717Z",
                "changeable_attributes": {
                    "can_delete": True,
                    "can_write": True,
                    "can_list": True,
                    "can_read": True,
                },
                "media_type": "application/vnd.oci.image.index.v1+json",
                "manifest": {
                    "schemaVersion": 2,
                    "mediaType": "application/vnd.oci.image.index.v1+json",
                    "manifests": [
                        {
                            "mediaType": "application/vnd.oci.image.manifest.v1+json",
                            "digest": "sha256:b9cec4d6b50c6bf25e3f7f93bdc1628e5dca972cf132d38ed8f5bc955bb179c3",
                            "size": 1809,
                            "platform": {"architecture": "amd64", "os": "linux"},
                        },
                        {
                            "mediaType": "application/vnd.oci.image.manifest.v1+json",
                            "digest": "sha256:3af01ee2d97dd3ec875ea71d31616cac4ca8c75c1b282644b27d947da569fbd1",
                            "size": 566,
                            "annotations": {
                                "vnd.docker.reference.digest": "sha256:b9cec4d6b50c6bf25e3f7f93bdc1628e5dca972cf132d38ed8f5bc955bb179c3",
                                "vnd.docker.reference.type": "attestation-manifest",
                            },
                            "platform": {"architecture": "unknown", "os": "unknown"},
                        },
                    ],
                },
            },
            {
                "digest": "sha256:b9cec4d6b50c6bf25e3f7f93bdc1628e5dca972cf132d38ed8f5bc955bb179c3",
                "size": 54882823,
                "created_on": "2026-04-10T17:25:59.59801Z",
                "last_updated_on": "2026-04-10T17:25:59.59801Z",
                "architecture": "amd64",
                "operating_system": "linux",
                "tags": ["latest"],
                "changeable_attributes": {
                    "can_delete": True,
                    "can_write": True,
                    "can_list": True,
                    "can_read": True,
                },
            },
        ],
    },
]

# Raw data-plane responses for the aci-helloworld repository: the manifest listing
# (GET /acr/v1/aci-helloworld/_manifests) and its OCI index, byte for byte, so the
# SDK's digest check passes.
MOCK_MANIFEST_LISTING = {
    "registry": "myregistry.azurecr.io",
    "imageName": "aci-helloworld",
    "manifests": [
        {
            "digest": "sha256:3af01ee2d97dd3ec875ea71d31616cac4ca8c75c1b282644b27d947da569fbd1",
            "imageSize": 2009,
            "createdTime": "2026-04-10T17:25:58.8838073Z",
            "lastUpdateTime": "2026-04-10T17:25:58.8838073Z",
            "architecture": "unknown",
            "os": "unknown",
            "mediaType": "application/vnd.oci.image.manifest.v1+json",
            "configMediaType": "application/vnd.oci.image.config.v1+json",
        },
        {
            "digest": "sha256:456a1150aa41340a14c7be1342deda2cde9e6e7df9fde6b8a69de0ae04f92fad",
            "imageSize": 54885688,
            "createdTime": "2026-04-10T17:25:58.6397178Z",
            "lastUpdateTime": "2026-04-10T17:25:58.6397178Z",
            "mediaType": "application/vnd.oci.image.index.v1+json",
            "tags": ["latest"],
        },
        {
            "digest": "sha256:b9cec4d6b50c6bf25e3f7f93bdc1628e5dca972cf132d38ed8f5bc955bb179c3",
            "imageSize": 54882823,
            "createdTime": "2026-04-10T17:25:59.5980107Z",
            "lastUpdateTime": "2026-04-10T17:25:59.5980107Z",
            "architecture": "amd64",
            "os": "linux",
            "mediaType": "application/vnd.oci.image.manifest.v1+json",
            "configMediaType": "application/vnd.oci.image.config.v1+json",
        },
    ],
}
MOCK_INDEX_MANIFEST = '{\n  "schemaVersion": 2,\n  "mediaType": "application/vnd.oci.image.index.v1+json",\n  "manifests": [\n    {\n      "mediaType": "application/vnd.oci.image.manifest.v1+json",\n      "digest": "sha256:b9cec4d6b50c6bf25e3f7f93bdc1628e5dca972cf132d38ed8f5bc955bb179c3",\n      "size": 1809,\n      "platform": {\n        "architecture": "amd64",\n        "os": "linux"\n      }\n    },\n    {\n      "mediaType": "application/vnd.oci.image.manifest.v1+json",\n      "digest": "sha256:3af01ee2d97dd3ec875ea71d31616cac4ca8c75c1b282644b27d947da569fbd1",\n      "size": 566,\n      "annotations": {\n        "vnd.docker.reference.digest": "sha256:b9cec4d6b50c6bf25e3f7f93bdc1628e5dca972cf132d38ed8f5bc955bb179c3",\n        "vnd.docker.reference.type": "attestation-manifest"\n      },\n      "platform": {\n        "architecture": "unknown",\n        "os": "unknown"\n      }\n    }\n  ]\n}'
