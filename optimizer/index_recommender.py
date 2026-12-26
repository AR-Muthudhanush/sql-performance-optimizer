"""Candidate index generation based on parsed predicates and joins."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

from sqlglot import exp


@dataclass(frozen=True)
class IndexCandidate:
    table: str
    column: str
    reason: str

    @property
    def statement(self) -> str:
        safe_table = self.table.replace('"', '""')
        safe_column = self.column.replace('"', '""')
        name = f"idx_{self.table}_{self.column}".replace('"', '').replace('-', '_')
        return f'CREATE INDEX {name} ON "{safe_table}" ("{safe_column}");'


def _table_aliases(expression: exp.Expression) -> dict[str, str]:
    aliases: dict[str, str] = {}
    tables = list(expression.find_all(exp.Table))
    for table in tables:
        name = table.name
        aliases[name] = name
        if table.alias:
            aliases[table.alias] = name
    if len(tables) == 1:
        aliases[""] = tables[0].name
    return aliases


def _column_pair(node: exp.Expression, aliases: dict[str, str]) -> tuple[tuple[str, str], tuple[str, str]] | None:
    columns = list(node.find_all(exp.Column))
    if len(columns) != 2:
        return None
    result = []
    for column in columns:
        table = aliases.get(column.table or "")
        if not table:
            continue
        result.append((table, column.name))
    return (result[0], result[1]) if len(result) == 2 else None


def suggest_indexes(expression: exp.Expression, existing_indexes: Iterable[tuple[str, str]] = ()) -> list[IndexCandidate]:
    """Suggest indexes for WHERE and equality-join columns."""

    aliases = _table_aliases(expression)
    existing = {(table.lower(), column.lower()) for table, column in existing_indexes}
    candidates: dict[tuple[str, str], IndexCandidate] = {}
    where = expression.args.get("where")
    if where:
        for column in where.find_all(exp.Column):
            table = aliases.get(column.table or "")
            if table and (table.lower(), column.name.lower()) not in existing:
                candidates[(table, column.name)] = IndexCandidate(table, column.name, "column appears in a WHERE predicate")
    for comparison in expression.find_all(exp.EQ):
        pair = _column_pair(comparison, aliases)
        if pair:
            for table, column in pair:
                if (table.lower(), column.lower()) not in existing:
                    candidates[(table, column)] = IndexCandidate(table, column, "column participates in an equality join")
    return list(candidates.values())
