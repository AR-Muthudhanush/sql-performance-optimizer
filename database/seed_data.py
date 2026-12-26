"""Create the schema and bulk-load a configurable sample dataset."""

from __future__ import annotations

import argparse
from pathlib import Path

from psycopg import sql

from database.db_connection import get_connection
from database.generate_data import customer_rows, order_item_rows, order_rows, product_rows


ROOT = Path(__file__).resolve().parent


def create_schema() -> None:
    """Apply the idempotent schema script without deleting existing data."""

    statements = (ROOT / "schema.sql").read_text(encoding="utf-8").split(";")
    with get_connection() as connection:
        with connection.cursor() as cursor:
            for statement in statements:
                if statement.strip():
                    cursor.execute(statement)
        connection.commit()


def bulk_insert(table: str, columns: list[str], rows) -> None:
    """Insert rows efficiently with PostgreSQL COPY."""

    query = sql.SQL("COPY {} ({}) FROM STDIN").format(sql.Identifier(table), sql.SQL(", ").join(map(sql.Identifier, columns)))
    with get_connection() as connection:
        with connection.cursor() as cursor:
            with cursor.copy(query) as copy:
                for row in rows:
                    copy.write_row(row)
        connection.commit()


def refresh_order_totals() -> None:
    """Calculate each order total from its order items."""

    with get_connection() as connection:
        connection.execute(
            """
            UPDATE orders AS o
            SET total_amount = totals.total_amount
            FROM (
                SELECT order_id, SUM(subtotal) AS total_amount
                FROM order_items
                GROUP BY order_id
            ) AS totals
            WHERE o.order_id = totals.order_id
            """
        )
        connection.commit()


def repair_orders_without_items() -> int:
    """Add one deterministic line item to any legacy order lacking items."""

    with get_connection() as connection:
        result = connection.execute(
            """
            INSERT INTO order_items (order_id, product_id, quantity, unit_price, subtotal)
            SELECT o.order_id, p.product_id, 1, p.price, p.price
            FROM orders AS o
            CROSS JOIN LATERAL (
                SELECT product_id, price
                FROM products
                ORDER BY product_id
                OFFSET (o.order_id % (SELECT count(*) FROM products))
                LIMIT 1
            ) AS p
            WHERE NOT EXISTS (
                SELECT 1 FROM order_items AS i WHERE i.order_id = o.order_id
            )
            """
        )
        connection.commit()
        return result.rowcount


def seed(customers: int, products: int, orders: int, order_items: int, *, replace: bool = False) -> None:
    """Seed data; replacement is explicit because it is destructive."""

    create_schema()
    with get_connection() as connection:
        if replace:
            connection.execute("TRUNCATE order_items, orders, products, customers RESTART IDENTITY CASCADE")
            connection.commit()
        existing = connection.execute("SELECT count(*) FROM customers").fetchone()[0]
    if existing:
        repaired = repair_orders_without_items()
        refresh_order_totals()
        print(f"Customers already contain {existing} rows; no data inserted. Repaired {repaired} orders without items.")
        return
    bulk_insert("customers", ["customer_name", "email", "phone", "city", "state", "country", "registration_date"], customer_rows(customers))
    bulk_insert("products", ["product_name", "category", "price", "stock_quantity", "created_at"], product_rows(products))
    bulk_insert("orders", ["customer_id", "order_date", "total_amount", "order_status", "payment_status"], order_rows(orders, customers))
    bulk_insert("order_items", ["order_id", "product_id", "quantity", "unit_price", "subtotal"], order_item_rows(order_items, orders, products))
    refresh_order_totals()
    print(f"Seeded customers={customers}, products={products}, orders={orders}, order_items={order_items}.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--customers", type=int, default=1_000)
    parser.add_argument("--products", type=int, default=250)
    parser.add_argument("--orders", type=int, default=5_000)
    parser.add_argument("--order-items", type=int, default=10_000)
    parser.add_argument("--replace", action="store_true", help="TRUNCATE and reseed; destructive")
    args = parser.parse_args()
    seed(args.customers, args.products, args.orders, args.order_items, replace=args.replace)


if __name__ == "__main__":
    main()
