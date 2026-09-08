# pylint: disable=broad-except, too-many-locals, too-many-branches
"""Experimental feeding scenarios using dated biomass and observed appetite.

The environmental sigmoid and adjustment constants are uncalibrated heuristics,
not probabilities or guarantees. ML reproduces historical feeding behavior and
is shown only as a separate, environmentally adjusted comparison. Missing
required measurements require explicit hypothetical assumptions.
"""

import logging
import math
import hashlib
import json
from teramina.cycle_data.services.cycle_state import get_cycle_state
from datetime import datetime
from bson import ObjectId

import numpy as np

from teramina.cycle_data.models.cycle_data_model import CycleData
from teramina.feeding.models.feed_realization_model import FeedRealization
from teramina.feeding.models.feeding_recommendation_model import (
    FeedingRecommendation,
    FeedingOverride,
)
from teramina.feeding.services.appetite_state import compute_appetite_belief
from teramina.feeding.services.feeding_ml_service import FeedingMLService
from teramina.schemas.general_schema import DataSuccessSchema, DataErrorSchema
from teramina.helpers.constant_value import Constant

ML_LAYER_DOC_THRESHOLD = 60

# Leftover thresholds for asymmetric adjustment
LEFTOVER_HIGH_THRESHOLD = 0.15   # > 15% leftover triggers overfeeding penalty
LEFTOVER_LOW_THRESHOLD = 0.02    # < 2%  leftover triggers underfeeding increase

logger = logging.getLogger("teramina")


# ─── Ration distribution helpers ──────────────────────────────────────────────

_FEEDING_WEIGHT_PRESETS: dict[int, list[float]] = {
    1: [1.0],
    2: [0.40, 0.60],
    3: [0.30, 0.20, 0.50],
    4: [0.30, 0.20, 0.10, 0.40],  # original default
}


def _feeding_time_weights(n: int) -> list[float]:
    """
    Per-ration weight distribution for n feeding slots.

    Biologically the last (evening) slot matters most for vannamei —
    shrimp are more active at dusk/night. For n > 4 the last slot
    is fixed at 0.35 and the remainder is split equally.
    """
    if n in _FEEDING_WEIGHT_PRESETS:
        return _FEEDING_WEIGHT_PRESETS[n]
    # n = 5-10: last slot fixed, rest uniform
    evening = 0.35
    each = (1.0 - evening) / (n - 1)
    weights = [each] * (n - 1) + [evening]
    total = sum(weights)
    return [round(w / total, 6) for w in weights]


# ─── Latent state helpers ──────────────────────────────────────────────────────

def _get_recent_leftover_ratio(cycle_id: str, doc: int, n_days: int = 3) -> float | None:
    """
    Average leftover ratio over last n_days.
    Only includes rations where feed_leftover was recorded (optional field).
    Returns None if no data.
    """
    records = FeedRealization.objects(
        cycle_id=cycle_id,
        doc__gte=max(1, doc - n_days),
        doc__lt=doc,
    ).only("feed_given", "feed_leftover")
    records = list(records)
    if not records:
        return None
    ratios = []
    for r in records:
        if r.feed_given and r.feed_given > 0 and r.feed_leftover is not None:
            ratios.append(r.feed_leftover / r.feed_given)
    return float(np.mean(ratios)) if ratios else None


def _get_current_metrics(cycle_id: str, doc: int | None = None) -> dict:
    state = get_cycle_state(cycle_id, doc=doc)
    return {**{key: metric["value"] for key, metric in state["metrics"].items()},
            "current_doc": state["current_doc"], "state": state}


def _base_ration_from_formula(doc: int, abw: float | None, biomass: float | None) -> float:
    """
    Base ration before any probabilistic adjustments.
    Simplified biomass-% approach derived from DPI formula.
    """
    if abw and biomass:
        if abw < 5:
            feed_rate_pct = 0.10
        elif abw < 15:
            feed_rate_pct = 0.06
        else:
            feed_rate_pct = 0.03
        return round(biomass * feed_rate_pct, 2)
    elif doc <= Constant.EARLY_STAGE_DOC_THRESHOLD:
        return round(2.0 + doc * 0.05, 2)
    else:
        return round(min(2.0 + doc * 0.04, 15.0), 2)


# ─── Asymmetric penalty ────────────────────────────────────────────────────────

def _asymmetric_ration_adjustment(
    base_ration: float,
    appetite: float,
    leftover_ratio: float | None,
) -> float:
    """
    Apply asymmetric loss to the base ration.

    Overfeeding (leftover > threshold):
        penalty = 1 − exp(−k · excess_above_threshold)
        Convex: each additional % of excess is costlier than the previous.
        At 15% excess → ~0%, at 30% → ~26%, at 50% → ~63% ration reduction.

    Underfeeding (leftover < threshold):
        bonus = appetite · shortage · 3.0   (linear, appetite-modulated)
        High appetite belief → larger correction.
        Capped at MAX_UNDERFEEDING_BOOST.

    Acceptable zone (between thresholds):
        Appetite fine-tunes within ±5%: multiplier ∈ [0.95, 1.05].

    No leftover data:
        Conservative: slightly scale by appetite prior (0.85 + 0.15·appetite).
    """
    if leftover_ratio is None:
        multiplier = 0.85 + 0.15 * appetite
        return round(base_ration * multiplier, 2)

    if leftover_ratio > LEFTOVER_HIGH_THRESHOLD:
        excess = leftover_ratio - LEFTOVER_HIGH_THRESHOLD
        reduction = 1.0 - math.exp(-Constant.OVERFEEDING_CONVEXITY * excess)
        reduction = min(reduction, Constant.MAX_OVERFEEDING_REDUCTION)
        multiplier = 1.0 - reduction

    elif leftover_ratio < LEFTOVER_LOW_THRESHOLD:
        shortage = LEFTOVER_LOW_THRESHOLD - leftover_ratio
        bonus = appetite * shortage * 3.0
        multiplier = min(1.0 + bonus, Constant.MAX_UNDERFEEDING_BOOST)

    else:
        # Acceptable zone: appetite fine-tunes within ±5%
        multiplier = 0.95 + 0.10 * appetite

    return round(base_ration * multiplier, 2)


# ─── Sigmoid risk function ─────────────────────────────────────────────────────

def _sigmoid_risk_multiplier(
    ration_kg: float,
    biomass_kg: float | None,
    do_avg: float | None,
    nh3: float | None,
) -> float:
    """
    Environment-conditional risk multiplier.

    P(stress) = σ(α·FR + β/DO + γ·NH3 − intercept)

    Key insight: the same feeding rate at DO=3 vs DO=6 carries
    completely different risk. This captures that interaction.

    Returns a multiplier in (1 − MAX_RISK_REDUCTION, 1.0].
    At typical conditions (DO=6, NH3=0.1, FR=3%): ~0.94  (minor reduction)
    At stressed (DO=3, NH3=0.8, FR=8%):           ~0.83  (17% reduction)
    At severe   (DO=2, NH3=1.5, FR=10%):           ~0.73  (27% reduction)
    """
    fr = (ration_kg / biomass_kg) if biomass_kg and biomass_kg > 0 else 0.0
    do_val = do_avg if do_avg and do_avg > 0 else 0.1   # avoid div/0

    risk_score = (
        Constant.RISK_ALPHA * fr
        + Constant.RISK_BETA / do_val
        + Constant.RISK_GAMMA * (nh3 or 0.0)
        - Constant.RISK_INTERCEPT
    )
    risk = 1.0 / (1.0 + math.exp(-risk_score))         # σ(score) ∈ (0, 1)
    penalty = Constant.MAX_RISK_REDUCTION * risk
    return round(1.0 - penalty, 4)


# ─── Reason builder ───────────────────────────────────────────────────────────

def _build_adjustment_reason(
    base_ration: float,
    final_ration: float,
    leftover_ratio: float | None,
    do_avg: float | None,
    nh3: float | None,
    appetite: float,
    confidence: float,
) -> str:
    parts = []
    if leftover_ratio is not None:
        if leftover_ratio > LEFTOVER_HIGH_THRESHOLD:
            parts.append(
                f"overfeeding penalty applied (leftover {leftover_ratio:.0%}; "
                f"exponential reduction)"
            )
        elif leftover_ratio < LEFTOVER_LOW_THRESHOLD:
            parts.append(
                f"underfeeding correction (leftover {leftover_ratio:.0%}; "
                f"appetite={appetite:.2f})"
            )
    if do_avg is not None and do_avg < Constant.DO_OPTIMAL_MIN:
        parts.append(f"DO risk ({do_avg:.1f} mg/L — sigmoid penalty applied)")
    if nh3 is not None and nh3 > Constant.NH3_OPTIMAL_MAX:
        parts.append(f"NH3 elevated ({nh3:.3f} mg/L — sigmoid penalty applied)")
    if confidence < 0.3:
        parts.append("few feeding observations — appetite evidence is incomplete")
    if not parts:
        return "standard recommendation"
    delta_pct = (final_ration - base_ration) / base_ration * 100 if base_ration else 0
    direction = "↓" if delta_pct < 0 else "↑"
    parts.insert(0, f"ration {direction}{abs(delta_pct):.1f}% from base")
    return "; ".join(parts)


# ─── Service ──────────────────────────────────────────────────────────────────

class FeedingRecommendationService:

    @staticmethod
    def get_recommendation(cycle_id: str, doc: int | None = None, n_rations: int = 4, assumptions=None) -> tuple:
        metrics = _get_current_metrics(cycle_id, doc)
        state = metrics["state"]
        doc = doc or state["current_doc"] or 1
        assumptions = assumptions or {}
        inputs = {key: dict(value) for key, value in state["metrics"].items()}
        for key, value in assumptions.items():
            inputs[key] = {"value": value, "unit": inputs[key]["unit"], "provenance": "assumed",
                           "freshness": "assumed", "source": "explicit_scenario_input", "observed_at": None}
        required = ("abw", "population", "do_avg", "nh3")
        missing = [key for key in required if inputs[key]["value"] is None or inputs[key]["freshness"] not in {"fresh", "assumed"}]
        base_payload = {"cycle_id": cycle_id, "doc": doc, "input_snapshot": inputs,
                        "data_quality": state["data_quality"], "decision_cutoff": state["cutoff"],
                        "assumptions": assumptions, "uncertainty": "uncalibrated",
                        "experimental": True, "missing_inputs": missing}
        if missing:
            return 200, DataSuccessSchema(code=200, message="Measurements required", payload={
                **base_payload, "status": "needs_measurement", "recommended_ration_kg": None,
                "adjustment_reason": "Measure or explicitly supply scenario assumptions for: " + ", ".join(missing)})
        abw, population, do_avg, nh3 = [inputs[key]["value"] for key in required]
        biomass = abw * population / 1000
        if biomass <= 0:
            return 200, DataSuccessSchema(code=200, message="No living biomass", payload={
                **base_payload, "status": "needs_measurement", "recommended_ration_kg": None,
                "adjustment_reason": "Confirm positive living biomass before generating a feeding scenario"})
        inputs["biomass"] = {"value": biomass, "unit": "kg", "provenance": "derived",
                             "inputs": [inputs["abw"], inputs["population"]]}
        n_rations = max(1, min(n_rations, Constant.MAX_FEED_TIME))
        appetite_belief = compute_appetite_belief(cycle_id, doc)
        leftover = _get_recent_leftover_ratio(cycle_id, doc)
        ml_result = FeedingMLService.predict(cycle_id, doc) if doc >= ML_LAYER_DOC_THRESHOLD and not assumptions else None
        snapshot = {"inputs": inputs, "doc": doc, "cutoff": state["cutoff"], "n_rations": n_rations,
                    "appetite": appetite_belief, "leftover": leftover, "ml": ml_result, "version": "3.0"}
        fingerprint = hashlib.sha256(json.dumps(snapshot, sort_keys=True, default=str).encode()).hexdigest()
        existing = FeedingRecommendation.objects(cycle_id=cycle_id, input_fingerprint=fingerprint).first()
        if existing:
            return 200, DataSuccessSchema(code=200, message="OK", payload={**existing.result_payload, "id": str(existing.id)})
        base = _base_ration_from_formula(doc, abw, biomass)
        candidate = _asymmetric_ration_adjustment(base, appetite_belief["appetite"], leftover)
        risk_mult = _sigmoid_risk_multiplier(candidate, biomass, do_avg, nh3)
        final = round(candidate * risk_mult, 2)
        comparison = None
        if ml_result:
            ml_candidate = ml_result["recommended_kg"]
            comparison = {**ml_result, "recommended_kg": round(ml_candidate * _sigmoid_risk_multiplier(ml_candidate, biomass, do_avg, nh3), 2),
                          "label": "Experimental historical-behavior comparison", "uncertainty": "uncalibrated"}
        slots = [round(final * w, 3) for w in _feeding_time_weights(n_rations)]
        slots[-1] = round(final - sum(slots[:-1]), 3)
        reason = _build_adjustment_reason(base, final, leftover, do_avg, nh3, appetite_belief["appetite"], appetite_belief["confidence"])
        payload = {**base_payload, "status": "assumed_scenario" if assumptions else "experimental_suggestion",
                   "recommended_ration_kg": final, "recommended_frequency": n_rations, "ration_per_feeding": slots,
                   "adjustment_reason": reason, "model_layer": "rule_v1", "model_version": "3.0",
                   "appetite_belief": {"appetite": appetite_belief["appetite"], "n_observations": appetite_belief["n_observations"]},
                   "observation_completeness": appetite_belief["n_observations"] / 7,
                   "environmental_multiplier": risk_mult, "ml_comparison": comparison,
                   "generated_at": datetime.utcnow().isoformat() + "Z", "input_fingerprint": fingerprint}
        rec = FeedingRecommendation(id=ObjectId(fingerprint[:24]), cycle_id=cycle_id, doc=doc, recommended_ration_kg=final,
                                    recommended_frequency=n_rations, ration_per_feeding=slots,
                                    adjustment_reason=reason, model_version="3.0", confidence=None,
                                    features_used=snapshot, input_fingerprint=fingerprint, result_payload=payload)
        rec.save()
        logger.info("feeding_result_generated cycle=%s status=%s", cycle_id, payload["status"])
        return 200, DataSuccessSchema(code=200, message="OK", payload={**payload, "id": str(rec.id)})

    @staticmethod
    def record_override(cycle_id: str, doc: int, data) -> tuple:
        """Log a farmer override — used as training signal for Layer 3."""
        try:
            recommendation_id = getattr(data, "recommendation_id", "")
            if recommendation_id:
                rec = FeedingRecommendation.objects(id=recommendation_id, cycle_id=cycle_id, doc=doc).first()
                if not rec:
                    return 400, DataErrorSchema(code=400, message="Recommendation not found in this cycle and DOC")
            else:
                rec = FeedingRecommendation.objects(cycle_id=cycle_id, doc=doc).order_by("-created_at").first()
            FeedingOverride(
                recommendation_id=str(rec.id) if rec else "",
                cycle_id=cycle_id,
                doc=doc,
                recommended_kg=rec.recommended_ration_kg if rec else None,
                actual_kg=data.actual_kg,
                override_reason=data.override_reason or "",
            ).save()
            return 200, DataSuccessSchema(
                code=200,
                message="Override recorded",
                payload={"cycle_id": cycle_id, "doc": doc},
            )
        except Exception as exc:
            return 400, DataErrorSchema(code=400, message=str(exc))

    @staticmethod
    def get_history(cycle_id: str) -> tuple:
        """Return last 30 days of recommendations for a cycle."""
        recs = FeedingRecommendation.objects(
            cycle_id=cycle_id
        ).order_by("-doc").limit(30)
        payload = [
            {
                "id": str(r.id),
                "status": "historical_result",
                "provenance": r.result_payload or {"status": "legacy", "uncertainty": "unknown"},
                "doc": r.doc,
                "recommended_ration_kg": r.recommended_ration_kg,
                "adjustment_reason": r.adjustment_reason,
                "model_layer": r.model_layer,
                "appetite_belief": r.features_used.get("appetite_belief"),
            }
            for r in recs
        ]
        return 200, DataSuccessSchema(
            code=200, message="OK", payload={"history": payload}
        )
