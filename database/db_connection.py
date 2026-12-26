"""Secure, reusable Psycopg 3 connection helpers."""

from __future__ import annotations

import os
from contextlib import contextmanager
from typing import Iterator

import psycopg
from dotenv import load_dotenv

load_dotenv()


def connection_settings() -> dict[str, str | int]:
    """Return PostgreSQL settings from environment variables."""

    return {
        "host": os.getenv("DB_HOST", "localhost"),
        "port": int(os.getenv("DB_PORT", "5432")),
        "dbname": os.getenv("DB_NAME", "ecommerce"),
        "user": os.getenv("DB_USER", "postgres"),
        "password": os.getenv("DB_PASSWORD", ""),
    }


@contextmanager
def get_connection(*, autocommit: bool = False) -> Iterator[psycopg.Connection]:
    """Yield a PostgreSQL connection and close it reliably."""

    connection = psycopg.connect(**connection_settings(), autocommit=autocommit)
    try:
        yield connection
    finally:
        connection.close()


def check_connection() -> bool:
    """Return whether the configured database accepts a connection."""

    with get_connection() as connection:
        connection.execute("SELECT 1")
    return True
