from cartography.graph.analysis import AnalysisJob
from cartography.graph.analysis import AnalysisStatement
from cartography.graph.analysis import SetProperties
from cartography.graph.analysis import Var

OPENAI_USER_MEMBERSHIP_FACTS = AnalysisJob(
    name="OpenAIUser membership facts",
    short_name="openai_user_membership_facts",
    statements=(
        AnalysisStatement(
            match="""
                MATCH (user:OpenAIUser)
                WITH user,
                    head(COLLECT {
                        MATCH (tenant:OpenAIOrganization)-[member:RESOURCE]->(user)
                        WHERE member.role IS NOT NULL
                        RETURN member.role
                        ORDER BY CASE member.role
                            WHEN 'owner' THEN 0
                            WHEN 'reader' THEN 1
                            ELSE 2
                        END, tenant.id
                        LIMIT 1
                    }) AS role,
                    head(COLLECT {
                        MATCH (tenant:OpenAIOrganization)-[member:RESOURCE]->(user)
                        WHERE member.added_at IS NOT NULL
                        RETURN member.added_at
                        ORDER BY member.added_at
                        LIMIT 1
                    }) AS added_at
            """,
            effects=(
                SetProperties(
                    "user",
                    {
                        "role": Var("role"),
                        "added_at": Var("added_at"),
                    },
                    label="OpenAIUser",
                ),
            ),
        ),
    ),
)
