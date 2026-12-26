from execution_plan.plan_extractor import PlanFeatures
from optimizer.recommendation_engine import recommend


def test_recommends_filter_index_and_select_star_review_without_database_changes():
    query = "SELECT * FROM products WHERE category = 'Books'"
    plan = PlanFeatures(1, 100, 1000, 32, 2, 1, 0, 0, 0, 0, 0, 0, 1, 0, ("products",))

    recommendations = recommend(query, plan, relation_row_counts={"products": 20_000})
    categories = {item.category for item in recommendations}
    statements = [item.example_sql for item in recommendations if item.example_sql]

    assert "index" in categories
    assert "sql" in categories
    assert any("CREATE INDEX" in statement for statement in statements)


def test_existing_index_suppresses_duplicate_index_candidate():
    recommendations = recommend(
        "SELECT product_id FROM products WHERE category = 'Books'",
        existing_indexes=[("products", "category")],
    )

    assert not any(item.category == "index" for item in recommendations)


def test_join_columns_are_candidates_when_unindexed():
    recommendations = recommend(
        "SELECT c.customer_id FROM customers c JOIN orders o ON o.customer_id = c.customer_id"
    )

    statements = [item.example_sql for item in recommendations if item.category == "index"]
    assert any('"customers" ("customer_id")' in statement for statement in statements)
    assert any('"orders" ("customer_id")' in statement for statement in statements)
