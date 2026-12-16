from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any
from typing import Iterable
from typing import Mapping
from typing import Sequence
from typing import TypeVar

import neo4j

from cartography.client.core.tx import read_list_of_dicts_tx
from cartography.client.core.tx import read_list_of_values_tx
from cartography.client.core.tx import run_write_query
from cartography.helpers import batch
from cartography.intel.supply_chain import SOURCE_LABELS_READ_VERSION

# Docker's canonical empty layer: the diff_id of an empty tar, which builders
# write for instructions such as WORKDIR that change no files.
EMPTY_LAYER_DIFF_ID = (
    "sha256:5f70bf18a086007016e948b04aed3b82103a36bea41755b6cddfaf10ace3c6ef"
)
_IDENTIFIER = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_NEXT_PAIR_BATCH_SIZE = 10_000
_T = TypeVar("_T", bound=Mapping[str, Any])


@dataclass(frozen=True)
class ContainerImageLayerGraphShape:
    """Describe the graph closure owned by a provider's layer enrichment."""

    image_label: str
    layer_label: str
    scope_label: str
    scope_properties: tuple[str, ...]
    image_scoped: bool = True
    layer_scoped: bool = True
    image_layer_rel_types: tuple[str, ...] = ("HAS_LAYER", "HEAD", "TAIL")
    stable_image_rel_types: tuple[str, ...] = ("BUILT_FROM",)
    stable_image_rels_are_matchlinks: bool = False
    has_next: bool = False
    # Set when cleanup deletes layers only once nothing links to them. Nothing
    # then reads the lastupdated of layer nodes, image-layer relationships or NEXT
    # edges, so the refresh leaves them alone.
    closure_cleaned_by_reachability: bool = False
    image_digest_property: str = "digest"
    image_layer_ids_property: str = "layer_diff_ids"
    layer_id_property: str = "diff_id"

    def __post_init__(self) -> None:
        identifiers = (
            self.image_label,
            self.layer_label,
            self.scope_label,
            self.image_digest_property,
            self.image_layer_ids_property,
            self.layer_id_property,
            *self.scope_properties,
            *self.image_layer_rel_types,
            *self.stable_image_rel_types,
        )
        invalid = [value for value in identifiers if not _IDENTIFIER.fullmatch(value)]
        if invalid:
            raise ValueError(f"Invalid Cypher identifier(s): {', '.join(invalid)}")


def _scope_parameters(
    shape: ContainerImageLayerGraphShape,
    scope_values: Mapping[str, Any],
) -> tuple[str, dict[str, Any]]:
    missing = set(shape.scope_properties) - scope_values.keys()
    extra = scope_values.keys() - set(shape.scope_properties)
    if missing or extra:
        raise ValueError(
            "Scope values do not match graph shape: "
            f"missing={sorted(missing)}, extra={sorted(extra)}",
        )

    parameters: dict[str, Any] = {}
    entries = []
    for property_name in shape.scope_properties:
        parameter_name = f"scope_{property_name}"
        entries.append(f"{property_name}: ${parameter_name}")
        parameters[parameter_name] = scope_values[property_name]
    return ", ".join(entries), parameters


def build_next_layer_rows(
    layers: Iterable[Mapping[str, Any]],
) -> list[dict[str, Any]]:
    """Return one NEXT row per (layer, next layer) pair.

    A shared base layer is followed by a different layer in every image built on
    it, so its next_diff_ids list grows with the registry. Sent as one row, that
    list makes Neo4j size a single allocation for the whole fan-out, which on a
    registry with millions of layers exceeds the transaction memory limit.
    """
    return [
        {"diff_id": layer["diff_id"], "next_diff_ids": [next_diff_id]}
        for layer in layers
        for next_diff_id in layer.get("next_diff_ids") or []
    ]


def get_complete_layer_digests(
    neo4j_session: neo4j.Session,
    shape: ContainerImageLayerGraphShape,
    digests: Iterable[str] | None,
    scope_values: Mapping[str, Any],
    *,
    batch_size: int = 500,
    min_label_provenance_version: int | None = None,
) -> set[str]:
    """
    Return digests whose layer closure is complete for the current scope. With
    min_label_provenance_version, an image whose config labels were read at an older
    version counts as incomplete so its config is read once more. The predicate
    mirrors supply_chain.label_provenance_is_current.
    """

    if batch_size <= 0:
        raise ValueError("batch_size must be greater than zero")
    unique_digests = sorted(set(digests)) if digests is not None else None
    if unique_digests == []:
        return set()

    scope_match, parameters = _scope_parameters(shape, scope_values)
    image_scope_predicate = ""
    if shape.image_scoped:
        image_scope_predicate = f"""
        AND EXISTS {{
            MATCH (scope:{shape.scope_label} {{{scope_match}}})-[:RESOURCE]->(img)
        }}
        """

    layer_scope_predicate = ""
    if shape.layer_scoped:
        layer_scope_predicate = f"""
        AND (
            size(img.{shape.image_layer_ids_property}) = 0
            OR all(layer_id IN img.{shape.image_layer_ids_property} WHERE EXISTS {{
                MATCH (scope:{shape.scope_label} {{{scope_match}}})-[:RESOURCE]->
                      (layer:{shape.layer_label} {{{shape.layer_id_property}: layer_id}})
            }})
        )
        """

    relationship_predicates: list[str] = []
    layer_ids = f"img.{shape.image_layer_ids_property}"
    layer_match = f"(layer:{shape.layer_label} {{{shape.layer_id_property}: layer_id}})"
    if "HAS_LAYER" in shape.image_layer_rel_types:
        relationship_predicates.append(
            f"""
            AND (
                size({layer_ids}) = 0
                OR all(layer_id IN {layer_ids} WHERE EXISTS {{
                    MATCH (img)-[:HAS_LAYER]->{layer_match}
                }})
            )
            """,
        )
    if "HEAD" in shape.image_layer_rel_types:
        relationship_predicates.append(
            f"""
            AND (
                size({layer_ids}) = 0
                OR EXISTS {{
                    MATCH (img)-[:HEAD]->
                          (:{shape.layer_label} {{
                              {shape.layer_id_property}: {layer_ids}[0]
                          }})
                }}
            )
            """,
        )
    if "TAIL" in shape.image_layer_rel_types:
        relationship_predicates.append(
            f"""
            AND (
                size({layer_ids}) = 0
                OR EXISTS {{
                    MATCH (img)-[:TAIL]->
                          (:{shape.layer_label} {{
                              {shape.layer_id_property}: {layer_ids}[
                                  size({layer_ids}) - 1
                              ]
                          }})
                }}
            )
            """,
        )
    relationship_predicate = "\n".join(relationship_predicates)

    label_provenance_predicate = ""
    if min_label_provenance_version is not None:
        label_provenance_predicate = (
            "AND (coalesce(img.label_provenance_version, 0) "
            ">= $min_label_provenance_version "
            "OR img.source_path_uri IS NOT NULL "
            "OR (img.source_uri IS NULL "
            "AND coalesce(img.label_provenance_version, 0) "
            ">= $source_labels_read_version))"
        )
        parameters["source_labels_read_version"] = SOURCE_LABELS_READ_VERSION
        parameters["min_label_provenance_version"] = min_label_provenance_version
    predicates = f"""
      AND img.{shape.image_layer_ids_property} IS NOT NULL
      {label_provenance_predicate}
      {image_scope_predicate}
      {layer_scope_predicate}
      {relationship_predicate}
    """
    if unique_digests is None:
        values = neo4j_session.execute_read(
            read_list_of_values_tx,
            f"""
            MATCH (img:{shape.image_label})
            WHERE true {predicates}
            RETURN img.{shape.image_digest_property}
            """,
            **parameters,
        )
        scope_digests = {str(value) for value in values if value}
        if not shape.has_next:
            return scope_digests
        # A scope can hold far more images than one batch, so their layer lists
        # are read and their NEXT pairs checked one batch at a time below.
        unique_digests = sorted(scope_digests)

    query = f"""
    MATCH (img:{shape.image_label})
    WHERE img.{shape.image_digest_property} IN $digests {predicates}
    RETURN img.{shape.image_digest_property} AS digest,
           img.{shape.image_layer_ids_property} AS layer_ids
    """
    # Large IN lists can exhaust Neo4j's heap even when no layers are cached.
    complete_digests: set[str] = set()
    for digest_batch in batch(unique_digests, size=batch_size):
        rows = neo4j_session.execute_read(
            read_list_of_dicts_tx,
            query,
            digests=digest_batch,
            **parameters,
        )
        complete_digests.update(
            _digests_with_complete_next(neo4j_session, shape, rows),
        )
    return complete_digests


def _digests_with_complete_next(
    neo4j_session: neo4j.Session,
    shape: ContainerImageLayerGraphShape,
    rows: Sequence[Mapping[str, Any]],
) -> set[str]:
    rows = [row for row in rows if row["digest"]]
    if not shape.has_next:
        return {str(row["digest"]) for row in rows}

    pairs_by_digest = {
        str(row["digest"]): set(zip(row["layer_ids"], row["layer_ids"][1:]))
        for row in rows
    }
    present_pairs = _present_next_pairs(
        neo4j_session,
        shape,
        set().union(*pairs_by_digest.values()),
    )
    return {
        digest for digest, pairs in pairs_by_digest.items() if pairs <= present_pairs
    }


def _present_next_pairs(
    neo4j_session: neo4j.Session,
    shape: ContainerImageLayerGraphShape,
    pairs: set[tuple[str, str]],
) -> set[tuple[str, str]]:
    # Shared layers such as Docker's empty layer can have hundreds of thousands
    # of NEXT edges, and the empty layer can follow itself. Matching a pair out
    # of one endpoint walks all of them, which takes minutes per 500-image batch.
    # Binding both endpoints first lets Neo4j check each pair from the side with
    # fewer edges, and each distinct pair is checked once for all images sharing it.
    query = f"""
    UNWIND $pairs AS pair
    MATCH (left:{shape.layer_label} {{{shape.layer_id_property}: pair[0]}})
    MATCH (right:{shape.layer_label} {{{shape.layer_id_property}: pair[1]}})
    WITH pair, left, right
    WHERE EXISTS {{ (left)-[:NEXT]->(right) }}
    RETURN pair[0] AS left_id, pair[1] AS right_id
    """
    present: set[tuple[str, str]] = set()
    for pair_batch in batch(sorted(pairs), size=_NEXT_PAIR_BATCH_SIZE):
        rows = neo4j_session.execute_read(
            read_list_of_dicts_tx,
            query,
            pairs=[list(pair) for pair in pair_batch],
        )
        present.update((row["left_id"], row["right_id"]) for row in rows)
    return present


def partition_layer_fetches(
    candidates: Sequence[_T],
    complete_digests: set[str],
    *,
    digest_key: str = "digest",
) -> tuple[list[_T], list[_T]]:
    """Partition mapping-shaped candidates into fetch and refresh lists."""

    to_fetch: list[_T] = []
    to_refresh: list[_T] = []
    for candidate in candidates:
        digest = candidate.get(digest_key)
        if digest and str(digest) in complete_digests:
            to_refresh.append(candidate)
        else:
            to_fetch.append(candidate)
    return to_fetch, to_refresh


def refresh_layer_closures(
    neo4j_session: neo4j.Session,
    shape: ContainerImageLayerGraphShape,
    digests: Iterable[str],
    scope_values: Mapping[str, Any],
    update_tag: int,
    *,
    batch_size: int = 500,
) -> None:
    """Refresh an unchanged image and its existing layer closure before cleanup."""

    if batch_size <= 0:
        raise ValueError("batch_size must be greater than zero")
    unique_digests = sorted(set(digests))
    if not unique_digests:
        return
    for digest_batch in batch(unique_digests, size=batch_size):
        _refresh_layer_closure_batch(
            neo4j_session,
            shape,
            digest_batch,
            scope_values,
            update_tag,
        )


def _refresh_layer_closure_batch(
    neo4j_session: neo4j.Session,
    shape: ContainerImageLayerGraphShape,
    digests: Sequence[str],
    scope_values: Mapping[str, Any],
    update_tag: int,
) -> None:
    scope_match, scope_parameters = _scope_parameters(shape, scope_values)
    parameters = {
        "digests": list(digests),
        "update_tag": update_tag,
        **scope_parameters,
    }

    # An unchanged image is never reloaded, so the ontology source fields are copied
    # here; otherwise images cached before those fields existed would never get them.
    ontology_source = """,
            img._ont_source_uri = img.source_uri,
            img._ont_source_revision = img.source_revision"""
    if shape.image_scoped:
        image_query = f"""
        MATCH (scope:{shape.scope_label} {{{scope_match}}})
              -[resource:RESOURCE]->(img:{shape.image_label})
        WHERE img.{shape.image_digest_property} IN $digests
        SET img.lastupdated = $update_tag,
            resource.lastupdated = $update_tag{ontology_source}
        """
    else:
        image_query = f"""
        MATCH (img:{shape.image_label})
        WHERE img.{shape.image_digest_property} IN $digests
        SET img.lastupdated = $update_tag{ontology_source}
        """
    run_write_query(neo4j_session, image_query, **parameters)

    if not shape.closure_cleaned_by_reachability:
        layer_query = f"""
        MATCH (img:{shape.image_label})
        WHERE img.{shape.image_digest_property} IN $digests
        UNWIND coalesce(img.{shape.image_layer_ids_property}, []) AS layer_id
        WITH DISTINCT layer_id
        MATCH (layer:{shape.layer_label} {{{shape.layer_id_property}: layer_id}})
        SET layer.lastupdated = $update_tag
        """
        run_write_query(neo4j_session, layer_query, **parameters)

    if shape.layer_scoped:
        # Images in a batch share base layers, so each layer is refreshed once.
        layer_scope_query = f"""
        MATCH (img:{shape.image_label})
        WHERE img.{shape.image_digest_property} IN $digests
        UNWIND coalesce(img.{shape.image_layer_ids_property}, []) AS layer_id
        WITH DISTINCT layer_id
        MATCH (scope:{shape.scope_label} {{{scope_match}}})
              -[resource:RESOURCE]->
              (layer:{shape.layer_label} {{{shape.layer_id_property}: layer_id}})
        SET resource.lastupdated = $update_tag
        """
        run_write_query(neo4j_session, layer_scope_query, **parameters)

    if shape.image_layer_rel_types and not shape.closure_cleaned_by_reachability:
        image_layer_query = f"""
        MATCH (img:{shape.image_label})-[relationship]->
              (layer:{shape.layer_label})
        WHERE img.{shape.image_digest_property} IN $digests
          AND type(relationship) IN $relationship_types
          AND layer.{shape.layer_id_property}
              IN coalesce(img.{shape.image_layer_ids_property}, [])
        SET relationship.lastupdated = $update_tag
        """
        run_write_query(
            neo4j_session,
            image_layer_query,
            relationship_types=list(shape.image_layer_rel_types),
            **parameters,
        )

    if shape.stable_image_rel_types:
        matchlink_predicate = ""
        if shape.stable_image_rels_are_matchlinks:
            if len(shape.scope_properties) != 1:
                raise ValueError(
                    "MatchLink relationship refresh requires a single-property scope",
                )
            scope_parameter = f"scope_{shape.scope_properties[0]}"
            matchlink_predicate = f"""
              AND relationship._sub_resource_label = '{shape.scope_label}'
              AND relationship._sub_resource_id = ${scope_parameter}
            """
        stable_image_rel_query = f"""
        MATCH (img:{shape.image_label})-[relationship]->()
        WHERE img.{shape.image_digest_property} IN $digests
          AND type(relationship) IN $relationship_types
          {matchlink_predicate}
        SET relationship.lastupdated = $update_tag
        """
        run_write_query(
            neo4j_session,
            stable_image_rel_query,
            relationship_types=list(shape.stable_image_rel_types),
            **parameters,
        )

    if shape.has_next and not shape.closure_cleaned_by_reachability:
        # Bind both layers before matching NEXT, as in _present_next_pairs. The
        # subquery keeps the planner from expanding NEXT out of one endpoint.
        next_query = f"""
        MATCH (img:{shape.image_label})
        WHERE img.{shape.image_digest_property} IN $digests
        WITH coalesce(img.{shape.image_layer_ids_property}, []) AS layer_ids
        UNWIND CASE
            WHEN size(layer_ids) > 1 THEN range(0, size(layer_ids) - 2)
            ELSE []
        END AS index
        WITH DISTINCT layer_ids[index] AS left_id, layer_ids[index + 1] AS right_id
        MATCH (left:{shape.layer_label} {{{shape.layer_id_property}: left_id}})
        MATCH (right:{shape.layer_label} {{{shape.layer_id_property}: right_id}})
        CALL (left, right) {{
            MATCH (left)-[relationship:NEXT]->(right)
            SET relationship.lastupdated = $update_tag
        }}
        """
        run_write_query(neo4j_session, next_query, **parameters)
