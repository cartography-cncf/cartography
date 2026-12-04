# Cloudflare Configuration

## Authentication

Create an account API token in Cloudflare under
`Manage account > Account API tokens`. An account API token belongs to the
account, so it keeps working when the user who created it leaves or loses a
role. A user API token from `My Profile > API Tokens` also works and covers
every account its permissions include. Store the token in an environment
variable.

## Required Permissions

Start from the `Read all resources` template, or grant these read permissions.
Listing accounts needs no permission.

| Permission | Policy scope | Used for |
| --- | --- | --- |
| Account Settings: Read | Account | Members and roles |
| Account Rulesets: Read | Account | Account-level rulesets and their rules |
| Workers R2 Storage: Read | Account | R2 buckets and their custom domains |
| Workers: Metadata Read-only | Account | Worker scripts |
| Access: Read | Account | Access applications and their attached policies |
| Zone: Read | All zones | Zones |
| DNS: Read | All zones | DNS records |
| Workers Routes: Read | All zones | Worker routes |
| Zone WAF Rules: Read | All zones | Zone-level rulesets and their rules |

The token summary lists some of these under their API names: `Access: Read`
as `Access: Apps and Policies Read`, `Workers: Metadata Read-only` as
`Workers Metadata Read-Only`, and `Zone WAF Rules: Read` as `Zone WAF Read`.
The legacy `Workers Scripts: Read` permission also covers Worker scripts.

The R2 and Access stages degrade instead of failing the run. If the bucket listing is
refused, R2 is skipped with a warning and the Workers and ruleset stages still
run; buckets from earlier runs are left in place rather than deleted. If only the
per-bucket domain lookups are refused, the buckets are ingested with their
internet exposure (`public`, `public_domains`) left unresolved. If an Access
application listing fails, Access loading and cleanup are skipped for that
account with a warning; its previous Access graph remains intact and later
accounts continue syncing.

R2 buckets are listed once per jurisdiction (`default`, `eu` and `fedramp`), since
each jurisdiction is a separate namespace that a single listing does not cover. The
`eu` and `fedramp` jurisdictions are granted on request, so an account without the
grant answers `403` or `404` there and is treated as holding no bucket in it. Any
other error on a jurisdiction listing holds the R2 cleanup back for that run, so
buckets Cartography could not re-read are not deleted.

## Configure Cartography

Pass the token environment variable name with `--cloudflare-token-env-var`.

## Run Cartography

```bash
cartography \
  --selected-modules cloudflare \
  --cloudflare-token-env-var CLOUDFLARE_TOKEN
```

## Access applications and policies

The Access stage inventories applications once per account and reads the attached
policies embedded in each application response, including reusable policies.
It does not make an additional policy-list request for each application. It creates
`CloudflareAccessApplication` and `CloudflareAccessPolicy` nodes, account
`RESOURCE` relationships, and application `HAS_POLICY` relationships.

Application graph IDs are `<account_id>/<application_id>`. A policy node represents
an attachment to one application, with ID
`<account_id>/<application_id>/<policy_id>`. The original provider IDs are retained
in `application_id` on applications and `policy_id` on policies. A policy node's
`application_id` is its account-qualified parent application ID. A reusable policy
therefore has one node per application, preserving its application-specific
`precedence` rather than overwriting another application's configuration.

Policy `include`, `require`, and `exclude` are JSON strings preserving the nested
rule blocks. An omitted or null block stays null; an empty block is stored as
`[]`. Decisions (`allow`, `deny`, `non_identity`, and `bypass`) are stored without
inferring effective protection. Application types without a DNS hostname are
supported. For public `self_hosted` applications, the stage reads public
`destinations` (or legacy `domain` and `self_hosted_domains` when destinations
are absent) and stores the validated configured values in `public_domains`.
An explicit empty or private-only destinations list overrides the legacy fields.
SaaS, bookmark, infrastructure, and private destinations are not correlated to
public DNS solely because they contain a hostname.

`CloudflareZone`-`HAS_APPLICATION` links point to the most specific known zone
in the same account for each configured public hostname. A zone association
can exist even if no matching DNS record was ingested.

`CloudflareAccessApplication`-`MATCHES_HOSTNAME` links correlate configured hostnames to
existing, concrete, proxied A/AAAA/CNAME records owned by the same account.
Hostname matching is case-insensitive, normalizes IDNA and a trailing DNS dot,
and respects hostname label boundaries. Access wildcards match within a single
label: `*.example.com` matches `one.example.com`, but not `example.com` or
`two.one.example.com`. Partial and multi-label patterns are supported. Wildcard
DNS records are not expanded or matched to application patterns; their DNS
resolution and precedence rules differ from Access wildcard matching.

Read the application's `public_domains` for path restrictions and its `HAS_POLICY` nodes
for decisions. A path-restricted application may have a hostname link without
protecting the entire host. These edges do not evaluate path inheritance,
overlapping application precedence, bypass policies, origin reachability, or
Cloudflare for SaaS hostname ownership. They are configuration correlations,
not effective-access verdicts. A successful resync removes obsolete DNS and
zone edges when domains or destinations change or a record becomes DNS-only.
A failed Access fetch preserves the previous application and correlation data.

See [Access application paths](https://developers.cloudflare.com/cloudflare-one/access-controls/policies/app-paths/)
and [wildcard DNS records](https://developers.cloudflare.com/dns/manage-dns-records/reference/wildcard-dns-records/)
for the different wildcard semantics.

If any application API page fails, including HTTP 403, authentication errors,
rate limits, server errors or connection failures, Access loading and cleanup
are skipped for that account. Its previous Access graph is preserved and later
accounts continue syncing. A warning identifies the account and error type
without logging the provider response body. Check the token's Access
application/policy read permission and retry the sync after resolving the error.
A successful empty application listing removes stale Access nodes for that
account. Other accounts are cleaned independently.

API reference: [applications and embedded policies](https://developers.cloudflare.com/api/resources/zero_trust/subresources/access/subresources/applications/methods/list/).

## Real-provider validation for Access

Use a Cloudflare test account with Zero Trust Access enabled and an active zone
you control. Arrange the following test data before starting; do not change
production Access rules or DNS records to create test cases:

- Concrete proxied DNS records and a self-hosted Access application for an exact
  hostname, including a path-restricted destination.
- A wildcard Access destination, with a matching one-level subdomain and an apex
  or deeper subdomain that must not match. A DNS-only record is a negative case.
- Multiple public destinations, preferably across two zones if available, plus
  a private-only or non-public application that must not acquire public DNS links.
- Policies with known decisions and include/require/exclude blocks. A reusable
  policy on two applications exercises attachment identity and precedence.
  A bypass example must remain visibly a bypass, not an inferred protected host.

The supported `cartography --selected-modules cloudflare` command enumerates
accounts and runs the account/member/role/zone/DNS/R2/Workers/ruleset stages as
well as Access. It does not expose an account-ID selector. Grant the read scopes
from the permission table above, including **Zone: Read**, **DNS: Read**, and
**Access: Read**, restricted to the test account and its zones.
Keep the token in a local environment variable (for example `CLOUDFLARE_TOKEN`);
never paste it into chat, source files, fixtures, or evidence.

Use a fresh disposable Neo4j database, with its URI and credentials supplied
locally. Run the existing zone and DNS stages before Access, passing the
returned zones and slim proxied DNS record inventory into the Access stage. Record the exact
Cartography revision, Python and Cloudflare SDK versions, chosen account scope,
and commands. The R2 SDK compatibility issue in [PR #3425](https://github.com/cartography-cncf/cartography/pull/3425)
may affect the complete module. Verify current upstream behavior and keep
unrelated fixes separate from Access validation.

Check these results in the graph:

```cypher
MATCH (a:CloudflareAccessApplication)-[r:MATCHES_HOSTNAME]->(d:CloudflareDNSRecord)
RETURN a.public_domains, d.name, d.type, d.proxied;

MATCH (z:CloudflareZone)-[:HAS_APPLICATION]->(a:CloudflareAccessApplication)
RETURN z.name, a.public_domains;

MATCH (a:CloudflareAccessApplication)-[:HAS_POLICY]->(p:CloudflareAccessPolicy)
RETURN a.application_id, p.policy_id, p.precedence, p.decision,
       p.include, p.require, p.exclude;
```

Run a second sync to verify stable counts and updated timestamps. With the test
account owner's permission, change a test destination or proxy setting and
verify the obsolete edge disappears. Test a refused Access read with a separate
restricted token and verify prior Access nodes and edges survive. If a second
account is available, verify identical hostnames do not create cross-account links.

Before submission, retain sanitized sync logs, node/relationship counts, and
query output or screenshots showing the expected graph and negative cases.
Remove tokens, account/application/policy identifiers, private hostnames, emails,
group IDs, and other personal data, using consistent placeholders to preserve
relationships. Real provider results are still required by `CONTRIBUTING.md`;
mocked API responses and local Neo4j tests do not replace that evidence.
