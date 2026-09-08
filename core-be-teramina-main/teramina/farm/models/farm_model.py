# pylint: disable=missing-class-docstring, no-member

from datetime import datetime
from mongoengine import Document, fields, QuerySetManager

class Farm(Document):
    name = fields.StringField()
    location = fields.StringField()
    timezone = fields.StringField(default="Asia/Jakarta")
    user_id = fields.StringField()
    demo_bundle_version = fields.StringField(default="")
    archived_at = fields.DateTimeField()
    archived_by = fields.StringField(default="")
    created_at = fields.DateTimeField(default=datetime.now)
    last_updated = fields.DateTimeField()

    meta = {"indexes": ["user_id"]}

    # Define the objects manager
    objects = QuerySetManager()

    def to_dict(self):
        """convert to dictionary"""
        return {
            "id": str(self.id),
            "name": self.name,
            "location": self.location,
            "timezone": self.timezone,
            "user_id": self.user_id,
            "demo_bundle_version": self.demo_bundle_version,
            "archived_at": self.archived_at,
            "archived_by": self.archived_by,
            "created_at": self.created_at,
            "last_updated": self.last_updated
        }
