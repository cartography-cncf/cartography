from cartography.models.ontology.mapping.specs import OntologyFieldMapping
from cartography.models.ontology.mapping.specs import OntologyMapping
from cartography.models.ontology.mapping.specs import OntologyNodeMapping

trivy_mapping = OntologyMapping(
    module_name="trivy",
    nodes=[
        OntologyNodeMapping(
            node_label="TrivyPackage",
            fields=[
                OntologyFieldMapping(
                    ontology_field="normalized_id",
                    node_field="normalized_id",
                    required=True,
                ),
                OntologyFieldMapping(ontology_field="name", node_field="name"),
                OntologyFieldMapping(ontology_field="version", node_field="version"),
                OntologyFieldMapping(ontology_field="type", node_field="type"),
                OntologyFieldMapping(ontology_field="purl", node_field="purl"),
            ],
        ),
    ],
)

syft_mapping = OntologyMapping(
    module_name="syft",
    nodes=[
        OntologyNodeMapping(
            node_label="SyftPackage",
            fields=[
                OntologyFieldMapping(
                    ontology_field="normalized_id",
                    node_field="normalized_id",
                    required=True,
                ),
                OntologyFieldMapping(ontology_field="name", node_field="name"),
                OntologyFieldMapping(ontology_field="version", node_field="version"),
                OntologyFieldMapping(ontology_field="type", node_field="type"),
                OntologyFieldMapping(ontology_field="purl", node_field="purl"),
            ],
        ),
    ],
)

harbor_mapping = OntologyMapping(
    module_name="harbor",
    nodes=[
        OntologyNodeMapping(
            node_label="HarborPackage",
            fields=[
                OntologyFieldMapping(
                    ontology_field="normalized_id",
                    node_field="normalized_id",
                    required=True,
                ),
                OntologyFieldMapping(ontology_field="name", node_field="name"),
                OntologyFieldMapping(ontology_field="version", node_field="version"),
                OntologyFieldMapping(ontology_field="type", node_field="type"),
                OntologyFieldMapping(ontology_field="purl", node_field="purl"),
            ],
        ),
    ],
)

gitlab_mapping = OntologyMapping(
    module_name="gitlab",
    nodes=[
        OntologyNodeMapping(
            node_label="GitLabDependency",
            fields=[
                OntologyFieldMapping(
                    ontology_field="normalized_id",
                    node_field="normalized_id",
                    required=True,
                ),
                OntologyFieldMapping(ontology_field="name", node_field="name"),
                OntologyFieldMapping(ontology_field="version", node_field="version"),
                OntologyFieldMapping(ontology_field="type", node_field="type"),
                OntologyFieldMapping(ontology_field="purl", node_field="purl"),
            ],
        ),
    ],
)

github_mapping = OntologyMapping(
    module_name="github",
    nodes=[
        OntologyNodeMapping(
            node_label="GitHubDependency",
            fields=[
                OntologyFieldMapping(
                    ontology_field="normalized_id",
                    node_field="normalized_id",
                    required=True,
                ),
                OntologyFieldMapping(ontology_field="name", node_field="name"),
                OntologyFieldMapping(ontology_field="version", node_field="version"),
                OntologyFieldMapping(ontology_field="type", node_field="type"),
                OntologyFieldMapping(ontology_field="purl", node_field="purl"),
            ],
        ),
    ],
)

semgrep_mapping = OntologyMapping(
    module_name="semgrep",
    nodes=[
        OntologyNodeMapping(
            # Both SemgrepGoLibrary and SemgrepNpmLibrary carry the :SemgrepDependency label.
            node_label="SemgrepDependency",
            fields=[
                OntologyFieldMapping(
                    ontology_field="normalized_id",
                    node_field="normalized_id",
                    required=True,
                ),
                OntologyFieldMapping(ontology_field="name", node_field="name"),
                OntologyFieldMapping(ontology_field="version", node_field="version"),
                OntologyFieldMapping(ontology_field="type", node_field="type"),
            ],
        ),
    ],
)

orca_mapping = OntologyMapping(
    module_name="orca",
    nodes=[
        OntologyNodeMapping(
            node_label="OrcaPackage",
            fields=[
                OntologyFieldMapping(
                    ontology_field="normalized_id",
                    node_field="normalized_id",
                    required=True,
                ),
                OntologyFieldMapping(ontology_field="name", node_field="name"),
                OntologyFieldMapping(ontology_field="version", node_field="version"),
                OntologyFieldMapping(ontology_field="type", node_field="type"),
                OntologyFieldMapping(ontology_field="purl", node_field="purl"),
            ],
        ),
    ],
)

crowdstrike_mapping = OntologyMapping(
    module_name="crowdstrike",
    nodes=[
        OntologyNodeMapping(
            node_label="CrowdstrikeApplication",
            fields=[
                OntologyFieldMapping(
                    ontology_field="normalized_id",
                    node_field="normalized_id",
                    required=True,
                ),
                OntologyFieldMapping(ontology_field="name", node_field="name"),
                OntologyFieldMapping(ontology_field="version", node_field="version"),
                OntologyFieldMapping(ontology_field="type", node_field="type"),
                OntologyFieldMapping(ontology_field="purl", node_field="purl"),
            ],
        ),
    ],
)

aws_inspector_mapping = OntologyMapping(
    module_name="aws",
    nodes=[
        OntologyNodeMapping(
            node_label="AWSInspectorPackage",
            fields=[
                OntologyFieldMapping(
                    ontology_field="normalized_id",
                    node_field="normalized_id",
                    required=True,
                ),
                OntologyFieldMapping(ontology_field="name", node_field="name"),
                OntologyFieldMapping(
                    ontology_field="version", node_field="purl_version"
                ),
                OntologyFieldMapping(ontology_field="type", node_field="type"),
                OntologyFieldMapping(ontology_field="purl", node_field="purl"),
            ],
        ),
    ],
)

PACKAGES_ONTOLOGY_MAPPING: dict[str, OntologyMapping] = {
    "trivy": trivy_mapping,
    "syft": syft_mapping,
    "harbor": harbor_mapping,
    "gitlab": gitlab_mapping,
    "github": github_mapping,
    "semgrep": semgrep_mapping,
    "orca": orca_mapping,
    "crowdstrike": crowdstrike_mapping,
    "aws": aws_inspector_mapping,
}
