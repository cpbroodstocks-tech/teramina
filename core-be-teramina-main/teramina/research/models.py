from datetime import datetime
from uuid import uuid4

from mongoengine import Document, fields


def identifier():
    return str(uuid4())


class ResearchSource(Document):
    id = fields.StringField(primary_key=True, default=identifier)
    user_id = fields.StringField(required=True)
    name = fields.StringField(required=True)
    kind = fields.StringField(choices=["excel", "google_sheets"])
    source_key = fields.StringField()
    content_hash = fields.StringField(required=True)
    tables = fields.ListField(fields.DictField())
    original_file = fields.BinaryField()
    created_at = fields.DateTimeField(default=datetime.utcnow)
    meta = {"indexes": ["user_id"], "collection": "research_sources"}


class DatasetSnapshot(Document):
    id = fields.StringField(primary_key=True, default=identifier)
    user_id = fields.StringField(required=True)
    name = fields.StringField(required=True)
    source_id = fields.StringField(required=True)
    content_hash = fields.StringField(required=True)
    mapping = fields.DictField()
    records = fields.ListField(fields.DictField())
    warnings = fields.ListField(fields.DictField())
    created_at = fields.DateTimeField(default=datetime.utcnow)
    meta = {
        "collection": "research_snapshots",
        "indexes": ["user_id", {"fields": ["user_id", "name", "content_hash"], "unique": True}],
    }


class CycleReview(Document):
    id = fields.StringField(primary_key=True, default=identifier)
    user_id = fields.StringField(required=True)
    snapshot_id = fields.StringField(required=True)
    content_hash = fields.StringField(required=True)
    request = fields.DictField()
    provenance = fields.DictField()
    result = fields.DictField()
    created_at = fields.DateTimeField(default=datetime.utcnow)
    meta = {"collection": "research_cycle_reviews", "indexes": ["user_id", {
        "fields": ["user_id", "content_hash"], "unique": True}]}


class CycleComparison(Document):
    id = fields.StringField(primary_key=True, default=identifier)
    user_id = fields.StringField(required=True)
    left_review_id = fields.StringField(required=True)
    right_review_id = fields.StringField(required=True)
    content_hash = fields.StringField(required=True)
    request = fields.DictField()
    provenance = fields.DictField()
    result = fields.DictField()
    created_at = fields.DateTimeField(default=datetime.utcnow)
    meta = {"collection": "research_cycle_comparisons", "indexes": ["user_id", {
        "fields": ["user_id", "content_hash"], "unique": True}]}


class ExperimentRun(Document):
    id = fields.StringField(primary_key=True, default=identifier)
    user_id = fields.StringField(required=True)
    snapshot_id = fields.StringField(required=True)
    kind = fields.StringField(default="forecast", choices=["forecast", "rsi", "code_rsi"])
    request = fields.DictField()
    provenance = fields.DictField()
    status = fields.StringField(default="queued", choices=["queued", "running", "completed", "failed", "cancelled"])
    lease = fields.StringField(default="")
    lease_expires_at = fields.DateTimeField()
    attempts = fields.IntField(default=0)
    progress = fields.ListField(fields.DictField())
    result = fields.DictField()
    error = fields.StringField(default="")
    created_at = fields.DateTimeField(default=datetime.utcnow)
    finished_at = fields.DateTimeField()
    meta = {"collection": "research_runs", "indexes": ["user_id", "status"]}


class ResearchAgentVersion(Document):
    id = fields.StringField(primary_key=True, default=identifier)
    user_id = fields.StringField(required=True)
    run_id = fields.StringField(required=True)
    genome_hash = fields.StringField(required=True)
    artifact_kind = fields.StringField(default="configuration", choices=["configuration", "code"])
    parent_hash = fields.StringField()
    arm = fields.StringField(required=True)
    generation = fields.IntField(default=-1)
    status = fields.StringField(choices=["seed", "accepted_selection", "rejected"])
    genome = fields.DictField()
    selection = fields.DictField()
    changes = fields.DictField()
    created_at = fields.DateTimeField(default=datetime.utcnow)
    meta = {"collection": "research_agent_versions", "indexes": ["user_id", {
        "fields": ["run_id", "arm", "generation", "genome_hash"], "unique": True}]}


class ResearchReference(Document):
    id = fields.StringField(primary_key=True, default=identifier)
    user_id = fields.StringField(required=True)
    title = fields.StringField(required=True)
    url = fields.StringField(required=True)
    note = fields.StringField(default="")
    kind = fields.StringField(default="published_finding")
    created_at = fields.DateTimeField(default=datetime.utcnow)
    meta = {"collection": "research_references", "indexes": ["user_id"]}
