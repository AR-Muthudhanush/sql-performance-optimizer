# System Architecture

## Architectural overview

The application is a Python modular system around PostgreSQL. The dashboard calls analysis services; those services parse SQL, request an estimated PostgreSQL plan, prepare model features, load a persisted model, and generate recommendations. Benchmark collection is intentionally separate and uses only curated read-only queries.

```mermaid
flowchart LR
    U[User] --> D[Streamlit dashboard]
    D --> QA[SQLGlot query analyzer]
    D --> EP[EXPLAIN plan analyzer]
    D --> ML[Persisted ML predictor]
    D --> OR[Recommendation engine]
    QA --> EP
    EP --> PG[(PostgreSQL ecommerce)]
    OR --> META[PostgreSQL metadata]
    ML --> ART[Joblib model bundle]
    B[Benchmark collector] --> PG
    B --> CSV[Benchmark CSV files]
    CSV --> T[Training pipeline]
    T --> ART
```

## Query-analysis workflow

```mermaid
sequenceDiagram
    participant User
    participant Dashboard
    participant SQLGlot
    participant PostgreSQL
    participant Model
    participant Rules

    User->>Dashboard: Submit one SELECT statement
    Dashboard->>SQLGlot: Parse and extract structure
    Dashboard->>PostgreSQL: EXPLAIN (FORMAT JSON)
    PostgreSQL-->>Dashboard: Estimated plan JSON
    Dashboard->>Model: Predict from query and plan features
    Dashboard->>Rules: Inspect plan and index metadata
    Rules-->>Dashboard: Explainable recommendations
    Dashboard-->>User: Analysis, estimate, plan, recommendations
```

The dashboard does not use `EXPLAIN ANALYZE` for user-submitted input. `EXPLAIN ANALYZE` is restricted to the curated benchmark collector.

## Database interaction

```mermaid
flowchart TD
    C[database.db_connection] -->|Psycopg 3| PG[(ecommerce database)]
    S[seed_data.py] --> C
    V[verify.py] --> C
    M[metadata.py] --> C
    E[explain_analyzer.py] --> C
    B[benchmark.py] --> C
    PG --> T1[customers]
    PG --> T2[products]
    PG --> T3[orders]
    PG --> T4[order_items]
```

Connections use `python-dotenv` and environment variables. The connection factory closes connections through a context manager.

## Machine-learning training pipeline

```mermaid
flowchart LR
    Q[Curated SELECT templates] --> B[benchmark.py]
    B --> P[Estimated EXPLAIN JSON]
    B --> A[Controlled EXPLAIN ANALYZE]
    P --> F[Pre-execution features]
    A --> Y[Median actual time target]
    F --> DS[benchmark_dataset.csv]
    Y --> DS
    DS --> G[GroupShuffleSplit by query template]
    G --> PRE[Imputation and encoding]
    PRE --> DT[Decision Tree]
    PRE --> RF[Random Forest]
    PRE --> GB[Gradient Boosting]
    DT --> E[Metrics]
    RF --> E
    GB --> E
    E --> J[Joblib model bundle and reports]
```

Actual execution time is the target and is excluded from model features. Estimated plan fields are collected before execution.

## Prediction and recommendation workflow

```mermaid
flowchart TD
    Q[SELECT query] --> A[analyze_sql]
    A --> P[explain_query]
    P --> X[PlanFeatures]
    A --> F[Query features]
    X --> M[Fixed feature schema]
    F --> M
    M --> L[Load Joblib model]
    L --> R[Predicted milliseconds]
    P --> O[Recommendation rules]
    O --> I[Index and SQL review suggestions]
```

## Component responsibilities

| Component | Responsibility |
|---|---|
| `database` | Connection, schema, data generation, seeding, verification, metadata |
| `query_analyzer` | SQLGlot parsing and structural features |
| `execution_plan` | Estimated PostgreSQL plan collection and recursive feature extraction |
| `experiments` | Controlled real benchmark collection |
| `machine_learning` | Dataset records, training, evaluation, persistence, prediction |
| `optimizer` | Non-destructive rule-based recommendations |
| `dashboard` | Streamlit presentation and user interaction |
| `tests` | Unit and integration-style validation |
