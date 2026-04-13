"""Sherlock data models."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class Sherlock(BaseModel):
    """Sherlock model representing an HTB Sherlock (DFIR challenge)."""

    model_config = ConfigDict(extra="ignore", populate_by_name=True)

    id: int
    name: str
    difficulty: str | None = None
    category_name: str | None = Field(default=None, validation_alias="category_name")
    state: str | None = None
    solves: int = 0
    is_owned: bool = Field(default=False, validation_alias="isOwned")
    progress: float = 0
    release_date: datetime | None = None
    retired: bool = False
    pinned: bool = False
    rating: float | None = None

    # Additional fields from API
    description: str | None = None
    creator_id: int | None = None
    creator_name: str | None = None

    @model_validator(mode="before")
    @classmethod
    def normalize_release_date(cls, data: Any) -> Any:
        """Accept both 'release_date' and 'release_at' from the API."""
        if isinstance(data, dict):
            if "release_at" in data and not data.get("release_date"):
                data["release_date"] = data["release_at"]
        return data

    @field_validator("solves", mode="before")
    @classmethod
    def convert_none_to_zero(cls, v: Any) -> int:
        if v is None:
            return 0
        return int(v)

    @field_validator("progress", mode="before")
    @classmethod
    def convert_none_to_zero_float(cls, v: Any) -> float:
        if v is None:
            return 0
        return float(v)

    def model_post_init(self, __context: Any) -> None:
        """Handle field mappings after initialization."""
        if self.is_owned is None:
            self.is_owned = False

    @property
    def is_active(self) -> bool:
        """Check if sherlock is currently active (not retired)."""
        if self.state:
            return self.state.lower() == "active"
        return not self.retired

    @property
    def is_released(self) -> bool:
        """Check if sherlock has been released (release_date is in the past)."""
        if not self.release_date:
            return True  # No release date means already released
        from datetime import datetime, timezone

        now = datetime.now(timezone.utc)
        release_time = self.release_date
        if release_time.tzinfo is None:
            release_time = release_time.replace(tzinfo=timezone.utc)
        return now >= release_time


class SherlockTask(BaseModel):
    """Sherlock task/question model."""

    model_config = ConfigDict(extra="ignore", populate_by_name=True)

    id: int
    title: str = ""
    completed: bool = False
    masked_flag: str | None = Field(default=None, validation_alias="masked_flag")
