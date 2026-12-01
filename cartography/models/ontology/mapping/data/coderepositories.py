from cartography.models.ontology.mapping.specs import OntologyFieldMapping
from cartography.models.ontology.mapping.specs import OntologyMapping
from cartography.models.ontology.mapping.specs import OntologyNodeMapping

# CodeRepository ontology fields:
# - id: Unique identifier (URL or URI)
# - name: Repository name
# - fullname: Full path including namespace (e.g., "org/repo")
# - description: Repository description
# - url: Web URL to access the repository
# - default_branch: Default branch name
# - public: Whether the repository is publicly accessible
# - archived: Whether the repository is archived
# - fork: Whether the repository was created as a fork of another repository

github_mapping = OntologyMapping(
    module_name="github",
    nodes=[
        OntologyNodeMapping(
            node_label="GitHubRepository",
            fields=[
                OntologyFieldMapping(ontology_field="name", node_field="name"),
                OntologyFieldMapping(ontology_field="fullname", node_field="fullname"),
                OntologyFieldMapping(
                    ontology_field="description",
                    node_field="description",
                    indexed=False,
                ),
                OntologyFieldMapping(ontology_field="url", node_field="url"),
                OntologyFieldMapping(
                    ontology_field="default_branch", node_field="defaultbranch"
                ),
                OntologyFieldMapping(
                    ontology_field="public",
                    node_field="private",
                    special_handling="invert_boolean",
                ),
                OntologyFieldMapping(ontology_field="archived", node_field="archived"),
                OntologyFieldMapping(ontology_field="fork", node_field="fork"),
            ],
        ),
    ],
)

# NOTE: GitLab has forks too (a project carries `forked_from_project` rather than a boolean),
# but the GitLab module does not ingest that data yet, so `fork` is deliberately unmapped here.
gitlab_mapping = OntologyMapping(
    module_name="gitlab",
    nodes=[
        OntologyNodeMapping(
            node_label="GitLabProject",
            fields=[
                OntologyFieldMapping(ontology_field="name", node_field="name"),
                OntologyFieldMapping(
                    ontology_field="fullname", node_field="path_with_namespace"
                ),
                OntologyFieldMapping(
                    ontology_field="description",
                    node_field="description",
                    indexed=False,
                ),
                OntologyFieldMapping(ontology_field="url", node_field="web_url"),
                OntologyFieldMapping(
                    ontology_field="default_branch", node_field="default_branch"
                ),
                # GitLab uses 'visibility' (private, internal, public) - only "public" maps to public=true
                OntologyFieldMapping(
                    ontology_field="public",
                    node_field="visibility",
                    special_handling="equal_boolean",
                    extra={"values": ["public"]},
                ),
                OntologyFieldMapping(ontology_field="archived", node_field="archived"),
            ],
        ),
    ],
)

# NOTE: Bitbucket exposes neither an archived flag nor (in this module) fork data.
bitbucket_mapping = OntologyMapping(
    module_name="bitbucket",
    nodes=[
        OntologyNodeMapping(
            node_label="BitbucketRepository",
            fields=[
                OntologyFieldMapping(ontology_field="name", node_field="name"),
                OntologyFieldMapping(ontology_field="fullname", node_field="full_name"),
                OntologyFieldMapping(
                    ontology_field="description",
                    node_field="description",
                    indexed=False,
                ),
                OntologyFieldMapping(ontology_field="url", node_field="link_html"),
                OntologyFieldMapping(
                    ontology_field="default_branch", node_field="mainbranch_name"
                ),
                OntologyFieldMapping(
                    ontology_field="public",
                    node_field="is_private",
                    special_handling="invert_boolean",
                ),
            ],
        ),
    ],
)

CODEREPOSITORIES_ONTOLOGY_MAPPING: dict[str, OntologyMapping] = {
    "github": github_mapping,
    "gitlab": gitlab_mapping,
    "bitbucket": bitbucket_mapping,
}
