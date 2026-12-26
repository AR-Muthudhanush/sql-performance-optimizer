"""Load a persisted model and predict from pre-execution features."""

from __future__ import annotations

from pathlib import Path

import joblib
import pandas as pd

from execution_plan.explain_analyzer import PlanAnalysis
from machine_learning.dataset_builder import build_record, model_features


def predict_execution_time(query: str, plan: PlanAnalysis, model_path: str | Path = "machine_learning/models/execution_time_model.joblib") -> float:
    """Return a model estimate in milliseconds; never uses actual execution data."""

    bundle = joblib.load(model_path)
    expected_schema = bundle.get("feature_schema", [])
    record = build_record(query, plan, actual_execution_time_ms=0.0)
    frame = model_features(pd.DataFrame([record]))
    if list(frame.columns) != list(expected_schema):
        raise ValueError("The model feature schema does not match the current application schema.")
    return float(bundle["model"].predict(frame)[0])
