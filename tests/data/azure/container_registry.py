import json

from cartography.intel.azure.container_registry import _summarize_supply_chain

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

# The aci-helloworld amd64 image's manifest and config, its attestation manifest
# and the SLSA provenance in it, byte for byte, so the SDK's digest checks pass.
MOCK_IMAGE_MANIFEST = '{\n  "schemaVersion": 2,\n  "mediaType": "application/vnd.oci.image.manifest.v1+json",\n  "config": {\n    "mediaType": "application/vnd.oci.image.config.v1+json",\n    "digest": "sha256:0cb4ef44c0ffdf98c19362becdb6f6b2b741de29e99a0192b34e3b8cc6be15cf",\n    "size": 3296\n  },\n  "layers": [\n    {\n      "mediaType": "application/vnd.oci.image.layer.v1.tar+gzip",\n      "digest": "sha256:8f818432a440095b81e4833b54170f95a5934c2f16fe572f2e1791ae8c3b79ca",\n      "size": 28625219\n    },\n    {\n      "mediaType": "application/vnd.oci.image.layer.v1.tar+gzip",\n      "digest": "sha256:f2b537ef1f87dd6adb06463f85270772ea0a14ea396d332684463ccde9cadc40",\n      "size": 4467\n    },\n    {\n      "mediaType": "application/vnd.oci.image.layer.v1.tar+gzip",\n      "digest": "sha256:0725fae8f0b806406ac61c4558493006faa255dbd7301d611bf6558aa94203a7",\n      "size": 23185244\n    },\n    {\n      "mediaType": "application/vnd.oci.image.layer.v1.tar+gzip",\n      "digest": "sha256:ccff92db37f183f4efd233b99346896843ca79ef0598bcfc4fbc879de03b0bcc",\n      "size": 93\n    },\n    {\n      "mediaType": "application/vnd.oci.image.layer.v1.tar+gzip",\n      "digest": "sha256:af22f00666e2b4235f966bbe6a71eb423403aa7ea9337ddac89ed3290b8c7e30",\n      "size": 124\n    },\n    {\n      "mediaType": "application/vnd.oci.image.layer.v1.tar+gzip",\n      "digest": "sha256:c37893588bc73b6447f34fcfed6f4ffa9e720df06d04b01064abb818bd5e8918",\n      "size": 684396\n    },\n    {\n      "mediaType": "application/vnd.oci.image.layer.v1.tar+gzip",\n      "digest": "sha256:4f4fb700ef54461cfa02571ae0db9a0dc1e0cdb5577484a6d75e68dc38e8acc1",\n      "size": 32\n    },\n    {\n      "mediaType": "application/vnd.oci.image.layer.v1.tar+gzip",\n      "digest": "sha256:dafee94ca1d854961af63a0d5572e282bdaa3925437581bb6dd85baa66615d74",\n      "size": 2378143\n    }\n  ]\n}'
MOCK_IMAGE_CONFIG = '{"architecture":"amd64","config":{"Env":["PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"],"Cmd":["/bin/sh","-c","node /usr/src/app/index.js"],"WorkingDir":"/usr/src/app","ArgsEscaped":true},"created":"2024-10-24T08:19:12.953154473Z","history":[{"created":"2024-10-10T12:31:21.550579666Z","comment":"Imported from -"},{"created":"2024-10-10T12:31:26.40659933Z","created_by":"ARG EULA=@EULA_FILE@","comment":"buildkit.dockerfile.v0","empty_layer":true},{"created":"2024-10-10T12:31:26.40659933Z","created_by":"COPY EULA-Container.txt . # buildkit","comment":"buildkit.dockerfile.v0"},{"created":"2024-10-10T12:31:26.40659933Z","created_by":"CMD [\\"bash\\"]","comment":"buildkit.dockerfile.v0","empty_layer":true},{"created":"2024-10-10T13:09:56.784521431Z","created_by":"ARG RPMS_TO_INSTALL","comment":"buildkit.dockerfile.v0","empty_layer":true},{"created":"2024-10-10T13:09:56.784521431Z","created_by":"RUN |1 RPMS_TO_INSTALL=ca-certificates nodejs18 /bin/sh -c RPMS_PATH=\\"/dockerStage/RPMS\\";     LOCAL_REPO_PATH=\\"/localrepo\\";     mkdir -p $LOCAL_REPO_PATH;     tdnf install -y createrepo;     cp -r ${RPMS_PATH} ${LOCAL_REPO_PATH};     cat /dockerStage/marinerLocalRepo.repo \\u003e\\u003e /etc/yum.repos.d/local.repo;     createrepo --database ${LOCAL_REPO_PATH} --workers 10; tdnf makecache;     tdnf autoremove -y createrepo;     for rpm in \\"${RPMS_TO_INSTALL[@]}\\"; do        echo \\"RPM: $rpm\\";        tdnf install -y $rpm;     done;     tdnf clean all;     rm -f /etc/yum.repos.d/local.repo;     rm -rf /var/cache/tdnf;     rm -rf ${LOCAL_REPO_PATH}; # buildkit","comment":"buildkit.dockerfile.v0"},{"created":"2024-10-10T13:09:58.592979455Z","created_by":"RUN |1 RPMS_TO_INSTALL=ca-certificates nodejs18 /bin/sh -c node --version;     npm --version # buildkit","comment":"buildkit.dockerfile.v0"},{"created":"2024-10-10T13:09:58.592979455Z","created_by":"CMD [\\"node\\"]","comment":"buildkit.dockerfile.v0","empty_layer":true},{"created":"2024-10-24T08:16:52.94332344Z","created_by":"RUN /bin/sh -c mkdir -p /usr/src/app # buildkit","comment":"buildkit.dockerfile.v0"},{"created":"2024-10-24T08:19:08.617099546Z","created_by":"COPY ./app/* /usr/src/app/ # buildkit","comment":"buildkit.dockerfile.v0"},{"created":"2024-10-24T08:19:08.670265577Z","created_by":"WORKDIR /usr/src/app","comment":"buildkit.dockerfile.v0"},{"created":"2024-10-24T08:19:12.953154473Z","created_by":"RUN /bin/sh -c npm install # buildkit","comment":"buildkit.dockerfile.v0"},{"created":"2024-10-24T08:19:12.953154473Z","created_by":"CMD [\\"/bin/sh\\" \\"-c\\" \\"node /usr/src/app/index.js\\"]","comment":"buildkit.dockerfile.v0","empty_layer":true}],"os":"linux","rootfs":{"type":"layers","diff_ids":["sha256:40e54459b81eed8fcad2455b5f50863d8abaf672a833465f3afbcf6408218b04","sha256:926a3c4c8cc8d1aeaac1138dc782c9d8ac5575c15d05f4bc60d5873afad19a97","sha256:15a0b2e0cb5ffd324aeb8629b53318ac6c5442a3f59980ae8c2d712021fa4018","sha256:ed95c22ef22c95542c9f312a1eb2b37c79291ab14e0ab9defcf0af78c363c4f3","sha256:36817324a2e7633b625e62c811cee1108988512494f0463bac00a6843f2b739d","sha256:7ebc158f9b1a091c3a53cc096b13575b1dc7805f0d92db7a968ed9be5db65b5c","sha256:5f70bf18a086007016e948b04aed3b82103a36bea41755b6cddfaf10ace3c6ef","sha256:6588f2750123f490833e3fb4b5fb37d88dc9b7a35604c88b791ed834b8a6f614"]}}'
MOCK_ATTESTATION_MANIFEST = '{\n  "schemaVersion": 2,\n  "mediaType": "application/vnd.oci.image.manifest.v1+json",\n  "config": {\n    "mediaType": "application/vnd.oci.image.config.v1+json",\n    "digest": "sha256:677e80a7b7988918ddfb6489ad1f93898d4e83d219a95a281466de03b6bed87a",\n    "size": 167\n  },\n  "layers": [\n    {\n      "mediaType": "application/vnd.in-toto+json",\n      "digest": "sha256:da1e2e1261e6974fef9f1736a5d29c49a7a71c51a46dfc3cd052383ff33d9ecc",\n      "size": 1276,\n      "annotations": {\n        "in-toto.io/predicate-type": "https://slsa.dev/provenance/v0.2"\n      }\n    }\n  ]\n}'
MOCK_PROVENANCE = '{"_type":"https://in-toto.io/Statement/v0.1","predicateType":"https://slsa.dev/provenance/v0.2","subject":[{"name":"pkg:docker/acihelloworld@latest?platform=linux%2Famd64","digest":{"sha256":"b9cec4d6b50c6bf25e3f7f93bdc1628e5dca972cf132d38ed8f5bc955bb179c3"}}],"predicate":{"builder":{"id":""},"buildType":"https://mobyproject.org/buildkit@v1","materials":[{"uri":"pkg:docker/mcr.microsoft.com/cbl-mariner/base/nodejs@18?platform=linux%2Famd64","digest":{"sha256":"f6f2ea378e69c7734a0908088be4953fc83123c581eeaa2d9fdcf5ababc9dbb5"}}],"invocation":{"configSource":{"entryPoint":"Dockerfile"},"parameters":{"frontend":"dockerfile.v0","locals":[{"name":"context"},{"name":"dockerfile"}]},"environment":{"platform":"linux/amd64"}},"metadata":{"buildInvocationID":"vppvj4i62s946qfyr1zcby2as","buildStartedOn":"2024-10-24T08:19:05.694676225Z","buildFinishedOn":"2024-10-24T08:19:13.669407597Z","completeness":{"parameters":true,"environment":true,"materials":false},"reproducible":false,"https://mobyproject.org/buildkit@v1#metadata":{"vcs":{"localdir:context":"src\\\\images\\\\aciHelloworld","localdir:dockerfile":"src\\\\images\\\\aciHelloworld","revision":"a3fcf5e5faad8401b61280133a9416e082ea582e","source":"https://msazure.visualstudio.com/DefaultCollection/One/_git/Compute-ACI"}}}}}'

# get_repositories(): the manifest listing, plus the media type and content of
# each manifest the listing reports no platform for, and the config and
# provenance of each platform image read for its supply chain.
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
                "supply_chain": _summarize_supply_chain(
                    "sha256:b9cec4d6b50c6bf25e3f7f93bdc1628e5dca972cf132d38ed8f5bc955bb179c3",
                    json.loads(MOCK_IMAGE_CONFIG),
                    json.loads(MOCK_PROVENANCE)["predicate"],
                ),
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
