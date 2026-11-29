from cartography.graph.analysis import AnalysisJob
from cartography.graph.analysis import AnalysisStatement
from cartography.graph.analysis import Param
from cartography.graph.analysis import SetProperties
from cartography.graph.analysis import Var

# A user can belong to several OpenAI organizations, and each organization's RESOURCE
# relationship holds its own role and join time. The OpenAIUser node holds the combination:
# the highest-privilege role and the earliest join time. Runs after the user cleanup, so a
# membership the organization dropped no longer counts.
OPENAI_USER_ORGANIZATION_FACTS = AnalysisJob(
    name="OpenAI user organization facts",
    short_name="openai_user_organization_facts",
    statements=(
        AnalysisStatement(
            match="""
            MATCH (member_of:OpenAIOrganization)-[membership:RESOURCE]->(user:OpenAIUser)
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
                    {
                        "role": Var("role"),
                        "added_at": Var("added_at"),
                        "organization_facts_lastupdated": Param("UPDATE_TAG"),
                    },
                    label="OpenAIUser",
                    cleanup_stamp="organization_facts_lastupdated",
                ),
            ),
        ),
    ),
)
