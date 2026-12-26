# Complete Technical Documentation

## 1. Project overview

### Title

**Machine Learning-Based Intelligent SQL Query Optimization and Performance Prediction Using PostgreSQL**

### Purpose

The project studies how SQL structure and PostgreSQL's estimated execution plan can support execution-time prediction and explainable optimization advice. It complements PostgreSQL's native optimizer; it does not replace or modify it.

### Problem statement

SQL performance depends on predicates, joins, aggregations, data volume, indexes, and the selected execution plan. A developer may see that a query is slow without knowing whether the cause is a sequential scan, join strategy, sort, or aggregation. The system provides structured analysis, a predicted execution-time estimate, controlled measurements, and recommendations that can be reviewed by a database expert.

### Objectives

1. Create a realistic PostgreSQL ecommerce dataset.
2. Parse SQL with SQLGlot.
3. Extract estimated PostgreSQL plan features.
4. Build a leakage-safe execution-time prediction pipeline.
5. Compare Decision Tree, Random Forest, and Gradient Boosting regressors.
6. Generate non-destructive index and SQL review recommendations.
7. Collect reproducible benchmark results.
8. Present results in a Streamlit dashboard.
9. Generate, rank, and validate candidate query improvements.

### Target users and applications

The primary user is an M.Tech student or database engineer studying query performance. Potential applications include database education, workload exploration, pre-execution query triage, and experimental comparison of index states. It is not a production autonomous tuning service.

## 2. Technology stack

| Technology | Role |
|---|---|
| Python | Application and experiment code |
| PostgreSQL | Relational database and native query optimizer |
| Psycopg 3 | PostgreSQL connectivity and `COPY` loading |
| SQLGlot | PostgreSQL SQL parsing and AST analysis |
| Pandas/NumPy | Dataset manipulation and numerical operations |
| Scikit-learn | Regression models, preprocessing, splitting, metrics |
| Joblib | Model persistence |
| Streamlit | Interactive dashboard |
| Plotly | Dashboard charts |
| Pytest | Automated tests |

## 3. Implemented phases

### Phase 1 — Database setup

**Objective:** Build a working ecommerce PostgreSQL database.

**Files:** `database/schema.sql`, `database/db_connection.py`, `database/generate_data.py`, `database/seed_data.py`, `database/verify.py`, and root `db_connection.py`.

**Implementation:** The schema creates four related tables with constraints and foreign keys. Generators produce deterministic rows. `seed_data.py` uses PostgreSQL `COPY`, recalculates totals, and repairs orders with no items. `verify.py` performs read-only counts and referential checks.

**Result:** The development database was verified with 1,000 customers, 250 products, 5,000 orders, and 10,662 order items, with no orphan records and no orders without items.

**Status:** Implemented. Larger datasets are configurable. A destructive `--replace` option exists and must be used intentionally.

### Phase 2 — SQL query analyzer

**Objective:** Extract structural query features without executing SQL.

**Files:** `query_analyzer/query_parser.py`, `query_analyzer/query_features.py`.

**Implementation:** `analyze_sql()` uses SQLGlot to parse exactly one statement and returns `QueryAnalysis`. It counts tables, joins, predicates, aggregations, grouping, sorting, subqueries, selected columns, and computes a complexity score. `analysis_to_features()` produces scalar model features.

**Safety:** Empty, invalid, and multi-statement input is rejected. Parsing itself has no database side effects.

**Status:** Implemented and tested.

### Phase 3 — PostgreSQL plan analyzer

**Objective:** Extract estimated plan data before query execution.

**Files:** `execution_plan/explain_analyzer.py`, `execution_plan/plan_extractor.py`.

**Implementation:** `explain_query()` accepts one `SELECT`, sets a statement timeout, and runs `EXPLAIN (FORMAT JSON)`. Recursive traversal counts scan types, joins, sorts, aggregates, relation names, and plan depth. No `EXPLAIN ANALYZE` is used here.

**Status:** Implemented and tested against both fixture JSON and the live database.

### Phase 4 — Benchmark dataset and ML pipeline

**Objective:** Create real target values and compare regressors.

**Files:** `machine_learning/dataset_builder.py`, `evaluate_model.py`, `train_model.py`, `predict.py`.

**Implementation:** Benchmark records combine pre-execution query/plan features with measured median execution time. Grouped splitting prevents template leakage. Three regressors are trained and evaluated. A persisted bundle includes the model, feature schema, model name, timestamp, metrics, and feature importance.

**Status:** Implemented. Current evaluation is a small baseline and has limited predictive strength.

### Phase 5 — Optimization recommendation engine

**Objective:** Produce explainable, non-destructive optimization advice.

**Files:** `optimizer/index_recommender.py`, `optimizer/query_rewriter.py`, `optimizer/recommendation_engine.py`, `database/metadata.py`.

**Implementation:** The engine identifies unindexed filter/join columns, sequential scans on relations above a configurable row threshold, sort operations, aggregation operations, `SELECT *`, and nested subqueries. It returns structured issues, explanations, example SQL, expected benefits, and trade-offs. `optimizer/query_rewriter.py` now generates explicit-projection and same-column OR-to-IN alternatives where the transformation is locally safe. Candidates include a reason and risk note and are never applied automatically.

**Status:** Implemented for conservative query rewrites. Result equivalence is checked when a user runs a candidate benchmark.

### Candidate ranking and performance validation

**Objective:** Select promising alternatives with ML and demonstrate measured performance changes.

**Files:** `optimizer/candidate_ranker.py`, `experiments/benchmark.py`, and `dashboard/app.py`.

**Implementation:** Each generated candidate receives a new `EXPLAIN (FORMAT JSON)` plan and the persisted execution-time model predicts its latency. Candidates are ranked from lowest predicted time to highest. The explicit benchmark path fetches both result sets for an equivalence check, then measures each query repeatedly with `EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)` in a read-only transaction. It reports median times and percentage improvement.

**Safety:** Only one `SELECT` statement is accepted; a statement timeout is applied; no index or schema mutation is performed. A faster candidate with different results is marked invalid for replacement.

### Phase 6 — Controlled benchmarking

**Objective:** Collect reproducible actual execution measurements.

**Files:** `experiments/benchmark.py`, `experiments/results/benchmark_dataset.csv`, `experiments/results/benchmark_results.csv`.

**Implementation:** Six internal read-only templates with three parameter sets each are analyzed, planned, and executed five times. The collector records median execution time, planning time, shared buffer hits/reads, repetition count, query, parameters, and index state. The transaction is set read-only. Only curated cases are sent to `EXPLAIN ANALYZE`.

**Result:** 72 records are now present from the expanded benchmark workload. The latest full collection used 18 templates, three parameter sets per template, and five repetitions per case, for 270 controlled executions in that run. The original six templates were collected in an earlier run as well, so the CSV contains repeated observations for those templates.

**Status:** Implemented for the development workload. Cold-cache experiments, optimized-query equivalence checks, and write-impact studies are not implemented.

### Phase 7 — Streamlit dashboard

**Objective:** Provide an interactive academic/research interface.

**Files:** `dashboard/app.py`, `dashboard/__init__.py`.

**Implementation:** The dashboard has overview, SQL analyzer, plan analyzer, recommendations, benchmark results, model evaluation, and query history sections. Query analysis accepts only `SELECT`; it requests an estimated plan, optionally predicts time from the saved model, and displays recommendations. Plotly charts show benchmark times and model metrics.

**Status:** Implemented and startup-validated. Query history currently lives in Streamlit session state rather than a persistent history table.

## 4. Data and execution flow

1. PostgreSQL stores the ecommerce relations.
2. A user enters one `SELECT` in Streamlit.
3. SQLGlot extracts structural features.
4. PostgreSQL returns an estimated JSON plan.
5. The plan is recursively converted to scalar features.
6. The persisted model predicts milliseconds if available.
7. Rule-based logic reads plan and metadata information to generate recommendations.
8. The rewrite engine creates conservative alternatives.
9. The candidate ranker predicts each alternative from its estimated plan.
10. An explicit benchmark measures the original and selected alternative and checks result equivalence.
11. The dashboard displays results and caveats.

## 5. Outputs and artifacts

| Artifact | Purpose |
|---|---|
| `experiments/results/benchmark_dataset.csv` | Training records and targets |
| `experiments/results/benchmark_results.csv` | Detailed benchmark measurements |
| `machine_learning/models/execution_time_model.joblib` | Persisted selected model |
| `machine_learning/models/model_comparison.csv` | MAE, RMSE, and R² by model |
| `machine_learning/models/training_report.json` | Metrics, selected model, groups, feature importance |

## 6. Security and safety decisions

- Credentials are loaded from environment variables.
- SQL parsing uses SQLGlot rather than regular expressions alone.
- Dashboard input is restricted to one `SELECT`.
- Estimated plans use a statement timeout.
- Arbitrary user queries are never sent to `EXPLAIN ANALYZE`; only a user-triggered, validated candidate comparison is measured.
- Index suggestions are not executed.
- No component modifies PostgreSQL's native optimizer.

## 7. Current limitations

The benchmark dataset is still small and represents one local PostgreSQL state. The model's R² remains limited. Query history is session-only. There is no persistent benchmark database table, authentication, cold-cache orchestration, or production deployment configuration. Generated rewrites cover conservative patterns rather than general SQL synthesis.

See [FUTURE_SCOPE.md](FUTURE_SCOPE.md) for proposed improvements.
