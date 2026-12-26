# Limitations and Future Scope

## Current limitations

1. The benchmark dataset currently contains 72 records across 18 templates, which is larger than the initial baseline but still small for a general performance model.
2. The current development database is small compared with the intended 100,000-customer and 500,000-order experiment scale.
3. Model evaluation uses one grouped holdout split rather than repeated cross-validation.
4. The current R² is low, so predictions should be treated as baseline estimates.
5. Benchmark collection uses warm local execution and does not orchestrate cold-cache measurements.
6. The dashboard stores query history only in Streamlit session state.
7. Recommendations are rule-based and advisory.
8. SQL rewrite suggestions are deliberately conservative and do not validate result equivalence automatically.
9. The dashboard does not yet provide a complete user-approved original-versus-optimized benchmark workflow.
10. There is no authentication, multi-user deployment configuration, or persistent benchmark-results table.

## Recommended future work

### Dataset and experiments

- Scale the ecommerce database gradually to the target row counts.
- Add more query templates and parameter distributions.
- Record database configuration, PostgreSQL version, index state, and hardware metadata for every run.
- Add controlled cold-cache and warm-cache protocols where operationally safe.
- Repeat each experiment across multiple database states and days.
- Persist benchmark results in PostgreSQL as well as CSV.

### Machine learning

- Keep Random Forest as the primary research model and report comparison models separately.
- Use repeated grouped cross-validation and confidence intervals.
- Tune hyperparameters with a validation strategy that preserves query-template groups.
- Add richer plan features, relation statistics, selectivity estimates, and database configuration features.
- Investigate quantile regression or prediction intervals instead of a single point estimate.
- Monitor model drift when data volume, indexes, or PostgreSQL settings change.

### Recommendation quality

- Rank recommendations by estimated benefit, selectivity, table size, and workload frequency.
- Generate composite multi-column index candidates only when predicate/order patterns justify them.
- Validate SQL rewrites by comparing result sets, row counts, NULL behavior, and duplicate semantics.
- Add a user approval workflow and record whether a recommendation helped, was neutral, or was harmful.

### Dashboard and deployment

- Persist query history and benchmark metadata in PostgreSQL.
- Add role-based access and a read-only database account.
- Add side-by-side original/optimized benchmark controls with explicit approval.
- Add authentication, configuration management, logging, and health checks.
- Package the application for reproducible deployment.

These are proposed improvements; they are not claimed as implemented features.
