from cartography.graph.analysis import AddValuesToSet
from cartography.graph.analysis import AnalysisJob
from cartography.graph.analysis import AnalysisStatement
from cartography.graph.analysis import IncrementalMatch
from cartography.graph.analysis import RawCypher
from cartography.graph.analysis import ScopeById
from cartography.graph.analysis import SetProperties
from cartography.graph.analysis import SetProperty
from cartography.graph.analysis import Var

AWS_S3ACL_ANALYSIS = AnalysisJob(
    name="AWS S3 Acl exposure analysis",
    short_name="aws_s3acl_analysis",
    scope=ScopeById("AWSAccount", "AWS_ID", scope_on="bucket"),
    statements=(
        # The generated cleanup clears every property below before these statements
        # run. A bucket whose ACL Cartography has read has AWSS3Acl nodes, at least
        # the owner grant, so it starts as not public through its ACL. A bucket with
        # no ACL nodes keeps a null ACL result, because its ACL is unknown.
        #
        # Every ACL statement reads only the AWSS3Acl nodes and APPLIES_TO
        # relationships of this sync. The stale ACL cleanup runs after this job, so a
        # grant removed in this sync must not count. The relationship needs its own
        # gate: buckets with the same grant share one AWSS3Acl node, which another
        # bucket's load gives the current update tag. The S3 sync gives the nodes of a failed ACL read the update tag of
        # this sync before the job runs, so their last-known-good grants still count.
        AnalysisStatement(
            match="MATCH (acl:AWSS3Acl)-[applies:APPLIES_TO]->(bucket:AWSS3Bucket)",
            effects=(
                SetProperties(
                    "bucket",
                    {
                        "acl_anonymous_access": False,
                        "acl_anonymous_actions": [],
                    },
                    label="AWSS3Bucket",
                ),
            ),
            incremental_on=("acl", IncrementalMatch("applies", relationship=True)),
        ),
        AnalysisStatement(
            match="""
            MATCH (acl:AWSS3Acl)-[applies:APPLIES_TO]->(bucket:AWSS3Bucket)
            WHERE acl.uri IN ['http://acs.amazonaws.com/groups/global/AllUsers', 'http://acs.amazonaws.com/groups/global/AuthenticatedUsers']
            AND acl.permission = 'READ'
            """,
            effects=(
                SetProperty(
                    "bucket", "acl_anonymous_access", True, label="AWSS3Bucket"
                ),
                AddValuesToSet(
                    "bucket",
                    "acl_anonymous_actions",
                    (
                        "s3:ListBucket",
                        "s3:ListBucketVersions",
                        "s3:ListBucketMultipartUploads",
                    ),
                    label="AWSS3Bucket",
                ),
            ),
            incremental_on=("acl", IncrementalMatch("applies", relationship=True)),
        ),
        AnalysisStatement(
            match="""
            MATCH (acl:AWSS3Acl)-[applies:APPLIES_TO]->(bucket:AWSS3Bucket)
            WHERE acl.uri IN ['http://acs.amazonaws.com/groups/global/AllUsers', 'http://acs.amazonaws.com/groups/global/AuthenticatedUsers']
            AND acl.permission = 'WRITE'
            """,
            effects=(
                SetProperty(
                    "bucket", "acl_anonymous_access", True, label="AWSS3Bucket"
                ),
                AddValuesToSet(
                    "bucket",
                    "acl_anonymous_actions",
                    ("s3:PutObject",),
                    label="AWSS3Bucket",
                ),
            ),
            incremental_on=("acl", IncrementalMatch("applies", relationship=True)),
        ),
        AnalysisStatement(
            match="""
            MATCH (acl:AWSS3Acl)-[applies:APPLIES_TO]->(bucket:AWSS3Bucket)
            WHERE acl.uri IN ['http://acs.amazonaws.com/groups/global/AllUsers', 'http://acs.amazonaws.com/groups/global/AuthenticatedUsers']
            AND acl.permission = 'READ_ACP'
            """,
            effects=(
                SetProperty(
                    "bucket", "acl_anonymous_access", True, label="AWSS3Bucket"
                ),
                AddValuesToSet(
                    "bucket",
                    "acl_anonymous_actions",
                    ("s3:GetBucketAcl",),
                    label="AWSS3Bucket",
                ),
            ),
            incremental_on=("acl", IncrementalMatch("applies", relationship=True)),
        ),
        AnalysisStatement(
            match="""
            MATCH (acl:AWSS3Acl)-[applies:APPLIES_TO]->(bucket:AWSS3Bucket)
            WHERE acl.uri IN ['http://acs.amazonaws.com/groups/global/AllUsers', 'http://acs.amazonaws.com/groups/global/AuthenticatedUsers']
            AND acl.permission = 'WRITE_ACP'
            """,
            effects=(
                SetProperty(
                    "bucket", "acl_anonymous_access", True, label="AWSS3Bucket"
                ),
                AddValuesToSet(
                    "bucket",
                    "acl_anonymous_actions",
                    ("s3:PutBucketAcl",),
                    label="AWSS3Bucket",
                ),
            ),
            incremental_on=("acl", IncrementalMatch("applies", relationship=True)),
        ),
        AnalysisStatement(
            match="""
            MATCH (acl:AWSS3Acl)-[applies:APPLIES_TO]->(bucket:AWSS3Bucket)
            WHERE acl.uri IN ['http://acs.amazonaws.com/groups/global/AllUsers', 'http://acs.amazonaws.com/groups/global/AuthenticatedUsers']
            AND acl.permission = 'FULL_CONTROL'
            """,
            effects=(
                SetProperty(
                    "bucket", "acl_anonymous_access", True, label="AWSS3Bucket"
                ),
                AddValuesToSet(
                    "bucket",
                    "acl_anonymous_actions",
                    (
                        "s3:ListBucket",
                        "s3:ListBucketVersions",
                        "s3:ListBucketMultipartUploads",
                        "s3:PutObject",
                        "s3:DeleteObject",
                        "s3:DeleteObjectVersion",
                        "s3:PutBucketAcl",
                    ),
                    label="AWSS3Bucket",
                ),
            ),
            incremental_on=("acl", IncrementalMatch("applies", relationship=True)),
        ),
        # The result combines the raw ACL and policy results. Cypher OR is true when
        # either side is true, false when both are false, and null otherwise, so a
        # bucket with an unknown side and no public side has a null result, and null
        # actions. Otherwise the actions are the policy actions followed by the ACL
        # actions not already listed. AWS overrides, such as disabled ACLs and Block Public Access, do not
        # apply yet.
        AnalysisStatement(
            match="MATCH (bucket:AWSS3Bucket)",
            effects=(
                SetProperties(
                    "bucket",
                    {
                        "anonymous_access": RawCypher(
                            "bucket.acl_anonymous_access OR bucket.policy_anonymous_access"
                        ),
                        "anonymous_actions": RawCypher(
                            "CASE WHEN (bucket.acl_anonymous_access OR "
                            "bucket.policy_anonymous_access) IS NULL THEN null "
                            "ELSE coalesce(bucket.policy_anonymous_actions, []) + "
                            "[action IN coalesce(bucket.acl_anonymous_actions, []) "
                            "WHERE NOT action IN "
                            "coalesce(bucket.policy_anonymous_actions, [])] END"
                        ),
                    },
                    label="AWSS3Bucket",
                ),
            ),
        ),
        # The ontology public flag follows the combined result.
        AnalysisStatement(
            match="MATCH (bucket:AWSS3Bucket)",
            effects=(
                SetProperty(
                    "bucket",
                    "_ont_public",
                    Var("bucket.anonymous_access"),
                    label="AWSS3Bucket",
                ),
            ),
        ),
    ),
)
