"""Read-only PostgreSQL metadata used by optimization recommendations."""

from __future__ import annotations

from database.db_connection import get_connection


def existing_index_columns() -> list[tuple[str, str]]:
    """Return indexed table/column pairs in the public schema."""

    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT table_class.relname, column_class.attname
            FROM pg_index AS index_info
            JOIN pg_class AS table_class ON table_class.oid = index_info.indrelid
            JOIN pg_namespace AS schema_info ON schema_info.oid = table_class.relnamespace
            JOIN pg_attribute AS column_class
              ON column_class.attrelid = table_class.oid
             AND column_class.attnum = ANY(index_info.indkey)
            WHERE schema_info.nspname = 'public'
            """
        ).fetchall()
    return [(str(table), str(column)) for table, column in rows]


def relation_row_counts() -> dict[str, int]:
    """Return PostgreSQL planner estimates for public relation sizes."""

    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT c.relname, GREATEST(c.reltuples, 0)::bigint
            FROM pg_class AS c
            JOIN pg_namespace AS n ON n.oid = c.relnamespace
            WHERE n.nspname = 'public' AND c.relkind IN ('r', 'p')
            """
        ).fetchall()
    return {str(table): int(count) for table, count in rows}


def table_columns() -> dict[str, list[str]]:
    """Return ordered columns for public tables, for explicit projections."""

    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT table_class.relname, column_class.attname
            FROM pg_class AS table_class
            JOIN pg_namespace AS schema_info ON schema_info.oid = table_class.relnamespace
            JOIN pg_attribute AS column_class ON column_class.attrelid = table_class.oid
            WHERE schema_info.nspname = 'public'
              AND table_class.relkind IN ('r', 'p')
              AND column_class.attnum > 0
              AND NOT column_class.attisdropped
            ORDER BY table_class.relname, column_class.attnum
            """
        ).fetchall()
    result: dict[str, list[str]] = {}
    for table, column in rows:
        result.setdefault(str(table), []).append(str(column))
    return result
