"""Sherlock data models."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator


class Sherlock(BaseModel):
    """Sherlock model representing an HTB Sherlock (DFIR challenge)."""

    model_config = ConfigDict(extra='ignore', populate_by_name=True)

    id: int
    name: str
    difficulty: str | None = None
    category_name: str | None = Field(default=None, validation_alias="category_name")
    state: str | None = None
    solves: int = 0
    is_owned: bool = Field(default=False, validation_alias="isOwned")
    progress: float = 0
    release_date: datetime | None = Field(default=None, validation_alias="release_date")
    retired: bool = False
    pinned: bool = False
    rating: float | None = None

    # Additional fields from API
    description: str | None = None
    creator_id: int | None = None
    creator_name: str | None = None

    @field_validator('solves', mode='before')
    @classmethod
    def convert_none_to_zero(cls, v: Any) -> int:
        if v is None:
            return 0
        return int(v)

    @field_validator('progress', mode='before')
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


class SherlockTask(BaseModel):
    """Sherlock task/question model."""

    model_config = ConfigDict(extra='ignore', populate_by_name=True)

    id: int
    title: str = ""
    completed: bool = False
    masked_flag: str | None = Field(default=None, validation_alias="masked_flag")
