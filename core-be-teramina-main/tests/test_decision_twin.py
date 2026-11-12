"""Contract v3: idempotent ingestion, corrections, daily fallback, replay."""

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from teramina.cycle.models.cycle_model import Cycle
from teramina.decision_twin.models import PondObservation
from teramina.decision_twin.schemas import ObservationRow
from teramina.decision_twin.services.daily_fallback import aggregate_daily, daily_rows
from teramina.decision_twin.services.ingest import ingest, latest_rows
from teramina.decision_twin.services.replay import replay
from teramina.research.oxygen_worlds import OxygenWorld, WorldParams
from teramina.user.models.user_model import User

ZONE = ZoneInfo("Asia/Jakarta")


@pytest.fixture
def owner_cycle():
    user = User(name="Twin", email="twin@test.com").save()
    cycle = Cycle(name="Contract v3", start_date=datetime(2026, 1, 1, tzinfo=ZONE)).save()
    yield str(cycle.id), str(user.id)
    PondObservation.objects(cycle_id=str(cycle.id)).delete()
    cycle.delete()
    user.delete()


def row(ts, do=5.0, temp=28.0, aeration=None, exchange=None, reference=None):
    return ObservationRow(
        ts=ts, do_mg_l=do, temperature_c=temp, aeration_state=aeration,
        water_exchange_m3=exchange, reference_do=reference,
        provenance={"do_mg_l": "measured"},
    )


def rows_for_day(day_offset=0):
    base = datetime(2026, 1, 1, tzinfo=ZONE) + timedelta(days=day_offset)
    values = [
        (0, 5.8, True), (1, 5.4, True), (2, 5.0, True), (3, 4.7, True),
        (4, 4.4, True), (5, 4.1, False), (6, 3.9, False), (7, 4.2, False),
        (8, 4.8, False), (9, 5.4, False), (10, 6.0, False), (11, 6.5, False),
        (12, 6.9, False), (13, 6.6, False), (14, 6.2, False), (15, 5.8, False),
        (16, 5.3, False), (17, 4.9, False), (18, 4.6, False), (19, 4.7, True),
        (20, 5.2, True), (21, 5.6, True), (22, 5.9, True), (23, 6.1, True),
    ]
    return [row(base + timedelta(hours=h), do=d, aeration=a) for h, d, a in values]


def test_ingest_is_idempotent(owner_cycle):
    cid, uid = owner_cycle
    rows = rows_for_day()
    first = ingest(uid, cid, "test", rows)
    assert first.accepted == 24 and first.rejected == 0
    second = ingest(uid, cid, "test", rows)
    assert second.accepted == 0 and second.skipped_identical == 24
    assert len(latest_rows(cid)) == 24


def test_correction_preserves_previous_values_in_history(owner_cycle):
    cid, uid = owner_cycle
    ts = datetime(2026, 1, 1, 5, 0, tzinfo=ZONE)
    ingest(uid, cid, "test", [row(ts, do=4.0)])
    changed = ingest(uid, cid, "test", [row(ts, do=3.2)])
    assert changed.superseded == 1 and changed.accepted == 0
    latest = latest_rows(cid)
    assert len(latest) == 1 and latest[0].do_mg_l == 3.2
    assert len(latest[0].history) == 1
    assert latest[0].history[0]["values"]["do_mg_l"] == 4.0


def test_validation_rejects_impossible_and_warns_stress(owner_cycle):
    cid, uid = owner_cycle
    ts = datetime(2026, 1, 1, 6, 0, tzinfo=ZONE)
    result = ingest(uid, cid, "test", [
        row(ts, do=-1.0),
        row(ts + timedelta(hours=1), do=17.0),
        row(ts + timedelta(hours=2), temp=50.0),
    ])
    assert result.rejected == 2
    assert any(w.field == "do_mg_l" for w in result.warnings)
    assert len(latest_rows(cid)) == 1


def test_daily_fallback_dawn_mean_and_aeration_hours(owner_cycle):
    cid, uid = owner_cycle
    ingest(uid, cid, "test", rows_for_day())
    daily = aggregate_daily(cid, datetime(2026, 1, 1, tzinfo=ZONE).date())
    assert daily["do_mg_l"] == 4.1          # dawn window 04:00-06:00 minimum
    assert daily["dawn_window_used"] == "04-06"
    assert daily["aeration_hours"] == 10.0  # 10 rows with aeration_state=True
    assert daily["temperature_c"] == 28.0
    assert daily["provenance"] == "derived"
    assert daily["row_count"] == 24


def test_daily_fallback_empty_day(owner_cycle):
    cid, _uid = owner_cycle
    assert aggregate_daily(cid, datetime(2026, 1, 2, tzinfo=ZONE).date()) is None


def test_replay_end_to_end_and_idempotent(owner_cycle):
    cid, uid = owner_cycle
    world = OxygenWorld(WorldParams(), seed=17)
    first = replay(world, uid, cid, days=2, dt_minutes=60)
    assert first.accepted == 48 and first.rejected == 0
    second = replay(world, uid, cid, days=2, dt_minutes=60)
    assert second.skipped_identical == 48
    assert len(latest_rows(cid)) == 48


def test_replay_produces_daily_contract_rows(owner_cycle):
    cid, uid = owner_cycle
    world = OxygenWorld(WorldParams(), seed=17)
    replay(world, uid, cid, days=2, dt_minutes=60)
    rows = daily_rows(cid, datetime(2026, 1, 1, tzinfo=ZONE).date(), datetime(2026, 1, 2, tzinfo=ZONE).date())
    assert len(rows) == 2
    for daily in rows:
        assert set(["do_mg_l", "temperature_c", "aeration_hours"]).issubset(daily)
        assert daily["do_mg_l"] is not None
        assert daily["aeration_hours"] == 10.0  # world aeration: 19:00-05:00


def test_stream_rows_carry_contract_fields_only():
    world = OxygenWorld(WorldParams(), seed=17)
    stream_row = next(world.stream_rows(1))
    assert set(stream_row) == {
        "ts", "do_mg_l", "temperature_c", "depth_m", "aeration_state",
        "sensor_status", "provenance",
    }
