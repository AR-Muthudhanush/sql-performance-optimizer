import pytest

from query_analyzer.query_parser import SQLAnalysisError, analyze_sql
from query_analyzer.query_features import analysis_to_features


def test_select_features_cover_joins_filters_grouping_and_sorting():
    result = analyze_sql(
        """
        SELECT c.city, COUNT(*) AS order_count
        FROM customers c
        JOIN orders o ON o.customer_id = c.customer_id
        WHERE c.country = 'India' AND o.total_amount > 1000
        GROUP BY c.city
        ORDER BY order_count DESC
        """
    )

    assert result.query_type == "SELECT"
    assert result.number_of_tables == 2
    assert result.number_of_joins == 1
    assert result.number_of_where_conditions == 2
    assert result.number_of_aggregations == 1
    assert result.number_of_group_by_expressions == 1
    assert result.number_of_order_by_expressions == 1
    assert result.number_of_selected_columns == 2
    assert result.complexity_indicators["has_joins"] is True


def test_nested_query_and_star_are_identified():
    result = analyze_sql(
        "SELECT * FROM products WHERE product_id IN (SELECT product_id FROM order_items WHERE quantity > 2)"
    )

    assert result.number_of_subqueries == 1
    assert result.complexity_indicators["selects_all_columns"] is True
    assert result.number_of_where_conditions == 1


def test_write_statement_type_is_detected_without_execution():
    result = analyze_sql("UPDATE products SET stock_quantity = stock_quantity - 1 WHERE product_id = 5")

    assert result.query_type == "UPDATE"
    assert result.complexity_indicators["is_write_statement"] is True


def test_feature_conversion_is_scalar_and_json_friendly():
    features = analysis_to_features(analyze_sql("SELECT product_id, price FROM products WHERE price > 100"))

    assert features["number_of_tables"] == 1
    assert features["indicator_has_filters"] is True


@pytest.mark.parametrize("sql", ["", "SELECT FROM", "SELECT 1; SELECT 2"])
def test_invalid_or_multiple_sql_is_rejected(sql):
    with pytest.raises(SQLAnalysisError):
        analyze_sql(sql)
