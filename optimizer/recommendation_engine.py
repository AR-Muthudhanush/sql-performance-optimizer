"""Explainable, non-destructive SQL optimization recommendations."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Iterable

import sqlglot

from execution_plan.plan_extractor import PlanFeatures
from database.metadata import existing_index_columns, relation_row_counts as fetch_relation_row_counts
from optimizer.index_recommender import IndexCandidate, suggest_indexes
from optimizer.query_rewriter import suggest_sql_improvements
from query_analyzer.query_parser import QueryAnalysis, analyze_sql


@dataclass(frozen=True)
class Recommendation:
    category: str
    issue: str
    explanation: str
    improvement: str
    example_sql: str | None
    expected_benefit: str
    tradeoff: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _index_recommendation(candidate: IndexCandidate) -> Recommendation:
    return Recommendation(
        category="index",
        issue=f"Potentially unindexed column: {candidate.table}.{candidate.column}",
        explanation=candidate.reason.capitalize() + ".",
        improvement="Review this candidate index against workload frequency and table size.",
        example_sql=candidate.statement,
        expected_benefit="May reduce scanned rows for selective filters or joins.",
        tradeoff="Consumes storage and can increase INSERT, UPDATE, and DELETE cost.",
    )


def recommend(
    query: str,
    plan: PlanFeatures | None = None,
    *,
    existing_indexes: Iterable[tuple[str, str]] = (),
    relation_row_counts: dict[str, int] | None = None,
    large_table_threshold: int = 10_000,
) -> list[Recommendation]:
    """Generate recommendations without executing SQL or creating indexes."""

    analysis: QueryAnalysis = analyze_sql(query)
    expression = sqlglot.parse_one(analysis.normalized_sql, read="postgres")
    output: list[Recommendation] = []
    row_counts = {name.lower(): count for name, count in (relation_row_counts or {}).items()}

    if plan:
        for relation in plan.relation_names:
            if plan.sequential_scan_count and row_counts.get(relation.lower(), 0) >= large_table_threshold:
                output.append(Recommendation(
                    category="plan",
                    issue=f"Sequential scan on large table: {relation}",
                    explanation=f"The estimated plan contains a sequential scan and {relation} has at least {large_table_threshold:,} rows.",
                    improvement="Review selective predicates and candidate indexes before changing the query.",
                    example_sql=None,
                    expected_benefit="A suitable selective index may reduce I/O.",
                    tradeoff="An index may not help low-selectivity predicates and adds write overhead.",
                ))
        if plan.sort_operation_count and not analysis.number_of_order_by_expressions == 0:
            output.append(Recommendation(
                category="plan",
                issue="Explicit sort operation in the estimated plan",
                explanation="Sorting can require memory or disk work as result size grows.",
                improvement="Review filter selectivity and consider an index aligned with the filter/order pattern.",
                example_sql=None,
                expected_benefit="May reduce sort work for suitable access paths.",
                tradeoff="A multi-column index increases storage and write maintenance.",
            ))
        if plan.aggregate_operation_count:
            output.append(Recommendation(
                category="plan",
                issue="Aggregation operation detected",
                explanation="Grouping or aggregation may process many input rows before producing the result.",
                improvement="Review filters and aggregation cardinality; measure alternatives with the same dataset.",
                example_sql=None,
                expected_benefit="Reducing input rows can lower aggregation cost.",
                tradeoff="Rewriting aggregation without equivalence tests can change results.",
            ))

    for candidate in suggest_indexes(expression, existing_indexes):
        output.append(_index_recommendation(candidate))

    for suggestion in suggest_sql_improvements(expression):
        output.append(Recommendation(
            category="sql",
            issue=suggestion["issue"],
            explanation="This is a review suggestion, not an equivalence claim.",
            improvement=suggestion["improvement"],
            example_sql=suggestion["example_sql"],
            expected_benefit="Potentially lower data transfer or improve readability after validation.",
            tradeoff=suggestion["tradeoff"],
        ))
    return output


def recommend_for_database(query: str, plan: PlanFeatures | None = None, *, large_table_threshold: int = 10_000) -> list[Recommendation]:
    """Generate recommendations using current PostgreSQL metadata, read-only."""

    return recommend(
        query,
        plan,
        existing_indexes=existing_index_columns(),
        relation_row_counts=fetch_relation_row_counts(),
        large_table_threshold=large_table_threshold,
    )
