"""Group Inspector findings into finding sets that resources with the same findings share."""

import hashlib
import json
from array import array
from dataclasses import dataclass
from dataclasses import field
from datetime import datetime
from datetime import timedelta
from datetime import timezone
from typing import Any
from typing import Dict
from typing import List
from typing import Tuple

from cartography.intel.trivy.util import canonical_cve_id

_ID_LENGTH = 32
_EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)

EC2_INSTANCE = "AWS_EC2_INSTANCE"
ECR_CONTAINER_IMAGE = "AWS_ECR_CONTAINER_IMAGE"
ECR_REPOSITORY = "AWS_ECR_REPOSITORY"
LAMBDA_FUNCTION = "AWS_LAMBDA_FUNCTION"
# Resources of every other type, such as code repositories, share one kind of node.
OTHER_RESOURCE = "OTHER"
RESOURCE_KINDS = (EC2_INSTANCE, ECR_CONTAINER_IMAGE, LAMBDA_FUNCTION, OTHER_RESOURCE)

PACKAGE_VULNERABILITY = "PACKAGE_VULNERABILITY"
NETWORK_REACHABILITY = "NETWORK_REACHABILITY"
CODE_VULNERABILITY = "CODE_VULNERABILITY"


def resource_kind(resource_type: str) -> str:
    return resource_type if resource_type in RESOURCE_KINDS else OTHER_RESOURCE


def ecr_image_digest(resource: Dict[str, Any]) -> str:
    image = (resource.get("details") or {}).get("awsEcrContainerImage") or {}
    # The resource ID ends with the digest after the repository name, which can
    # itself contain slashes.
    return image.get("imageHash") or resource["id"].rsplit("/", 1)[1]


def lambda_function_arn(resource_id: str) -> str:
    """Drop the version or alias that Inspector appends to a function's ARN."""
    return ":".join(resource_id.split(":")[:7])


def _resource_properties(resource: Dict[str, Any]) -> Dict[str, Any]:
    details = resource.get("details") or {}
    kind = resource_kind(resource["type"])
    if kind == EC2_INSTANCE:
        instance = details.get("awsEc2Instance") or {}
        return {"instanceid": resource["id"], "imageid": instance.get("imageId")}
    if kind == ECR_CONTAINER_IMAGE:
        image = details.get("awsEcrContainerImage") or {}
        return {
            "imagedigest": ecr_image_digest(resource),
            "repositoryname": image.get("repositoryName"),
            "repositoryarn": resource["id"].rsplit("/", 1)[0],
        }
    if kind == LAMBDA_FUNCTION:
        function = details.get("awsLambdaFunction") or {}
        return {
            "functionarn": lambda_function_arn(resource["id"]),
            "functionname": function.get("functionName"),
        }
    return {
        "resourcetype": resource["type"],
        "ecrrepositoryarn": (
            resource["id"] if resource["type"] == ECR_REPOSITORY else None
        ),
    }


def _hash(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()[:_ID_LENGTH]


def transform_finding_content(
    finding: Dict[str, Any],
    package_ids: List[str],
) -> Dict[str, Any]:
    """Return the parts of a finding that do not depend on the affected resource."""
    adjusted = (finding.get("inspectorScoreDetails") or {}).get("adjustedCvss") or {}
    content: Dict[str, Any] = {
        "title": finding.get("title"),
        "type": finding["type"],
        "status": finding["status"],
        "severity": finding["severity"],
        "cvssscore": adjusted.get("score"),
        "cvssvector": adjusted.get("scoringVector"),
    }
    # Only a type's own keys are added, so the IDs of package contents written by
    # earlier versions stay the same.
    detail: Any = None
    if finding["type"] == PACKAGE_VULNERABILITY:
        details = finding["packageVulnerabilityDetails"]
        content.update(
            {
                "vulnerabilityid": details["vulnerabilityId"],
                "cve_id": canonical_cve_id(details["vulnerabilityId"]),
                "vendorseverity": details.get("vendorSeverity"),
                "vulnerablepackageids": sorted(package_ids),
            }
        )
        # Package details (fix version, remediation, file path) are part of the
        # finding too, so two findings that differ only there must not share a content.
        # The image layer is not: a build that installs packages writes them into a
        # layer of its own, so keeping it would give every image its own contents.
        detail = sorted(
            json.dumps(
                {k: v for k, v in p.items() if k != "sourceLayerHash"},
                sort_keys=True,
                default=str,
            )
            for p in details["vulnerablePackages"]
        )
    elif finding["type"] == NETWORK_REACHABILITY:
        # The description names the instance and its network interface, so a content
        # keeps only what instances behind the same path have in common.
        details = finding["networkReachabilityDetails"]
        ports = details["openPortRange"]
        content.update(
            {
                "protocol": details["protocol"],
                "portrangebegin": ports["begin"],
                "portrangeend": ports["end"],
                "portrange": f"{ports['begin']}-{ports['end']}",
                "networkpath": [
                    component
                    for step in (details.get("networkPath") or {}).get("steps", [])
                    if (component := step.get("componentId"))
                    and not component.startswith(("eni-", "i-"))
                ],
            }
        )
    else:
        details = finding.get("codeVulnerabilityDetails") or {}
        location = details.get("filePath") or {}
        content.update(
            {
                "description": finding.get("description"),
                "detectorname": details.get("detectorName"),
                "ruleid": details.get("ruleId"),
                "cwes": details.get("cwes"),
                "filepath": location.get("filePath"),
                "startline": location.get("startLine"),
                "endline": location.get("endLine"),
            }
        )
        detail = details
    content.update(
        {
            "fixavailable": finding.get("fixAvailable"),
            "exploitavailable": finding.get("exploitAvailable"),
            "lastknownexploitat": (finding.get("exploitabilityDetails") or {}).get(
                "lastKnownExploitAt",
            ),
            "epss_score_inspector": (finding.get("epss") or {}).get("score"),
        }
    )
    key: List[Any] = [content] if detail is None else [content, detail]
    content["id"] = _hash(json.dumps(key, sort_keys=True, default=str))
    return content


def split_finding_arn(finding: Dict[str, Any]) -> Tuple[str, str]:
    """Split a finding ARN into its prefix, which carries the partition, and its ID."""
    prefix, finding_id = finding["findingArn"].rsplit("/", 1)
    return f"{prefix}/", finding_id


# Times are held to the microsecond, so the latest of two deliveries of a finding
# is found even within one millisecond, and written in milliseconds.
def _epoch_us(value: datetime) -> int:
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return (value - _EPOCH) // timedelta(microseconds=1)


def _ms(microseconds: int) -> int:
    return round(microseconds / 1000)


@dataclass
class _ResourceFindings:
    resource_kind: str
    awsaccount: str
    properties: Dict[str, Any]
    finding_arn_prefix: str
    # Parallel columns keep a large fleet's findings compact while a region syncs.
    content_indexes: array = field(default_factory=lambda: array("I"))
    finding_ids: bytearray = field(default_factory=bytearray)
    first_observed_us: array = field(default_factory=lambda: array("q"))
    last_observed_us: array = field(default_factory=lambda: array("q"))
    updated_us: array = field(default_factory=lambda: array("q"))
    source_layer_hashes: List[str] = field(default_factory=list)


def _source_layer_hashes(finding: Dict[str, Any]) -> str:
    packages = (finding.get("packageVulnerabilityDetails") or {}).get(
        "vulnerablePackages", []
    )
    return ",".join(
        sorted({p["sourceLayerHash"] for p in packages if p.get("sourceLayerHash")})
    )


@dataclass
class ResourceFindingSets:
    """Collects one region's findings until every batch has loaded.

    A resource's set is known only after all of its findings arrive, and Inspector
    returns them spread across finding ID shards and load batches.
    """

    _content_ids: List[str] = field(default_factory=list)
    _content_indexes: Dict[str, int] = field(default_factory=dict)
    _resources: Dict[str, _ResourceFindings] = field(default_factory=dict)

    def add(self, finding: Dict[str, Any], content_id: str) -> None:
        resource = finding["resources"][0]
        arn_prefix, raw_finding_id = split_finding_arn(finding)
        collected = self._resources.get(resource["id"])
        if collected is None:
            collected = _ResourceFindings(
                resource_kind=resource_kind(resource["type"]),
                awsaccount=finding["awsAccountId"],
                properties=_resource_properties(resource),
                finding_arn_prefix=arn_prefix,
            )
            self._resources[resource["id"]] = collected
        index = self._content_indexes.get(content_id)
        if index is None:
            index = len(self._content_ids)
            self._content_ids.append(content_id)
            self._content_indexes[content_id] = index
        collected.content_indexes.append(index)
        collected.finding_ids.extend(bytes.fromhex(raw_finding_id))
        collected.first_observed_us.append(_epoch_us(finding["firstObservedAt"]))
        collected.last_observed_us.append(_epoch_us(finding["lastObservedAt"]))
        collected.updated_us.append(_epoch_us(finding["updatedAt"]))
        if collected.resource_kind == ECR_CONTAINER_IMAGE:
            collected.source_layer_hashes.append(_source_layer_hashes(finding))

    def discard_account(self, awsaccount: str) -> None:
        """Drop an account's resources after an incomplete read.

        A partial set would replace the resource's complete set from the last sync.
        """
        dropped = [i for i, f in self._resources.items() if f.awsaccount == awsaccount]
        for resource_id in dropped:
            del self._resources[resource_id]

    def build(
        self,
    ) -> Tuple[
        List[Dict[str, Any]],
        List[Dict[str, Any]],
        Dict[str, List[Dict[str, Any]]],
    ]:
        """Return the region's finding sets, their content slots, and each kind of resource's findings, and start over.

        A set lists its contents in a fixed order, repeating a content once per finding
        that reports it, and every resource on the set lists its findings in that order.
        Position k of a resource's columns is the finding in slot k of its set.
        """
        sets: Dict[str, List[str]] = {}
        resources: Dict[str, List[Dict[str, Any]]] = {
            kind: [] for kind in RESOURCE_KINDS
        }
        for resource_id, collected in self._resources.items():
            # Inspector can return a finding twice while it pages; keep its latest version.
            positions: Dict[bytes, int] = {}
            for position in range(len(collected.content_indexes)):
                raw_id = bytes(
                    collected.finding_ids[position * 16 : (position + 1) * 16]
                )
                known = positions.get(raw_id)
                if (
                    known is None
                    or collected.updated_us[position] > collected.updated_us[known]
                ):
                    positions[raw_id] = position
            occurrences = sorted(
                (
                    self._content_ids[collected.content_indexes[position]],
                    raw_id,
                    position,
                )
                for raw_id, position in positions.items()
            )
            content_ids = [content_id for content_id, _, _ in occurrences]
            set_id = _hash("\n".join(content_ids))
            sets[set_id] = content_ids
            layers = (
                {
                    "source_layer_hashes": [
                        collected.source_layer_hashes[p] for _, _, p in occurrences
                    ],
                }
                if collected.resource_kind == ECR_CONTAINER_IMAGE
                else {}
            )
            resources[collected.resource_kind].append(
                {
                    **layers,
                    "id": resource_id,
                    **collected.properties,
                    "awsaccount": collected.awsaccount,
                    "finding_set_id": set_id,
                    "finding_arn_prefix": collected.finding_arn_prefix,
                    "finding_ids": [raw_id.hex() for _, raw_id, _ in occurrences],
                    "first_observed_at_ms": [
                        _ms(collected.first_observed_us[p]) for _, _, p in occurrences
                    ],
                    "last_observed_at_ms": [
                        _ms(collected.last_observed_us[p]) for _, _, p in occurrences
                    ],
                    "updated_at_ms": [
                        _ms(collected.updated_us[p]) for _, _, p in occurrences
                    ],
                },
            )
        self._content_ids.clear()
        self._content_indexes.clear()
        self._resources.clear()
        slots: List[Dict[str, Any]] = []
        for set_id, content_ids in sets.items():
            content_slots: Dict[str, List[int]] = {}
            for slot, content_id in enumerate(content_ids):
                content_slots.setdefault(content_id, []).append(slot)
            slots.extend(
                {"setid": set_id, "contentid": content_id, "slots": content_slot_list}
                for content_id, content_slot_list in content_slots.items()
            )
        return (
            [{"id": set_id, "content_ids": ids} for set_id, ids in sets.items()],
            slots,
            resources,
        )
