"""User data models."""

from typing import Any

from pydantic import AliasChoices, BaseModel, ConfigDict, Field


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
    system_owns: int = Field(default=0, validation_alias=AliasChoices("system_owns", "root_owns"))
    root_owns: int = Field(default=0, validation_alias=AliasChoices("root_owns", "system_owns"))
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


class CreatedMachine(BaseModel):
    """Machine created by a user."""

    model_config = ConfigDict(extra='ignore')

    id: int
    name: str
    os: str | None = None
    difficulty: str | None = None
    rating: float = 0.0
    user_owns: int = 0
    system_owns: int = 0


class CreatedChallenge(BaseModel):
    """Challenge created by a user."""

    model_config = ConfigDict(extra='ignore')

    id: int
    name: str
    category: str | None = Field(default=None, validation_alias="category_name")
    difficulty: str | None = None
    rating: float = 0.0
    solves: int = 0


class CreatedSherlock(BaseModel):
    """Sherlock created by a user."""

    model_config = ConfigDict(extra='ignore')

    id: int
    name: str
    difficulty: str | None = None
    rating: float = 0.0


class UserWriteup(BaseModel):
    """Writeup by a user."""

    model_config = ConfigDict(extra='ignore')

    id: int
    machine_id: int | None = None
    machine_name: str | None = None
    url: str | None = None
    likes: int = 0
    dislikes: int = 0
    type: str | None = None


class UserContent(BaseModel):
    """Content created by a user."""

    model_config = ConfigDict(extra='ignore')

    machines: list[CreatedMachine] = []
    challenges: list[CreatedChallenge] = []
    sherlocks: list[CreatedSherlock] = []
    writeups: list[UserWriteup] = []

    @property
    def has_content(self) -> bool:
        """Check if user has any created content."""
        return bool(self.machines or self.challenges or self.sherlocks)
