"""Evaluation and feature-importance helpers for execution-time models."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score


def regression_metrics(actual: Any, predicted: Any) -> dict[str, float]:
    """Calculate the required regression metrics in milliseconds where applicable."""

    actual_values = np.asarray(actual, dtype=float)
    predicted_values = np.asarray(predicted, dtype=float)
    return {
        "MAE": float(mean_absolute_error(actual_values, predicted_values)),
        "RMSE": float(np.sqrt(mean_squared_error(actual_values, predicted_values))),
        "R2": float(r2_score(actual_values, predicted_values)),
    }


def feature_importance_frame(pipeline, feature_names: list[str] | None = None) -> pd.DataFrame:
    """Return feature importances from a fitted tree-based preprocessing pipeline."""

    estimator = pipeline.named_steps["model"]
    if not hasattr(estimator, "feature_importances_"):
        return pd.DataFrame(columns=["feature", "importance"])
    names = feature_names or list(pipeline.named_steps["preprocessor"].get_feature_names_out())
    return pd.DataFrame({"feature": names, "importance": estimator.feature_importances_}).sort_values("importance", ascending=False, ignore_index=True)
