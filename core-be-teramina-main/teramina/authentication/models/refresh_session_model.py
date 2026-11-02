"""One independently renewable session per Firebase sign-in."""

from mongoengine import Document, fields


class RefreshSession(Document):
    id = fields.StringField(primary_key=True)
    user_id = fields.StringField(required=True)
    refresh_jti_hash = fields.StringField(required=True)
    expires_at = fields.DateTimeField(required=True)

    meta = {"indexes": [{"fields": ["expires_at"], "expireAfterSeconds": 0}]}
