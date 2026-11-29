from cartography.graph.analysis import AnalysisJob
from cartography.graph.analysis import AnalysisStatement
from cartography.graph.analysis import ScopeById
from cartography.graph.analysis import SetProperties
from cartography.graph.analysis import Var

# A user can belong to several Vercel teams, and each team's MEMBER_OF relationship holds its
# own membership details. The VercelUser node holds the combination: the role and join method
# of the user's highest-privilege membership, the earliest join time, and confirmed when any
# team reports it (max() skips nulls and ranks true above false). The job runs in each team's
# user sync between load and cleanup, and only reaches that team's users, so users of teams
# that have not synced since an upgrade keep their values. The team sync that precedes the user
# sync refreshes the team node, so a membership of this team that the sync did not write is one
# the cleanup is about to delete, and it no longer counts. The generated cleanup clears the
# values before the statement sets them, so two teams syncing at once cannot erase each other's
# values.
VERCEL_TEAM_USER_FACTS = AnalysisJob(
    name="Vercel user team facts for one team",
    short_name="vercel_team_user_facts",
    scope=ScopeById("VercelTeam", "TEAM_ID", scope_on="team"),
    statements=(
        AnalysisStatement(
            match="""
            MATCH (team:VercelTeam)-[:RESOURCE]->(user:VercelUser)
            MATCH (user)-[membership:MEMBER_OF]->(member_of:VercelTeam)
            WHERE member_of <> team OR membership.lastupdated = team.lastupdated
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
                    },
                    label="VercelUser",
                ),
            ),
        ),
    ),
)
