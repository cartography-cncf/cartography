# Kubernetes

The Kubernetes module ingests cluster inventory, GPU capacity and requests,
persistent storage, workloads, networking resources, secrets metadata, and RBAC
identities and permissions. It also connects Kubernetes resources to cloud
infrastructure, container images, and shared ontology labels so that workload and
identity paths can be queried across providers.

PersistentVolumes managed by the AWS EBS or Azure Disk CSI drivers connect to
already-ingested cloud disks with `BACKED_BY` relationships.

Container `MOUNTS` relationships identify the PersistentVolumeClaims used by
individual containers. Each container's `persistent_volume_claim_mounts`
property preserves the claim identifier, mount path, effective read-only
setting, and other per-mount Kubernetes configuration as a JSON-encoded list. A
mount is read-only when either its `volumeMounts[].readOnly` or the pod volume's
`persistentVolumeClaim.readOnly` is set. The
`persistent_volume_claim_read_write_ids` property provides a queryable list of
claims that have at least one read-write mount.

For raw block volumes, container `USES_BLOCK_DEVICE` relationships and the
`persistent_volume_claim_devices` property preserve the claim identifier and
device path. Pod `REFERENCES` relationships identify claims declared by pod
volumes, including claims that no container mounts.

Every container that a pod spec declares is a `KubernetesContainer` node, and
`container_type` records where it is declared: `app` (`spec.containers`), `init`
(`spec.initContainers`), `sidecar` (an init container with
`restartPolicy: Always`), or `ephemeral` (`spec.ephemeralContainers`). Container
storage relationships cover all four types. An init container that has finished
stays in the graph with `status_state` set to `terminated`, so filter on
`container_type` or `status_state` to count only running application containers.

Ingress relationships describe configuration, not the request path.
`KubernetesIngress -[:TARGETS]-> KubernetesService` records the backends named in
the routing rules, and `KubernetesIngress -[:USES_LOAD_BALANCER]-> LoadBalancer`
records the load balancer the controller provisioned for the ingress, read from its
status. A hostname in an ingress rule is linked to matching DNS records with
`KubernetesIngress -[:MATCHES_HOSTNAME]-> DNSRecord`, which doesn't imply that the
record resolves to that ingress's load balancer. The runtime path for AWS follows
`DNSRecord -[:DNS_POINTS_TO]-> AWSLoadBalancerV2 -[:ELBV2_TARGET_GROUP]->
AWSELBV2TargetGroup -[:TARGETS]-> KubernetesService -[:TARGETS]-> KubernetesPod`.

Use the configuration guide to grant read-only access and connect one or more
clusters. The schema reference is generated from the model definitions and is
included automatically in the built documentation. The query guide contains
operational examples for inspecting the resulting graph.

## Optional permission behavior

When Gateway API CRDs are absent, Cartography treats Gateway API inventory as
empty and cleans stale `KubernetesGateway` and `KubernetesHTTPRoute` nodes. If
the CRDs exist but the identity cannot list them, Cartography skips ingestion
and cleanup, preserving existing nodes. Ingested gateways and HTTP routes form
the `Gateway -[:ROUTES]-> HTTPRoute -[:TARGETS]-> Service` traffic path.

When the AWS Load Balancer Controller CRDs are absent, Cartography treats
TargetGroupBindings as empty and cleans stale target group edges. If the CRDs
exist but the identity cannot list them, Cartography skips ingestion and
cleanup, preserving existing edges. Each binding that sets
`spec.targetGroupARN` and `spec.serviceRef.name` adds an
`AWSELBV2TargetGroup -[:TARGETS]-> Service` edge. Bindings that only set
`spec.targetGroupName` are skipped, because a target group name is unique only
within one account and region. When the load balancer is exposed to the
internet (`exposed_internet` set by the AWS asset exposure analysis, or an
internet-facing NLB), the Service, its pods, and their containers are marked as
exposed even when no Ingress or Service status points to that load balancer.

If the identity cannot list network policies, Cartography skips both ingestion
and cleanup and preserves existing `KubernetesNetworkPolicy` nodes. Ingested
policies use `APPLIES_TO` edges to identify selected pods.

Until v1.0.0, if the identity cannot list persistent volumes, persistent volume
claims, or storage classes, Cartography skips persistent storage ingestion and
cleanup and preserves existing storage nodes. Pods continue to load. On a first
sync, pods have no `REFERENCES` relationships and containers have no `MOUNTS` or
`USES_BLOCK_DEVICE` relationships. After an earlier successful storage sync,
pods and containers can link to the preserved storage snapshot, which may be
stale until permissions are restored.

If the identity cannot list secrets, Cartography skips secret ingestion and
cleanup and preserves existing `KubernetesSecret` nodes. Cartography stores
only secret metadata, never secret content.

For EKS, Cartography reads `mapRoles`, `mapUsers`, and `mapAccounts` from the
legacy `aws-auth` ConfigMap when permitted. Account mappings connect every
already-synced IAM principal from the listed AWS account to a `KubernetesUser`
named for the principal ARN. Without the ConfigMap, Access Entries and external
OIDC mappings still load, but stale identity cleanup removes mappings that were
previously supplied only by `aws-auth`.

```{toctree}
config
queries
schema
```
