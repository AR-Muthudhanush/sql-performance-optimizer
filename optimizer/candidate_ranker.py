"""ML ranking for generated SQL alternatives."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable

from execution_plan.explain_analyzer import PlanAnalysis, explain_query
from machine_learning.predict import predict_execution_time
from optimizer.query_rewriter import RewriteCandidate


@dataclass(frozen=True)
class RankedCandidate:
    candidate: RewriteCandidate
    predicted_execution_time_ms: float
    estimated_plan_cost: float


def rank_candidates(
    candidates: Iterable[RewriteCandidate],
    *,
    model_path: str | Path = "machine_learning/models/execution_time_model.joblib",
    plan_loader: Callable[[str], PlanAnalysis] = explain_query,
    predictor: Callable[[str, PlanAnalysis, str | Path], float] = predict_execution_time,
) -> list[RankedCandidate]:
    """Rank candidates by the trained execution-time model.

    Each candidate receives a fresh estimated PostgreSQL plan before the model
    predicts its time.  The function does not execute the candidate query.
    """

    ranked: list[RankedCandidate] = []
    for candidate in candidates:
        plan = plan_loader(candidate.sql)
        predicted = predictor(candidate.sql, plan, model_path)
        ranked.append(RankedCandidate(candidate, float(predicted), plan.features.estimated_total_cost))
    return sorted(ranked, key=lambda item: item.predicted_execution_time_ms)
