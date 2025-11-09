"""User data models."""

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class User(BaseModel):
    """User model representing an HTB user."""

    model_config = ConfigDict(extra='ignore')  # Ignore extra fields from API

    id: int
    name: str
    avatar: str | None = None
    rank: str | None = None
    rank_id: int | None = None
    points: int = 0
    user_owns: int = 0
    system_owns: int = 0
    root_owns: int = Field(default=0, alias="system_owns")  # Some APIs use root_owns
    team: dict[str, Any] | None = None
    respects: int = 0
    university_name: str | None = None
    description: str | None = None
    country_name: str | None = None
    country_code: str | None = None

    # Blood counts
    user_bloods: int = 0
    system_bloods: int = 0
    challenge_bloods: int = 0

    # Subscription info
    isVip: bool | None = None
    isDedicatedVip: bool | None = None
    public: bool | None = None
