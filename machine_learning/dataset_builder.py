"""Build and load benchmark records used by the prediction models."""

from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd
import sqlglot
from sqlglot import exp

from execution_plan.explain_analyzer import PlanAnalysis
from execution_plan.plan_extractor import PlanFeatures
from query_analyzer.query_features import analysis_to_features
from query_analyzer.query_parser import QueryAnalysis, analyze_sql


DATASET_COLUMNS = [
    "recorded_at",
    "query_template",
    "query_template_hash",
    "actual_execution_time_ms",
]
PLAN_FEATURE_COLUMNS = [
    "estimated_startup_cost", "estimated_total_cost", "estimated_rows", "estimated_row_width",
    "plan_tree_depth", "sequential_scan_count", "index_scan_count", "index_only_scan_count",
    "bitmap_scan_count", "nested_loop_count", "hash_join_count", "merge_join_count",
    "sort_operation_count", "aggregate_operation_count",
]
QUERY_FEATURE_COLUMNS = [
    "query_type", "number_of_tables", "number_of_joins", "number_of_where_conditions",
    "number_of_aggregations", "number_of_group_by_expressions", "number_of_order_by_expressions",
    "number_of_subqueries", "number_of_selected_columns", "complexity_score",
    "indicator_has_joins", "indicator_has_subqueries", "indicator_has_aggregations",
    "indicator_has_filters", "indicator_has_grouping", "indicator_has_sorting",
    "indicator_selects_all_columns", "indicator_is_write_statement",
]
MODEL_FEATURE_COLUMNS = QUERY_FEATURE_COLUMNS + PLAN_FEATURE_COLUMNS


def query_template_hash(normalized_sql: str) -> str:
    """Create a stable identifier used to keep similar templates together."""

    return hashlib.sha256(normalized_sql.lower().encode("utf-8")).hexdigest()[:16]


def canonical_query_template(normalized_sql: str) -> str:
    """Replace parsed literal values with placeholders for grouped evaluation."""

    expression = sqlglot.parse_one(normalized_sql, read="postgres")
    templated = expression.transform(lambda node: exp.Placeholder() if isinstance(node, exp.Literal) else node)
    return templated.sql(dialect="postgres", pretty=False)


def build_record(
    query: str,
    plan: PlanAnalysis | PlanFeatures,
    actual_execution_time_ms: float,
    *,
    recorded_at: datetime | None = None,
) -> dict[str, Any]:
    """Combine pre-execution features with one measured target value.

    Actual execution time is stored only as the target. It is never included in
    ``MODEL_FEATURE_COLUMNS``.
    """

    analysis: QueryAnalysis = analyze_sql(query)
    plan_features = plan.features if isinstance(plan, PlanAnalysis) else plan
    if actual_execution_time_ms < 0:
        raise ValueError("Actual execution time cannot be negative.")
    record = {
        "recorded_at": (recorded_at or datetime.now(timezone.utc)).isoformat(),
        "query_template": canonical_query_template(analysis.normalized_sql),
        "query_template_hash": query_template_hash(canonical_query_template(analysis.normalized_sql)),
        "actual_execution_time_ms": float(actual_execution_time_ms),
        **analysis_to_features(analysis),
        **{name: getattr(plan_features, name) for name in PLAN_FEATURE_COLUMNS},
    }
    return record


def append_record(record: dict[str, Any], dataset_path: str | Path) -> None:
    """Append one benchmark record to CSV, writing a header when needed."""

    path = Path(dataset_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    frame = pd.DataFrame([record])
    frame.to_csv(path, mode="a", header=not path.exists(), index=False)


def load_dataset(dataset_path: str | Path) -> pd.DataFrame:
    """Load and validate a benchmark CSV."""

    path = Path(dataset_path)
    if not path.exists():
        raise FileNotFoundError(f"Benchmark dataset does not exist: {path}")
    frame = pd.read_csv(path)
    required = set(DATASET_COLUMNS + MODEL_FEATURE_COLUMNS)
    missing = sorted(required.difference(frame.columns))
    if missing:
        raise ValueError(f"Benchmark dataset is missing columns: {', '.join(missing)}")
    frame["actual_execution_time_ms"] = pd.to_numeric(frame["actual_execution_time_ms"], errors="coerce")
    if frame["actual_execution_time_ms"].isna().any():
        raise ValueError("Benchmark dataset contains a missing or non-numeric execution-time target.")
    return frame


def model_features(frame: pd.DataFrame) -> pd.DataFrame:
    """Return only features available before execution, in fixed order."""

    return frame.loc[:, MODEL_FEATURE_COLUMNS].copy()
