"""Challenge data models."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator


class Challenge(BaseModel):
    """Challenge model representing an HTB challenge."""

    model_config = ConfigDict(extra="ignore", populate_by_name=True)

    id: int
    name: str
    category: str | None = Field(default=None, validation_alias="category_name")
    difficulty: str | None = None
    difficulty_chart: dict[str, Any] | None = None
    points: int = 0
    solves: int = Field(default=0, validation_alias="solves")
    likes: int = 0
    dislikes: int = 0
    description: str | None = None
    retired: bool = False
    solved: bool = Field(default=False, validation_alias="isSolved")
    has_docker: bool = Field(default=False, validation_alias="docker")
    has_download: bool = Field(default=False, validation_alias="download")

    release_date: datetime | None = Field(default=None, validation_alias="release_date")
    retired_date: datetime | None = Field(default=None, validation_alias="retired_date")

    # Author information
    creator_id: int | None = Field(default=None, validation_alias="creator_id")
    creator_name: str | None = Field(default=None, validation_alias="creator_name")
    creator2_id: int | None = Field(default=None, validation_alias="creator2_id")
    creator2_name: str | None = Field(default=None, validation_alias="creator2_name")

    # First blood information
    first_blood_user: str | None = None
    first_blood_user_id: int | None = None
    first_blood_time: str | None = None

    # Additional fields from API
    avatar: str | None = None
    sha256: str | None = None
    docker_ip: str | None = None
    docker_ports: str | int | list | None = None

    # User-specific state
    authUserSolve: bool | None = None
    isActive: bool | None = None
    recommended: int = 0

    @field_validator("has_docker", "has_download", mode="before")
    @classmethod
    def convert_none_to_false(cls, v: Any) -> bool:
        """Convert None to False for boolean fields."""
        if v is None:
            return False
        return bool(v)

    @field_validator("recommended", "points", "likes", "dislikes", mode="before")
    @classmethod
    def convert_none_to_zero(cls, v: Any) -> int:
        """Convert None to 0 for integer fields."""
        if v is None:
            return 0
        return int(v)

    def model_post_init(self, __context: Any) -> None:
        """Handle field mappings after initialization."""
        # Map authUserSolve to solved if present
        if self.authUserSolve is not None and not self.solved:
            self.solved = self.authUserSolve

    @property
    def is_active(self) -> bool:
        """Check if challenge is currently active (not retired)."""
        return not self.retired

    @property
    def has_instance(self) -> bool:
        """Check if challenge has an active Docker instance."""
        return bool(self.docker_ip)


class ChallengeInstance(BaseModel):
    """Challenge Docker instance model."""

    model_config = ConfigDict(extra="ignore", populate_by_name=True)

    id: int = 0
    challenge_id: int
    challenge_name: str = ""
    ip: str | None = Field(default=None, validation_alias="docker_ip")
    port: int | str | list | None = Field(default=None, validation_alias="docker_ports")
    expires_at: datetime | None = None

    @property
    def connection_string(self) -> str | None:
        """Get the connection string (ip:port) for the instance."""
        if self.ip and self.port:
            port_str = (
                "/".join(str(p) for p in self.port)
                if isinstance(self.port, list)
                else str(self.port)
            )
            return f"{self.ip}:{port_str}"
        elif self.ip:
            return self.ip
        return None

    @property
    def is_expired(self) -> bool:
        """Check if instance has expired."""
        if not self.expires_at:
            return False
        return datetime.now(self.expires_at.tzinfo) > self.expires_at


class ChallengeCategory(BaseModel):
    """Challenge category model."""

    model_config = ConfigDict(extra="ignore")

    id: int
    name: str
    challenges_count: int = 0
