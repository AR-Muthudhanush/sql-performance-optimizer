from datetime import datetime, timezone
from pathlib import Path
import shutil

import pandas as pd
import pytest

from execution_plan.plan_extractor import PlanFeatures
from machine_learning.dataset_builder import MODEL_FEATURE_COLUMNS, build_record, load_dataset, model_features
from machine_learning.evaluate_model import regression_metrics
from machine_learning.train_model import InsufficientTrainingData, train_models


def sample_plan() -> PlanFeatures:
    return PlanFeatures(1.0, 10.0, 10.0, 64.0, 2, 1, 0, 0, 0, 0, 0, 0, 1, 0, ("products",))


def test_dataset_record_excludes_target_from_model_features():
    record = build_record("SELECT product_id FROM products", sample_plan(), 12.5, recorded_at=datetime.now(timezone.utc))

    assert record["actual_execution_time_ms"] == 12.5
    assert "actual_execution_time_ms" not in MODEL_FEATURE_COLUMNS
    assert list(model_features(pd.DataFrame([record])).columns) == MODEL_FEATURE_COLUMNS


def test_metrics_are_calculated():
    metrics = regression_metrics([10, 20, 30], [12, 18, 33])

    assert metrics["MAE"] > 0
    assert metrics["RMSE"] >= metrics["MAE"]
    assert "R2" in metrics


def test_training_requires_realistic_number_of_template_groups():
    root = Path("tests/.tmp_ml_training")
    try:
        root.mkdir(parents=True, exist_ok=True)
        path = root / "dataset.csv"
        record = build_record("SELECT product_id FROM products", sample_plan(), 10.0)
        pd.DataFrame([record] * 3).to_csv(path, index=False)

        with pytest.raises(InsufficientTrainingData):
            train_models(path, root / "models")
    finally:
        shutil.rmtree(root, ignore_errors=True)


def test_dataset_loader_rejects_missing_columns():
    root = Path("tests/.tmp_ml_loader")
    try:
        root.mkdir(parents=True, exist_ok=True)
        path = root / "bad.csv"
        pd.DataFrame({"actual_execution_time_ms": [1.0]}).to_csv(path, index=False)

        with pytest.raises(ValueError, match="missing columns"):
            load_dataset(path)
    finally:
        shutil.rmtree(root, ignore_errors=True)
