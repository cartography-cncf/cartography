from cartography.graph.analysis import AnalysisJob
from cartography.graph.analysis import AnalysisStatement
from cartography.graph.analysis import Param
from cartography.graph.analysis import SetProperties
from cartography.graph.analysis import Var

# A user can belong to several Vercel teams, and each team's MEMBER_OF relationship holds its
# own membership details. The VercelUser node holds the combination: the role and join method
# of the user's highest-privilege membership, the earliest join time, and confirmed when any
# team reports it (max() skips nulls and ranks true above false). Runs after the user cleanup,
# so a membership the team dropped no longer counts.
VERCEL_USER_TEAM_FACTS = AnalysisJob(
    name="Vercel user team facts",
    short_name="vercel_user_team_facts",
    statements=(
        AnalysisStatement(
            match="""
            MATCH (user:VercelUser)-[membership:MEMBER_OF]->(member_of:VercelTeam)
            WITH user, membership, member_of
            ORDER BY CASE toUpper(membership.role)
                WHEN 'OWNER' THEN 0
                WHEN 'MEMBER' THEN 1
                WHEN 'DEVELOPER' THEN 2
                WHEN 'SECURITY' THEN 3
                WHEN 'BILLING' THEN 4
                WHEN 'VIEWER' THEN 5
                WHEN 'VIEWER_FOR_PLUS' THEN 6
                WHEN 'CONTRIBUTOR' THEN 7
                ELSE 8
            END, member_of.id
            WITH user,
                head(collect(membership.role)) AS role,
                head(collect(membership.joined_from)) AS joined_from,
                min(membership.created_at) AS created_at,
                max(membership.confirmed) AS confirmed
            """,
            effects=(
                SetProperties(
                    "user",
                    {
                        "role": Var("role"),
                        "joined_from": Var("joined_from"),
                        "created_at": Var("created_at"),
                        "confirmed": Var("confirmed"),
                        "_ont_active": Var("confirmed"),
                        "team_facts_lastupdated": Param("UPDATE_TAG"),
                    },
                    label="VercelUser",
                    cleanup_stamp="team_facts_lastupdated",
                ),
            ),
        ),
    ),
)
