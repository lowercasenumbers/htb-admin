"""Machine data models."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class Blood(BaseModel):
    """Blood (first solve) information."""

    model_config = ConfigDict(extra="ignore")

    user_id: int | None = None
    user: dict[str, Any] | None = None
    username: str | None = None
    blood_difference: str | None = None
    created_at: datetime | None = None


class Machine(BaseModel):
    """Machine model representing an HTB machine."""

    model_config = ConfigDict(extra="ignore", populate_by_name=True)

    id: int
    name: str
    os: str
    difficulty: int | str | None = None  # Can be int (difficulty rating) or string
    difficultyText: str | None = None  # API uses this field for text representation
    difficulty_chart: dict[str, Any] | None = None
    points: int = 0
    static_points: int | None = None
    release: datetime | None = None
    retired_date: datetime | None = None
    ip: str | None = None
    avatar: str | None = None
    maker: dict[str, Any] | None = None
    maker2: dict[str, Any] | None = None
    active: bool | None = None  # Can be None, True, or False
    retired: bool = False
    free: bool = False
    user_owns: int = Field(default=0, validation_alias="user_owns_count")
    root_owns: int = Field(default=0, validation_alias="root_owns_count")
    user_owns_count: int | None = None  # API field
    root_owns_count: int | None = None  # API field
    ratings_pro: float | None = None
    ratings_difficulty: float | None = None

    # Blood information
    user_blood: Blood | None = Field(default=None, validation_alias="userBlood")
    root_blood: Blood | None = Field(default=None, validation_alias="rootBlood")
    userBlood: Blood | None = None  # API field name
    rootBlood: Blood | None = None  # API field name
    user_blood_avatar: str | None = None
    root_blood_avatar: str | None = None

    # Recent activity
    authUserInUserOwns: bool | None = None
    authUserInRootOwns: bool | None = None
    authUserHasReviewed: bool | None = None

    # Ratings
    stars: float | None = None
    recommended: int | None = None

    # v5 API field names
    releaseDate: datetime | None = None
    state: str | None = None

    # Additional info
    description: str | None = None
    synopsis: str | None = None
    playInfo: dict[str, Any] | None = None
    feedbackForChart: dict[str, Any] | None = None
    reviews_count: int | None = None

    def model_post_init(self, __context: Any) -> None:
        """Post-initialization to handle field mappings."""
        # v5 API uses releaseDate; v4 used release
        if self.release is None and self.releaseDate is not None:
            self.release = self.releaseDate

        # Prefer difficultyText over difficulty if available
        if self.difficultyText:
            self.difficulty = self.difficultyText

        # Use user_owns_count/root_owns_count if available
        if self.user_owns_count is not None and self.user_owns == 0:
            self.user_owns = self.user_owns_count
        if self.root_owns_count is not None and self.root_owns == 0:
            self.root_owns = self.root_owns_count

        # Copy blood information from camelCase to snake_case
        if self.userBlood and not self.user_blood:
            self.user_blood = self.userBlood
        if self.rootBlood and not self.root_blood:
            self.root_blood = self.rootBlood

    @property
    def is_released(self) -> bool:
        """Check if machine has been released."""
        if not self.release:
            return False
        # Make comparison timezone-aware
        from datetime import timezone

        now = datetime.now(timezone.utc)
        release_time = self.release
        if release_time.tzinfo is None:
            # If release time is naive, assume UTC
            release_time = release_time.replace(tzinfo=timezone.utc)
        return now >= release_time

    @property
    def is_active(self) -> bool:
        """Check if machine is currently active (not retired)."""
        # If active is None, assume true if not retired
        if self.active is None:
            return not self.retired
        return self.active and not self.retired


class MachineInstance(BaseModel):
    """Active machine instance."""

    id: int
    machine_id: int
    machine_name: str
    ip: str | None = None
    is_spawning: bool = False
    expires_at: datetime | None = None
    spawned_at: datetime | None = None
    vpn_server_id: int | None = None

    @property
    def is_expired(self) -> bool:
        """Check if instance has expired."""
        if not self.expires_at:
            return False
        # Make comparison timezone-aware
        from datetime import timezone

        now = datetime.now(timezone.utc)
        expires_time = self.expires_at
        if expires_time.tzinfo is None:
            # If expiration time is naive, assume UTC
            expires_time = expires_time.replace(tzinfo=timezone.utc)
        return now >= expires_time
