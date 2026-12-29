import textwrap
from typing import Any
from typing import List

from cartography.intel.github.repos import UserAffiliationAndRepoPermission
from tests.data.github.branch_protection_rules import PROTECTED_BRANCH_STRONG
from tests.data.github.rulesets import RULESET_PRODUCTION

# Dependency graph test data for unit tests
DEPENDENCY_GRAPH_WITH_MULTIPLE_ECOSYSTEMS = {
    "nodes": [
        {
            "blobPath": "/package.json",
            "filename": "package.json",
            "dependencies": {
                "nodes": [
                    {
                        "packageName": "react",
                        "packageUrl": "pkg:npm/react@18.2.0",
                        "requirements": "18.2.0",
                        "packageManager": "NPM",
                    },
                    {
                        "packageName": "lodash",
                        "packageUrl": "",
                        "requirements": "",
                        "packageManager": "NPM",
                    },
                ],
            },
        },
        {
            "blobPath": "/requirements.txt",
            "filename": "requirements.txt",
            "dependencies": {
                "nodes": [
                    {
                        "packageName": "Django",
                        "packageUrl": "pkg:pypi/django@4.2.0",
                        "requirements": "= 4.2.0",
                        "packageManager": "PIP",
                    },
                ],
            },
        },
        {
            "blobPath": "/pom.xml",
            "filename": "pom.xml",
            "dependencies": {
                "nodes": [
                    {
                        "packageName": "org.springframework:spring-core",
                        "packageUrl": "pkg:maven/org.springframework/spring-core@5.3.21",
                        "requirements": "5.3.21",
                        "packageManager": "MAVEN",
                    },
                ],
            },
        },
    ],
}

GET_REPOS: List[dict[str, Any]] = [
    {
        "name": "sample_repo",
        "nameWithOwner": "simpsoncorp/sample_repo",
        "primaryLanguage": {
            "name": "Python",
        },
        "url": "https://github.com/simpsoncorp/sample_repo",
        "sshUrl": "git@github.com:simpsoncorp/sample_repo.git",
        "createdAt": "2011-02-15T18:40:15Z",
        "description": "My description",
        "updatedAt": "2020-01-02T20:10:09Z",
        "pushedAt": "2020-01-03T08:00:00Z",
        "homepageUrl": "",
        "languages": {
            "totalCount": 1,
            "nodes": [
                {"name": "Python"},
            ],
        },
        "defaultBranchRef": {
            "name": "master",
            "id": "branch_ref_id==",
        },
        "isPrivate": True,
        "visibility": "PRIVATE",
        "isArchived": False,
        "isDisabled": False,
        "isLocked": True,
        "isFork": False,
        "parent": None,
        "owner": {
            "url": "https://github.com/simpsoncorp",
            "login": "SimpsonCorp",
            "__typename": "Organization",
        },
        "directCollaborators": {"totalCount": 0},
        "outsideCollaborators": {"totalCount": 0},
        "requirements": {
            "text": "cartography\ncartography==0.1.0\nhttplib2<0.7.0\njinja2\nlxml\nokta==0.9.0\n-e git+https://example.com#egg=foobar\nhttps://example.com/foobar.tar.gz\npip @ https://github.com/pypa/pip/archive/1.3.1.zip#sha1=da9234ee9982d4bbb3c72346a6de940a148ea686\n",
        },  # noqa
        "setupCfg": {
            "text": textwrap.dedent(
                """
                [options]
                install_requires =
                    neo4j
                    scipy!=1.20.0  # comment
                    okta
            """,
            ),
        },
    },
    {
        "name": "SampleRepo2",
        "nameWithOwner": "simpsoncorp/SampleRepo2",
        "primaryLanguage": {
            "name": "Python",
        },
        "url": "https://github.com/simpsoncorp/SampleRepo2",
        "sshUrl": "git@github.com:simpsoncorp/SampleRepo2.git",
        "createdAt": "2011-09-21T18:55:16Z",
        "description": "Some other description",
        "updatedAt": "2020-07-03T00:25:25Z",
        # GitHub declares this field nullable.
        "pushedAt": None,
        "homepageUrl": "http://example.com/",
        "languages": {
            "totalCount": 1,
            "nodes": [
                {"name": "Python"},
            ],
        },
        "defaultBranchRef": {
            "name": "master",
            "id": "other_branch_ref_id==",
        },
        "isPrivate": False,
        "visibility": "PUBLIC",
        "isArchived": False,
        "isDisabled": False,
        "isLocked": False,
        # Forked from a repo that is also synced.
        "isFork": True,
        "parent": {"url": "https://github.com/cartography-cncf/cartography"},
        "owner": {
            "url": "https://github.com/simpsoncorp",
            "login": "SimpsonCorp",
            "__typename": "Organization",
        },
        "directCollaborators": {"totalCount": 1},
        "outsideCollaborators": {"totalCount": 0},
        "requirements": None,
        "setupCfg": None,
    },
    {
        "name": "cartography",
        "nameWithOwner": "lyft/cartography",
        "primaryLanguage": {"name": "Python"},
        "url": "https://github.com/cartography-cncf/cartography",
        "sshUrl": "git@github.com:lyft/cartography.git",
        "createdAt": "2019-02-27T00:16:29Z",
        "description": "One graph to rule them all",
        "updatedAt": "2020-09-02T18:35:17Z",
        "pushedAt": "2020-08-30T12:00:00Z",
        "homepageUrl": "",
        "languages": {
            "totalCount": 2,
            "nodes": [{"name": "Python"}, {"name": "Makefile"}],
        },
        "defaultBranchRef": {
            "name": "master",
            "id": "putsomethinghere",
        },
        "isPrivate": False,
        "visibility": "PUBLIC",
        "isArchived": False,
        "isDisabled": False,
        "isLocked": False,
        # Forked from a repo that is not synced, which is the common case for forks.
        "isFork": True,
        "parent": {"url": "https://github.com/some-upstream-org/cartography"},
        "owner": {
            "url": "https://github.com/simpsoncorp",
            "login": "SimpsonCorp",
            "__typename": "Organization",
        },
        "directCollaborators": {"totalCount": 3},
        "outsideCollaborators": {"totalCount": 5},
        "requirements": {
            "text": "cartography==0.1.0\nhttplib2>=0.7.0\njinja2\nlxml\n# This is a comment line to be ignored\nokta==0.9.0",  # noqa
        },
        "setupCfg": {
            "text": textwrap.dedent(
                """
                [options]
                install_requires =
                    neo4j>=1.0.0
                    numpy!=1.20.0  # comment
                    okta
            """,
            ),
        },
        "branchProtectionRules": {
            "nodes": [PROTECTED_BRANCH_STRONG],
        },
        "rulesets": {
            "nodes": [RULESET_PRODUCTION],
        },
    },
]

GET_REPOS_CIRCLECI_PROVENANCE: list[dict[str, Any]] = [
    {
        "name": "service",
        "nameWithOwner": "exampleorg/service",
        "primaryLanguage": {"name": "Python"},
        "url": "https://github.com/exampleorg/service",
        "sshUrl": "git@github.com:exampleorg/service.git",
        "createdAt": "2025-01-01T00:00:00Z",
        "description": "Example service",
        "updatedAt": "2025-01-02T00:00:00Z",
        "pushedAt": "2025-01-02T00:00:00Z",
        "homepageUrl": "",
        "languages": {"totalCount": 1, "nodes": [{"name": "Python"}]},
        "defaultBranchRef": {"name": "main", "id": "branch_ref_id=="},
        "isPrivate": False,
        "visibility": "PUBLIC",
        "isArchived": False,
        "isDisabled": False,
        "isLocked": False,
        "isFork": False,
        "parent": None,
        "owner": {
            "url": "https://github.com/exampleorg",
            "login": "exampleorg",
            "__typename": "Organization",
        },
        "directCollaborators": {"totalCount": 0},
        "outsideCollaborators": {"totalCount": 0},
        "branchProtectionRules": {"nodes": []},
        "requirements": None,
        "setupCfg": None,
    },
]

# Dependency graph manifests returned by the per-repo fetch function, keyed by repo URL.
# Only repos with dependency manifests have entries here.
DEP_MANIFESTS_BY_URL: dict[str, dict[str, Any]] = {
    GET_REPOS[2]["url"]: DEPENDENCY_GRAPH_WITH_MULTIPLE_ECOSYSTEMS,
}


# - This list is not a raw API response, but the lightly processed collected results of all the API calls, for all
# repos that have collaborators.
# - The actual values are mostly arbitrary but the length of the lists is directly tied to the data in GET_REPOS,
# e.g. since GET_REPOS notes that 'sample_repo' has 0 direct collaborators, the 'sample_repo' list below is empty.
OUTSIDE_COLLABORATORS: dict[str, List[UserAffiliationAndRepoPermission]] = {
    GET_REPOS[0]["url"]: [],
    GET_REPOS[1]["url"]: [],
    GET_REPOS[2]["url"]: [
        UserAffiliationAndRepoPermission(
            user={
                "url": "https://github.com/marco-lancini",
                "login": "marco-lancini",
                "name": "Marco Lancini",
                "email": "m@example.com",
                "company": "ExampleCo",
            },
            permission="WRITE",
            affiliation="OUTSIDE",
        ),
        UserAffiliationAndRepoPermission(
            user={
                "url": "https://github.com/sachafaust",
                "login": "sachafaust",
                "name": "Sacha Faust",
                "email": "s@example.com",
                "company": "ExampleCo",
            },
            permission="READ",
            affiliation="OUTSIDE",
        ),
        UserAffiliationAndRepoPermission(
            user={
                "url": "https://github.com/SecPrez",
                "login": "SecPrez",
                "name": "SecPrez",
                "email": "sec@example.com",
                "company": "ExampleCo",
            },
            permission="ADMIN",
            affiliation="OUTSIDE",
        ),
        UserAffiliationAndRepoPermission(
            user={
                "url": "https://github.com/ramonpetgrave64",
                "login": "ramonpetgrave64",
                "name": "Ramon Petgrave",
                "email": "r@example.com",
                "company": "ExampleCo",
            },
            permission="TRIAGE",
            affiliation="OUTSIDE",
        ),
        UserAffiliationAndRepoPermission(
            user={
                "url": "https://github.com/roshinis78",
                "login": "roshinis78",
                "name": "Roshini Saravanakumar",
                "email": "ro@example.com",
                "company": "ExampleCo",
            },
            permission="MAINTAIN",
            affiliation="OUTSIDE",
        ),
    ],
}


# - All notes for OUTSIDE_COLLABORATORS apply here as well.
# - We also include the lists from OUTSIDE_COLLABORATORS here.  Users who are outside collaborators are
#   also marked as direct collaborators, by Github, so we mimic that idea in our test data here.
DIRECT_COLLABORATORS: dict[str, List[UserAffiliationAndRepoPermission]] = {
    GET_REPOS[0]["url"]: [],
    GET_REPOS[1]["url"]: [
        *OUTSIDE_COLLABORATORS[GET_REPOS[1]["url"]],
        UserAffiliationAndRepoPermission(
            user={
                "url": "https://github.com/direct_foo",
                "login": "direct_foo",
                "name": "Foo User",
                "email": "",
                "company": None,
            },
            permission="ADMIN",
            affiliation="DIRECT",
        ),
    ],
    GET_REPOS[2]["url"]: [
        *OUTSIDE_COLLABORATORS[GET_REPOS[2]["url"]],
        UserAffiliationAndRepoPermission(
            user={
                "url": "https://github.com/direct_bar",
                "login": "direct_bar",
                "name": "Bar User",
                "email": "b@sushigrass.com",
                "company": "sushiGrass",
            },
            permission="WRITE",
            affiliation="DIRECT",
        ),
        UserAffiliationAndRepoPermission(
            user={
                "url": "https://github.com/direct_baz",
                "login": "direct_baz",
                "name": "Baz User",
                "email": "b@testco.com",
                "company": "TestCo",
            },
            permission="READ",
            affiliation="DIRECT",
        ),
        UserAffiliationAndRepoPermission(
            user={
                "url": "https://github.com/direct_bat",
                "login": "direct_bat",
                "name": "Bat User",
                "email": "",
                "company": None,
            },
            permission="MAINTAIN",
            affiliation="DIRECT",
        ),
        UserAffiliationAndRepoPermission(
            user={
                "url": "https://github.com/direct_moderator",
                "login": "direct_moderator",
                "name": "direct_moderator",
                "email": "",
                "company": None,
            },
            permission="MODERATE",
            affiliation="DIRECT",
        ),
        UserAffiliationAndRepoPermission(
            user={
                "url": "https://github.com/direct_triage_plus",
                "login": "direct_triage_plus",
                "name": "direct_triage_plus",
                "email": "",
                "company": None,
            },
            permission="TRIAGE_PLUS",
            affiliation="DIRECT",
        ),
        UserAffiliationAndRepoPermission(
            user={
                "url": "https://github.com/direct_unmodeled",
                "login": "direct_unmodeled",
                "name": "direct_unmodeled",
                "email": "",
                "company": None,
            },
            permission="NOT_A_KNOWN_PERMISSION",
            affiliation="DIRECT",
        ),
    ],
}


# REST /orgs/{org}/repos `security_and_analysis`, keyed by repository URL.
# SampleRepo2 is absent: GitHub omits the settings when the credential is not
# a repository administrator, so its status stays unknown.
REPO_SECURITY_AND_ANALYSIS_BY_URL = {
    "https://github.com/simpsoncorp/sample_repo": {
        "advanced_security": {"status": "enabled"},
        "secret_scanning": {"status": "enabled"},
        "secret_scanning_push_protection": {"status": "disabled"},
        "secret_scanning_non_provider_patterns": {"status": "disabled"},
        "secret_scanning_validity_checks": {"status": "enabled"},
        "dependabot_security_updates": {"status": "enabled"},
    },
    "https://github.com/cartography-cncf/cartography": {
        "secret_scanning": {"status": "disabled"},
        "secret_scanning_push_protection": {"status": "disabled"},
        "dependabot_security_updates": {"status": "enabled"},
    },
}
