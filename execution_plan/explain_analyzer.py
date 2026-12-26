"""Safe PostgreSQL estimated-plan collection."""

from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import Any

from database.db_connection import get_connection
from execution_plan.plan_extractor import PlanFeatures, extract_plan_features
from query_analyzer.query_parser import SQLAnalysisError, analyze_sql


@dataclass(frozen=True)
class PlanAnalysis:
    """The raw estimated plan plus extracted features."""

    sql: str
    plan_json: Any
    features: PlanFeatures

    def to_dict(self) -> dict[str, Any]:
        return {**asdict(self), "features": self.features.to_dict()}


def explain_query(query: str, *, statement_timeout_ms: int = 10_000) -> PlanAnalysis:
    """Collect an estimated plan for one SELECT without executing it.

    PostgreSQL's EXPLAIN (without ANALYZE) plans the statement but does not run
    it. DML and multi-statement input are rejected before reaching the database.
    """

    try:
        parsed = analyze_sql(query)
    except SQLAnalysisError:
        raise
    if parsed.query_type != "SELECT":
        raise SQLAnalysisError("Execution-plan analysis accepts SELECT statements only.")

    explain_sql = f"EXPLAIN (FORMAT JSON) {parsed.normalized_sql}"
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute("SELECT set_config('statement_timeout', %s, true)", (str(statement_timeout_ms),))
            cursor.execute(explain_sql)
            row = cursor.fetchone()
    if not row:
        raise RuntimeError("PostgreSQL returned no execution plan.")
    plan_json = row[0]
    return PlanAnalysis(sql=parsed.normalized_sql, plan_json=plan_json, features=extract_plan_features(plan_json))
