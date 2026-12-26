"""Helpers for turning query analyses into model-ready scalar features."""

from __future__ import annotations

from typing import Any

from query_analyzer.query_parser import QueryAnalysis


def analysis_to_features(analysis: QueryAnalysis) -> dict[str, Any]:
    """Return numeric and categorical query features for later ML integration."""

    return {
        "query_type": analysis.query_type,
        "number_of_tables": analysis.number_of_tables,
        "number_of_joins": analysis.number_of_joins,
        "number_of_where_conditions": analysis.number_of_where_conditions,
        "number_of_aggregations": analysis.number_of_aggregations,
        "number_of_group_by_expressions": analysis.number_of_group_by_expressions,
        "number_of_order_by_expressions": analysis.number_of_order_by_expressions,
        "number_of_subqueries": analysis.number_of_subqueries,
        "number_of_selected_columns": analysis.number_of_selected_columns,
        "complexity_score": analysis.complexity_score,
        **{f"indicator_{name}": value for name, value in analysis.complexity_indicators.items()},
    }
