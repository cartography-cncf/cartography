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

Cartography stores only allowlisted fields. It doesn't store raw API responses,
connection or destination configuration payloads, credential material, or
replicated records. It doesn't enumerate team or direct connection grants, so the
graph isn't a complete effective-access calculation. See the [schema](schema.md)
for the fields and relationships the module stores.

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
