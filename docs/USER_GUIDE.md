# User and Execution Guide

## Prerequisites

- Windows PowerShell.
- Python compatible with the existing `D:\ecommerce\venv`.
- PostgreSQL running on `localhost:5432`.
- PostgreSQL database `ecommerce` and a user with access.

## Configure the connection

Create or edit `D:\ecommerce\.env` with:

```text
DB_HOST=localhost
DB_PORT=5432
DB_NAME=ecommerce
DB_USER=postgres
DB_PASSWORD=your_password
```

Do not commit `.env`. The inspected repository did not contain `.env.example`; the values above are the expected configuration.

## Install dependencies

```powershell
Set-Location D:\ecommerce
.\venv\Scripts\Activate.ps1
.\venv\Scripts\python.exe -m pip install -r requirements.txt
```

## Initialize and verify the database

```powershell
.\venv\Scripts\python.exe -m database.seed_data
.\venv\Scripts\python.exe -m database.verify
```

The seed command is idempotent for an already-populated development database. Do not use `--replace` unless a destructive reset is explicitly intended:

```powershell
.\venv\Scripts\python.exe -m database.seed_data --replace
```

## Generate real benchmark data

The collector runs only the curated templates in `experiments/benchmark.py`:

```powershell
.\venv\Scripts\python.exe -m experiments.benchmark --repetitions 5
```

Output:

- `experiments/results/benchmark_dataset.csv`
- `experiments/results/benchmark_results.csv`

## Train the models

```powershell
.\venv\Scripts\python.exe -m machine_learning.train_model
```

Output:

- `machine_learning/models/execution_time_model.joblib`
- `machine_learning/models/model_comparison.csv`
- `machine_learning/models/training_report.json`

If the dataset has fewer than 12 records or fewer than four query-template groups, training stops with an informative message.

## Run the dashboard

```powershell
.\venv\Scripts\streamlit.exe run dashboard\app.py
```

Open `http://localhost:8501`. Select a page from the sidebar:

- **Dashboard Overview:** benchmark and model summary.
- **SQL Query Analyzer:** enter one read-only `SELECT` and inspect structure.
- **Generated query alternatives:** inspect conservative candidates such as replacing `SELECT *` with an explicit projection or combining same-column equality predicates into `IN`.
- **Execution Plan Analyzer:** inspect estimated cost, rows, scan counts, and raw JSON.
- **Optimization Recommendations:** review advisory index and SQL suggestions.
- **ML candidate ranking:** rank generated alternatives by the persisted model's predicted execution time after each candidate receives a fresh estimated plan.
- **Before-and-after benchmark:** execute the original and selected candidate in a read-only transaction, collect repeated `EXPLAIN ANALYZE` timings, and check that their returned columns and rows are equivalent.
- **Benchmark Results:** inspect measured median times and chart.
- **Model Evaluation:** inspect model metrics and feature importance.
- **Query History:** inspect analyses from the current dashboard session.

The dashboard does not automatically create indexes or apply rewrites. The before-and-after action executes only validated single-statement `SELECT` queries, uses a statement timeout, and must be run explicitly by the user. Predictions are estimates; only the benchmark can demonstrate an observed improvement.

## Run tests

```powershell
.\venv\Scripts\python.exe -m pytest -p no:cacheprovider tests -q
```

The latest repository validation produced 20 passing tests. The `-p no:cacheprovider` option avoids a Windows permission issue encountered with Pytest's cache directory in this environment.
