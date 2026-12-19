# Shaped like the Security Center REST API's list response items.
MOCK_ASSESSMENTS = [
    {
        "id": "/subscriptions/00-00-00-00/providers/Microsoft.Security/assessments/00000000-0000-0000-0000-000000000001",
        "name": "00000000-0000-0000-0000-000000000001",
        "type": "Microsoft.Security/assessments",
        "tags": {"env": "prod", "service": "security"},
        "properties": {
            "displayName": "Secure transfer to storage accounts should be enabled",
            "resourceDetails": {"Source": "Azure", "Id": "/subscriptions/00-00-00-00"},
            "status": {"code": "Unhealthy"},
            "metadata": {
                "displayName": "Secure transfer to storage accounts should be enabled",
                "description": "This is a test security assessment description.",
                "remediationDescription": "This is a test remediation description.",
                "severity": "High",
                "assessmentType": "BuiltIn",
            },
        },
    },
    {
        # Defender for Containers returns one of these per vulnerable package per
        # image, with no metadata, no tags, and no resourceDetails.source.
        "id": "/subscriptions/00-00-00-00/resourceGroups/rg/providers/Microsoft.ContainerRegistry/registries/acr/securityentitydata/repositories-app-images-sha256:abc/providers/Microsoft.Security/assessments/00000000-0000-0000-0000-000000000003",
        "name": "00000000-0000-0000-0000-000000000003",
        "type": "Microsoft.Security/assessments",
        "properties": {
            "displayName": "Update libc6",
            "resourceDetails": {"Id": "/subscriptions/00-00-00-00/resourceGroups/rg"},
            "status": {"code": "Unhealthy"},
        },
    },
]
