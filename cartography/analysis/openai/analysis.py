from cartography.graph.analysis import AnalysisJob
from cartography.graph.analysis import AnalysisStatement
from cartography.graph.analysis import ScopeById
from cartography.graph.analysis import SetProperties
from cartography.graph.analysis import Var

OPENAI_USER_MEMBERSHIP_FACTS = AnalysisJob(
    name="OpenAIUser membership facts",
    short_name="openai_user_membership_facts",
    scope=ScopeById("OpenAIUser", "USER_ID", scope_on="user"),
    statements=(
        AnalysisStatement(
            match="""
                MATCH (user:OpenAIUser)
                WITH user, head(COLLECT {
                    MATCH (tenant:OpenAIOrganization)-[member:RESOURCE]->(user)
                    WHERE member.role IS NOT NULL OR member.added_at IS NOT NULL
                    RETURN member ORDER BY tenant.id LIMIT 1
                }) AS member
            """,
            effects=(
                SetProperties(
                    "user",
                    {
                        "role": Var("member.role"),
                        "added_at": Var("member.added_at"),
                    },
                    label="OpenAIUser",
                ),
            ),
        ),
    ),
)
