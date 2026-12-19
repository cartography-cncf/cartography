import json
import logging
import os
import re
from string import Template
from typing import Any
from typing import Dict
from typing import List
from typing import Pattern
from typing import Tuple

import boto3
import neo4j
import yaml

from cartography.client.core.tx import load_graph_data
from cartography.client.core.tx import read_list_of_dicts_tx
from cartography.client.core.tx import read_list_of_values_tx
from cartography.graph.statement import GraphStatement
from cartography.util import timeit

logger = logging.getLogger(__name__)


def evaluate_clause(clause: str, match: str) -> bool:
    """Evaluates the a clause in IAM. Clauses can be AWS [not]actions and [not]resources

    Arguments:
        clause {str, re.Pattern} -- The clause you are evaluating against. Clauses can use
            variable length wildcards (*)
            fixed length wildcards (?)
        match {str} -- The item to match against.

    Returns:
        [bool] -- True if the clause matched, False otherwise
    """
    if match is None:
        raise ValueError("match must not be None")
    result = compile_regex(clause).fullmatch(match)
    return result is not None


def evaluate_notaction_for_permission(statement: Dict, permission: str) -> bool:
    """Return whether an IAM 'notaction' clause in the given statement applies to the item"""
    if "notaction" not in statement:
        return False
    for clause in statement["notaction"]:
        if evaluate_clause(clause, permission):
            return True
    return False


def evaluate_action_for_permission(statement: Dict, permission: str) -> bool:
    """Return whether an IAM 'action' clause in the given statement applies to the permission"""
    if "action" not in statement:
        return True
    for clause in statement["action"]:
        if evaluate_clause(clause, permission):
            return True
    return False


# Prefix of every S3 bucket ARN, in any partition ("aws", "aws-us-gov", "aws-cn").
# S3 ARNs are region- and account-less, so this uniquely identifies a bucket
# resource. Object ARNs nest under the bucket as "<bucket-arn>/<key>", which is
# the only AWS resource family where a "/"-scoped grant in a policy maps back to
# the parent resource node.
_S3_BUCKET_ARN_PREFIX = re.compile(r"arn:[^:]+:s3:::")


def evaluate_resource_clause(clause: str, resource_arn: str) -> bool:
    """Evaluate a resource clause against a resource ARN.

    For S3 buckets only, this also matches object-level grants against the
    bucket node. An S3 object ARN nests under the bucket as
    "<bucket-arn>/<key>", so a policy granting "s3:GetObject" on any object
    pattern under the bucket -- "arn:aws:s3:::my-bucket/*",
    "arn:aws:s3:::my-bucket/logs/*", "arn:aws:s3:::my-bucket/key" -- should
    still draw an edge to the AWSS3Bucket node "arn:aws:s3:::my-bucket". To do so
    we compare the *bucket portion* of the clause (everything before the first
    key separator) against the bucket ARN. This handles arbitrary key prefixes,
    not just "<bucket>/*". See
    https://github.com/cartography-cncf/cartography/issues/1639

    This is scoped to S3 ARNs on purpose: for other resource families a "/" in
    the ARN is part of the resource name itself (e.g. an IAM role
    "arn:aws:iam::000000000000:role/MyRole"), so a grant on ".../MyRole/*"
    targets a different resource path, not an object under "MyRole", and must
    not match the parent node.

    Arguments:
        clause {str, re.Pattern} -- The resource clause to evaluate against.
        resource_arn {str} -- The resource ARN to match.

    Returns:
        [bool] -- True if the clause matches the resource ARN, False otherwise
    """
    if evaluate_clause(clause, resource_arn):
        return True
    if not _S3_BUCKET_ARN_PREFIX.match(resource_arn):
        return False
    # The clause may be a precompiled pattern; recover its regex source so we
    # can isolate the bucket portion. "/" is never a regex metacharacter and
    # never appears in an S3 bucket name, so the first "/" reliably separates
    # the bucket pattern from the object-key pattern.
    clause_regex = compile_regex(clause).pattern
    bucket_regex = clause_regex.split("/", 1)[0]
    return re.fullmatch(bucket_regex, resource_arn, flags=re.IGNORECASE) is not None


def evaluate_resource_for_permission(statement: Dict, resource_arn: str) -> bool:
    """Return whether the given IAM 'resource' statement applies to the resource_arn"""
    if "resource" not in statement:
        # AWS rejects a statement with both Resource and NotResource, so a statement
        # without Resource uses NotResource: it applies to every resource except the
        # ones evaluate_notresource_for_permission excludes.
        return "notresource" in statement
    for clause in statement["resource"]:
        if evaluate_resource_clause(clause, resource_arn):
            return True
    return False


def evaluate_notresource_for_permission(statement: Dict, resource_arn: str) -> bool:
    """Return whether an IAM 'notresource' clause in the given statement excludes the resource_arn

    The S3 permissions mapped to the bucket node (s3:GetObject, s3:PutObject) act on
    objects, so a bucket is excluded only when a clause covers every object in it
    ("arn:aws:s3:::my-bucket/*"). The bare bucket ARN excludes no objects, and a clause
    that covers some objects ("arn:aws:s3:::my-bucket/logs/*") leaves the others
    reachable. This assumes object-level permissions: a custom mapping of a
    bucket-level action such as s3:ListBucket to the bucket node is not modeled.
    """
    if "notresource" not in statement:
        return False
    if _S3_BUCKET_ARN_PREFIX.match(resource_arn):
        # Probe keys made of "*" can only be matched by wildcards. A clause that
        # matches both the one- and two-character probes is built from "*" and at
        # most one "?", so it covers every non-empty object key; "?" alone covers
        # only one-character keys and matches just the first probe.
        probes = [f"{resource_arn}/*", f"{resource_arn}/**"]
    else:
        probes = [resource_arn]
    for clause in statement["notresource"]:
        if all(evaluate_clause(clause, probe) for probe in probes):
            return True
    return False


def statement_applies_to_permission(
    statement: Dict,
    permission: str,
    resource_arn: str,
) -> bool:
    """Return whether a single statement applies to the given permission and resource.

    This is the core action/resource matching predicate, ignoring Effect (Allow/Deny)
    and any Condition block. It is shared between permission evaluation and condition
    metadata collection so both stay in sync.
    """
    return (
        not evaluate_notaction_for_permission(statement, permission)
        and evaluate_action_for_permission(statement, permission)
        and evaluate_resource_for_permission(statement, resource_arn)
        and not evaluate_notresource_for_permission(statement, resource_arn)
    )


def evaluate_statements_for_permission(
    statements: List[Dict],
    permission: str,
    resource_arn: str,
) -> bool:
    """Evaluate an entire statement for a specific permission against a resource

    Arguments:
        statements {[dict]} -- The list of statements to be evaluated
        permission {str} -- The permission to evaluate. ex "s3:GetObject"
        resource_arn {[type]} -- The resource to test the permission against

    Returns:
        [bool] -- If the statement grants the specific permission to the resource
    """
    for statement in statements:
        if statement_applies_to_permission(statement, permission, resource_arn):
            return True

    return False


def evaluate_policy_for_permissions(
    statements: List[Dict],
    permissions: List[str],
    resource_arn: str,
) -> Tuple[bool, bool]:
    """Evaluates an entire policy for specific permissions to a resource.
    AWS Policy evaluation reference
    https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_policies_evaluation-logic.html

    Arguments:
        statements {[dict]} -- The list of statements for the policy
        permissions {[str]} -- The permissions to evaluate
        resource_arn {[type]} -- The resource to test the permission against

    Returns:
        [(bool, bool)] -- (allowed_by_policy, explicitly_denied_by_policy)
        return cases
        (True, False) - The policy allows the action
        (False, False) - The poliy does not allow the action, but also doesn't explicitly deny it
        (False, True) - The policy specifically denies the action. There is no need to evaluate other policies
    """
    allow_statements = [s for s in statements if s["effect"] == "Allow"]
    deny_statements = [s for s in statements if s["effect"] == "Deny"]
    for permission in permissions:
        if evaluate_statements_for_permission(
            deny_statements,
            permission,
            resource_arn,
        ):
            # The action explicitly denied then no other policy can override it
            return False, True
        else:
            if evaluate_statements_for_permission(
                allow_statements,
                permission,
                resource_arn,
            ):
                # The action is allowed by this policy
                return True, False
    # The action is not allowed by this policy, but not specifically denied either
    return False, False


def _permission_allowed_on_resource(
    policies: Dict,
    resource_arn: str,
    permission: str,
) -> bool:
    granted = False
    for statements in policies.values():
        allowed, explicit_deny = evaluate_policy_for_permissions(
            statements,
            [permission],
            resource_arn,
        )
        if explicit_deny:
            return False
        granted = granted or allowed
    return granted


def allowed_permissions_on_resource(
    policies: Dict,
    resource_arn: str,
    permissions: List[str],
) -> List[str]:
    """Return the permissions that the policies allow on the resource.

    AWS evaluates an explicit deny against the requested action only, so each
    permission is evaluated on its own: denying one leaves the others allowed.
    """
    if not isinstance(permissions, list):
        raise ValueError("permissions is not a list")
    return [
        permission
        for permission in permissions
        if _permission_allowed_on_resource(policies, resource_arn, permission)
    ]


def principal_allowed_on_resource(
    policies: Dict,
    resource_arn: str,
    permissions: List[str],
) -> bool:
    """Return whether the policies allow any of the permissions on the resource."""
    if not isinstance(permissions, list):
        raise ValueError("permissions is not a list")
    return any(
        _permission_allowed_on_resource(policies, resource_arn, permission)
        for permission in permissions
    )


def parse_condition_blob(condition_blob: Any) -> List[Any]:
    """Normalize a stored Condition value into a list of operator maps.

    Statements ingested by the IAM module store their Condition block as a JSON string
    (see cartography.intel.aws.iam._transform_policy_statements). The structure is a list
    of operator maps, e.g. [{"IpAddress": {"aws:SourceIp": "10.0.0.0/8"}}]. Returns an
    empty list for missing or malformed values.
    """
    if not condition_blob:
        return []
    if isinstance(condition_blob, str):
        try:
            conditions = json.loads(condition_blob)
        except (TypeError, ValueError):
            logger.warning("Could not parse IAM condition blob: %s", condition_blob)
            return []
    else:
        conditions = condition_blob
    if isinstance(conditions, dict):
        conditions = [conditions]
    if not isinstance(conditions, list):
        return []
    return conditions


def extract_condition_context_keys(condition_blob: Any) -> List[str]:
    """Extract the IAM condition context keys (e.g. 'aws:SourceIp') from a stored
    Condition value, sorted and de-duplicated across all operators.
    """
    keys: set = set()
    for operator_map in parse_condition_blob(condition_blob):
        if not isinstance(operator_map, dict):
            continue
        for context_map in operator_map.values():
            if isinstance(context_map, dict):
                keys.update(context_map.keys())
    return sorted(keys)


def collect_edge_conditions(
    policies: Dict,
    resource_arn: str,
    permissions: List[str],
) -> Dict[str, Any]:
    """Determine the condition metadata to stamp on a granted permission edge.

    AWS evaluates conditions at request time, so we cannot statically decide whether a
    conditional grant resolves to allow or deny. Instead we annotate the edge:
    - If any matching Allow statement grants access *without* a Condition, the edge is
      reachable unconditionally and we report has_condition=False.
    - Otherwise every path to the grant is gated by a Condition; we report
      has_condition=True along with the union of referenced context keys and the raw
      condition blobs (as a JSON string) for downstream filtering.

    This should only be called for edges already confirmed by principal_allowed_on_resource.
    """
    conditional_blobs: List[Any] = []
    condition_keys: set = set()
    for statements in policies.values():
        for statement in statements:
            if statement.get("effect") != "Allow":
                continue
            if not any(
                statement_applies_to_permission(statement, permission, resource_arn)
                for permission in permissions
            ):
                continue
            condition = statement.get("condition")
            if not condition:
                # An unconditional Allow path exists; the edge is effectively unconditional.
                return {
                    "has_condition": False,
                    "condition_keys": [],
                    "conditions": None,
                }
            # The statement carries a Condition. Fail safe toward "conditional": if the
            # blob can't be parsed (it should always be valid JSON written by the IAM
            # module), keep the edge flagged and preserve the raw blob rather than
            # downgrading it to an unconditional grant.
            parsed = parse_condition_blob(condition)
            if parsed:
                conditional_blobs.extend(parsed)
                condition_keys.update(extract_condition_context_keys(parsed))
            else:
                conditional_blobs.append(
                    condition if isinstance(condition, str) else str(condition)
                )

    if not conditional_blobs:
        # Defensive: a granted edge with no matching Allow statement shouldn't happen.
        return {"has_condition": False, "condition_keys": [], "conditions": None}

    return {
        "has_condition": True,
        "condition_keys": sorted(condition_keys),
        "conditions": json.dumps(conditional_blobs),
    }


def calculate_permission_relationships(
    principals: Dict,
    resource_arns: List[str],
    permissions: List[str],
) -> List[Dict]:
    """Evaluate principals permissions to resources
    This currently only evaluates policies on IAM principals. It does not take into account
    Resource Policies - Policies attached to the resource instead of the IAM principal
    Permission Boundaries - Boundaries for an IAM principal
    Session Policies - Special policies for Federated users

    AWS Policy evaluation reference
    https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_policies_evaluation-logic.html

    Arguments:
        principals {[dict]} -- The principals to check permission for
        resource_arns {[str]} -- The resources to test the permission against
        permissions {[str]} -- The permissions to evaluate

    Returns:
        [dict] -- The allowed mappings
    """
    allowed_mappings: List[Dict] = []
    for resource_arn in resource_arns:
        for principal_arn, policies in principals.items():
            allowed = allowed_permissions_on_resource(
                policies,
                resource_arn,
                permissions,
            )
            if allowed:
                conditions = collect_edge_conditions(policies, resource_arn, allowed)
                allowed_mappings.append(
                    {
                        "principal_arn": principal_arn,
                        "resource_arn": resource_arn,
                        **conditions,
                    },
                )
    return allowed_mappings


def compile_regex(item: str) -> Pattern:
    r"""Compile a clause into a regex. Clause checking in AWS is case insensitive.
    AWS wildcards become their regex equivalents and every other character
    matches literally:
    * -> .* (zero or more characters)
    ? -> . (exactly one character)

    A "?" must not become ".?": a run of optional characters backtracks
    exponentially on an ARN that shares the clause's prefix but not its shape,
    which stalls the whole sync.

    Arguments:
        item {str} -- the item to create the regex for

    Returns:
        [re.Pattern] -- The precompiled regex pattern.
    """

    if isinstance(item, str):
        pattern = re.escape(item).replace(r"\*", ".*").replace(r"\?", ".")
        return re.compile(pattern, flags=re.IGNORECASE)
    return item


def compile_statement(statements: List[Any]) -> List[Any]:
    """Compile a statement by precompiling the regex for the relevant clauses. This is done to boost
    performance by not recompiling the regex over and over again.

    Arguments:
        statements {dict} -- The statement dictionary

    Returns:
        [dict] -- the compiled statement
    """
    properties = ["action", "resource", "notresource", "notaction"]
    for statement in statements:
        for statement_property in properties:
            if statement_property in statement:
                statement[statement_property] = [
                    compile_regex(item) for item in statement[statement_property]
                ]
    return statements


def get_principals_for_account(neo4j_session: neo4j.Session, account_id: str) -> Dict:
    get_policy_query = """
    MATCH
    (acc:AWSAccount{id:$AccountId})-[:RESOURCE]->
    (principal:AWSPrincipal)-[:POLICY]->
    (policy:AWSPolicy)-[:STATEMENT]->
    (statements:AWSPolicyStatement)
    RETURN
    DISTINCT principal.arn as principal_arn, policy.id as policy_id, collect(statements) as statements
    """
    results = neo4j_session.execute_read(
        read_list_of_dicts_tx,
        get_policy_query,
        AccountId=account_id,
    )
    principals: Dict[Any, Any] = {}
    for r in results:
        principal_arn = r["principal_arn"]
        policy_id = r["policy_id"]
        statements = r["statements"]
        if principal_arn not in principals:
            principals[principal_arn] = {}
        principals[principal_arn][policy_id] = compile_statement(statements)
    return principals


def build_target_precondition_clause(precondition: Dict | None) -> str:
    """Build a Cypher WHERE fragment for an optional target precondition.

    A precondition requires the candidate resource to be connected to a node of a given
    label via a given relationship. This lets a permission relationship require graph
    state in addition to IAM permissions (e.g. an EC2 instance must be managed by SSM
    before a CAN_START_SESSION edge is drawn). See issue #1643.

    The precondition dict accepts:
    - related_label (str): the label of the node the resource must be connected to
    - relationship (str): the relationship type connecting them
    - direction (str): "outgoing" (default) for (resource)-[rel]->(related) or
      "incoming" for (resource)<-[rel]-(related)
    """
    if not precondition:
        return ""
    related_label = precondition["related_label"]
    relationship = precondition["relationship"]
    direction = precondition.get("direction", "outgoing")
    if not isinstance(direction, str) or direction.lower() not in (
        "incoming",
        "outgoing",
    ):
        raise ValueError(
            "target_precondition.direction must be 'incoming' or 'outgoing', "
            f"got: {direction!r}",
        )
    if direction.lower() == "incoming":
        pattern = f"(resource)<-[:{relationship}]-(:{related_label})"
    else:
        pattern = f"(resource)-[:{relationship}]->(:{related_label})"
    return f"AND EXISTS {{ MATCH {pattern} }}"


def get_resource_arns(
    neo4j_session: neo4j.Session,
    account_id: str,
    node_label: str,
    target_precondition: Dict | None = None,
) -> List[Any]:
    get_resource_query = Template(
        """
    MATCH (acc:AWSAccount{id:$AccountId})-[:RESOURCE]->(resource:$node_label)
    WHERE resource.arn IS NOT NULL
    $precondition_clause
    return resource.arn as arn
    """,
    )
    get_resource_query_template = get_resource_query.safe_substitute(
        node_label=node_label,
        precondition_clause=build_target_precondition_clause(target_precondition),
    )
    return neo4j_session.execute_read(
        read_list_of_values_tx,
        get_resource_query_template,
        AccountId=account_id,
    )


def load_principal_mappings(
    neo4j_session: neo4j.Session,
    principal_mappings: List[Dict],
    node_label: str,
    relationship_name: str,
    update_tag: int,
) -> None:
    map_policy_query = Template(
        """
    UNWIND $DictList as mapping
    MATCH (principal:AWSPrincipal{arn:mapping.principal_arn})
    MATCH (resource:$node_label{arn:mapping.resource_arn})
    MERGE (principal)-[r:$relationship_name]->(resource)
    SET r.lastupdated = $aws_update_tag,
        r.has_condition = coalesce(mapping.has_condition, false),
        r.condition_keys = mapping.condition_keys,
        r.conditions = mapping.conditions
    """,
    )
    if not principal_mappings:
        return
    map_policy_query_template = map_policy_query.safe_substitute(
        node_label=node_label,
        relationship_name=relationship_name,
    )
    # A wildcard grant expands to every principal x resource pair. Sent in one
    # transaction, that can be millions of rows in a single Bolt message, which
    # the server can drop with a connection reset.
    load_graph_data(
        neo4j_session,
        map_policy_query_template,
        principal_mappings,
        aws_update_tag=update_tag,
    )


def cleanup_rpr(
    neo4j_session: neo4j.Session,
    node_label: str,
    relationship_name: str,
    update_tag: int,
    current_aws_id: str,
) -> None:
    logger.info(
        "Cleaning up relationship '%s' for node label '%s'",
        relationship_name,
        node_label,
    )
    cleanup_rpr_query = Template(
        """
        MATCH (:AWSAccount{id: $AWS_ID})-[:RESOURCE]->(principal:AWSPrincipal)-[r:$relationship_name]->
        (resource:$node_label)
        WHERE r.lastupdated <> $UPDATE_TAG
        WITH r LIMIT $LIMIT_SIZE  DELETE (r) return COUNT(*) as TotalCompleted
    """,
    )
    cleanup_rpr_query_template = cleanup_rpr_query.safe_substitute(
        node_label=node_label,
        relationship_name=relationship_name,
    )

    statement = GraphStatement(
        cleanup_rpr_query_template,
        {"UPDATE_TAG": update_tag, "AWS_ID": current_aws_id},
        True,
        1000,
        parent_job_name=f"{relationship_name}:{node_label}",
        parent_job_sequence_num=1,
    )
    statement.run(neo4j_session)


def parse_permission_relationships_file(file_path: str) -> List[Any]:
    try:
        if not os.path.isabs(file_path):
            file_path = os.path.join(os.getcwd(), file_path)
        with open(file_path) as f:
            relationship_mapping = yaml.load(f, Loader=yaml.FullLoader)
        return relationship_mapping
    except FileNotFoundError:
        logger.warning(
            f"Permission relationships mapping file {file_path} not found, skipping sync stage {__name__}. "
            f"If you want to run this sync, please explicitly set a value for --permission-relationships-file in the "
            f"command line interface.",
        )
        return []


def is_valid_rpr(rpr: Dict) -> bool:
    required_fields = ["permissions", "relationship_name", "target_label"]
    for field in required_fields:
        if field not in rpr:
            return False

    precondition = rpr.get("target_precondition")
    if precondition is not None:
        if not isinstance(precondition, dict):
            return False
        for field in ("related_label", "relationship"):
            if field not in precondition:
                return False

    return True


@timeit
def sync(
    neo4j_session: neo4j.Session,
    boto3_session: boto3.session.Session,
    regions: List[str],
    current_aws_account_id: str,
    update_tag: int,
    common_job_parameters: Dict,
) -> None:
    logger.info(
        "Syncing Permission Relationships for account '%s'.",
        current_aws_account_id,
    )
    principals = get_principals_for_account(neo4j_session, current_aws_account_id)
    pr_file = common_job_parameters["permission_relationships_file"]
    if not pr_file:
        logger.warning(
            "Permission relationships file was not specified, skipping. If this is not expected, please check your "
            "value of --permission-relationships-file",
        )
        return
    relationship_mapping = parse_permission_relationships_file(pr_file)
    for rpr in relationship_mapping:
        if not is_valid_rpr(rpr):
            raise ValueError(
                """
        Resource permission relationship is missing fields.
        Required fields: permissions, relationship_name, target_label.
        Optional target_precondition requires: related_label, relationship.
        """,
            )
        permissions = rpr["permissions"]
        relationship_name = rpr["relationship_name"]
        target_label = rpr["target_label"]
        target_precondition = rpr.get("target_precondition")
        resource_arns = get_resource_arns(
            neo4j_session,
            current_aws_account_id,
            target_label,
            target_precondition,
        )
        logger.info(
            "Syncing relationship '%s' for node label '%s'",
            relationship_name,
            target_label,
        )
        allowed_mappings = calculate_permission_relationships(
            principals,
            resource_arns,
            permissions,
        )
        load_principal_mappings(
            neo4j_session,
            allowed_mappings,
            target_label,
            relationship_name,
            update_tag,
        )
        cleanup_rpr(
            neo4j_session,
            target_label,
            relationship_name,
            update_tag,
            current_aws_account_id,
        )
