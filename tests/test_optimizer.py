from execution_plan.plan_extractor import PlanFeatures
from optimizer.recommendation_engine import recommend
from optimizer.query_rewriter import generate_rewrites
from optimizer.candidate_ranker import rank_candidates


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


def test_rewriter_generates_explicit_projection_candidate():
    candidates = generate_rewrites(
        "SELECT * FROM products WHERE category = 'Books'",
        {"products": ["product_id", "product_name", "price"]},
    )

    assert candidates[0].name == "Explicit projection"
    assert "SELECT product_id, product_name, price" in candidates[0].sql


def test_rewriter_generates_or_to_in_candidate():
    candidates = generate_rewrites(
        "SELECT product_id FROM products WHERE category = 'Books' OR category = 'Home'"
    )

    assert any("IN ('Books', 'Home')" in candidate.sql for candidate in candidates)


def test_ml_ranker_orders_candidates_by_predicted_time():
    candidates = generate_rewrites(
        "SELECT product_id FROM products WHERE category = 'Books' OR category = 'Home'"
    )

    class Features:
        estimated_total_cost = 42.0

    class Plan:
        features = Features()

    ranked = rank_candidates(
        candidates,
        plan_loader=lambda sql: Plan(),
        predictor=lambda sql, plan, model_path: 20.0 if "IN" in sql else 30.0,
    )

    assert ranked[0].predicted_execution_time_ms == 20.0
