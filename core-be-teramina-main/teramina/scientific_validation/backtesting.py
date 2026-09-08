"""Retrospective biological baselines using only observations available at cutoff."""

from collections import defaultdict
from math import sqrt

from .schemas import CompletedCycleDataset


def backtest_growth(
    dataset: CompletedCycleDataset,
    checkpoints=(30, 45, 60, 75, 90),
    horizons=(7, 14, 21, 30),
    rolling_window_days=7,
):
    """Compare fixed 0.15 g/day and trailing-ADG predictions."""
    observed = {
        row.doc: row.abw_g
        for row in dataset.daily_observations
        if row.abw_g is not None
    }
    errors = defaultdict(list)
    predictions = []
    for checkpoint in checkpoints:
        if checkpoint not in observed:
            continue
        prior_docs = [doc for doc in observed if doc < checkpoint]
        window_start = checkpoint - rolling_window_days
        usable_prior = [doc for doc in prior_docs if doc >= window_start]
        rolling_adg = 0.15
        if usable_prior:
            first_doc = min(usable_prior)
            rolling_adg = (observed[checkpoint] - observed[first_doc]) / (
                checkpoint - first_doc
            )

        for horizon in horizons:
            target_doc = checkpoint + horizon
            if target_doc not in observed:
                continue
            actual = observed[target_doc]
            for model, adg in (("fixed_adg_0.15", 0.15), ("rolling_adg", rolling_adg)):
                predicted = observed[checkpoint] + adg * horizon
                error = predicted - actual
                errors[(model, horizon)].append(error)
                predictions.append(
                    {
                        "cycle_id": dataset.cycle["cycle_id"],
                        "outcome": "abw",
                        "unit": "g",
                        "checkpoint_doc": checkpoint,
                        "horizon_days": horizon,
                        "model": model,
                        "predicted_abw_g": round(predicted, 4),
                        "actual_abw_g": actual,
                        "error_g": round(error, 4),
                        "error": round(error, 4),
                    }
                )

    metrics = []
    for (model, horizon), values in sorted(errors.items()):
        metrics.append(
            {
                "model": model,
                "horizon_days": horizon,
                "count": len(values),
                "mae_g": round(sum(abs(value) for value in values) / len(values), 4),
                "bias_g": round(sum(values) / len(values), 4),
                "rmse_g": round(
                    sqrt(sum(value * value for value in values) / len(values)), 4
                ),
            }
        )
    return {"metrics": metrics, "predictions": predictions}


def backtest_operational_series(
    dataset: CompletedCycleDataset,
    checkpoints=(30, 45, 60, 75, 90),
    horizons=(7, 14, 21, 30),
    rolling_window_days=7,
):
    """Backtest persistence and trailing-trend survival and biomass baselines."""
    configurations = (
        ("survival_rate", "percent", 0, 100),
        ("biomass_kg", "kg", 0, None),
    )
    predictions = []
    errors = defaultdict(list)
    for outcome, unit, lower_bound, upper_bound in configurations:
        observed = {
            row.doc: getattr(row, outcome)
            for row in dataset.daily_observations
            if getattr(row, outcome) is not None
        }
        for checkpoint in checkpoints:
            if checkpoint not in observed:
                continue
            usable_prior = [
                doc
                for doc in observed
                if checkpoint - rolling_window_days <= doc < checkpoint
            ]
            trend = 0
            if usable_prior:
                first_doc = min(usable_prior)
                trend = (observed[checkpoint] - observed[first_doc]) / (
                    checkpoint - first_doc
                )

            for horizon in horizons:
                target_doc = checkpoint + horizon
                if target_doc not in observed:
                    continue
                actual = observed[target_doc]
                candidates = (
                    ("persistence", observed[checkpoint]),
                    ("rolling_trend", observed[checkpoint] + trend * horizon),
                )
                for model, predicted in candidates:
                    predicted = max(lower_bound, predicted)
                    if upper_bound is not None:
                        predicted = min(upper_bound, predicted)
                    error = predicted - actual
                    errors[(outcome, unit, model, horizon)].append(error)
                    predictions.append(
                        {
                            "cycle_id": dataset.cycle["cycle_id"],
                            "outcome": outcome,
                            "unit": unit,
                            "checkpoint_doc": checkpoint,
                            "horizon_days": horizon,
                            "model": model,
                            "predicted": round(predicted, 4),
                            "actual": actual,
                            "error": round(error, 4),
                        }
                    )

    metrics = []
    for (outcome, unit, model, horizon), values in sorted(errors.items()):
        metrics.append(
            {
                "outcome": outcome,
                "unit": unit,
                "model": model,
                "horizon_days": horizon,
                "count": len(values),
                "mae": round(sum(abs(value) for value in values) / len(values), 4),
                "bias": round(sum(values) / len(values), 4),
                "rmse": round(
                    sqrt(sum(value * value for value in values) / len(values)), 4
                ),
            }
        )
    return {"metrics": metrics, "predictions": predictions}


def aggregate_backtest_predictions(predictions):
    """Aggregate predictions overall and by farm while retaining group counts."""
    grouped = defaultdict(list)
    for prediction in predictions:
        base_key = (
            prediction["outcome"],
            prediction["unit"],
            prediction["model"],
            prediction["horizon_days"],
        )
        grouped[("overall", None, *base_key)].append(prediction)
        if prediction.get("farm_id"):
            grouped[("farm", prediction["farm_id"], *base_key)].append(prediction)

    metrics = []
    for key, rows in sorted(grouped.items(), key=lambda item: str(item[0])):
        scope, farm_id, outcome, unit, model, horizon = key
        values = [row["error"] for row in rows]
        metrics.append(
            {
                "scope": scope,
                "farm_id": farm_id,
                "outcome": outcome,
                "unit": unit,
                "model": model,
                "horizon_days": horizon,
                "prediction_count": len(values),
                "cycle_count": len({row["cycle_id"] for row in rows}),
                "farm_count": len(
                    {row.get("farm_id") for row in rows if row.get("farm_id")}
                ),
                "mae": round(sum(abs(value) for value in values) / len(values), 4),
                "bias": round(sum(values) / len(values), 4),
                "rmse": round(
                    sqrt(sum(value * value for value in values) / len(values)), 4
                ),
            }
        )
    return metrics
