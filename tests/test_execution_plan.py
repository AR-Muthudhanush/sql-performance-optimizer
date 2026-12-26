import pytest

from execution_plan.explain_analyzer import explain_query
from execution_plan.plan_extractor import extract_plan_features
from query_analyzer.query_parser import SQLAnalysisError


def test_plan_features_are_extracted_recursively():
    plan = [{"Plan": {
        "Node Type": "Sort", "Startup Cost": 1.5, "Total Cost": 20.5,
        "Plan Rows": 10, "Plan Width": 64,
        "Plans": [{
            "Node Type": "Hash Join", "Plans": [
                {"Node Type": "Seq Scan", "Relation Name": "customers"},
                {"Node Type": "Index Only Scan", "Relation Name": "orders"},
            ],
        }],
    }}]

    features = extract_plan_features(plan)

    assert features.estimated_total_cost == 20.5
    assert features.plan_tree_depth == 3
    assert features.sequential_scan_count == 1
    assert features.index_only_scan_count == 1
    assert features.hash_join_count == 1
    assert features.sort_operation_count == 1
    assert features.relation_names == ("customers", "orders")


def test_invalid_plan_shape_is_rejected():
    with pytest.raises(ValueError):
        extract_plan_features({"Planning Time": 1})


def test_write_queries_are_rejected_before_explain():
    with pytest.raises(SQLAnalysisError, match="SELECT statements"):
        explain_query("UPDATE products SET price = 1")


def test_real_postgresql_estimated_plan():
    result = explain_query("SELECT product_id, price FROM products WHERE price > 100")

    assert result.features.estimated_total_cost >= result.features.estimated_startup_cost
    assert "products" in result.features.relation_names
