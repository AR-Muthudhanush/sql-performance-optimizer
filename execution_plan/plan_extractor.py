"""Feature extraction from PostgreSQL EXPLAIN JSON plan trees."""

from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import Any


@dataclass(frozen=True)
class PlanFeatures:
    """Estimated features available before query execution."""

    estimated_startup_cost: float
    estimated_total_cost: float
    estimated_rows: float
    estimated_row_width: float
    plan_tree_depth: int
    sequential_scan_count: int
    index_scan_count: int
    index_only_scan_count: int
    bitmap_scan_count: int
    nested_loop_count: int
    hash_join_count: int
    merge_join_count: int
    sort_operation_count: int
    aggregate_operation_count: int
    relation_names: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        """Return scalar and collection features as a dictionary."""

        return asdict(self)


def _walk_plan(node: dict[str, Any], depth: int, state: dict[str, Any]) -> None:
    """Recursively collect node counts and maximum tree depth."""

    state["plan_tree_depth"] = max(state["plan_tree_depth"], depth)
    node_type = str(node.get("Node Type", ""))
    if node_type == "Seq Scan":
        state["sequential_scan_count"] += 1
    elif node_type == "Index Scan":
        state["index_scan_count"] += 1
    elif node_type == "Index Only Scan":
        state["index_only_scan_count"] += 1
    elif "Bitmap" in node_type:
        state["bitmap_scan_count"] += 1
    elif node_type == "Nested Loop":
        state["nested_loop_count"] += 1
    elif node_type == "Hash Join":
        state["hash_join_count"] += 1
    elif node_type == "Merge Join":
        state["merge_join_count"] += 1
    elif node_type == "Sort":
        state["sort_operation_count"] += 1
    elif "Aggregate" in node_type:
        state["aggregate_operation_count"] += 1
    relation = node.get("Relation Name")
    if relation:
        state["relation_names"].add(str(relation))
    for child in node.get("Plans", []) or []:
        if isinstance(child, dict):
            _walk_plan(child, depth + 1, state)


def extract_plan_features(plan_json: dict[str, Any] | list[dict[str, Any]]) -> PlanFeatures:
    """Extract estimated features from a PostgreSQL FORMAT JSON result."""

    # Psycopg returns EXPLAIN JSON as one row containing a one-item JSON list.
    document = plan_json[0] if isinstance(plan_json, list) else plan_json
    if not isinstance(document, dict):
        raise ValueError("EXPLAIN JSON must be an object or a one-item list of objects.")
    root = document.get("Plan", document)
    if not isinstance(root, dict) or "Node Type" not in root:
        raise ValueError("EXPLAIN JSON does not contain a valid Plan root.")

    state: dict[str, Any] = {
        "plan_tree_depth": 0,
        "sequential_scan_count": 0,
        "index_scan_count": 0,
        "index_only_scan_count": 0,
        "bitmap_scan_count": 0,
        "nested_loop_count": 0,
        "hash_join_count": 0,
        "merge_join_count": 0,
        "sort_operation_count": 0,
        "aggregate_operation_count": 0,
        "relation_names": set(),
    }
    _walk_plan(root, 1, state)
    return PlanFeatures(
        estimated_startup_cost=float(root.get("Startup Cost", 0.0)),
        estimated_total_cost=float(root.get("Total Cost", 0.0)),
        estimated_rows=float(root.get("Plan Rows", 0.0)),
        estimated_row_width=float(root.get("Plan Width", 0.0)),
        relation_names=tuple(sorted(state.pop("relation_names"))),
        **state,
    )
