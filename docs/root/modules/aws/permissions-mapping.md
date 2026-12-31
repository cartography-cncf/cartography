## Permissions Mapping

### How to use Permissions Mapping
An AWSPrincipal contains AWSPolicies which contain AWSPolicyStatements which grant permission to resources. Cartography can map in permission relationships between IAM Pricipals (AWSPrincipal  nodes) and the resources they have permission to.

As mapping all permissions is infeasible both to calculate and store Cartography will only map in the relationships defined in the [permission relationship file](https://github.com/cartography-cncf/cartography/blob/master/cartography/data/permission_relationships.yaml) which includes some default permission mappings including s3 read access.

You can specify your own permission mapping file using the `--permission-relationships-file` command line parameter

#### Permission Mapping File
The [permission relationship file](https://github.com/cartography-cncf/cartography/blob/master/cartography/data/permission_relationships.yaml) is a yaml file that specifies what permission relationships should be created in the graph. It consists of RPR (Resource Permission Relationship) sections that are going to map specific permissions between AWSPrincipals and resources
```yaml
- target_label: AWSS3Bucket
  permissions:
  - S3:GetObject
  relationship_name: CAN_READ
```
Each RPR consists of
- ResourceType (string) - The node Label that permissions will be built for
- Permissions (list(string)) - The list of permissions to map. If any of these permissions are present between a resource and a permission then the relationship is created.
- RelationshipName - (string) - The name of the relationship cartography will create

It can also be used to absract many different permissions into one. This example combines all of the permissions that would allow a dynamodb table to be queried.
```yaml
- target_label: AWSDynamoDBTable
  permissions:
  - dynamodb:BatchGetItem
  - dynamodb:GetItem
  - dynamodb:GetRecords
  - dynamodb:Query
  relationship_name: CAN_QUERY
```
If a principal has any of the permission it will be mapped

#### Statement evaluation

Cartography evaluates each mapped permission on its own, as AWS does for each request. The following rules apply:

- An explicit `Deny` removes only the permissions that it matches. If a `Deny` covers `dynamodb:BatchGetItem` and an `Allow` grants `dynamodb:GetItem`, Cartography still creates the `CAN_QUERY` edge.
- A statement with `NotResource` and no `Resource` applies to every resource except the ones that it lists. For example, `Deny s3:*` with `NotResource: ["arn:aws:s3:::my-bucket", "arn:aws:s3:::my-bucket/*"]` limits the principal to `my-bucket`.
- An `AWSS3Bucket` node represents a bucket and its objects, and the default S3 mappings (`S3:GetObject` and `S3:PutObject`) are actions on objects. A `NotResource` clause excludes a bucket only when it covers every object key, such as `arn:aws:s3:::my-bucket/*`.
- A `NotResource` clause that covers only some keys, such as `arn:aws:s3:::my-bucket/logs/*` or `arn:aws:s3:::my-bucket/?`, leaves the edge in place. The bare bucket ARN `arn:aws:s3:::my-bucket` also leaves the edge in place, because it names the bucket and not its objects.
- Cartography applies the same object rule to custom mappings for bucket actions, such as `s3:ListBucket`.

#### Target preconditions

An RPR may declare a `target_precondition` so the edge is only drawn when the target resource also satisfies a graph condition, in addition to the IAM permission. This is useful when a permission is only meaningful if the resource is in a particular state.

For example, a principal can only open an SSM Session Manager shell on an EC2 instance if it has `ssm:StartSession` **and** the instance is actually managed by SSM (it has an `(:AWSEC2Instance)-[:HAS_INFORMATION]->(:AWSSSMInstanceInformation)` edge). See issue #1643.

```yaml
- target_label: AWSEC2Instance
  permissions:
  - ssm:StartSession
  relationship_name: CAN_START_SESSION
  target_precondition:
    related_label: AWSSSMInstanceInformation
    relationship: HAS_INFORMATION
    direction: outgoing
```

A `target_precondition` accepts:
- `related_label` (string) - the label of the node the resource must be connected to.
- `relationship` (string) - the relationship type connecting them.
- `direction` (string) - `outgoing` (default) for `(resource)-[rel]->(related)`, or `incoming` for `(resource)<-[rel]-(related)`.

### IAM policy conditions on permission edges

IAM policy statements can carry a `Condition` block (for example, restricting access to a corporate IP range or requiring MFA). AWS evaluates conditions at request time, so Cartography cannot statically decide whether a conditional grant resolves to allow or deny. Instead, every permission edge is annotated so you can reason about conditional access yourself:

- `has_condition` (bool) - `true` when *every* matching Allow statement that grants the edge is gated by a `Condition`. Only the permissions that survive any `Deny` count toward the edge's conditions. If any matching Allow grants the access unconditionally, this is `false`.
- `condition_keys` (list of string) - the IAM condition context keys referenced by those conditions, e.g. `["aws:SourceIp", "aws:MultiFactorAuthPresent"]`.
- `conditions` (string) - the raw condition operator maps as a JSON string, for full-fidelity inspection.

Exclude conditionally-gated access from an analysis:
```cypher
MATCH (p:AWSPrincipal)-[r:CAN_READ]->(b:AWSS3Bucket)
WHERE NOT r.has_condition
RETURN p.arn, b.arn
```

Find buckets only reachable when an IP-range condition holds:
```cypher
MATCH (p:AWSPrincipal)-[r:CAN_READ]->(b:AWSS3Bucket)
WHERE r.has_condition AND 'aws:SourceIp' IN r.condition_keys
RETURN p.arn, b.arn, r.conditions
```

> Note: conditions on `Deny` statements are not yet modeled; a conditional `Deny` is currently treated as an absolute deny when computing edges.
