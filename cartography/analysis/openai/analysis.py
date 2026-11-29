from cartography.graph.analysis import AnalysisJob
from cartography.graph.analysis import AnalysisStatement
from cartography.graph.analysis import ScopeById
from cartography.graph.analysis import SetProperties
from cartography.graph.analysis import Var

# A user can belong to several OpenAI organizations, and each organization's RESOURCE
# relationship holds its own role and join time. The OpenAIUser node holds the combination:
# the highest-privilege role and the earliest join time. The job runs in each organization's
# user sync between load and cleanup, and only reaches that organization's users, so users of
# organizations that have not synced since an upgrade keep their values. The sync refreshes the
# organization node, so a membership of this organization that the sync did not write is one
# the cleanup is about to delete, and it no longer counts. The generated cleanup clears the
# values before the statement sets them, so two organizations syncing at once cannot erase
# each other's values.
OPENAI_ORGANIZATION_USER_FACTS = AnalysisJob(
    name="OpenAI user organization facts for one organization",
    short_name="openai_organization_user_facts",
    scope=ScopeById("OpenAIOrganization", "ORG_ID", scope_on="org"),
    statements=(
        AnalysisStatement(
            match="""
            MATCH (org:OpenAIOrganization)-[:RESOURCE]->(user:OpenAIUser)
            MATCH (member_of:OpenAIOrganization)-[membership:RESOURCE]->(user)
            WHERE member_of <> org OR membership.lastupdated = org.lastupdated
            WITH user, membership, member_of
            ORDER BY CASE membership.role
                WHEN 'owner' THEN 0
                WHEN 'reader' THEN 1
                ELSE 2
            END, member_of.id
            WITH user,
                head(collect(membership.role)) AS role,
                min(membership.added_at) AS added_at
            """,
            effects=(
                SetProperties(
                    "user",
                    {"role": Var("role"), "added_at": Var("added_at")},
                    label="OpenAIUser",
                ),
            ),
        ),
    ),
)
