"""Backward-compatible PostgreSQL connection check.

The reusable connection factory lives in :mod:`database.db_connection`.
"""

from database.db_connection import check_connection, get_connection


if __name__ == "__main__":
    try:
        with get_connection():
            print("E-commerce database connected successfully!")
    except Exception as exc:
        print(f"Connection failed: {exc}")
