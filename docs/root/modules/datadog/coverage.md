# Datadog coverage and sync safety

The Datadog module covers access governance: who has access to the
organization, which roles they hold, and what those roles permit. This page
lists what the module reads, how it protects existing graph data, and what it
doesn't cover.

## Collected data

| Node or relationship | Fields |
| --- | --- |
| `DatadogOrganization` | ID, name, public ID, API base URL |
| `DatadogUser` | Scoped graph ID, opaque Datadog user ID, status, disabled, created and modified times |
| `DatadogServiceAccount` | Scoped graph ID, Datadog service account ID, name, email, status, disabled, created and modified times |
| `DatadogRole` | Scoped graph ID, Datadog role ID, name, created and modified times, user count, permission names, inherited managed roles |
| `HAS_ROLE` | Role memberships of users and service accounts |

Transforms copy an explicit list of fields, so other attributes in Datadog's
responses never reach the graph. In particular, Cartography doesn't collect:

- Personal details: a person's email address, name, handle, title, icon,
  verification state, MFA state, allowed login methods, and last sign-in.
  People are identified only by their opaque Datadog user ID, so
  `DatadogUser` nodes don't carry the `UserAccount` ontology label and aren't
  linked to canonical `User` nodes.
- Credentials: API keys, application keys, personal access tokens, and
  service access tokens, including their metadata.
- Logs or any other telemetry.

## Sync safety

Cartography reads and transforms all four required endpoints before writing
or cleaning up the organization. A denied or failed read, including a request
timeout, leaves that organization's existing nodes and relationships intact.
This is a guarantee about provider reads, not a rollback of graph writes.

- **Roles and users**: Cartography reads up to 100 items per request. If Datadog
  reports a total, it must stay consistent across pages and match the item count.
  Without a total, a short page ends the listing. Duplicate IDs, inconsistent
  totals, or exceeding the page limit cause the listing to be retried and then
  rejected if the problem persists.
- **Non-empty listings**: Cartography assumes a configured organization has at
  least one role and at least one identity. An empty roles or users response
  raises `DatadogIncompleteListError` instead of deleting all roles or identities.
  The module doesn't require any particular built-in role to exist.
- **Permissions**: Datadog documents [List permissions](https://docs.datadoghq.com/api/latest/roles/list-permissions/)
  as a single, unpaginated `data` array. Its only query option is `include_scopes`,
  which Cartography leaves at the default `false` to request role-assignable
  permissions only. Cartography uses that array to resolve permission names and
  keeps the original ID when a permission isn't listed.
- **Organization scope**: Roles, users, and service accounts use graph IDs of
  the form `<org_id>/<provider_id>` and store the original opaque ID separately
  as `provider_id`. Membership matching and cleanup stay within the organization.
- **Read-only client**: The HTTP session refuses every method except `GET`.

## Coverage gaps

The module doesn't read these Datadog access controls:

| Resource | Endpoint | Why it matters |
| --- | --- | --- |
| Teams and team memberships | `GET /api/v2/team` (`teams_read`) | Teams grant team-scoped roles and own resources. |
| SAML role mappings | `GET /api/v2/authn_mappings` (`user_access_read`) | Mappings assign roles from identity provider attributes. The resulting role memberships are still synced. |
| Organization login settings | `GET /api/v1/org/{public_id}` | SAML strict mode and default login methods. The API reference doesn't list the required permission. |
| Restriction policies | `GET /api/v2/restriction_policy/{resource_id}` | Per-resource access grants on dashboards, monitors, and other objects. There's no list endpoint, so each resource must be read separately. |

API limits:

- **Managed roles**: The API doesn't flag managed roles, and role names aren't
  unique, so `DatadogRole` doesn't record whether a role is built in.
- **Other organizations**: A user's memberships in other organizations aren't
  synced. Run Cartography with a credential from each organization.
- **Identity correlation**: Without email addresses, a Datadog user can't be
  matched to the same person in other modules. Resolve a user ID to a person
  in Datadog itself.
