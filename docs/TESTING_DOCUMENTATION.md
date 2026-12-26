# Testing and Validation Documentation

## Framework and command

Tests use Pytest and are stored in `tests/`.

```powershell
.\venv\Scripts\python.exe -m pytest -p no:cacheprovider tests -q
```

The latest run completed with:

```text
20 passed
```

## Test files

### `test_query_analyzer.py`

Validates joins, filters, aggregations, grouping, sorting, subqueries, `SELECT *`, write-statement classification, scalar feature conversion, invalid SQL, and multiple-statement rejection.

### `test_execution_plan.py`

Validates recursive plan traversal using fixture JSON, invalid plan rejection, write-query rejection, and a live PostgreSQL estimated plan.

### `test_machine_learning.py`

Validates target exclusion from model features, metric calculation, insufficient template-group handling, and dataset missing-column validation. The Phase 4 subset consisted of 4 tests; the complete suite includes later optimizer and dashboard tests.

### `test_optimizer.py`

Validates filter-index suggestions, `SELECT *` review suggestions, suppression of already-existing indexes, and join-column candidates.

### `test_dashboard.py`

Validates dashboard entrypoint existence and Python compilation without starting an interactive browser session.

## Validation levels

- **Unit-level:** parser, feature extraction, metrics, dataset validation, and recommendation rules.
- **Integration-style:** live PostgreSQL plan extraction and database-backed plan analysis.
- **Startup validation:** Streamlit was launched headlessly and reported a local URL successfully.

## Error-handling behavior tested or implemented

- Invalid and empty SQL raises `SQLAnalysisError`.
- Multiple SQL statements are rejected.
- Non-`SELECT` queries are rejected by plan analysis and dashboard analysis.
- Invalid plan JSON raises `ValueError`.
- Missing benchmark files and columns are reported.
- Insufficient benchmark data prevents training.
- Model feature-schema mismatches prevent prediction.
- Missing model files are handled by the dashboard as unavailable predictions.

## Known testing limitations

The test suite does not prove equivalence of arbitrary rewritten queries because the project does not automatically rewrite queries. It also does not perform large-scale load testing, cold-cache testing, or production security testing. Benchmark measurements are controlled experiments on the local development database.
