# Machine-Learning Documentation

## Pipeline overview

The model predicts SQL execution time in milliseconds from features available before execution. The target is measured by controlled PostgreSQL benchmarks, not generated or fabricated values.

## Dataset preparation

`experiments/benchmark.py` currently runs 18 curated read-only query templates with three parameter sets each. The workload covers filters, joins, aggregations, date analysis, subqueries, window ranking, and pagination. Each case is executed five times by default, and the median `Execution Time` from PostgreSQL's `EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)` is stored.

Generated files:

- `experiments/results/benchmark_dataset.csv`: model records.
- `experiments/results/benchmark_results.csv`: benchmark details, planning time, repetitions, and median buffer statistics.

`dataset_builder.py` combines:

- SQL structural features from SQLGlot.
- Estimated plan features from `EXPLAIN (FORMAT JSON)`.
- The measured median execution time as the target.

The actual execution-time target is not in `MODEL_FEATURE_COLUMNS`. Query literals are replaced with placeholders for a stable query-template hash. `load_dataset()` validates required columns and rejects missing or non-numeric targets.

## Feature schema

Query features include query type, table count, joins, predicates, aggregations, grouping, sorting, subqueries, selected columns, complexity score, and boolean complexity indicators.

Plan features include estimated startup/total cost, estimated rows and width, plan depth, scan counts, join algorithm counts, sort count, and aggregate count.

The categorical `query_type` feature is one-hot encoded. Numeric features use median imputation and scaling. The persisted bundle stores the exact feature schema, and `predict.py` rejects schema mismatches.

## Grouped evaluation

`train_model.py` uses `GroupShuffleSplit` with `query_template_hash` groups. This prevents records from the same query template from being placed in both training and test sets, reducing template leakage.

Training requires at least 12 records across four templates and at least two records in the holdout. If insufficient data exists, training stops with an informative message and does not fabricate a model.

## Algorithms

### DecisionTreeRegressor

A decision tree recursively partitions feature space into regions and predicts a value in each leaf. It is easy to interpret and provides a useful baseline, but it can overfit. The implementation limits depth to 8 and requires at least two samples per leaf.

### RandomForestRegressor

Random Forest trains many randomized decision trees and averages their predictions. It generally reduces the variance of a single tree and is the project's required primary algorithm. The implementation uses 200 trees, a fixed random seed, one worker for reliable Windows execution, and the default minimum leaf size.

### GradientBoostingRegressor

Gradient Boosting builds trees sequentially, with each new tree focusing on previous residual errors. It can model nonlinear relationships effectively but may overfit small noisy datasets and is more sensitive to configuration. The implementation uses a fixed seed and 100 estimators.

The training script compares all three models and currently selects the lowest-MAE model for persistence. On the current small dataset this selected Gradient Boosting. Random Forest remains the primary algorithm specified for the project and should be retained as the main research baseline in expanded experiments.

## Actual evaluation results

The saved `machine_learning/models/model_comparison.csv` currently contains:

| Model | MAE | RMSE | R² |
|---|---:|---:|---:|
| DecisionTreeRegressor | 1.7377 | 3.3487 | 0.3553 |
| RandomForestRegressor | 1.7028 | 3.3217 | 0.3656 |
| GradientBoostingRegressor | 1.7627 | 3.7005 | 0.2127 |

Random Forest currently has the lowest MAE and RMSE and the highest R² on the expanded dataset. The R² of 0.3656 still indicates that substantial execution-time variation is unexplained. The results are a development baseline from 72 records across 18 templates, so they must not be interpreted as production accuracy.

### Metrics

- **MAE** is the average absolute prediction error. Lower is better and is expressed in milliseconds here.
- **RMSE** is the square root of average squared error. Lower is better; it penalizes large errors more strongly than MAE.
- **R²** compares the model with a mean-target baseline. Higher is better; 1 is perfect, 0 is baseline-like, and negative values indicate performance worse than the baseline on the test split.

## Persistence and prediction

Training writes:

- `execution_time_model.joblib`: selected preprocessing pipeline and model.
- `training_report.json`: metrics, selected model, record count, template count, and feature importance.
- `model_comparison.csv`: model comparison table.

`predict.py` loads the bundle, builds only pre-execution features, checks the feature schema, and returns a predicted number of milliseconds. It never uses actual execution time as an input.

## Limitations

The dataset is small, the development database is small, and cache/configuration states are not comprehensively varied. The current evaluation is one grouped holdout split rather than cross-validation. More query templates, database sizes, index states, server configurations, and repeated experiments are required for a reliable research conclusion.
