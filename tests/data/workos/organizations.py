class MockOrganization:
    """Mock WorkOS Organization object for testing."""

    def __init__(self, data: dict):
        self.id = data["id"]
        self.name = data["name"]
        self.created_at = data["created_at"]
        self.updated_at = data["updated_at"]
        self.allow_profiles_outside_organization = data[
            "allow_profiles_outside_organization"
        ]


WORKOS_ORGANIZATIONS = [
    MockOrganization(
        {
            "id": "org_01HXYZ1234567890ABCDEFGHIJ",
            "name": "Springfield Nuclear Power Plant",
            "created_at": "2024-10-30T23:58:27.427722Z",
            "updated_at": "2024-11-01T23:59:27.427722Z",
            "allow_profiles_outside_organization": False,
        }
    ),
    MockOrganization(
        {
            "id": "org_02HXYZ0987654321ZYXWVUTSRQ",
            "name": "Kwik-E-Mart",
            "created_at": "2024-10-31T12:00:00.000000Z",
            "updated_at": "2024-11-02T08:30:00.000000Z",
            "allow_profiles_outside_organization": True,
        }
    ),
]


# 4-byte UTF-8 characters are the worst case for the index's byte limit.
OVERSIZED_ORGANIZATION_NAMES = {
    "org_03HXYZOVERSIZEDASCII00000": "A" * 20_000,
    "org_04HXYZOVERSIZEDEMOJI00000": "\U0001f600" * 20_000,
}

WORKOS_ORGANIZATIONS_WITH_OVERSIZED_NAMES = [
    MockOrganization(
        {
            "id": org_id,
            "name": name,
            "created_at": "2024-11-03T10:00:00.000000Z",
            "updated_at": "2024-11-03T10:00:00.000000Z",
            "allow_profiles_outside_organization": False,
        }
    )
    for org_id, name in OVERSIZED_ORGANIZATION_NAMES.items()
]
