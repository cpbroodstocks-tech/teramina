"""Synthetic sensor replay: world streams through the real ingestion path."""

from .ingest import ingest
from ..schemas import ObservationRow


def replay(world, owner_id, cycle_id, days, dt_minutes=15, source="oxygen-world-v1"):
    """Emit a planted-truth world's stream and ingest it like a live sensor.

    The identical function is what a future sensor adapter will call with its
    own row stream; the world only supplies rows.
    """
    rows = [
        ObservationRow(**row)
        for row in world.stream_rows(days, dt_minutes)
    ]
    return ingest(owner_id, cycle_id, source, rows)
