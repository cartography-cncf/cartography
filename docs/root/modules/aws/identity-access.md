## AWS Identity and Access Investigations

Cartography distinguishes configured permission from observed role use. This
matters for IAM and AWS Identity Center investigations because a principal can
be permitted to assume many roles while using only a subset.

### IAM policy scope and federation

Inline policies belong to one IAM principal and are scoped through that
principal's AWS account. Managed policies are reusable objects and are not
attached to one `AWSAccount`; follow their attachment relationships to users,
groups, and roles when account context is required.

Federated principals are discovered from IAM role trust policies. Cartography
does not create a federated principal solely because it exists in an external
identity provider.

### Role trust policies

`TRUSTS_AWS_PRINCIPAL` connects an `AWSRole` to each principal that its trust
policy allows to assume it. The relationship exists only where an `Allow`
statement grants that principal an assume-role action it can call, and no
`Deny` without a `Condition` takes that action away. A `Deny` with a
`Condition` is evaluated at request time, so it does not remove the
relationship.

`STS_ASSUMEROLE_ALLOW` connects a principal to a role that trusts it only when
the principal's own policies also allow `sts:AssumeRole` on that role.
Cartography evaluates those policies, including statements that use
`NotResource`, as described in
"Statement evaluation" in [Permissions Mapping](permissions-mapping.md).

AWS evaluates the `Condition` blocks of a trust policy at request time, so
Cartography records them instead of resolving them. `has_condition` is `false`
when at least one statement grants the trust without a `Condition`. Otherwise,
`condition_keys` lists the condition keys involved and `conditions` holds the
raw `Condition` blocks as a JSON string.

`has_external_id` is always set. It is `true` only when every statement that
grants the trust requires the caller to pass an `sts:ExternalId`, the value a
third party presents to show which customer it is acting for. Conditions that
still match without one, such as `StringEqualsIfExists` or `StringNotEquals`,
do not count. Only `sts:AssumeRole` accepts an external ID, so the property is
relevant to trusts in other AWS accounts.

Find roles that an AWS account outside the sync scope can assume without an
external ID, which leaves them open to the confused deputy problem:

```cypher
MATCH (a:AWSAccount {inscope: true})-[:RESOURCE]->(role:AWSRole)
      -[trust:TRUSTS_AWS_PRINCIPAL]->(p:AWSPrincipal)<-[:RESOURCE]-(ext:AWSAccount)
WHERE coalesce(ext.inscope, false) <> true
  AND trust.has_external_id = false
RETURN role.arn, p.arn, trust.conditions
```

Find roles that trust GitHub Actions without a condition on the `sub` claim,
which identifies the repository and workflow context, such as a branch or tag ref,
an environment, or a pull request:

```cypher
MATCH (role:AWSRole)-[trust:TRUSTS_AWS_PRINCIPAL]->(idp:AWSFederatedPrincipal)
WHERE idp.arn ENDS WITH ':oidc-provider/token.actions.githubusercontent.com'
  AND NOT 'token.actions.githubusercontent.com:sub' IN trust.condition_keys
RETURN role.arn, trust.has_condition, trust.conditions
```

`STS_ASSUMEROLE_ALLOW` connects a principal to a role it can assume: the role
trusts the principal, and the principal's own policies allow `sts:AssumeRole`
on the role. A trust in an account's root principal,
`arn:aws:iam::<account>:root`, gives the relationship to every user and role in
that account whose policies allow the call, the trusting role included.

Cartography only checks policies attached directly to the principal, so a user
who gets `sts:AssumeRole` from a group does not get the relationship. Trust
`Condition` blocks and external IDs are not evaluated. A principal in another
account only gets the relationship once that account has been synced.

### CloudFormation execution permissions

`CAN_EXEC` indicates that a principal is permitted to call
`cloudformation:UpdateStack` on a stack. This can become a privilege-escalation
path when the stack specifies a `role_arn`, because CloudFormation performs the
update with that execution role.

When `role_arn` is absent, CloudFormation uses the caller's permissions.
Treating every `CAN_EXEC` relationship as privilege escalation would therefore
overstate access.

### Enable CloudTrail management event relationships

Cartography reads role assumptions and resource creations from CloudTrail event
history with the `LookupEvents` API. Event history is on by default in every
AWS account and Region, and it keeps management events for 90 days. You don't
need to create a trail, an S3 bucket, or a CloudTrail Lake event data store.

The `SecurityAudit` policy that Cartography already uses grants
`cloudtrail:LookupEvents`. To enable these relationships, run Cartography with
the lookback window, in hours:

```bash
cartography --aws-cloudtrail-management-events-lookback-hours LOOKBACK_HOURS
```

Replace `LOOKBACK_HOURS` with the number of hours of event history to read. The
maximum that CloudTrail keeps is 2160 hours (90 days).

If you don't set the lookback window, Cartography skips the CloudTrail
management events sync.

### CloudTrail role-assumption evidence

CloudTrail management events produce relationships that summarize observed
role assumptions during the configured lookback window.

Standard `AssumeRole` events connect an AWS principal to an IAM role:

```cypher
(:AWSPrincipal)-[:ASSUMED_ROLE {
  times_used,
  first_seen,
  last_seen,
  last_event_id,
  lastused
}]->(:AWSRole)
```

SAML assumptions connect an Identity Center user to the role that was used:

```cypher
(:AWSSSOUser)-[:ASSUMED_ROLE_WITH_SAML {
  times_used,
  first_seen_in_time_window,
  last_used,
  last_event_id,
  lastupdated
}]->(:AWSRole)
```

GitHub Actions web-identity assumptions use the same window-oriented property
names:

```cypher
(:GitHubRepository)-[:ASSUMED_ROLE_WITH_WEB_IDENTITY {
  times_used,
  first_seen_in_time_window,
  last_used,
  last_event_id,
  lastupdated
}]->(:AWSRole)
```

Generic web-identity providers are not currently modeled by that relationship.

`last_event_id` holds the ID of the most recent CloudTrail event in the window.
Use it to look up that event in CloudTrail.

Take care with the property names: the standard, SAML, and web-identity
relationships do not use one common timestamp vocabulary.

### CloudTrail resource creation evidence

CloudTrail management events also record which principal created a resource
during the lookback window:

```cypher
(:AWSPrincipal)-[:CREATED {
  created_at,
  event_id,
  event_name,
  session_name,
  lastupdated
}]->(:AWSEC2Instance|AWSS3Bucket|AWSLambda|AWSRDSInstance|AWSSecretsManagerSecret|AWSRole)
```

| Event | Resource |
|---|---|
| `RunInstances` | `AWSEC2Instance` |
| `CreateBucket` | `AWSS3Bucket` |
| `CreateFunction20150331` | `AWSLambda` |
| `CreateDBInstance` | `AWSRDSInstance` |
| `CreateSecret` | `AWSSecretsManagerSecret` |
| `CreateRole` | `AWSRole` |

`event_id` holds the ID of the CloudTrail event that created the resource, and
`created_at` holds its time.

When the caller is an assumed role, the relationship starts at the role and
`session_name` holds the role session name. For an IAM Identity Center
permission set role, the session name is the user name. A user name is unique
only within one identity store, so match the user through the role's
`ALLOWED_BY` relationship.

An id that is deleted and created again by another principal, such as a bucket
name, can carry more than one `CREATED` relationship. The one with the latest
`created_at` names the current creator. This query names the person who
created each bucket:

```cypher
MATCH (principal:AWSPrincipal)-[created:CREATED]->(bucket:AWSS3Bucket)
WITH bucket, principal, created ORDER BY created.created_at DESC
WITH bucket, head(collect({principal: principal, created: created})) AS latest
WITH bucket, latest.principal AS role, latest.created AS created
MATCH (role)-[:ALLOWED_BY]->(user:AWSSSOUser {user_name: created.session_name})
RETURN bucket.name, user.user_name, created.created_at
```

`ALLOWED_BY` reflects current assignments, so a creator whose assignment was
removed does not match.

Calls that failed and calls made by an AWS service, including a service-linked
role such as Auto Scaling, create no relationship. A resource is linked only
when the account being synced holds it.

The creation relationships have the following limits:

- IAM is a global service, and CloudTrail records `CreateRole` in one Region of
  the partition (`us-east-1` for commercial accounts). Include that Region in
  the sync to link roles to their creators.
- At most 10,000 events are read for each event name and Region. Cartography
  logs a warning when a query reaches that limit.
- In `us-east-1`, S3 accepts `CreateBucket` for a bucket the caller's account
  already owns, so a repeated call can replace the recorded creator.
A `CREATED` relationship stays after its event leaves the lookback window,
because the fact stays true. It is removed with the resource node.

### Identity Center assignments

`AWSIdentityCenter` owns `AWSPermissionSet` nodes. A permission set creates an
`AWSRole` in each account where it is assigned:

```cypher
(:AWSIdentityCenter)-[:HAS_PERMISSION_SET]->(:AWSPermissionSet)
(:AWSPermissionSet)-[:ASSIGNED_TO_ROLE]->(:AWSRole)
```

Users and groups receive `HAS_ROLE` summary relationships to permission sets.
These show that the permission set is available, but they do not identify the
specific account assignment. Account-specific role access is represented by
`ALLOWED_BY`:

```cypher
(:AWSSSOUser)-[:HAS_ROLE]->(:AWSPermissionSet)
(:AWSSSOGroup)-[:HAS_ROLE]->(:AWSPermissionSet)
(:AWSRole)-[:ALLOWED_BY]->(:AWSSSOUser)
(:AWSRole)-[:ALLOWED_BY]->(:AWSSSOGroup)
```

`AWSSSOUser` access includes direct assignments and assignments inherited
through `AWSSSOGroup` membership. The AWS Identity Center
`list_account_assignments_for_principal` API resolves group membership
server-side. As a result, a user can have direct `HAS_ROLE` and `ALLOWED_BY`
edges even when the underlying assignment was made only to a group. Keep the
`MEMBER_OF` and group assignment paths when the assignment source matters.

Find a user's permitted account roles and the permission sets that created
them:

```cypher
MATCH (user:AWSSSOUser {id: $user_id})<-[:ALLOWED_BY]-(role:AWSRole)
MATCH (permission_set:AWSPermissionSet)-[:ASSIGNED_TO_ROLE]->(role)
MATCH (account:AWSAccount)-[:RESOURCE]->(role)
RETURN account.id, account.name, role.arn,
       permission_set.name, permission_set.arn
ORDER BY account.name, permission_set.name
```

Show group paths that can explain inherited access:

```cypher
MATCH (user:AWSSSOUser {id: $user_id})-[:MEMBER_OF]->(group:AWSSSOGroup)
MATCH (group)-[:HAS_ROLE]->(permission_set:AWSPermissionSet)
MATCH (permission_set)-[:ASSIGNED_TO_ROLE]->(role:AWSRole)
WHERE (role)-[:ALLOWED_BY]->(user)
RETURN group.display_name, permission_set.name, role.arn
ORDER BY group.display_name, permission_set.name
```

### Permitted access versus actual use

`ALLOWED_BY` represents permitted account-role access. CloudTrail-derived
`ASSUMED_ROLE_WITH_SAML` represents actual use. Compare them to find permitted
roles that were not observed during the lookback window:

```cypher
MATCH (user:AWSSSOUser {id: $user_id})<-[:ALLOWED_BY]-(role:AWSRole)
WHERE NOT (user)-[:ASSUMED_ROLE_WITH_SAML]->(role)
MATCH (account:AWSAccount)-[:RESOURCE]->(role)
RETURN account.id, role.arn
ORDER BY account.id, role.arn
```

The absence of an observed edge is not proof that a role has never been used.
It is limited by CloudTrail availability, event coverage, and the configured
lookback window.

Summarize observed use:

```cypher
MATCH (user:AWSSSOUser)-[usage:ASSUMED_ROLE_WITH_SAML]->(role:AWSRole)
RETURN user.user_name, role.arn, usage.times_used,
       usage.first_seen_in_time_window, usage.last_used
ORDER BY usage.last_used DESC
```

### Okta and Entra federation

Federated identity paths connect external identity providers to Identity
Center users:

```cypher
(:OktaUser)-[:CAN_ASSUME_IDENTITY]->(:AWSSSOUser)
(:UserAccount)-[:CAN_ASSUME_IDENTITY]->(:AWSSSOUser)
(:EntraUser)-[:CAN_SIGN_ON_TO]->(:AWSSSOUser)
(:EntraServicePrincipal)-[:FEDERATES_TO]->(:AWSIdentityCenter)
```

For an Okta user, combine federation, permitted access, and actual use:

```cypher
MATCH (external:OktaUser)-[:CAN_ASSUME_IDENTITY]->(user:AWSSSOUser)
OPTIONAL MATCH (user)<-[:ALLOWED_BY]-(permitted:AWSRole)
OPTIONAL MATCH (user)-[usage:ASSUMED_ROLE_WITH_SAML]->(used:AWSRole)
RETURN external.login, user.user_name,
       collect(DISTINCT permitted.arn) AS permitted_roles,
       collect(DISTINCT {
         role: used.arn,
         times_used: usage.times_used,
         last_used: usage.last_used
       }) AS observed_role_use
```

For Entra, begin with `EntraUser-[:CAN_SIGN_ON_TO]->AWSSSOUser` and apply the
same permission and usage patterns.
