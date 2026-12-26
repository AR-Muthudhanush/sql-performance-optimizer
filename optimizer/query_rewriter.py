"""Conservative SQL rewrite candidates.

Candidates are generated locally from a SQLGlot AST.  They are never executed
automatically because a syntactically valid rewrite is not proof of semantic
equivalence.
"""

from __future__ import annotations

from dataclasses import dataclass

import sqlglot
from sqlglot import exp
from query_analyzer.query_parser import SQLAnalysisError, analyze_sql


@dataclass(frozen=True)
class RewriteCandidate:
    """A proposed SQL alternative and the reason it was generated."""

    name: str
    sql: str
    reason: str
    risk: str


def _rewrite_or_to_in(node: exp.Expression) -> exp.Expression:
    """Collapse ``x = a OR x = b`` into ``x IN (a, b)`` where safe."""

    if isinstance(node, exp.Or):
        left = _rewrite_or_to_in(node.left)
        right = _rewrite_or_to_in(node.right)
        if isinstance(left, exp.EQ) and isinstance(right, exp.EQ):
            if left.left.sql() == right.left.sql() and not left.left.find(exp.Subquery):
                return exp.In(this=left.left.copy(), expressions=[left.right.copy(), right.right.copy()])
        return node.copy().set("this", left).set("expression", right)
    return node


def generate_rewrites(query: str, column_catalog: dict[str, list[str]] | None = None) -> list[RewriteCandidate]:
    """Generate executable alternatives for conservative, local rewrites.

    ``column_catalog`` maps a table name to its columns and is required for a
    safe ``SELECT *`` projection candidate.  OR-to-IN rewrites are generated
    without database access.  Every candidate must still be benchmarked and
    reviewed by the user.
    """

    analysis = analyze_sql(query)
    if analysis.query_type != "SELECT":
        raise SQLAnalysisError("SQL rewrites accept SELECT statements only.")
    expression = sqlglot.parse_one(analysis.normalized_sql, read="postgres")
    candidates: list[RewriteCandidate] = []

    if isinstance(expression, exp.Select) and any(isinstance(item, exp.Star) for item in expression.expressions):
        tables = list(expression.find_all(exp.Table))
        if len(tables) == 1 and column_catalog:
            table_name = tables[0].name
            columns = column_catalog.get(table_name) or column_catalog.get(table_name.lower())
            if columns:
                explicit = expression.copy()
                explicit.set("expressions", [exp.column(column) for column in columns])
                candidates.append(RewriteCandidate(
                    "Explicit projection",
                    explicit.sql(dialect="postgres"),
                    "Replaces SELECT * with the known columns of the single source table.",
                    "Verify that every consumer only needs these columns.",
                ))

    where = expression.args.get("where") if isinstance(expression, exp.Select) else None
    if where:
        rewritten_condition = _rewrite_or_to_in(where.this)
        if rewritten_condition.sql(dialect="postgres") != where.this.sql(dialect="postgres"):
            alternative = expression.copy()
            alternative.set("where", exp.Where(this=rewritten_condition))
            candidates.append(RewriteCandidate(
                "OR predicates to IN",
                alternative.sql(dialect="postgres"),
                "Combines equality predicates on the same column into an IN predicate.",
                "Confirm NULL behavior and planner choices on the target PostgreSQL version.",
            ))
    return candidates


def suggest_sql_improvements(expression: exp.Expression) -> list[dict[str, str]]:
    """Return suggestions that require user validation for semantic equivalence."""

    suggestions: list[dict[str, str]] = []
    if isinstance(expression, exp.Select) and any(isinstance(item, exp.Star) for item in expression.expressions):
        suggestions.append({
            "issue": "SELECT * retrieves every column",
            "improvement": "Select only the columns needed by the application.",
            "example_sql": "Replace * with an explicit column list after confirming the required output.",
            "tradeoff": "The projection must remain semantically equivalent for all consumers.",
        })
    if list(expression.find_all(exp.Subquery)):
        suggestions.append({
            "issue": "Nested subquery detected",
            "improvement": "Review whether a join or a common table expression is clearer and equivalent.",
            "example_sql": "No automatic rewrite proposed; validate row multiplicity and NULL behavior first.",
            "tradeoff": "A rewrite that looks simpler can change results or performance.",
        })
    return suggestions
