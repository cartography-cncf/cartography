from cartography.graph.analysis import AnalysisJob
from cartography.graph.analysis import AnalysisStatement
from cartography.graph.analysis import ScopeById
from cartography.graph.analysis import SetProperties
from cartography.graph.analysis import Var

VERCEL_USER_MEMBERSHIP_FACTS = AnalysisJob(
    name="VercelUser membership facts",
    short_name="vercel_user_membership_facts",
    scope=ScopeById("VercelUser", "USER_ID", scope_on="user"),
    statements=(
        AnalysisStatement(
            match="""
                MATCH (user:VercelUser)
                WITH user, head(COLLECT {
                    MATCH (user)-[member:MEMBER_OF]->(tenant:VercelTeam)
                    RETURN member ORDER BY tenant.id LIMIT 1
                }) AS member
            """,
            effects=(
                SetProperties(
                    "user",
                    {
                        "role": Var("member.role"),
                        "created_at": Var("member.created_at"),
                        "joined_from": Var("member.joined_from"),
                        "confirmed": Var("member.confirmed"),
                        "_ont_active": Var("member.confirmed"),
                    },
                    label="VercelUser",
                ),
            ),
        ),
    ),
)
