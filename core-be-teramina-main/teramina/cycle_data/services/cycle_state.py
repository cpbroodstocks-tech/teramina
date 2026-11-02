"""Dated, provenance-preserving inputs for operational decisions.

Freshness limits are provisional product rules, not biological safety limits.
"""
from datetime import date, datetime, timedelta, timezone
from math import isfinite
from zoneinfo import ZoneInfo

from bson import ObjectId
from teramina.cycle.models.cycle_model import Cycle
from teramina.cycle_data.models.cycle_data_model import CycleData, ResultData
from teramina.farm.models.farm_model import Farm
from teramina.pond.models.pond_model import Pond

METRICS = {
    "abw": (("abw",), "g", 7),
    "population": (("population",), "animals", 7),
    "biomass": (("biomass_kg", "biomass", "pond_biomass"), "kg", 7),
    "do_avg": (("do_avg", "do"), "mg/L", 1),
    "nh3": (("nh3",), "mg/L", 1),
    "temp_avg": (("temp_avg", "temperature"), "°C", 1),
    "feed_given_kg": (("feed_given_kg", "feed_given"), "kg", 1),
}

OBSERVATION_ALIASES = {key: value[0] for key, value in METRICS.items()} | {
    "sr": ("sr",), "initial_stocking": ("initial_stocking",),
}


def observation_row(row):
    """Restore original observations without changing legacy model inputs."""
    observed = dict(row)
    metadata = row.get("measurement_metadata") or {}
    for key, aliases in OBSERVATION_ALIASES.items():
        item = metadata.get(key, {})
        if "is_observation" not in item:
            continue
        value = item.get("value") if item["is_observation"] else None
        for alias in set(aliases) | {key}:
            observed[alias] = value
    return observed


def observation_date(value, zone):
    if isinstance(value, datetime):
        return value.astimezone(zone).date() if value.tzinfo else value.date()
    if isinstance(value, date):
        return value
    if value:
        try:
            return observation_date(datetime.fromisoformat(str(value).replace("Z", "+00:00")), zone)
        except ValueError:
            pass
    return None


def build_cycle_state(rows, *, cycle_id, start_date=None, farm_timezone="Asia/Jakarta", doc=None, now=None):
    zone = ZoneInfo(farm_timezone)
    now = now or datetime.now(timezone.utc)
    today = now.astimezone(zone).date()
    start = observation_date(start_date, zone)
    current_doc = max(1, (today - start).days + 1) if start else None
    cutoff = min(today, start + timedelta(days=doc - 1)) if start and doc is not None else today
    issues, candidates = [], {key: [] for key in METRICS}
    for index, row in enumerate(rows):
        row = observation_row(row)
        if row.get("category", "historical") != "historical":
            continue
        row_doc = row.get("doc")
        try:
            row_doc = int(row_doc) if row_doc is not None else None
        except (ValueError, TypeError):
            issues.append({"code": "invalid_doc", "row": index})
            continue
        if row_doc is not None and (row_doc < 1 or (doc is not None and row_doc > doc)):
            continue
        raw_date = row.get("date")
        try:
            observed_time = raw_date if isinstance(raw_date, datetime) else datetime.fromisoformat(str(raw_date).replace("Z", "+00:00")) if raw_date and "T" in str(raw_date) else None
        except ValueError:
            observed_time = None
        if observed_time:
            observed_time = observed_time if observed_time.tzinfo else observed_time.replace(tzinfo=zone)
            if observed_time > now:
                continue
        observed = observation_date(raw_date, zone)
        reconstructed = start + timedelta(days=row_doc - 1) if start and row_doc else None
        if observed and reconstructed and observed != reconstructed:
            issues.append({"code": "date_doc_conflict", "row": index})
            continue
        date_source = "recorded" if observed else "cycle_start_and_doc" if reconstructed else "unknown"
        observed = observed or reconstructed
        if observed and observed > cutoff:
            continue
        for key, (aliases, unit, max_age) in METRICS.items():
            raw = next((row[k] for k in aliases if row.get(k) is not None), None)
            if raw is None:
                continue
            try:
                value = float(raw)
                valid = isfinite(value) and value >= 0
            except (TypeError, ValueError):
                valid = False
            if not valid:
                issues.append({"code": "invalid_measurement", "metric": key, "row": index})
                continue
            metadata = (row.get("measurement_metadata") or {}).get(key, {})
            metric_date = observation_date(metadata.get("observed_at"), zone) or observed
            if metric_date and metric_date > cutoff:
                continue
            age = (cutoff - metric_date).days if metric_date else None
            provenance = metadata.get("provenance", "unknown")
            if provenance not in {"measured", "derived", "assumed", "unknown"}:
                provenance = "unknown"
            candidates[key].append({
                "value": value, "unit": unit, "observed_at": metric_date.isoformat() if metric_date else None,
                "date_source": metadata.get("date_source", date_source), "age_days": age, "provenance": provenance,
                "observation_source": metadata.get("source", "unknown"),
                "source": f"cycle:{cycle_id}:row:{row.get('sheet_row_id') or index}:{key}",
                "freshness": "unknown" if age is None else "fresh" if age <= max_age else "stale",
            })
    metrics, trends, averages = {}, {}, {}
    for key, values in candidates.items():
        dated = sorted((v for v in values if v["observed_at"]), key=lambda v: v["observed_at"])
        latest = dated[-1] if dated else values[-1] if values else None
        if latest and sum(v["observed_at"] == latest["observed_at"] for v in values) > 1:
            issues.append({"code": "duplicate_measurement", "metric": key})
            latest = {**latest, "freshness": "conflict", "value": None}
        metrics[key] = latest or {"value": None, "unit": METRICS[key][1], "observed_at": None,
                                   "age_days": None, "provenance": "unknown", "freshness": "missing", "source": None}
        for days in (3, 7):
            window = [v["value"] for v in dated if v["age_days"] < days]
            averages[f"{key}_{days}d"] = sum(window) / len(window) if window and metrics[key]["freshness"] == "fresh" else None
        recent = [v for v in dated if v["age_days"] <= 7]
        unique_dates = len({v["observed_at"] for v in recent}) == len(recent)
        if len(recent) >= 2 and unique_dates:
            days = (date.fromisoformat(recent[-1]["observed_at"]) - date.fromisoformat(recent[0]["observed_at"])).days
            trends[key] = {"change_per_day": (recent[-1]["value"] - recent[0]["value"]) / days,
                           "from": recent[0]["observed_at"], "to": recent[-1]["observed_at"], "observations": len(recent)}
        else:
            trends[key] = {"change_per_day": None, "reason": "insufficient_unambiguous_observations"}
    abw, population = metrics["abw"], metrics["population"]
    if metrics["biomass"]["value"] is None and all(m["freshness"] == "fresh" for m in (abw, population)):
        if abw["observed_at"] == population["observed_at"]:
            metrics["biomass"] = {**abw, "value": abw["value"] * population["value"] / 1000,
                                  "unit": "kg", "provenance": "derived", "source": "abw_times_population",
                                  "inputs": [abw["source"], population["source"]]}
    return {"cycle_id": cycle_id, "current_doc": current_doc or doc, "cutoff": cutoff.isoformat(),
            "timezone": farm_timezone, "metrics": metrics, "trends": trends, "averages": averages, "data_quality": issues,
            "freshness_policy": "provisional-calendar-days-v1"}


def get_cycle_state(cycle_id, doc=None, now=None):
    cycle = Cycle.objects(id=cycle_id).first() if ObjectId.is_valid(cycle_id) else None
    pond = Pond.objects(id=cycle.pond_id).first() if cycle and ObjectId.is_valid(cycle.pond_id) else None
    farm = Farm.objects(id=pond.farm_id).first() if pond and ObjectId.is_valid(pond.farm_id) else None
    raw = CycleData.objects(cycle_id=cycle_id).first()
    rows = list(raw.result_data or []) if raw else []
    # Retrospective model outputs have no dependency/as-of lineage. Their row
    # dates alone cannot prove that future measurements were not used.
    derived = ResultData.objects(cycle_id=cycle_id).first()
    state = build_cycle_state(rows, cycle_id=cycle_id, start_date=cycle.start_date if cycle else None,
                             farm_timezone=(farm.timezone if farm else None) or "Asia/Jakarta", doc=doc, now=now)
    if derived and any(any(row.get(key) is not None for key in ("population", "biomass", "biomass_kg", "pond_biomass")) for row in derived.result_data or []):
        state["data_quality"].append({"code": "unverified_derived_lineage", "metrics": ["population", "biomass"], "source": "ResultData"})
    return state
