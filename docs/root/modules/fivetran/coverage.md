# Fivetran coverage and permissions

The module reads governance metadata from the Fivetran REST API. It doesn't
modify Fivetran or read replicated data.

## API coverage

All operations are `GET` requests to `https://api.fivetran.com`.

| Data | API endpoint | Required visibility |
| --- | --- | --- |
| Account identity and name | [`/v1/account/info`](https://fivetran.com/docs/rest-api/api-reference/account/get-account-info) | Account of the authenticating key |
| Users and their account role assignments | [`/v1/users`](https://fivetran.com/docs/developer-resources/rest-api/api-reference/users/list-all-users) | All account users |
| Role catalog | [`/v1/roles`](https://fivetran.com/docs/rest-api/api-reference/roles/list-all-roles) | All account roles |
| Groups | [`/v1/groups`](https://fivetran.com/docs/developer-resources/rest-api/api-reference/groups/list-all-groups) | All account groups |
| User memberships and roles in each group | [`/v1/groups/{groupId}/users`](https://fivetran.com/docs/developer-resources/rest-api/api-reference/groups/list-all-users-in-group) | All group user memberships |
| Destinations | [`/v1/destinations`](https://fivetran.com/docs/rest-api/api-reference/destinations/list-destinations) | All account destinations |
| Connections in each group | [`/v1/groups/{groupId}/connections`](https://fivetran.com/docs/developer-resources/rest-api/api-reference/groups/list-all-connections-in-group) | All connections across groups |

### Optional inventory

| Data | API endpoint |
| --- | --- |
| Teams | [`/v1/teams`](https://fivetran.com/docs/rest-api/api-reference/teams) |
| Team membership and explicit team grants | [`/v1/teams/{teamId}/users`, `/groups`, and `/connections`](https://fivetran.com/docs/rest-api/api-reference/teams) |
| Direct user connection grants | [`/v1/users/{userId}/connections`](https://fivetran.com/docs/rest-api/api-reference/users/get-user-memberships-in-connections) |
| Destination-level log forwarding | [`/v1/external-logging`](https://fivetran.com/docs/rest-api/api-reference/log-service-management/list-log-services) |
| Account-level log forwarding | [`/v1/external-logging/account`](https://fivetran.com/docs/rest-api/api-reference/log-service-management) |

Cartography uses the user and team membership resources, not effective-access
lists. Grants from those resources stay separate in the graph. `CONNECTED_BY`
identifies an actor, not a grant. Cartography doesn't expand team, group, or
account roles into effective user permissions. Cartography skips an assignment
whose user, group, or connection is missing from the base inventory.

For external logging, Cartography stores only the service ID, provider type,
enabled flag, and scope links. Fivetran's
[Terraform provider](https://github.com/fivetran/terraform-provider-fivetran/blob/cf03c92406930c60232012485151bcfe83c2efee/fivetran/framework/resources/external_logging_v2_api.go)
identifies a destination log service by its group ID. Cartography only links a
listed service to a group with that ID in the same account. The account endpoint
can include configuration in its response; Cartography discards it, doesn't call
destination log-service detail endpoints, and never reads log events. It doesn't
persist raw responses, configs, credentials, or replicated records. See the
[schema](schema.md) for the stored fields and relationships.

## Permissions and plan limitations

Fivetran documents that [the REST API is available on all plans, including
trials](https://fivetran.com/docs/developer-resources/rest-api/getting-started).
[Custom roles and some standard roles](https://fivetran.com/docs/getting-started/fivetran-dashboard/account-settings/role-based-access-control)
are limited to Enterprise and Business Critical. Fivetran lists access to account
users, roles, destinations, and connections for the Account Administrator role.
The provider's role descriptions aren't an endpoint-by-endpoint minimum-grant
matrix. Don't assume a role such as Account Reviewer can read all of the
required endpoints. Confirm full visibility before running the sync.

For [existing system keys](https://fivetran.com/docs/developer-resources/rest-api/getting-started/authentication/system-keys),
Fivetran documents `READ` access levels and the `USER`, `ROLES`, `DESTINATION`
(including groups), and `CONNECTOR` resource types. It also documents that
permissions can filter successful list responses. Don't use a key with partial
visibility: the module can't distinguish filtered results from revoked
memberships or deleted resources.

## Sync and cleanup

Cartography first verifies that the API key belongs to the configured account.
It completes all required reads, including all pages, before writing to the graph. A failed or invalid read stops the sync without writing or running
cleanup.

Cartography lists destinations once for the account and matches each one to its
group by group ID. A group without a destination gets no `FivetranDestination`
node. A user without an account role gets a null `role` and no `HAS_ROLE`
relationship. If a group lists a member that the account user listing doesn't
return, for example because the user changed between the two reads, Cartography
logs a warning and skips that membership.

The sync fails closed if it exceeds 1,000 groups, 10,000 pages per listing, or
100,000 staged list records across the account.

After a successful sync, Cartography removes stale nodes and relationships for
the configured account only. This lets the graph reflect membership and role
revocations without affecting other synced accounts.

The optional inventories are independent: teams (including memberships and both
team grant types), direct connection grants, destination log forwarding, and
account log forwarding. The corresponding `*_collected` properties on
`FivetranAccount` report whether each inventory was collected in the latest sync.
Only a complete inventory can remove stale records in its scope. A denied,
unavailable, malformed, or incomplete response preserves prior records at
their old update tags. Base inventory cleanup always runs, so removing a
user, group, or connection also removes any optional relationship to it.

Cartography treats an empty list as authoritative only when it can verify
visibility. An account-level logging `404` does not confirm that forwarding
is disabled or absent.

Team and direct-grant collection are each limited to 1,000 principals to bound
API fan-out. The shared snapshot record and pagination limits also apply to
optional lists.
