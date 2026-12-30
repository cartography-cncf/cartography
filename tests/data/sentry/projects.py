SENTRY_PROJECTS = [
    {
        "id": "400",
        "name": "backend-api",
        "slug": "backend-api",
        "platform": "python",
        "dateCreated": "2024-02-01T10:00:00.000Z",
        "firstEvent": "2024-02-02T08:30:00.000Z",
        "dataScrubber": True,
        "dataScrubberDefaults": True,
        "sensitiveFields": ["sig"],
        "safeFields": [],
        "scrubIPAddresses": False,
        "teams": [
            {"id": "200", "name": "Backend Team", "slug": "backend-team"},
        ],
    },
    {
        "id": "401",
        "name": "frontend-app",
        "slug": "frontend-app",
        "platform": "javascript",
        "dateCreated": "2024-02-01T11:00:00.000Z",
        "firstEvent": None,
        "dataScrubber": False,
        "dataScrubberDefaults": True,
        "sensitiveFields": [],
        "safeFields": [],
        "scrubIPAddresses": False,
        "teams": [
            {"id": "201", "name": "Frontend Team", "slug": "frontend-team"},
        ],
    },
]
