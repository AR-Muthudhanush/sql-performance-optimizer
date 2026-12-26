"""Collect real, controlled PostgreSQL benchmark records.

Only the read-only SELECT templates defined in ``BENCHMARK_CASES`` are run.
This module is intentionally separate from any dashboard input so arbitrary
user SQL is never sent to EXPLAIN ANALYZE automatically.
"""

from __future__ import annotations

import argparse
import csv
import json
import statistics
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from database.db_connection import get_connection
from execution_plan.explain_analyzer import explain_query
from machine_learning.dataset_builder import append_record, build_record
from query_analyzer.query_parser import analyze_sql


@dataclass(frozen=True)
class QueryComparison:
    """Measured before/after result for two semantically comparable queries."""

    original_median_ms: float
    optimized_median_ms: float
    improvement_ms: float
    improvement_percent: float
    original_measurements_ms: tuple[float, ...]
    optimized_measurements_ms: tuple[float, ...]
    equivalent_results: bool


def _validate_select(query: str) -> str:
    parsed = analyze_sql(query)
    if parsed.query_type != "SELECT":
        raise ValueError("Only one SELECT statement can be benchmarked.")
    return parsed.normalized_sql


def compare_queries(
    original_query: str,
    optimized_query: str,
    *,
    repetitions: int = 5,
    statement_timeout_ms: int = 30_000,
) -> QueryComparison:
    """Execute original and optimized SELECTs read-only and compare medians.

    Results are fetched once for an equivalence check, then each query is
    measured with ``EXPLAIN ANALYZE``.  No index or database schema is changed.
    """

    if repetitions < 2:
        raise ValueError("Use at least two repetitions per query.")
    original = _validate_select(original_query)
    optimized = _validate_select(optimized_query)
    with get_connection() as connection:
        connection.execute("SET TRANSACTION READ ONLY")
        with connection.cursor() as cursor:
            cursor.execute("SELECT set_config('statement_timeout', %s, true)", (str(statement_timeout_ms),))
            cursor.execute(original)
            original_rows = (cursor.description, cursor.fetchall())
            cursor.execute(optimized)
            optimized_rows = (cursor.description, cursor.fetchall())
        original_measurements = tuple(_run_measurement(connection, original, statement_timeout_ms)["execution_time_ms"] for _ in range(repetitions))
        optimized_measurements = tuple(_run_measurement(connection, optimized, statement_timeout_ms)["execution_time_ms"] for _ in range(repetitions))
    original_median = float(statistics.median(original_measurements))
    optimized_median = float(statistics.median(optimized_measurements))
    improvement = original_median - optimized_median
    return QueryComparison(
        original_median,
        optimized_median,
        improvement,
        (improvement / original_median * 100.0) if original_median else 0.0,
        original_measurements,
        optimized_measurements,
        original_rows == optimized_rows,
    )


@dataclass(frozen=True)
class BenchmarkCase:
    name: str
    sql_template: str
    parameter_sets: tuple[tuple[Any, ...], ...]


BENCHMARK_CASES = (
    BenchmarkCase(
        "product_price_filter",
        "SELECT product_id, product_name, price FROM products WHERE price > %s ORDER BY price DESC",
        ((100,), (1000,), (10000,)),
    ),
    BenchmarkCase(
        "customer_orders_join",
        "SELECT c.customer_id, c.city, o.order_id, o.total_amount FROM customers c JOIN orders o ON o.customer_id = c.customer_id WHERE c.city = %s ORDER BY o.order_date DESC",
        (("Chennai",), ("Mumbai",), ("Delhi",)),
    ),
    BenchmarkCase(
        "orders_date_filter",
        "SELECT order_id, customer_id, total_amount FROM orders WHERE order_date >= %s AND order_status = %s ORDER BY order_date DESC",
        (("2024-01-01", "delivered"), ("2025-01-01", "processing"), ("2025-06-01", "delivered")),
    ),
    BenchmarkCase(
        "sales_by_status",
        "SELECT order_status, COUNT(*) AS order_count, SUM(total_amount) AS revenue FROM orders WHERE order_date >= %s GROUP BY order_status ORDER BY revenue DESC",
        (("2023-01-01",), ("2024-01-01",), ("2025-01-01",)),
    ),
    BenchmarkCase(
        "product_item_aggregation",
        "SELECT p.category, SUM(oi.quantity) AS units, SUM(oi.subtotal) AS revenue FROM order_items oi JOIN products p ON p.product_id = oi.product_id WHERE p.category = %s GROUP BY p.category",
        (("Electronics",), ("Books",), ("Home",)),
    ),
    BenchmarkCase(
        "customer_spend_subquery",
        "SELECT c.customer_id, c.customer_name FROM customers c WHERE c.customer_id IN (SELECT o.customer_id FROM orders o WHERE o.total_amount > %s) ORDER BY c.customer_id",
        ((1000,), (5000,), (20000,)),
    ),
    BenchmarkCase(
        "product_stock_category_filter",
        "SELECT product_id, product_name, stock_quantity FROM products WHERE stock_quantity < %s AND category = %s ORDER BY stock_quantity",
        ((50, "Electronics"), (250, "Books"), (1000, "Home")),
    ),
    BenchmarkCase(
        "customer_registration_city_filter",
        "SELECT customer_id, customer_name, city FROM customers WHERE registration_date >= %s AND city = %s ORDER BY registration_date DESC",
        (("2022-01-01", "Chennai"), ("2023-01-01", "Bengaluru"), ("2024-01-01", "Mumbai")),
    ),
    BenchmarkCase(
        "order_payment_amount_filter",
        "SELECT order_id, customer_id, total_amount FROM orders WHERE payment_status = %s AND total_amount BETWEEN %s AND %s ORDER BY total_amount DESC",
        (("paid", 100, 5000), ("paid", 5000, 50000), ("refunded", 1000, 100000)),
    ),
    BenchmarkCase(
        "item_quantity_product_join",
        "SELECT oi.order_item_id, oi.order_id, p.product_name, oi.quantity FROM order_items oi JOIN products p ON p.product_id = oi.product_id WHERE oi.quantity >= %s AND p.category = %s ORDER BY oi.quantity DESC",
        ((2, "Electronics"), (3, "Fashion"), (4, "Sports")),
    ),
    BenchmarkCase(
        "monthly_order_summary",
        "SELECT DATE_TRUNC('month', order_date) AS order_month, COUNT(*) AS order_count, SUM(total_amount) AS revenue FROM orders WHERE order_date >= %s GROUP BY DATE_TRUNC('month', order_date) ORDER BY order_month",
        (("2023-01-01",), ("2024-01-01",), ("2025-01-01",)),
    ),
    BenchmarkCase(
        "top_customers_by_revenue",
        "SELECT c.customer_id, c.customer_name, SUM(o.total_amount) AS revenue FROM customers c JOIN orders o ON o.customer_id = c.customer_id WHERE o.order_status = %s GROUP BY c.customer_id, c.customer_name ORDER BY revenue DESC LIMIT %s",
        (("delivered", 5), ("delivered", 25), ("shipped", 50)),
    ),
    BenchmarkCase(
        "unsold_products_subquery",
        "SELECT p.product_id, p.product_name FROM products p WHERE NOT EXISTS (SELECT 1 FROM order_items oi WHERE oi.product_id = p.product_id) ORDER BY p.product_id",
        ((), (), ()),
    ),
    BenchmarkCase(
        "customer_order_item_join",
        "SELECT c.city, COUNT(DISTINCT o.order_id) AS orders, SUM(oi.subtotal) AS revenue FROM customers c JOIN orders o ON o.customer_id = c.customer_id JOIN order_items oi ON oi.order_id = o.order_id WHERE o.order_status = %s AND c.city = %s GROUP BY c.city",
        (("delivered", "Chennai"), ("shipped", "Bengaluru"), ("processing", "Mumbai")),
    ),
    BenchmarkCase(
        "category_revenue_date_filter",
        "SELECT p.category, SUM(oi.quantity) AS units, SUM(oi.subtotal) AS revenue FROM order_items oi JOIN products p ON p.product_id = oi.product_id JOIN orders o ON o.order_id = oi.order_id WHERE o.order_date >= %s AND o.order_status = %s GROUP BY p.category ORDER BY revenue DESC",
        (("2023-01-01", "delivered"), ("2024-01-01", "shipped"), ("2025-01-01", "delivered")),
    ),
    BenchmarkCase(
        "order_status_window_ranking",
        "SELECT order_id, order_status, total_amount, RANK() OVER (PARTITION BY order_status ORDER BY total_amount DESC) AS amount_rank FROM orders WHERE order_date >= %s",
        (("2023-01-01",), ("2024-01-01",), ("2025-01-01",)),
    ),
    BenchmarkCase(
        "orders_above_customer_average",
        "SELECT o.order_id, o.customer_id, o.total_amount FROM orders o WHERE o.total_amount > (SELECT AVG(o2.total_amount) FROM orders o2 WHERE o2.customer_id = o.customer_id) ORDER BY o.total_amount DESC",
        ((), (), ()),
    ),
    BenchmarkCase(
        "product_price_pagination",
        "SELECT product_id, product_name, price FROM products ORDER BY price DESC LIMIT %s OFFSET %s",
        ((10, 0), (25, 25), (50, 100)),
    ),
)


def _format_query(sql_template: str, parameters: tuple[Any, ...]) -> str:
    """Render only internally-defined parameters for pre-execution planning."""

    query = sql_template
    for parameter in parameters:
        if isinstance(parameter, str):
            value = "'" + parameter.replace("'", "''") + "'"
        else:
            value = str(parameter)
        query = query.replace("%s", value, 1)
    if "%s" in query:
        raise ValueError("Benchmark parameter count does not match SQL template.")
    return query


def _buffer_totals(node: dict[str, Any], totals: dict[str, int]) -> None:
    buffers = node.get("Buffers", {})
    totals["shared_hit"] += int(buffers.get("Shared Hit Blocks", 0))
    totals["shared_read"] += int(buffers.get("Shared Read Blocks", 0))
    for child in node.get("Plans", []) or []:
        if isinstance(child, dict):
            _buffer_totals(child, totals)


def _run_measurement(connection, query: str, statement_timeout_ms: int) -> dict[str, Any]:
    with connection.cursor() as cursor:
        cursor.execute("SELECT set_config('statement_timeout', %s, true)", (str(statement_timeout_ms),))
        cursor.execute(f"EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) {query}")
        document = cursor.fetchone()[0][0]
    plan = document.get("Plan", {})
    buffers = {"shared_hit": 0, "shared_read": 0}
    _buffer_totals(plan, buffers)
    return {
        "execution_time_ms": float(document["Execution Time"]),
        "planning_time_ms": float(document["Planning Time"]),
        **buffers,
    }


def collect_benchmarks(
    dataset_path: str | Path = "experiments/results/benchmark_dataset.csv",
    results_path: str | Path = "experiments/results/benchmark_results.csv",
    *,
    repetitions: int = 5,
    statement_timeout_ms: int = 30_000,
) -> int:
    """Run the curated cases and append median real execution measurements."""

    if repetitions < 2:
        raise ValueError("Use at least two repetitions per benchmark case.")
    dataset = Path(dataset_path)
    results = Path(results_path)
    dataset.parent.mkdir(parents=True, exist_ok=True)
    results.parent.mkdir(parents=True, exist_ok=True)
    result_exists = results.exists()
    result_fields = ["recorded_at", "case_name", "query", "parameters", "repetitions", "median_execution_time_ms", "median_planning_time_ms", "median_shared_hit_blocks", "median_shared_read_blocks", "index_state"]
    records = 0
    with get_connection() as connection:
        connection.execute("SET TRANSACTION READ ONLY")
        with results.open("a", newline="", encoding="utf-8") as result_file:
            writer = csv.DictWriter(result_file, fieldnames=result_fields)
            if not result_exists:
                writer.writeheader()
            for case in BENCHMARK_CASES:
                for parameters in case.parameter_sets:
                    query = _format_query(case.sql_template, parameters)
                    parsed = analyze_sql(query)
                    if parsed.query_type != "SELECT":
                        raise ValueError(f"Non-SELECT benchmark case rejected: {case.name}")
                    estimated_plan = explain_query(query, statement_timeout_ms=statement_timeout_ms)
                    measurements = [_run_measurement(connection, query, statement_timeout_ms) for _ in range(repetitions)]
                    median_time = statistics.median(item["execution_time_ms"] for item in measurements)
                    median_plan = statistics.median(item["planning_time_ms"] for item in measurements)
                    median_hit = statistics.median(item["shared_hit"] for item in measurements)
                    median_read = statistics.median(item["shared_read"] for item in measurements)
                    append_record(build_record(query, estimated_plan, median_time), dataset)
                    writer.writerow({
                        "recorded_at": datetime.now(timezone.utc).isoformat(),
                        "case_name": case.name,
                        "query": query,
                        "parameters": json.dumps(parameters),
                        "repetitions": repetitions,
                        "median_execution_time_ms": median_time,
                        "median_planning_time_ms": median_plan,
                        "median_shared_hit_blocks": median_hit,
                        "median_shared_read_blocks": median_read,
                        "index_state": "schema-default-indexes",
                    })
                    records += 1
    return records


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", default="experiments/results/benchmark_dataset.csv")
    parser.add_argument("--results", default="experiments/results/benchmark_results.csv")
    parser.add_argument("--repetitions", type=int, default=5)
    parser.add_argument("--timeout-ms", type=int, default=30_000)
    args = parser.parse_args()
    count = collect_benchmarks(args.dataset, args.results, repetitions=args.repetitions, statement_timeout_ms=args.timeout_ms)
    print(f"Collected {count} real benchmark records.")


if __name__ == "__main__":
    main()
