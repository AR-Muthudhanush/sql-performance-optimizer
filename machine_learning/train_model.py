"""Train and persist execution-time prediction models."""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.model_selection import GroupShuffleSplit
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.tree import DecisionTreeRegressor

from machine_learning.dataset_builder import MODEL_FEATURE_COLUMNS, load_dataset, model_features
from machine_learning.evaluate_model import feature_importance_frame, regression_metrics


class InsufficientTrainingData(ValueError):
    """Raised when a real benchmark dataset cannot support a reliable split."""


@dataclass(frozen=True)
class TrainingReport:
    metrics: dict[str, dict[str, float]]
    selected_model: str
    record_count: int
    template_group_count: int
    feature_importance: list[dict[str, Any]]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _pipeline(model) -> Pipeline:
    categorical = ["query_type"]
    numeric = [column for column in MODEL_FEATURE_COLUMNS if column not in categorical]
    preprocessor = ColumnTransformer([
        ("numeric", Pipeline([
            ("imputer", SimpleImputer(strategy="median")),
            ("scale", StandardScaler()),
        ]), numeric),
        ("categorical", Pipeline([
            ("imputer", SimpleImputer(strategy="most_frequent")),
            ("onehot", OneHotEncoder(handle_unknown="ignore", sparse_output=False)),
        ]), categorical),
    ])
    return Pipeline([("preprocessor", preprocessor), ("model", model)])


def train_models(dataset_path: str | Path, model_dir: str | Path = "machine_learning/models") -> TrainingReport:
    """Train three regressors using a query-template-grouped holdout split."""

    frame = load_dataset(dataset_path)
    groups = frame["query_template_hash"].astype(str)
    if len(frame) < 12 or groups.nunique() < 4:
        raise InsufficientTrainingData(
            f"Need at least 12 benchmark records across 4 query templates; found {len(frame)} records across {groups.nunique()} templates."
        )
    splitter = GroupShuffleSplit(n_splits=1, test_size=0.25, random_state=42)
    train_idx, test_idx = next(splitter.split(frame, groups=groups))
    train_frame, test_frame = frame.iloc[train_idx], frame.iloc[test_idx]
    if len(test_frame) < 2:
        raise InsufficientTrainingData("The grouped holdout contains fewer than two test records.")

    models = {
        "DecisionTreeRegressor": DecisionTreeRegressor(max_depth=8, min_samples_leaf=2, random_state=42),
        # Single-worker mode is more reliable in restricted Windows environments.
        "RandomForestRegressor": RandomForestRegressor(n_estimators=200, min_samples_leaf=1, random_state=42, n_jobs=1),
        "GradientBoostingRegressor": GradientBoostingRegressor(random_state=42, n_estimators=100),
    }
    x_train, x_test = model_features(train_frame), model_features(test_frame)
    y_train, y_test = train_frame["actual_execution_time_ms"], test_frame["actual_execution_time_ms"]
    fitted: dict[str, Pipeline] = {}
    metrics: dict[str, dict[str, float]] = {}
    for name, estimator in models.items():
        pipeline = _pipeline(estimator)
        pipeline.fit(x_train, y_train)
        fitted[name] = pipeline
        metrics[name] = regression_metrics(y_test, pipeline.predict(x_test))
    selected_name = min(metrics, key=lambda name: metrics[name]["MAE"])
    selected_pipeline = fitted[selected_name]
    output_dir = Path(model_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    report = TrainingReport(
        metrics=metrics,
        selected_model=selected_name,
        record_count=len(frame),
        template_group_count=int(groups.nunique()),
        feature_importance=feature_importance_frame(selected_pipeline).to_dict("records"),
    )
    bundle = {
        "model": selected_pipeline,
        "feature_schema": MODEL_FEATURE_COLUMNS,
        "model_name": selected_name,
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "report": report.to_dict(),
    }
    joblib.dump(bundle, output_dir / "execution_time_model.joblib")
    (output_dir / "training_report.json").write_text(json.dumps(report.to_dict(), indent=2), encoding="utf-8")
    pd.DataFrame.from_dict(metrics, orient="index").rename_axis("model").reset_index().to_csv(output_dir / "model_comparison.csv", index=False)
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", default="experiments/results/benchmark_dataset.csv")
    parser.add_argument("--model-dir", default="machine_learning/models")
    args = parser.parse_args()
    try:
        report = train_models(args.dataset, args.model_dir)
    except (FileNotFoundError, InsufficientTrainingData, ValueError) as exc:
        print(f"Model training not completed: {exc}")
        raise SystemExit(1) from exc
    print(json.dumps(report.to_dict(), indent=2))


if __name__ == "__main__":
    main()
