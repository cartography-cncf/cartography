"""Test data for GitLab groups module."""

# Raw GitLab API response format - matches what /groups/:id/descendant_groups returns
GET_GITLAB_GROUPS_RESPONSE = [
    {
        "id": 20,
        "name": "Platform",
        "path": "platform",
        "full_path": "myorg/platform",
        "description": "Platform engineering team",
        "visibility": "private",
        "web_url": "https://gitlab.example.com/myorg/platform",
        "created_at": "2023-06-15T09:00:00Z",
        "parent_id": 100,  # Parent is the org (not in descendant list)
    },
    {
        "id": 30,
        "name": "Apps",
        "path": "apps",
        "full_path": "myorg/apps",
        "description": "Application development teams",
        "visibility": "internal",
        "web_url": "https://gitlab.example.com/myorg/apps",
        "created_at": "2023-07-20T14:30:00Z",
        "parent_id": 100,  # Parent is the org (not in descendant list)
    },
    {
        "id": 40,
        "name": "Infrastructure",
        "path": "infrastructure",
        "full_path": "myorg/platform/infrastructure",
        "description": "Infrastructure as code",
        "visibility": "private",
        "web_url": "https://gitlab.example.com/myorg/platform/infrastructure",
        "created_at": "2024-01-10T11:00:00Z",
        "parent_id": 20,  # Parent is Platform group
    },
]

TEST_ORG_URL = "https://gitlab.example.com/myorg"
TEST_ORG_ID = 100
TEST_ORG_NODE_ID = "https://gitlab.example.com/groups/100"
TEST_GITLAB_URL = "https://gitlab.example.com"

# Expected transformed groups output
TRANSFORMED_GROUPS = [
    {
        "id": "https://gitlab.example.com/groups/20",
        "gitlab_id": 20,
        "web_url": "https://gitlab.example.com/myorg/platform",
        "name": "Platform",
        "path": "platform",
        "full_path": "myorg/platform",
        "description": "Platform engineering team",
        "visibility": "private",
        "parent_id": 100,
        "parent_group_id": "https://gitlab.example.com/groups/100",
        "created_at": "2023-06-15T09:00:00Z",
        "gitlab_url": TEST_GITLAB_URL,
    },
    {
        "id": "https://gitlab.example.com/groups/30",
        "gitlab_id": 30,
        "web_url": "https://gitlab.example.com/myorg/apps",
        "name": "Apps",
        "path": "apps",
        "full_path": "myorg/apps",
        "description": "Application development teams",
        "visibility": "internal",
        "parent_id": 100,
        "parent_group_id": "https://gitlab.example.com/groups/100",
        "created_at": "2023-07-20T14:30:00Z",
        "gitlab_url": TEST_GITLAB_URL,
    },
    {
        "id": "https://gitlab.example.com/groups/40",
        "gitlab_id": 40,
        "web_url": "https://gitlab.example.com/myorg/platform/infrastructure",
        "name": "Infrastructure",
        "path": "infrastructure",
        "full_path": "myorg/platform/infrastructure",
        "description": "Infrastructure as code",
        "visibility": "private",
        "parent_id": 20,
        "parent_group_id": "https://gitlab.example.com/groups/20",
        "created_at": "2024-01-10T11:00:00Z",
        "gitlab_url": TEST_GITLAB_URL,
    },
]
