"""Streamlit dashboard for the intelligent PostgreSQL query optimizer."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from execution_plan.explain_analyzer import PlanAnalysis, explain_query  # noqa: E402
from experiments.benchmark import QueryComparison, compare_queries  # noqa: E402
from database.metadata import table_columns  # noqa: E402
from machine_learning.predict import predict_execution_time  # noqa: E402
from optimizer.candidate_ranker import RankedCandidate, rank_candidates  # noqa: E402
from optimizer.recommendation_engine import Recommendation, recommend_for_database  # noqa: E402
from optimizer.query_rewriter import RewriteCandidate, generate_rewrites  # noqa: E402
from query_analyzer.query_parser import QueryAnalysis, SQLAnalysisError, analyze_sql  # noqa: E402


DATASET_PATH = ROOT / "experiments" / "results" / "benchmark_dataset.csv"
RESULTS_PATH = ROOT / "experiments" / "results" / "benchmark_results.csv"
MODEL_PATH = ROOT / "machine_learning" / "models" / "execution_time_model.joblib"
REPORT_PATH = ROOT / "machine_learning" / "models" / "training_report.json"


st.set_page_config(page_title="Intelligent SQL Query Optimizer", page_icon="📊", layout="wide")


def _load_csv(path: Path) -> pd.DataFrame:
    return pd.read_csv(path) if path.exists() else pd.DataFrame()


def _load_report() -> dict:
    if not REPORT_PATH.exists():
        return {}
    try:
        return json.loads(REPORT_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def _history() -> list[dict]:
    return st.session_state.setdefault("query_history", [])


def _analyze_query(query: str) -> None:
    try:
        analysis = analyze_sql(query)
        if analysis.query_type != "SELECT":
            raise SQLAnalysisError("The dashboard accepts SELECT statements only.")
        plan = explain_query(query)
        try:
            prediction = predict_execution_time(query, plan, MODEL_PATH)
        except (FileNotFoundError, ValueError, KeyError) as exc:
            prediction = None
            st.session_state["prediction_error"] = str(exc)
        try:
            recommendations = recommend_for_database(query, plan.features)
        except Exception as exc:  # database metadata should not break analysis display
            recommendations = []
            st.session_state["recommendation_error"] = str(exc)
        try:
            rewrites = generate_rewrites(query, table_columns())
        except Exception as exc:
            rewrites = []
            st.session_state["rewrite_error"] = str(exc)
        st.session_state.update(analysis=analysis, plan=plan, prediction=prediction, recommendations=recommendations, rewrites=rewrites)
        _history().insert(0, {
            "query": analysis.normalized_sql,
            "timestamp": pd.Timestamp.now(tz="UTC"),
            "predicted_ms": prediction,
            "recommendations": len(recommendations),
        })
    except (SQLAnalysisError, RuntimeError, OSError) as exc:
        st.error(str(exc))


def _render_analysis(analysis: QueryAnalysis) -> None:
    st.subheader("SQL structure")
    values = {
        "Query type": analysis.query_type,
        "Tables": ", ".join(analysis.tables) or "—",
        "Joins": analysis.number_of_joins,
        "WHERE conditions": analysis.number_of_where_conditions,
        "Aggregations": analysis.number_of_aggregations,
        "GROUP BY expressions": analysis.number_of_group_by_expressions,
        "ORDER BY expressions": analysis.number_of_order_by_expressions,
        "Subqueries": analysis.number_of_subqueries,
        "Complexity score": analysis.complexity_score,
    }
    columns = st.columns(5)
    for column, (label, value) in zip(columns * 2, list(values.items())[:10]):
        column.metric(label, value)
    if analysis.filter_expressions:
        st.write("Filters:", list(analysis.filter_expressions))


def _render_plan(plan: PlanAnalysis) -> None:
    features = plan.features
    st.subheader("Estimated PostgreSQL plan")
    metrics = st.columns(5)
    metrics[0].metric("Total cost", f"{features.estimated_total_cost:.2f}")
    metrics[1].metric("Estimated rows", f"{features.estimated_rows:,.0f}")
    metrics[2].metric("Plan depth", features.plan_tree_depth)
    metrics[3].metric("Sequential scans", features.sequential_scan_count)
    metrics[4].metric("Index scans", features.index_scan_count + features.index_only_scan_count)
    st.json(plan.plan_json)


def _render_recommendations(items: list[Recommendation]) -> None:
    st.subheader("Optimization recommendations")
    if not items:
        st.info("No recommendations were generated for this query.")
        return
    for number, item in enumerate(items, 1):
        with st.expander(f"{number}. {item.issue}"):
            st.write(item.explanation)
            st.write("**Improvement:**", item.improvement)
            st.write("**Expected benefit:**", item.expected_benefit)
            st.write("**Trade-off:**", item.tradeoff)
            if item.example_sql:
                st.code(item.example_sql, language="sql")


def page_overview() -> None:
    dataset = _load_csv(DATASET_PATH)
    results = _load_csv(RESULTS_PATH)
    report = _load_report()
    st.title("INTELLIGENT SQL QUERY OPTIMIZER")
    st.caption("Machine Learning-Based SQL Performance Prediction and Optimization Using PostgreSQL")
    cards = st.columns(5)
    cards[0].metric("Queries analyzed", len(_history()))
    cards[1].metric("Benchmark records", len(dataset))
    cards[2].metric("Recommendations", sum(item.get("recommendations", 0) for item in _history()))
    cards[3].metric("Model", report.get("selected_model", "Not trained"))
    average = results["median_execution_time_ms"].mean() if "median_execution_time_ms" in results else None
    cards[4].metric("Average measured ms", f"{average:.3f}" if pd.notna(average) else "—")
    st.info("Predictions are model estimates. Benchmark measurements are collected separately from controlled read-only queries.")
    if not results.empty:
        st.plotly_chart(px.bar(results, x="case_name", y="median_execution_time_ms", color="case_name", title="Median benchmark execution times"), use_container_width=True)


def page_analyzer() -> None:
    st.title("SQL Query Analyzer")
    query = st.text_area("Enter one read-only SELECT statement", value="SELECT product_id, price FROM products WHERE price > 100", height=160)
    if st.button("Analyze query", type="primary"):
        _analyze_query(query)
    analysis = st.session_state.get("analysis")
    if analysis:
        _render_analysis(analysis)
        if st.session_state.get("prediction") is not None:
            st.metric("Predicted execution time (ms)", f"{st.session_state['prediction']:.3f}")
        if st.session_state.get("prediction_error"):
            st.warning(f"Prediction unavailable: {st.session_state['prediction_error']}")
        rewrites: list[RewriteCandidate] = st.session_state.get("rewrites", [])
        st.subheader("Generated query alternatives")
        if not rewrites:
            st.info("No conservative rewrite candidate was generated for this query.")
        else:
            labels = [item.name for item in rewrites]
            selected = st.selectbox("Candidate to inspect or benchmark", labels)
            candidate = rewrites[labels.index(selected)]
            st.code(candidate.sql, language="sql")
            st.caption(f"{candidate.reason} Risk: {candidate.risk}")
            col_rank, col_compare = st.columns(2)
            if col_rank.button("Rank candidates with ML"):
                try:
                    st.session_state["ranked_candidates"] = rank_candidates(rewrites, model_path=MODEL_PATH)
                except Exception as exc:
                    st.error(f"ML ranking unavailable: {exc}")
            if col_compare.button("Run before-and-after benchmark"):
                try:
                    st.session_state["query_comparison"] = compare_queries(analysis.normalized_sql, candidate.sql)
                except Exception as exc:
                    st.error(f"Benchmark failed: {exc}")
            ranked: list[RankedCandidate] = st.session_state.get("ranked_candidates", [])
            if ranked:
                st.write("ML ranking (lowest predicted time first)")
                st.dataframe(pd.DataFrame([
                    {"candidate": item.candidate.name, "predicted_ms": item.predicted_execution_time_ms, "plan_cost": item.estimated_plan_cost}
                    for item in ranked
                ]), use_container_width=True, hide_index=True)
            comparison: QueryComparison | None = st.session_state.get("query_comparison")
            if comparison:
                st.subheader("Measured before-and-after performance")
                metrics = st.columns(4)
                metrics[0].metric("Original median (ms)", f"{comparison.original_median_ms:.3f}")
                metrics[1].metric("Candidate median (ms)", f"{comparison.optimized_median_ms:.3f}")
                metrics[2].metric("Improvement", f"{comparison.improvement_percent:.2f}%")
                metrics[3].metric("Equivalent result", "Yes" if comparison.equivalent_results else "No")
                if not comparison.equivalent_results:
                    st.error("The candidate returned different columns or rows; do not use it as a replacement.")


def page_plan() -> None:
    st.title("Execution Plan Analyzer")
    plan = st.session_state.get("plan")
    if plan:
        _render_plan(plan)
    else:
        st.info("Analyze a SELECT query first.")


def page_recommendations() -> None:
    st.title("Optimization Recommendations")
    _render_recommendations(st.session_state.get("recommendations", []))


def page_benchmarks() -> None:
    st.title("Benchmark Results")
    results = _load_csv(RESULTS_PATH)
    if results.empty:
        st.info("No benchmark results are available yet.")
        return
    st.dataframe(results, use_container_width=True, hide_index=True)
    st.plotly_chart(px.bar(results, x="case_name", y="median_execution_time_ms", color="case_name", title="Median execution time by benchmark case"), use_container_width=True)
    st.caption("These are controlled benchmark measurements, not model predictions.")


def page_model() -> None:
    st.title("Model Evaluation")
    report = _load_report()
    if not report:
        st.info("Train a model after collecting benchmark records.")
        return
    metrics = pd.DataFrame(report.get("metrics", {})).T.reset_index(names="model")
    st.dataframe(metrics, use_container_width=True, hide_index=True)
    st.plotly_chart(px.bar(metrics, x="model", y=["MAE", "RMSE"], barmode="group", title="Model error comparison"), use_container_width=True)
    importance = pd.DataFrame(report.get("feature_importance", [])).head(15)
    if not importance.empty:
        st.plotly_chart(px.bar(importance.sort_values("importance"), x="importance", y="feature", orientation="h", title="Top feature importances"), use_container_width=True)
    st.warning("Metrics are based on the currently collected benchmark dataset and should be re-evaluated as more templates and database states are added.")


def page_history() -> None:
    st.title("Query History")
    history = _history()
    if history:
        st.dataframe(pd.DataFrame(history), use_container_width=True, hide_index=True)
    else:
        st.info("No queries analyzed in this dashboard session.")


def main() -> None:
    pages = {
        "Dashboard Overview": page_overview,
        "SQL Query Analyzer": page_analyzer,
        "Execution Plan Analyzer": page_plan,
        "Optimization Recommendations": page_recommendations,
        "Benchmark Results": page_benchmarks,
        "Model Evaluation": page_model,
        "Query History": page_history,
    }
    choice = st.sidebar.radio("Navigation", list(pages))
    st.sidebar.caption("PostgreSQL optimizer remains unchanged; recommendations require user review.")
    pages[choice]()


if __name__ == "__main__":
    main()
