# pylint: disable=missing-class-docstring, too-few-public-methods

from ninja import Schema
from pydantic import ConfigDict, field_validator
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


class FarmDataSchema(Schema):
    name: str
    location: str
    timezone: str = "Asia/Jakarta"

    @field_validator("timezone")
    @classmethod
    def valid_timezone(cls, value):
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError) as exc:
            raise ValueError("Unknown timezone") from exc
        return value

    model_config = ConfigDict(json_schema_extra={
            "name": "Farm Data",
            "example": {
                "name": "Tambak Wonosari",
                "location": "Desa Wringinputih, Kecamatan Muncar, Kab Banyuwangi, Jawa Timur",
            },
        })
