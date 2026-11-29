from cartography.graph.analysis import AnalysisJob
from cartography.graph.analysis import AnalysisStatement
from cartography.graph.analysis import SetProperties
from cartography.graph.analysis import Var

VERCEL_USER_MEMBERSHIP_FACTS = AnalysisJob(
    name="VercelUser membership facts",
    short_name="vercel_user_membership_facts",
    statements=(
        AnalysisStatement(
            match="""
                MATCH (user:VercelUser)
                WITH user,
                    head(COLLECT {
                        MATCH (user)-[member:MEMBER_OF]->(tenant:VercelTeam)
                        WHERE member.role IS NOT NULL
                        RETURN member.role
                        ORDER BY CASE member.role
                            WHEN 'OWNER' THEN 0
                            WHEN 'ADMIN' THEN 1
                            WHEN 'BILLING' THEN 2
                            WHEN 'DEVELOPER' THEN 3
                            WHEN 'MEMBER' THEN 4
                            WHEN 'SECURITY' THEN 5
                            WHEN 'VIEWER' THEN 6
                            WHEN 'VIEWER_FOR_PLUS' THEN 7
                            WHEN 'CONTRIBUTOR' THEN 8
                            ELSE 9
                        END, tenant.id
                        LIMIT 1
                    }) AS role,
                    head(COLLECT {
                        MATCH (user)-[member:MEMBER_OF]->(tenant:VercelTeam)
                        WHERE member.created_at IS NOT NULL
                        RETURN member.created_at
                        ORDER BY member.created_at
                        LIMIT 1
                    }) AS created_at,
                    head(COLLECT {
                        MATCH (user)-[member:MEMBER_OF]->(tenant:VercelTeam)
                        WHERE member.joined_from IS NOT NULL
                        RETURN member.joined_from
                        ORDER BY tenant.id
                        LIMIT 1
                    }) AS joined_from,
                    head(COLLECT {
                        MATCH (user)-[member:MEMBER_OF]->(tenant:VercelTeam)
                        WHERE member.confirmed IS NOT NULL
                        RETURN member.confirmed
                        ORDER BY member.confirmed DESC
                        LIMIT 1
                    }) AS confirmed
            """,
            effects=(
                SetProperties(
                    "user",
                    {
                        "role": Var("role"),
                        "created_at": Var("created_at"),
                        "joined_from": Var("joined_from"),
                        "confirmed": Var("confirmed"),
                        "_ont_active": Var("confirmed"),
                    },
                    label="VercelUser",
                ),
            ),
        ),
    ),
)
