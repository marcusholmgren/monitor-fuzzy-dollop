import json
from datetime import datetime, timezone
from typing import Annotated, Any
from uuid import UUID
from pydantic import AwareDatetime, BaseModel, Field, RootModel, field_validator
from monitor_fuzzy_dollop.core.config import settings
from monitor_fuzzy_dollop.domain.commands import IngestReadingsBatchCommand, ReadingItem

_UNIX_EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)


class ReadingItemSchema(BaseModel):
    sensor_id: UUID
    house_id: UUID
    # Must carry a UTC offset: (sensor_id, recorded_at) is the dedup key, so a
    # naive timestamp interpreted in the DB session's TimeZone could duplicate
    # or collide with readings sent by other sources.
    recorded_at: AwareDatetime
    metric_value: float = Field(allow_inf_nan=False)
    metadata: dict[str, Any] = Field(default_factory=dict)

    @field_validator("recorded_at")
    @classmethod
    def _recorded_at_in_uuid7_range(cls, value: datetime) -> datetime:
        # The reading id is a UUIDv7 built from recorded_at, which cannot
        # represent times before the Unix epoch.
        if value < _UNIX_EPOCH:
            raise ValueError("recorded_at must not be before 1970-01-01T00:00:00Z")
        return value

    @field_validator("metadata")
    @classmethod
    def _metadata_size(cls, value: dict[str, Any]) -> dict[str, Any]:
        size = len(json.dumps(value, separators=(",", ":")).encode("utf-8"))
        if size > settings.max_metadata_bytes:
            raise ValueError(
                f"metadata is {size} bytes; at most {settings.max_metadata_bytes} allowed"
            )
        return value

    def to_domain(self) -> ReadingItem:
        return ReadingItem(
            sensor_id=self.sensor_id,
            house_id=self.house_id,
            recorded_at=self.recorded_at,
            metric_value=self.metric_value,
            metadata=self.metadata,
        )


class IngestReadingsRequest(
    RootModel[Annotated[list[ReadingItemSchema], Field(max_length=settings.max_batch_size)]]
):
    def to_command(self) -> IngestReadingsBatchCommand:
        items = [item.to_domain() for item in self.root]
        return IngestReadingsBatchCommand(items=items)


class IngestReadingsResponse(BaseModel):
    inserted: int
