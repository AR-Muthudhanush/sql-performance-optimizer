"""Read-only Phase 1 database verification."""

from database.db_connection import get_connection


TABLES = ("customers", "products", "orders", "order_items")


def verify() -> None:
    with get_connection() as connection:
        tables = [row[0] for row in connection.execute("SELECT table_name FROM information_schema.tables WHERE table_schema = 'public' AND table_name IN ('customers', 'products', 'orders', 'order_items') ORDER BY table_name")]
        print(f"Tables: {', '.join(tables)}")
        for table in TABLES:
            count = connection.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
            print(f"{table}: {count:,} rows")
        checks = {
            "orphan orders": "SELECT count(*) FROM orders o LEFT JOIN customers c ON c.customer_id = o.customer_id WHERE c.customer_id IS NULL",
            "orphan order items (orders)": "SELECT count(*) FROM order_items i LEFT JOIN orders o ON o.order_id = i.order_id WHERE o.order_id IS NULL",
            "orphan order items (products)": "SELECT count(*) FROM order_items i LEFT JOIN products p ON p.product_id = i.product_id WHERE p.product_id IS NULL",
            "orders without items": "SELECT count(*) FROM orders o WHERE NOT EXISTS (SELECT 1 FROM order_items i WHERE i.order_id = o.order_id)",
            "orders with non-positive totals": "SELECT count(*) FROM orders WHERE total_amount <= 0",
        }
        for label, query in checks.items():
            print(f"{label}: {connection.execute(query).fetchone()[0]}")


if __name__ == "__main__":
    verify()
