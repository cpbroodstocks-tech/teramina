"""Contract v3 ingestion: idempotent, provenance-preserving sensor rows.

One code path serves both synthetic replay streams and a future live sensor
adapter — a stream is a stream.
"""

import hashlib
import json
import math
from datetime import datetime

from teramina.cycle_data.services.data_validator import PHYSIOLOGICAL_BOUNDS

from ..models import PondObservation
from ..schemas import IngestIssue, IngestResult

FIELDS = (
    "do_mg_l",
    "temperature_c",
    "depth_m",
    "aeration_state",
    "feed_event_kg",
    "water_exchange_m3",
    "reference_do",
    "sensor_status",
)

# Physiological bounds reused from the cycle-data validator. Stream ingestion
# treats negative DO as a hard failure (physically impossible), and the stress
# bands as warnings.
_BOUNDS = {
    "do_mg_l": {
        "hard_min": 0,
        "hard_max": PHYSIOLOGICAL_BOUNDS["do"]["hard_max"],
        "warn_min": PHYSIOLOGICAL_BOUNDS["do"]["warn_min"],
        "warn_max": PHYSIOLOGICAL_BOUNDS["do"]["warn_max"],
    },
    "temperature_c": {
        "hard_min": 0,
        "hard_max": PHYSIOLOGICAL_BOUNDS["temperature"]["hard_max"],
        "warn_min": PHYSIOLOGICAL_BOUNDS["temperature"]["warn_min"],
        "warn_max": PHYSIOLOGICAL_BOUNDS["temperature"]["warn_max"],
    },
}


def record_id(cycle_id, ts, source):
    raw = f"{cycle_id}|{ts.isoformat()}|{source}"
    return hashlib.sha256(raw.encode()).hexdigest()


def content_hash(values):
    return hashlib.sha256(
        json.dumps(values, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    ).hexdigest()


def validate_row(row):
    """Return (hard_failures, warnings) for one measured row."""
    hard, warnings = [], []
    for field, bounds in _BOUNDS.items():
        value = getattr(row, field)
        if value is None:
            continue
        if not math.isfinite(value) or value < bounds["hard_min"] or value > bounds["hard_max"]:
            hard.append({"field": field, "reason": f"{value} outside physical bounds"})
            continue
        if bounds["warn_min"] is not None and value < bounds["warn_min"]:
            warnings.append({"field": field, "reason": f"{value} below stress threshold"})
        if bounds["warn_max"] is not None and value > bounds["warn_max"]:
            warnings.append({"field": field, "reason": f"{value} above stress threshold"})
    return hard, warnings


def _values(row):
    return {field: getattr(row, field) for field in FIELDS}


def ingest(owner_id, cycle_id, source, rows):
    """Append rows idempotently. Identical rows are skipped; changed rows
    update the current value and preserve the previous values in history."""
    result = IngestResult(
        accepted=0, skipped_identical=0, superseded=0, rejected=0,
        hard_failures=[], warnings=[],
    )
    for index, row in enumerate(rows):
        hard, warnings = validate_row(row)
        if hard:
            result.rejected += 1
            for issue in hard:
                result.hard_failures.append(IngestIssue(row=index, **issue))
            continue
        for issue in warnings:
            result.warnings.append(IngestIssue(row=index, **issue))

        rid = record_id(cycle_id, row.ts, source)
        values = _values(row)
        digest = content_hash(values)
        existing = PondObservation.objects(record_id=rid).first()
        if existing and existing.content_hash == digest:
            result.skipped_identical += 1
            continue

        if existing:
            previous = {
                field: getattr(existing, field) for field in FIELDS
            }
            existing.update(
                set__content_hash=digest,
                set__provenance=row.provenance,
                push__history={
                    "values": previous,
                    "content_hash": existing.content_hash,
                    "superseded_at": datetime.utcnow(),
                },
                **{f"set__{field}": getattr(row, field) for field in FIELDS},
            )
            result.superseded += 1
            continue

        PondObservation(
            record_id=rid,
            user_id=owner_id,
            cycle_id=cycle_id,
            ts=row.ts,
            source=source,
            content_hash=digest,
            provenance=row.provenance,
            history=[],
            **{field: getattr(row, field) for field in FIELDS},
        ).save()
        result.accepted += 1
    return result


def latest_rows(cycle_id, source=None):
    query = {"cycle_id": cycle_id}
    if source:
        query["source"] = source
    return list(PondObservation.objects(**query).order_by("ts"))


def latest_as_rows(cycle_id, source=None):
    """Contract-v3 rows for the latest (non-superseded) observations."""
    return [
        {
            "ts": row.ts,
            "do_mg_l": row.do_mg_l,
            "temperature_c": row.temperature_c,
            "depth_m": row.depth_m,
            "aeration_state": row.aeration_state,
            "feed_event_kg": row.feed_event_kg,
            "water_exchange_m3": row.water_exchange_m3,
            "reference_do": row.reference_do,
            "sensor_status": row.sensor_status,
            "provenance": row.provenance,
            "source": row.source,
        }
        for row in latest_rows(cycle_id, source)
    ]


def now_utc():
    return datetime.utcnow()
