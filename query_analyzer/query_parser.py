"""PostgreSQL SQL parsing and structural feature extraction using SQLGlot."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

import sqlglot
from sqlglot import exp
from sqlglot.errors import ParseError


class SQLAnalysisError(ValueError):
    """Raised when SQL cannot be safely parsed as one supported statement."""


@dataclass(frozen=True)
class QueryAnalysis:
    """Structured, JSON-friendly description of a SQL statement."""

    query_type: str
    tables: tuple[str, ...]
    number_of_tables: int
    number_of_joins: int
    number_of_where_conditions: int
    number_of_aggregations: int
    number_of_group_by_expressions: int
    number_of_order_by_expressions: int
    number_of_subqueries: int
    number_of_selected_columns: int
    complexity_score: int
    complexity_indicators: dict[str, bool]
    filter_expressions: tuple[str, ...]
    normalized_sql: str

    def to_dict(self) -> dict[str, Any]:
        """Return the analysis in a form suitable for APIs and Streamlit."""

        return asdict(self)


def _condition_count(condition: exp.Expression | None) -> int:
    """Count leaf predicates below AND/OR, treating one predicate as one filter."""

    if condition is None:
        return 0
    if isinstance(condition, (exp.And, exp.Or)):
        return _condition_count(condition.left) + _condition_count(condition.right)
    return 1


def _filter_expressions(condition: exp.Expression | None) -> tuple[str, ...]:
    if condition is None:
        return ()
    if isinstance(condition, (exp.And, exp.Or)):
        return _filter_expressions(condition.left) + _filter_expressions(condition.right)
    return (condition.sql(dialect="postgres"),)


def _query_type(expression: exp.Expression) -> str:
    if isinstance(expression, exp.Select):
        return "SELECT"
    if isinstance(expression, exp.Insert):
        return "INSERT"
    if isinstance(expression, exp.Update):
        return "UPDATE"
    if isinstance(expression, exp.Delete):
        return "DELETE"
    return expression.key.upper()


def analyze_sql(sql: str) -> QueryAnalysis:
    """Parse one PostgreSQL statement and extract structural features.

    This function only parses text. It never connects to or executes PostgreSQL.
    """

    if not isinstance(sql, str) or not sql.strip():
        raise SQLAnalysisError("SQL text must contain one non-empty statement.")
    try:
        statements = sqlglot.parse(sql, read="postgres")
    except ParseError as exc:
        raise SQLAnalysisError(f"Invalid PostgreSQL SQL: {exc}") from exc
    if len(statements) != 1:
        raise SQLAnalysisError("Only one SQL statement can be analyzed at a time.")

    expression = statements[0]
    tables = tuple(dict.fromkeys(table.sql(dialect="postgres") for table in expression.find_all(exp.Table)))
    joins = tuple(expression.find_all(exp.Join))
    where = expression.args.get("where")
    where_condition = where.this if where else None
    aggregations = tuple(expression.find_all(exp.AggFunc))
    group = expression.args.get("group")
    order = expression.args.get("order")
    selected_columns = len(expression.expressions) if isinstance(expression, exp.Select) else 0
    subqueries = tuple(expression.find_all(exp.Subquery))

    indicators = {
        "has_joins": bool(joins),
        "has_subqueries": bool(subqueries),
        "has_aggregations": bool(aggregations),
        "has_filters": bool(where_condition),
        "has_grouping": bool(group and group.expressions),
        "has_sorting": bool(order and order.expressions),
        "selects_all_columns": any(isinstance(item, exp.Star) for item in expression.expressions) if isinstance(expression, exp.Select) else False,
        "is_write_statement": _query_type(expression) in {"INSERT", "UPDATE", "DELETE"},
    }
    complexity_score = (
        len(tables)
        + len(joins) * 2
        + _condition_count(where_condition)
        + len(aggregations) * 2
        + (len(group.expressions) if group else 0)
        + (len(order.expressions) if order else 0)
        + len(subqueries) * 3
    )

    return QueryAnalysis(
        query_type=_query_type(expression),
        tables=tables,
        number_of_tables=len(tables),
        number_of_joins=len(joins),
        number_of_where_conditions=_condition_count(where_condition),
        number_of_aggregations=len(aggregations),
        number_of_group_by_expressions=len(group.expressions) if group else 0,
        number_of_order_by_expressions=len(order.expressions) if order else 0,
        number_of_subqueries=len(subqueries),
        number_of_selected_columns=selected_columns,
        complexity_score=complexity_score,
        complexity_indicators=indicators,
        filter_expressions=_filter_expressions(where_condition),
        normalized_sql=expression.sql(dialect="postgres", pretty=False),
    )
