"""Daily-grain fallback: aggregate contract-v3 rows into the spreadsheet contract.

Produces one row per pond-day with the same keys the research importer expects
(do_mg_l, temperature_c, aeration_hours, water_exchange_m3, feed_given_kg),
carrying derived provenance. This is the bridge that lets manual daily records
and sub-daily streams feed the same downstream machinery.
"""

from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from .ingest import latest_rows

DAWN_WINDOW = (4, 6)      # primary: minimum DO in 04:00-06:00 local
DAWN_FALLBACK = (3, 7)    # fallback when the primary window has no DO row


def _as_utc(value):
    """MongoEngine returns naive UTC datetimes; normalize for comparisons."""
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _median_step_minutes(rows):
    timestamps = sorted(_as_utc(row.ts) for row in rows)
    if len(timestamps) < 2:
        return 15
    gaps = [
        (timestamps[i + 1] - timestamps[i]).total_seconds() / 60
        for i in range(len(timestamps) - 1)
    ]
    gaps.sort()
    return gaps[len(gaps) // 2]


def aggregate_daily(cycle_id, day, timezone="Asia/Jakarta"):
    """Aggregate one day of latest stream rows into one daily contract row.

    Returns a dict with spreadsheet-contract keys, or None when the day has no
    rows. Dawn DO follows the METHOD_CLAIMS definition (minimum DO in the dawn
    window, 03:00-07:00 fallback).
    """
    zone = ZoneInfo(timezone)
    start = datetime.combine(day, datetime.min.time(), tzinfo=zone)
    end = start + timedelta(days=1)
    rows = [
        row for row in latest_rows(cycle_id)
        if start <= _as_utc(row.ts) < end
    ]
    if not rows:
        return None

    def local_hour(row):
        return _as_utc(row.ts).astimezone(zone).hour

    def window_do(low, high):
        values = [
            r.do_mg_l for r in rows
            if r.do_mg_l is not None and low <= local_hour(r) < high
        ]
        return min(values) if values else None

    dawn = window_do(*DAWN_WINDOW)
    dawn_window_used = f"{DAWN_WINDOW[0]:02d}-{DAWN_WINDOW[1]:02d}"
    if dawn is None:
        dawn = window_do(*DAWN_FALLBACK)
        dawn_window_used = f"{DAWN_FALLBACK[0]:02d}-{DAWN_FALLBACK[1]:02d}" if dawn is not None else None

    temperatures = [r.temperature_c for r in rows if r.temperature_c is not None]
    on_minutes = sum(_median_step_minutes(rows) for r in rows if r.aeration_state)
    exchange = sum(r.water_exchange_m3 for r in rows if r.water_exchange_m3 is not None)
    feed = sum(r.feed_event_kg for r in rows if r.feed_event_kg is not None)
    references = [r.reference_do for r in rows if r.reference_do is not None]

    return {
        "date": day.isoformat(),
        "do_mg_l": dawn,
        "temperature_c": round(sum(temperatures) / len(temperatures), 3) if temperatures else None,
        "aeration_hours": round(on_minutes / 60, 2),
        "water_exchange_m3": exchange or None,
        "feed_given_kg": feed or None,
        "reference_do": references[-1] if references else None,
        "provenance": "derived",
        "source": "pond_observations",
        "row_count": len(rows),
        "dawn_window_used": dawn_window_used,
    }


def daily_rows(cycle_id, start_day, end_day, timezone="Asia/Jakarta"):
    """Daily contract rows for an inclusive day range."""
    rows = []
    day = start_day
    while day <= end_day:
        row = aggregate_daily(cycle_id, day, timezone)
        if row:
            rows.append(row)
        day += timedelta(days=1)
    return rows
