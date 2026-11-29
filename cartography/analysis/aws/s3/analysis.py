from cartography.graph.analysis import AddValuesToSet
from cartography.graph.analysis import AnalysisJob
from cartography.graph.analysis import AnalysisStatement
from cartography.graph.analysis import ScopeById
from cartography.graph.analysis import SetProperties
from cartography.graph.analysis import SetProperty
from cartography.graph.analysis import Var

AWS_S3ACL_ANALYSIS = AnalysisJob(
    name="AWS S3 Acl exposure analysis",
    short_name="aws_s3acl_analysis",
    scope=ScopeById("AWSAccount", "AWS_ID", scope_on="bucket"),
    statements=(
        # The generated cleanup clears anonymous_access and anonymous_actions before
        # these statements run. Start from the bucket policy result, which the policy
        # load stores in its own properties, so the ACL statements add to it instead
        # of replacing it.
        AnalysisStatement(
            match="MATCH (bucket:AWSS3Bucket)",
            effects=(
                SetProperties(
                    "bucket",
                    {
                        "anonymous_access": Var("bucket.policy_anonymous_access"),
                        "anonymous_actions": Var("bucket.policy_anonymous_actions"),
                    },
                    label="AWSS3Bucket",
                ),
            ),
        ),
        AnalysisStatement(
            match="""
            MATCH (acl:AWSS3Acl)-[:APPLIES_TO]->(bucket:AWSS3Bucket)
            WHERE acl.uri IN ['http://acs.amazonaws.com/groups/global/AllUsers', 'http://acs.amazonaws.com/groups/global/AuthenticatedUsers']
            AND acl.permission = 'READ'
            """,
            effects=(
                SetProperty("bucket", "anonymous_access", True, label="AWSS3Bucket"),
                AddValuesToSet(
                    "bucket",
                    "anonymous_actions",
                    (
                        "s3:ListBucket",
                        "s3:ListBucketVersions",
                        "s3:ListBucketMultipartUploads",
                    ),
                    label="AWSS3Bucket",
                ),
            ),
        ),
        AnalysisStatement(
            match="""
            MATCH (acl:AWSS3Acl)-[:APPLIES_TO]->(bucket:AWSS3Bucket)
            WHERE acl.uri IN ['http://acs.amazonaws.com/groups/global/AllUsers', 'http://acs.amazonaws.com/groups/global/AuthenticatedUsers']
            AND acl.permission = 'WRITE'
            """,
            effects=(
                SetProperty("bucket", "anonymous_access", True, label="AWSS3Bucket"),
                AddValuesToSet(
                    "bucket",
                    "anonymous_actions",
                    ("s3:PutObject",),
                    label="AWSS3Bucket",
                ),
            ),
        ),
        AnalysisStatement(
            match="""
            MATCH (acl:AWSS3Acl)-[:APPLIES_TO]->(bucket:AWSS3Bucket)
            WHERE acl.uri IN ['http://acs.amazonaws.com/groups/global/AllUsers', 'http://acs.amazonaws.com/groups/global/AuthenticatedUsers']
            AND acl.permission = 'READ_ACP'
            """,
            effects=(
                SetProperty("bucket", "anonymous_access", True, label="AWSS3Bucket"),
                AddValuesToSet(
                    "bucket",
                    "anonymous_actions",
                    ("s3:GetBucketAcl",),
                    label="AWSS3Bucket",
                ),
            ),
        ),
        AnalysisStatement(
            match="""
            MATCH (acl:AWSS3Acl)-[:APPLIES_TO]->(bucket:AWSS3Bucket)
            WHERE acl.uri IN ['http://acs.amazonaws.com/groups/global/AllUsers', 'http://acs.amazonaws.com/groups/global/AuthenticatedUsers']
            AND acl.permission = 'WRITE_ACP'
            """,
            effects=(
                SetProperty("bucket", "anonymous_access", True, label="AWSS3Bucket"),
                AddValuesToSet(
                    "bucket",
                    "anonymous_actions",
                    ("s3:PutBucketAcl",),
                    label="AWSS3Bucket",
                ),
            ),
        ),
        AnalysisStatement(
            match="""
            MATCH (acl:AWSS3Acl)-[:APPLIES_TO]->(bucket:AWSS3Bucket)
            WHERE acl.uri IN ['http://acs.amazonaws.com/groups/global/AllUsers', 'http://acs.amazonaws.com/groups/global/AuthenticatedUsers']
            AND acl.permission = 'FULL_CONTROL'
            """,
            effects=(
                SetProperty("bucket", "anonymous_access", True, label="AWSS3Bucket"),
                AddValuesToSet(
                    "bucket",
                    "anonymous_actions",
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
        ),
        # The ontology public flag follows the combined policy and ACL result.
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
