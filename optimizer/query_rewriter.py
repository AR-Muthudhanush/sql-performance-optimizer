"""Conservative SQL improvement suggestions; no automatic rewriting."""

from __future__ import annotations

from sqlglot import exp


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
