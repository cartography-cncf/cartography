"""Representative CloudTrail events used to assess CloudWatch metric filters."""

import ast
import json
import re
from fnmatch import fnmatchcase

_API_EVENTS = {
    "cloudtrail_changes": (
        "cloudtrail",
        ["CreateTrail", "UpdateTrail", "DeleteTrail", "StartLogging", "StopLogging"],
    ),
    "config_changes": (
        "config",
        [
            "StopConfigurationRecorder",
            "DeleteDeliveryChannel",
            "PutDeliveryChannel",
            "PutConfigurationRecorder",
        ],
    ),
    "iam_policy_changes": (
        "iam",
        [
            "CreatePolicy",
            "DeletePolicy",
            "CreatePolicyVersion",
            "DeletePolicyVersion",
            "SetDefaultPolicyVersion",
            "PutRolePolicy",
            "PutUserPolicy",
            "PutGroupPolicy",
            "DeleteRolePolicy",
            "DeleteUserPolicy",
            "DeleteGroupPolicy",
            "AttachRolePolicy",
            "DetachRolePolicy",
            "AttachUserPolicy",
            "DetachUserPolicy",
            "AttachGroupPolicy",
            "DetachGroupPolicy",
        ],
    ),
    "kms_cmk_deletion": ("kms", ["ScheduleKeyDeletion", "DisableKey"]),
    "network_acl_changes": (
        "ec2",
        [
            "CreateNetworkAcl",
            "CreateNetworkAclEntry",
            "DeleteNetworkAcl",
            "DeleteNetworkAclEntry",
            "ReplaceNetworkAclEntry",
            "ReplaceNetworkAclAssociation",
        ],
    ),
    "network_gateway_changes": (
        "ec2",
        [
            "CreateCustomerGateway",
            "DeleteCustomerGateway",
            "AttachInternetGateway",
            "CreateInternetGateway",
            "DeleteInternetGateway",
            "DetachInternetGateway",
        ],
    ),
    "organizations_changes": (
        "organizations",
        ["CreateAccount", "MoveAccount", "UpdateOrganizationalUnit"],
    ),
    "route_table_changes": (
        "ec2",
        [
            "CreateRouteTable",
            "DeleteRouteTable",
            "CreateRoute",
            "DeleteRoute",
            "ReplaceRoute",
            "ReplaceRouteTableAssociation",
        ],
    ),
    "s3_bucket_policy_changes": (
        "s3",
        [
            "PutBucketPolicy",
            "DeleteBucketPolicy",
            "PutBucketAcl",
            "PutBucketCors",
            "DeleteBucketCors",
            "PutBucketLifecycle",
            "DeleteBucketLifecycle",
            "PutBucketReplication",
            "DeleteBucketReplication",
        ],
    ),
    "security_group_changes": (
        "ec2",
        [
            "AuthorizeSecurityGroupIngress",
            "AuthorizeSecurityGroupEgress",
            "RevokeSecurityGroupIngress",
            "RevokeSecurityGroupEgress",
            "CreateSecurityGroup",
            "DeleteSecurityGroup",
        ],
    ),
    "vpc_changes": (
        "ec2",
        [
            "CreateVpc",
            "DeleteVpc",
            "ModifyVpcAttribute",
            "CreateVpcPeeringConnection",
            "DeleteVpcPeeringConnection",
            "AcceptVpcPeeringConnection",
            "RejectVpcPeeringConnection",
            "ModifyVpcPeeringConnectionOptions",
        ],
    ),
}

AUDIT_EVENTS: dict[str, list[dict[str, str | None]]] = {
    "authentication_failures": [
        {"eventName": "ConsoleLogin", "errorMessage": "Failed authentication"}
    ],
    "root_usage": [
        {
            "userIdentity.type": "Root",
            "userIdentity.invokedBy": None,
            "eventType": "AwsApiCall",
        },
        {
            "userIdentity.type": "Root",
            "userIdentity.invokedBy": None,
            "eventType": "AwsConsoleSignIn",
        },
    ],
    "sign_in_without_mfa": [
        {
            "eventName": "ConsoleLogin",
            "additionalEventData.MFAUsed": "No",
            "userIdentity.type": "IAMUser",
        }
    ],
    "unauthorized_api_calls": [
        {"errorCode": "AccessDenied"},
        {"errorCode": "AccessDeniedException"},
        {"errorCode": "Client.UnauthorizedOperation"},
    ],
}
AUDIT_EVENTS.update(
    {
        family: [
            {"eventSource": f"{service}.amazonaws.com", "eventName": name}
            for name in names
        ]
        for family, (service, names) in _API_EVENTS.items()
    }
)


def event_key(family: str, event: dict[str, str | None]) -> str:
    for field in ("eventName", "eventType", "errorCode"):
        if value := event.get(field):
            return f"{family}/{value}"
    raise ValueError(f"Missing identifier for {family} event")


# Tokenize the supported JSON filter syntax before parsing Boolean precedence.
# Only generated integer indexes, parentheses and Boolean operators reach ast.parse.
_TOKEN = re.compile(
    r'\s*(?:(\$\.[\w.]+)\s*(?:(NOT\s+EXISTS)|(!=|=)\s*("(?:[^"\\]|\\.)*"|[\w.*:-]+))|(\|\||&&|\(|\)))'
)


def audit_event_matches(pattern: str | None) -> list[str]:
    events = {
        event_key(family, event): event
        for family, probes in AUDIT_EVENTS.items()
        for event in probes
    }
    if pattern is None:
        return []
    if not pattern.strip():
        return list(events)
    pattern = pattern.strip()
    if not (pattern.startswith("{") and pattern.endswith("}")):
        return []
    expression = pattern[1:-1].strip()
    parts = []
    matches: list[set[str]] = []
    index = 0
    while index < len(expression):
        token = _TOKEN.match(expression, index)
        if token is None:
            return []
        index = token.end()
        field, absent, op, value, boolean = token.groups()
        if boolean:
            parts.append({"||": "or", "&&": "and"}.get(boolean, boolean))
            continue
        field = field[2:]
        if absent:
            covered = {
                key
                for key, event in events.items()
                if field in event and event[field] is None
            }
        else:
            if value.startswith('"'):
                try:
                    value = json.loads(value)
                except ValueError:
                    return []
            glob = value.replace("[", "[[]").replace("?", "[?]")
            covered = {
                key
                for key, event in events.items()
                if (actual := event.get(field)) is not None
                and fnmatchcase(actual, glob) == (op == "=")
            }
        parts.append(str(len(matches)))
        matches.append(covered)

    def evaluate(node: ast.expr) -> set[str]:
        if isinstance(node, ast.Constant) and type(node.value) is int:
            return matches[node.value]
        if isinstance(node, ast.BoolOp):
            children = [evaluate(child) for child in node.values]
            return (
                set.intersection(*children)
                if isinstance(node.op, ast.And)
                else set.union(*children)
            )
        raise ValueError("Unsupported filter expression")

    try:
        tree = ast.parse(" ".join(parts), mode="eval")
        return sorted(evaluate(tree.body))
    except (SyntaxError, ValueError, RecursionError):
        return []
