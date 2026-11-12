from datetime import datetime

from mongoengine import Document, fields


class PondObservation(Document):
    """Contract v3 time-series row: one sensor-grain observation per pond/cycle.

    record_id is deterministic (cycle_id | ts | source), which makes ingestion
    idempotent: re-importing the identical row is a no-op, and a changed value
    updates the row while its previous values are preserved in `history`.
    """

    record_id = fields.StringField(primary_key=True)
    user_id = fields.StringField(required=True)
    cycle_id = fields.StringField(required=True)
    ts = fields.DateTimeField(required=True)
    source = fields.StringField(required=True)

    do_mg_l = fields.FloatField()
    temperature_c = fields.FloatField()
    depth_m = fields.FloatField()
    aeration_state = fields.BooleanField()
    feed_event_kg = fields.FloatField()
    water_exchange_m3 = fields.FloatField()
    reference_do = fields.FloatField()
    sensor_status = fields.StringField()

    provenance = fields.DictField()
    content_hash = fields.StringField(required=True)
    history = fields.ListField(fields.DictField())
    created_at = fields.DateTimeField(default=datetime.utcnow)

    meta = {
        "collection": "pond_observations",
        "indexes": [{"fields": ["cycle_id", "ts", "source"]}],
    }
