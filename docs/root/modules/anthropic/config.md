# Anthropic Configuration

Cartography authenticates to the Anthropic Admin API with an Admin API key or
with workload identity federation. Choose one. You can also add a Compliance
Access Key to read organization settings, such as zero data retention, or use
that key on its own.

## Option 1: Admin API key

The kind of key depends on your organization:

- **Claude Console**: Create an Admin API key in the
  [Claude Console](https://platform.claude.com/settings/admin-keys). Console
  admin keys have full Admin API access.
- **Claude Enterprise**: Create a scoped admin key with only the
  `read:members` scope. Cartography needs nothing more, and the key can't change
  anything. Enterprise organizations have no workspaces or API keys, so
  Cartography syncs the organization and its users and skips the rest.

With a Console admin key, Cartography also records the data residency,
customer-managed encryption key ID (`external_key_id`), and user profile ID
(`user_profile_id`) of each workspace that the Admin API lists. That list leaves
out the organization's default workspace and archived workspaces, so Cartography
doesn't sync them or their settings. For organizations enabled for
[Enterprise Frontier Safeguards](https://platform.claude.com/docs/en/manage-claude/enterprise-frontier-safeguards/overview),
Cartography records human review and storage settings. If Anthropic rejects
the EFS beta header on the first workspace request, Cartography retries without
the header and keeps the last recorded human review and storage settings. A
rejection on a later page stops the workspace sync before it writes any changes.

These settings alone don't establish whether a workspace uses zero data retention
(ZDR). Cartography doesn't ingest or interpret the workspace's
`inference_data_retention` field.

Store the key in an environment variable, and pass the variable's name to
Cartography:

```bash
cartography \
  --selected-modules anthropic \
  --anthropic-apikey-env-var ANTHROPIC_API_KEY
```

## Option 2: Workload identity federation

With [workload identity federation](https://platform.claude.com/docs/en/manage-claude/workload-identity-federation),
Cartography stores no Anthropic credential. It exchanges an OIDC token from the
environment that it runs in for an access token that expires on its own. For
example, the OIDC token can come from a Kubernetes service account, AWS, or
GitHub Actions.

1. In the Claude Console, go to **Settings > Workload identity** and register
   the OIDC issuer that signs Cartography's identity token.
1. Create a service account with the `admin` organization role.
1. Create a federation rule with these settings:
   - **Subject**: the subject of Cartography's identity token
   - **Audience**: `https://api.anthropic.com`
   - **Service account**: the service account from the previous step
   - **Scope**: `org:admin`. The Admin API accepts no narrower scope.
1. Run Cartography with the path to its identity token and the IDs from the
   Claude Console:

   ```bash
   cartography \
     --selected-modules anthropic \
     --anthropic-identity-token-file /var/run/secrets/anthropic.com/token \
     --anthropic-federation-rule-id fdrl_... \
     --anthropic-organization-id 00000000-0000-0000-0000-000000000000 \
     --anthropic-service-account-id svac_...
   ```

   If the federation rule covers more than one workspace, also pass
   `--anthropic-workspace-id`.

Anthropic accepts each identity token only once, so Cartography exchanges a
token again only after the token file holds a new one. Give the federation rule
a token lifetime that's longer than a sync, or read the token from a file that
your platform rotates in place, such as a projected Kubernetes service account
token.

## Optional: Compliance Access Key

A [Compliance Access Key](https://platform.claude.com/docs/en/manage-claude/compliance-api-access)
lets Cartography read each organization's
[effective settings](https://platform.claude.com/docs/en/api/compliance/organizations/settings/retrieve),
such as zero data retention, HIPAA, CMEK, Access Transparency, single sign-on
and its enforcement, the IP allowlist, session length, directory sync,
retention periods, verified domains, and identity providers. Compliance Access
Keys are available to organizations in a Claude Enterprise tenant.

Each successful settings read writes every settings property of the
organization. The API omits a setting that the organization's administrators
can't change, and Cartography sets an omitted setting to null. The API reports
verified domains and identity providers only to a key for the parent
organization, so a key for a single organization sets those properties to null.

Cartography skips an organization if its settings endpoint returns a 404, an
incomplete or mismatched response, or only settings that Cartography doesn't
know, and logs a warning. The organization
keeps the settings from its last successful read. An invalid setting entry, a
malformed organization list, a redirect, or a request failure such as a 403 or
timeout stops the compliance sync before it writes any settings. An
organization that the key no longer covers keeps its last settings.
Cartography doesn't delete organization nodes or their relationships.

1. In claude.ai, go to **Organization settings > API** and create a key with
   only the `read:compliance_org_data` scope. Don't add
   `read:compliance_user_data`: it also reads chats, files, and session
   transcripts.
1. Store the key in an environment variable, and pass the variable's name to
   Cartography:

   ```bash
   cartography \
     --selected-modules anthropic \
     --anthropic-compliance-apikey-env-var ANTHROPIC_COMPLIANCE_ACCESS_KEY
   ```

You can pass the key alone or together with an Admin API key or workload
identity federation. On its own, Cartography syncs only the organizations that
the key covers and their settings. A key for the parent organization covers
every linked organization.
