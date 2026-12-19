import json
from datetime import datetime

# =============================================================================
# INTEGRATION TEST MOCK DATA
# =============================================================================
# Mock data for integration tests that work with real Neo4j database
# Each test uses different account IDs and ARNs to prevent data isolation issues

# Test data for basic relationships test
INTEGRATION_TEST_BASIC_ACCOUNT_ID = "123456789012"
INTEGRATION_TEST_BASIC_IAM_USERS = [
    {
        "UserName": "john.doe",
        "UserId": "AIDACKCEVSQ6C2EXAMPLE",
        "Arn": "arn:aws:iam::123456789012:user/john.doe",
        "Path": "/",
        "CreateDate": datetime(2024, 1, 1, 10, 0, 0),
    },
    {
        "UserName": "alice",
        "UserId": "AIDACKCEVSQ6C2ALICE",
        "Arn": "arn:aws:iam::123456789012:user/alice",
        "Path": "/",
        "CreateDate": datetime(2024, 1, 1, 10, 0, 0),
    },
]

INTEGRATION_TEST_BASIC_IAM_ROLES = [
    {
        "RoleName": "ApplicationRole",
        "RoleId": "AROA00000000000000001",
        "Arn": "arn:aws:iam::123456789012:role/ApplicationRole",
        "Path": "/",
        "CreateDate": datetime(2024, 1, 1, 10, 0, 0),
        "AssumeRolePolicyDocument": {
            "Version": "2012-10-17",
            "Statement": [
                {
                    "Effect": "Allow",
                    "Principal": {"AWS": "arn:aws:iam::123456789012:root"},
                    "Action": "sts:AssumeRole",
                }
            ],
        },
    },
    {
        "RoleName": "SAMLRole",
        "RoleId": "AROA00000000000000002",
        "Arn": "arn:aws:iam::123456789012:role/SAMLRole",
        "Path": "/",
        "CreateDate": datetime(2024, 1, 1, 10, 0, 0),
        "AssumeRolePolicyDocument": {
            "Version": "2012-10-17",
            "Statement": [
                {
                    "Effect": "Allow",
                    "Principal": {
                        "Federated": "arn:aws:iam::123456789012:saml-provider/ExampleProvider"
                    },
                    "Action": "sts:AssumeRoleWithSAML",
                }
            ],
        },
    },
]

# Test data for aggregation test - different account to prevent conflicts
INTEGRATION_TEST_AGGREGATION_ACCOUNT_ID = "111111111111"
INTEGRATION_TEST_AGGREGATION_IAM_USERS = [
    {
        "UserName": "test-user",
        "UserId": "AIDACKCEVSQ6C2TESTUSER",
        "Arn": "arn:aws:iam::111111111111:user/test-user",
        "Path": "/",
        "CreateDate": datetime(2024, 1, 1, 10, 0, 0),
    },
]

INTEGRATION_TEST_AGGREGATION_IAM_ROLES = [
    {
        "RoleName": "TestRole",
        "RoleId": "AROA00000000000000002",
        "Arn": "arn:aws:iam::111111111111:role/TestRole",
        "Path": "/",
        "CreateDate": datetime(2024, 1, 1, 10, 0, 0),
        "AssumeRolePolicyDocument": {
            "Version": "2012-10-17",
            "Statement": [
                {
                    "Effect": "Allow",
                    "Principal": {"AWS": "arn:aws:iam::111111111111:root"},
                    "Action": "sts:AssumeRole",
                }
            ],
        },
    },
]

# Test data for cross-account test - different account to prevent conflicts
INTEGRATION_TEST_CROSS_ACCOUNT_ID = "222222222222"
INTEGRATION_TEST_CROSS_ACCOUNT_IAM_USERS = [
    {
        "UserName": "cross-user",
        "UserId": "AIDACKCEVSQ6C2CROSSUSER",
        "Arn": "arn:aws:iam::222222222222:user/cross-user",
        "Path": "/",
        "CreateDate": datetime(2024, 1, 1, 10, 0, 0),
    },
]

INTEGRATION_TEST_CROSS_ACCOUNT_IAM_ROLES = [
    {
        "RoleName": "ExternalRole",
        "RoleId": "AROA00000000000000003",
        "Arn": "arn:aws:iam::333333333333:role/ExternalRole",
        "Path": "/",
        "CreateDate": datetime(2024, 1, 1, 10, 0, 0),
        "AssumeRolePolicyDocument": {
            "Version": "2012-10-17",
            "Statement": [
                {
                    "Effect": "Allow",
                    "Principal": {"AWS": "arn:aws:iam::222222222222:root"},
                    "Action": "sts:AssumeRole",
                }
            ],
        },
    },
]

# Test data for SSO users for SAML tests
TEST_SSO_USERS = [
    {
        "UserName": "admin@example.com",
        "UserId": "admin-user-id-1",
        "ExternalIds": [
            {
                "Issuer": "https://scim.aws.com/test",
                "Id": "admin-external-id",
            },
        ],
        "Name": {
            "FamilyName": "Admin",
            "GivenName": "Test",
        },
        "DisplayName": "Test Admin",
        "Emails": [
            {
                "Value": "admin@example.com",
                "Type": "work",
                "Primary": True,
            },
        ],
        "IdentityStoreId": "d-1234567890",
    },
    {
        "UserName": "alice@example.com",
        "UserId": "alice-user-id-2",
        "ExternalIds": [
            {
                "Issuer": "https://scim.aws.com/test",
                "Id": "alice-external-id",
            },
        ],
        "Name": {
            "FamilyName": "Alice",
            "GivenName": "Test",
        },
        "DisplayName": "Test Alice",
        "Emails": [
            {
                "Value": "alice@example.com",
                "Type": "work",
                "Primary": True,
            },
        ],
        "IdentityStoreId": "d-1234567890",
    },
]

# =============================================================================
# GITHUB ACTIONS WEB IDENTITY TEST MOCK DATA
# =============================================================================

# Mock CloudTrail AssumeRoleWithWebIdentity events for GitHub Actions
GITHUB_WEB_IDENTITY_CLOUDTRAIL_EVENTS = [
    {
        "EventName": "AssumeRoleWithWebIdentity",
        "EventTime": "2024-01-15T13:10:25.123000",
        "UserIdentity": {
            "type": "WebIdentityUser",
            "principalId": "repo:example-org/example-repo:ref:refs/heads/main",
            "identityProvider": "token.actions.githubusercontent.com",
            "userName": "repo:example-org/example-repo:ref:refs/heads/main",
        },
        "Resources": [
            {
                "ResourceType": "AWS::IAM::Role",
                "ResourceName": "arn:aws:iam::123456789012:role/GitHubActionsRole",
                "AccountId": "123456789012",
            }
        ],
        "CloudTrailEvent": '{"userIdentity": {"type": "WebIdentityUser", "principalId": "repo:example-org/example-repo:ref:refs/heads/main", "identityProvider": "token.actions.githubusercontent.com", "userName": "repo:example-org/example-repo:ref:refs/heads/main"}, "requestParameters": {"roleArn": "arn:aws:iam::123456789012:role/GitHubActionsRole"}, "responseElements": {"assumedRoleUser": {"arn": "arn:aws:sts::123456789012:assumed-role/GitHubActionsRole/example-repo"}}}',
    },
    # Repositories created after 2026-07-15 use GitHub's immutable OIDC subject format,
    # which appends "@{id}" to the owner and repository names.
    {
        "EventName": "AssumeRoleWithWebIdentity",
        "EventTime": "2024-01-15T14:30:45.789000",
        "UserIdentity": {
            "type": "WebIdentityUser",
            "principalId": "repo:myorg@123456/demo-app@456789:ref:refs/heads/develop",
            "identityProvider": "token.actions.githubusercontent.com",
            "userName": "repo:myorg@123456/demo-app@456789:ref:refs/heads/develop",
        },
        "Resources": [
            {
                "ResourceType": "AWS::IAM::Role",
                "ResourceName": "arn:aws:iam::987654321098:role/CrossAccountGitHubRole",
                "AccountId": "987654321098",
            }
        ],
        "CloudTrailEvent": '{"userIdentity": {"type": "WebIdentityUser", "principalId": "repo:myorg@123456/demo-app@456789:ref:refs/heads/develop", "identityProvider": "token.actions.githubusercontent.com", "userName": "repo:myorg@123456/demo-app@456789:ref:refs/heads/develop"}, "requestParameters": {"roleArn": "arn:aws:iam::987654321098:role/CrossAccountGitHubRole"}, "responseElements": {"assumedRoleUser": {"arn": "arn:aws:sts::987654321098:assumed-role/CrossAccountGitHubRole/demo-app"}}}',
    },
]

# Mock AWS roles for GitHub Actions tests
GITHUB_ACTIONS_IAM_ROLES = [
    {
        "RoleName": "GitHubActionsRole",
        "RoleId": "AROA00000000000000003",
        "Arn": "arn:aws:iam::123456789012:role/GitHubActionsRole",
        "Path": "/",
        "CreateDate": "2024-01-01T10:00:00Z",
        "AssumeRolePolicyDocument": {
            "Version": "2012-10-17",
            "Statement": [
                {
                    "Effect": "Allow",
                    "Principal": {
                        "Federated": "arn:aws:iam::123456789012:oidc-provider/token.actions.githubusercontent.com"
                    },
                    "Action": "sts:AssumeRoleWithWebIdentity",
                }
            ],
        },
    },
    {
        "RoleName": "CrossAccountGitHubRole",
        "RoleId": "AROA00000000000000004",
        "Arn": "arn:aws:iam::987654321098:role/CrossAccountGitHubRole",
        "Path": "/",
        "CreateDate": "2024-01-01T10:00:00Z",
        "AssumeRolePolicyDocument": {
            "Version": "2012-10-17",
            "Statement": [
                {
                    "Effect": "Allow",
                    "Principal": {
                        "Federated": "arn:aws:iam::987654321098:oidc-provider/token.actions.githubusercontent.com"
                    },
                    "Action": "sts:AssumeRoleWithWebIdentity",
                }
            ],
        },
    },
]

# GitHub Actions aggregation test data
GITHUB_ACTIONS_AGGREGATION_CLOUDTRAIL_EVENTS = [
    {
        "EventName": "AssumeRoleWithWebIdentity",
        "EventTime": "2024-01-15T09:10:25.123000",
        "UserIdentity": {
            "type": "WebIdentityUser",
            "principalId": "repo:myorg/test-repo:ref:refs/heads/main",
            "identityProvider": "token.actions.githubusercontent.com",
            "userName": "repo:myorg/test-repo:ref:refs/heads/main",
        },
        "Resources": [
            {
                "ResourceType": "AWS::IAM::Role",
                "ResourceName": "arn:aws:iam::111111111111:role/GitHubTestRole",
                "AccountId": "111111111111",
            }
        ],
        "CloudTrailEvent": '{"userIdentity": {"type": "WebIdentityUser", "principalId": "repo:myorg/test-repo:ref:refs/heads/main", "identityProvider": "token.actions.githubusercontent.com", "userName": "repo:myorg/test-repo:ref:refs/heads/main"}, "requestParameters": {"roleArn": "arn:aws:iam::111111111111:role/GitHubTestRole"}, "responseElements": {"assumedRoleUser": {"arn": "arn:aws:sts::111111111111:assumed-role/GitHubTestRole/test-repo"}}}',
    },
    {
        "EventName": "AssumeRoleWithWebIdentity",
        "EventTime": "2024-01-15T11:30:45.789000",
        "UserIdentity": {
            "type": "WebIdentityUser",
            "principalId": "repo:myorg/test-repo:ref:refs/heads/develop",
            "identityProvider": "token.actions.githubusercontent.com",
            "userName": "repo:myorg/test-repo:ref:refs/heads/develop",
        },
        "Resources": [
            {
                "ResourceType": "AWS::IAM::Role",
                "ResourceName": "arn:aws:iam::111111111111:role/GitHubTestRole",
                "AccountId": "111111111111",
            }
        ],
        "CloudTrailEvent": '{"userIdentity": {"type": "WebIdentityUser", "principalId": "repo:myorg/test-repo:ref:refs/heads/develop", "identityProvider": "token.actions.githubusercontent.com", "userName": "repo:myorg/test-repo:ref:refs/heads/develop"}, "requestParameters": {"roleArn": "arn:aws:iam::111111111111:role/GitHubTestRole"}, "responseElements": {"assumedRoleUser": {"arn": "arn:aws:sts::111111111111:assumed-role/GitHubTestRole/test-repo"}}}',
    },
    {
        "EventName": "AssumeRoleWithWebIdentity",
        "EventTime": "2024-01-15T14:15:30.456000",
        "UserIdentity": {
            "type": "WebIdentityUser",
            "principalId": "repo:myorg/test-repo:ref:refs/heads/main",
            "identityProvider": "token.actions.githubusercontent.com",
            "userName": "repo:myorg/test-repo:ref:refs/heads/main",
        },
        "Resources": [
            {
                "ResourceType": "AWS::IAM::Role",
                "ResourceName": "arn:aws:iam::111111111111:role/GitHubTestRole",
                "AccountId": "111111111111",
            }
        ],
        "CloudTrailEvent": '{"userIdentity": {"type": "WebIdentityUser", "principalId": "repo:myorg/test-repo:ref:refs/heads/main", "identityProvider": "token.actions.githubusercontent.com", "userName": "repo:myorg/test-repo:ref:refs/heads/main"}, "requestParameters": {"roleArn": "arn:aws:iam::111111111111:role/GitHubTestRole"}, "responseElements": {"assumedRoleUser": {"arn": "arn:aws:sts::111111111111:role/GitHubTestRole/test-repo"}}}',
    },
]

# GitHub Actions aggregation test IAM roles
GITHUB_ACTIONS_AGGREGATION_IAM_ROLES = [
    {
        "RoleName": "GitHubTestRole",
        "RoleId": "AROA00000000000000005",
        "Arn": "arn:aws:iam::111111111111:role/GitHubTestRole",
        "Path": "/",
        "CreateDate": "2024-01-01T10:00:00Z",
        "AssumeRolePolicyDocument": {
            "Version": "2012-10-17",
            "Statement": [
                {
                    "Effect": "Allow",
                    "Principal": {
                        "Federated": "arn:aws:iam::111111111111:oidc-provider/token.actions.githubusercontent.com"
                    },
                    "Action": "sts:AssumeRoleWithWebIdentity",
                }
            ],
        },
    },
]

# =============================================================================
# BASIC ASSUMEROLE TEST MOCK DATA
# =============================================================================

# Mock CloudTrail AssumeRole event for basic relationship test
BASIC_ASSUME_ROLE_CLOUDTRAIL_EVENTS = [
    {
        "EventName": "AssumeRole",
        "EventTime": "2024-01-15T10:30:15.123000",
        "UserIdentity": {"arn": "arn:aws:iam::123456789012:user/john.doe"},
        "Resources": [
            {
                "ResourceType": "AWS::IAM::Role",
                "ResourceName": "arn:aws:iam::123456789012:role/ApplicationRole",
                "AccountId": "123456789012",
            }
        ],
        "CloudTrailEvent": '{"userIdentity": {"arn": "arn:aws:iam::123456789012:user/john.doe"}, "requestParameters": {"roleArn": "arn:aws:iam::123456789012:role/ApplicationRole"}}',
    },
]

# =============================================================================
# AGGREGATION TEST MOCK DATA
# =============================================================================

# Mock CloudTrail AssumeRole events for aggregation test (same user/role multiple times)
AGGREGATION_ASSUME_ROLE_CLOUDTRAIL_EVENTS = [
    {
        "EventName": "AssumeRole",
        "EventId": "assume-role-at-09",
        "EventTime": "2024-01-15T09:00:00.000000",
        "UserIdentity": {"arn": "arn:aws:iam::111111111111:user/test-user"},
        "Resources": [
            {
                "ResourceType": "AWS::IAM::Role",
                "ResourceName": "arn:aws:iam::111111111111:role/TestRole",
                "AccountId": "111111111111",
            }
        ],
        "CloudTrailEvent": '{"userIdentity": {"arn": "arn:aws:iam::111111111111:user/test-user"}, "requestParameters": {"roleArn": "arn:aws:iam::111111111111:role/TestRole"}}',
    },
    {
        "EventName": "AssumeRole",
        "EventId": "assume-role-at-17",
        "EventTime": "2024-01-15T17:00:00.000000",
        "UserIdentity": {"arn": "arn:aws:iam::111111111111:user/test-user"},
        "Resources": [
            {
                "ResourceType": "AWS::IAM::Role",
                "ResourceName": "arn:aws:iam::111111111111:role/TestRole",
                "AccountId": "111111111111",
            }
        ],
        "CloudTrailEvent": '{"userIdentity": {"arn": "arn:aws:iam::111111111111:user/test-user"}, "requestParameters": {"roleArn": "arn:aws:iam::111111111111:role/TestRole"}}',
    },
    {
        "EventName": "AssumeRole",
        "EventId": "assume-role-at-13",
        "EventTime": "2024-01-15T13:00:00.000000",
        "UserIdentity": {"arn": "arn:aws:iam::111111111111:user/test-user"},
        "Resources": [
            {
                "ResourceType": "AWS::IAM::Role",
                "ResourceName": "arn:aws:iam::111111111111:role/TestRole",
                "AccountId": "111111111111",
            }
        ],
        "CloudTrailEvent": '{"userIdentity": {"arn": "arn:aws:iam::111111111111:user/test-user"}, "requestParameters": {"roleArn": "arn:aws:iam::111111111111:role/TestRole"}}',
    },
]

# =============================================================================
# CROSS-ACCOUNT TEST MOCK DATA
# =============================================================================

# Mock CloudTrail AssumeRole event for cross-account relationship test
CROSS_ACCOUNT_ASSUME_ROLE_CLOUDTRAIL_EVENTS = [
    {
        "EventName": "AssumeRole",
        "EventTime": "2024-01-15T10:30:15.123000",
        "UserIdentity": {"arn": "arn:aws:iam::222222222222:user/cross-user"},
        "Resources": [
            {
                "ResourceType": "AWS::IAM::Role",
                "ResourceName": "arn:aws:iam::333333333333:role/ExternalRole",
                "AccountId": "333333333333",
            }
        ],
        "CloudTrailEvent": '{"userIdentity": {"arn": "arn:aws:iam::222222222222:user/cross-user"}, "requestParameters": {"roleArn": "arn:aws:iam::333333333333:role/ExternalRole"}}',
    },
]

# =============================================================================
# SAML TEST MOCK DATA
# =============================================================================

# Mock CloudTrail AssumeRoleWithSAML events for SAML relationship test
SAML_ASSUME_ROLE_CLOUDTRAIL_EVENTS = [
    {
        "EventName": "AssumeRoleWithSAML",
        "EventTime": "2024-01-15T11:45:22.456000",
        "UserIdentity": {
            "type": "SAMLUser",
            "principalId": "SAML:admin@example.com",
            "arn": "arn:aws:sts::123456789012:assumed-role/SAMLRole/admin@example.com",
            "accountId": "123456789012",
        },
        "Resources": [
            {
                "ResourceType": "AWS::IAM::Role",
                "ResourceName": "arn:aws:iam::123456789012:role/ApplicationRole",
                "AccountId": "123456789012",
            }
        ],
        "CloudTrailEvent": '{"userIdentity": {"type": "SAMLUser", "principalId": "SAML:admin@example.com", "userName": "admin@example.com"}, "requestParameters": {"roleArn": "arn:aws:iam::123456789012:role/ApplicationRole", "principalArn": "arn:aws:iam::123456789012:saml-provider/ExampleProvider"}, "responseElements": {"assumedRoleUser": {"arn": "arn:aws:sts::123456789012:assumed-role/SAMLRole/admin@example.com"}}}',
    },
    {
        "EventName": "AssumeRoleWithSAML",
        "EventTime": "2024-01-15T12:20:30.789000",
        "UserIdentity": {
            "type": "SAMLUser",
            "principalId": "SAML:alice@example.com",
            "arn": "arn:aws:sts::123456789012:assumed-role/SAMLRole/alice@example.com",
            "accountId": "123456789012",
        },
        "Resources": [
            {
                "ResourceType": "AWS::IAM::Role",
                "ResourceName": "arn:aws:iam::987654321098:role/CrossAccountRole",
                "AccountId": "987654321098",
            }
        ],
        "CloudTrailEvent": '{"userIdentity": {"type": "SAMLUser", "principalId": "SAML:alice@example.com", "userName": "alice@example.com"}, "requestParameters": {"roleArn": "arn:aws:iam::987654321098:role/CrossAccountRole", "principalArn": "arn:aws:iam::123456789012:saml-provider/ExampleProvider"}, "responseElements": {"assumedRoleUser": {"arn": "arn:aws:sts::123456789012:assumed-role/SAMLRole/alice@example.com"}}}',
    },
]

# =============================================================================
# EDGE CASE TEST MOCK DATA - ACCESS DENIED EVENTS
# =============================================================================

# Mock CloudTrail AssumeRole events that failed with AccessDenied error
# These events have null requestParameters which causes NoneType errors
ACCESS_DENIED_ASSUME_ROLE_CLOUDTRAIL_EVENTS = [
    {
        "EventName": "AssumeRole",
        "EventTime": "2024-01-15T15:45:30.123000",
        "UserIdentity": {"arn": "arn:aws:iam::123456789012:user/john.doe"},
        "Resources": [],
        "ErrorCode": "AccessDenied",
        "ErrorMessage": "User: arn:aws:iam::123456789012:user/john.doe is not authorized to perform: sts:AssumeRole on resource: arn:aws:iam::123456789012:role/RestrictedRole",
        "CloudTrailEvent": '{"eventVersion": "1.08", "userIdentity": {"type": "IAMUser", "principalId": "AIDACKCEVSQ6C2EXAMPLE", "arn": "arn:aws:iam::123456789012:user/john.doe", "accountId": "123456789012", "userName": "john.doe"}, "eventTime": "2024-01-15T15:45:30Z", "eventSource": "sts.amazonaws.com", "eventName": "AssumeRole", "awsRegion": "us-east-1", "sourceIPAddress": "203.0.113.12", "userAgent": "aws-cli/2.0.0", "errorCode": "AccessDenied", "errorMessage": "User: arn:aws:iam::123456789012:user/john.doe is not authorized to perform: sts:AssumeRole on resource: arn:aws:iam::123456789012:role/RestrictedRole", "requestParameters": null, "responseElements": null, "requestID": "12345678-1234-1234-1234-123456789012", "eventID": "87654321-4321-4321-4321-210987654321", "readOnly": false, "eventType": "AwsApiCall", "apiVersion": "2011-06-15", "managementEvent": true, "recipientAccountId": "123456789012", "eventCategory": "Management", "tlsDetails": {"tlsVersion": "TLSv1.2", "cipherSuite": "ECDHE-RSA-AES128-GCM-SHA256"}}',
    },
    {
        "EventName": "AssumeRole",
        "EventTime": "2024-01-15T16:20:45.789000",
        "UserIdentity": {"arn": "arn:aws:iam::123456789012:user/alice"},
        "Resources": [],
        "ErrorCode": "AccessDenied",
        "ErrorMessage": "User: arn:aws:iam::123456789012:user/alice is not authorized to perform: sts:AssumeRole on resource: arn:aws:iam::999999999999:role/CrossAccountRole",
        "CloudTrailEvent": '{"eventVersion": "1.08", "userIdentity": {"type": "IAMUser", "principalId": "AIDACKCEVSQ6C2ALICE", "arn": "arn:aws:iam::123456789012:user/alice", "accountId": "123456789012", "userName": "alice"}, "eventTime": "2024-01-15T16:20:45Z", "eventSource": "sts.amazonaws.com", "eventName": "AssumeRole", "awsRegion": "us-west-2", "sourceIPAddress": "203.0.113.45", "userAgent": "aws-sdk-java/1.12.0", "errorCode": "AccessDenied", "errorMessage": "User: arn:aws:iam::123456789012:user/alice is not authorized to perform: sts:AssumeRole on resource: arn:aws:iam::999999999999:role/CrossAccountRole", "requestParameters": null, "responseElements": null, "requestID": "abcdef12-ab34-cd56-ef78-abcdef123456", "eventID": "fedcba98-9876-5432-1098-fedcba987654", "readOnly": false, "eventType": "AwsApiCall", "apiVersion": "2011-06-15", "managementEvent": true, "recipientAccountId": "123456789012", "eventCategory": "Management", "tlsDetails": {"tlsVersion": "TLSv1.3", "cipherSuite": "TLS_AES_128_GCM_SHA256"}}',
    },
]

# Mock CloudTrail AssumeRoleWithSAML events that failed with AccessDenied error
ACCESS_DENIED_SAML_ASSUME_ROLE_CLOUDTRAIL_EVENTS = [
    {
        "EventName": "AssumeRoleWithSAML",
        "EventTime": "2024-01-15T17:30:15.456000",
        "UserIdentity": {
            "type": "SAMLUser",
            "principalId": "SAML:unauthorized@example.com",
        },
        "Resources": [],
        "ErrorCode": "AccessDenied",
        "ErrorMessage": "Not authorized to perform sts:AssumeRoleWithSAML",
        "CloudTrailEvent": '{"eventVersion": "1.08", "userIdentity": {"type": "SAMLUser", "principalId": "SAML:unauthorized@example.com", "userName": "unauthorized@example.com"}, "eventTime": "2024-01-15T17:30:15Z", "eventSource": "sts.amazonaws.com", "eventName": "AssumeRoleWithSAML", "awsRegion": "us-east-1", "sourceIPAddress": "203.0.113.78", "userAgent": "custom-saml-client/1.0", "errorCode": "AccessDenied", "errorMessage": "Not authorized to perform sts:AssumeRoleWithSAML", "requestParameters": null, "responseElements": {"assumedRoleUser": {"arn": "arn:aws:sts::123456789012:assumed-role/SAMLRole/unauthorized@example.com"}}, "requestID": "saml1234-5678-9abc-def0-123456789abc", "eventID": "saml9876-5432-1098-7654-321098765432", "readOnly": false, "eventType": "AwsApiCall", "apiVersion": "2011-06-15", "managementEvent": true, "recipientAccountId": "123456789012", "eventCategory": "Management"}',
    },
]

# Mock CloudTrail AssumeRoleWithWebIdentity events that failed with AccessDenied error
ACCESS_DENIED_WEB_IDENTITY_ASSUME_ROLE_CLOUDTRAIL_EVENTS = [
    {
        "EventName": "AssumeRoleWithWebIdentity",
        "EventTime": "2024-01-15T18:45:22.789000",
        "UserIdentity": {
            "type": "WebIdentityUser",
            "principalId": "repo:unauthorizedorg/forbidden-repo:ref:refs/heads/main",
        },
        "Resources": [],
        "ErrorCode": "AccessDenied",
        "ErrorMessage": "Not authorized to perform sts:AssumeRoleWithWebIdentity",
        "CloudTrailEvent": '{"eventVersion": "1.08", "userIdentity": {"type": "WebIdentityUser", "principalId": "repo:unauthorizedorg/forbidden-repo:ref:refs/heads/main", "identityProvider": "token.actions.githubusercontent.com", "userName": "repo:unauthorizedorg/forbidden-repo:ref:refs/heads/main"}, "eventTime": "2024-01-15T18:45:22Z", "eventSource": "sts.amazonaws.com", "eventName": "AssumeRoleWithWebIdentity", "awsRegion": "us-west-2", "sourceIPAddress": "140.82.112.3", "userAgent": "GitHub-Actions", "errorCode": "AccessDenied", "errorMessage": "Not authorized to perform sts:AssumeRoleWithWebIdentity", "requestParameters": null, "responseElements": {"assumedRoleUser": {"arn": "arn:aws:sts::123456789012:assumed-role/GitHubActionsRole/forbidden-repo"}}, "requestID": "github12-3456-789a-bcde-f0123456789a", "eventID": "github98-7654-321a-bcde-f0987654321a", "readOnly": false, "eventType": "AwsApiCall", "apiVersion": "2011-06-15", "managementEvent": true, "recipientAccountId": "123456789012", "eventCategory": "Management"}',
    },
]


def _creation_event(event_name, time, user_identity, **cloudtrail_fields):
    return {
        "EventId": f"{event_name}-{time.isoformat()}",
        "EventName": event_name,
        "EventTime": time,
        "CloudTrailEvent": json.dumps(
            {"userIdentity": user_identity, **cloudtrail_fields}
        ),
    }


_DEPLOY_SESSION = {
    "type": "AssumedRole",
    "arn": "arn:aws:sts::123456789012:assumed-role/ApplicationRole/alice@example.com",
    "sessionContext": {
        "sessionIssuer": {
            "type": "Role",
            "arn": "arn:aws:iam::123456789012:role/ApplicationRole",
        }
    },
}
_JOHN = {"type": "IAMUser", "arn": "arn:aws:iam::123456789012:user/john.doe"}

RESOURCE_CREATION_CLOUDTRAIL_EVENTS = {
    "CreateBucket": [
        _creation_event(
            "CreateBucket",
            datetime(2024, 1, 15, 10, 30, 15),
            _DEPLOY_SESSION,
            requestParameters={"bucketName": "example-artifacts"},
        ),
        # A denied call and a call by an AWS service create no relationship.
        _creation_event(
            "CreateBucket",
            datetime(2024, 1, 16, 10, 30, 15),
            _JOHN,
            errorCode="AccessDenied",
            requestParameters={"bucketName": "example-artifacts"},
        ),
        _creation_event(
            "CreateBucket",
            datetime(2024, 1, 17, 10, 30, 15),
            {"type": "AWSService", "invokedBy": "cloudtrail.amazonaws.com"},
            requestParameters={"bucketName": "example-artifacts"},
        ),
        # The bucket name was first created by another principal. The later
        # creator wins.
        _creation_event(
            "CreateBucket",
            datetime(2024, 1, 10, 10, 30, 15),
            _JOHN,
            requestParameters={"bucketName": "example-artifacts"},
        ),
        # Another account holds this bucket name now.
        _creation_event(
            "CreateBucket",
            datetime(2024, 1, 11, 10, 30, 15),
            _JOHN,
            requestParameters={"bucketName": "name-now-held-by-another-account"},
        ),
    ],
    "CreateRole": [
        _creation_event(
            "CreateRole",
            datetime(2024, 1, 14, 9, 0, 0),
            _JOHN,
            responseElements={
                "role": {"arn": "arn:aws:iam::123456789012:role/ApplicationRole"}
            },
        ),
    ],
    "RunInstances": [
        _creation_event(
            "RunInstances",
            datetime(2024, 1, 14, 9, 0, 0),
            _JOHN,
            responseElements={
                "instancesSet": {
                    "items": [{"instanceId": "i-01"}, {"instanceId": "i-02"}]
                }
            },
        ),
        # Auto Scaling launches instances through its service-linked role.
        _creation_event(
            "RunInstances",
            datetime(2024, 1, 18, 9, 0, 0),
            {**_DEPLOY_SESSION, "invokedBy": "autoscaling.amazonaws.com"},
            responseElements={"instancesSet": {"items": [{"instanceId": "i-01"}]}},
        ),
    ],
    "CreateFunction20150331": [
        _creation_event(
            "CreateFunction20150331",
            datetime(2024, 1, 14, 9, 0, 0),
            _JOHN,
            responseElements={
                "functionArn": "arn:aws:lambda:us-east-1:123456789012:function:resize"
            },
        ),
    ],
    "CreateDBInstance": [
        _creation_event(
            "CreateDBInstance",
            datetime(2024, 1, 14, 9, 0, 0),
            _JOHN,
            responseElements={
                "dBInstanceArn": "arn:aws:rds:us-east-1:123456789012:db:orders"
            },
        ),
    ],
    "CreateSecret": [
        _creation_event(
            "CreateSecret",
            datetime(2024, 1, 14, 9, 0, 0),
            _JOHN,
            responseElements={
                "arn": "arn:aws:secretsmanager:us-east-1:123456789012:secret:api-key"
            },
        ),
    ],
}
