"""ProLab data models."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ProLabFlag(BaseModel):
    """ProLab flag model."""

    model_config = ConfigDict(extra="ignore", populate_by_name=True)

    id: int
    title: str
    points: int = 0
    owned: bool = False


class ProLabMachine(BaseModel):
    """ProLab machine model."""

    model_config = ConfigDict(extra="ignore", populate_by_name=True)

    id: int
    name: str
    os: str | None = None


class ProLabMilestone(BaseModel):
    """ProLab milestone model."""

    model_config = ConfigDict(extra="ignore", populate_by_name=True)

    percent: float = 0
    icon: str | None = None
    text: str | None = None
    description: str | None = None
    is_milestone_reached: bool = Field(default=False, validation_alias="isMilestoneReached")
    isMilestoneReached: bool | None = None
    rarity: str | None = None

    def model_post_init(self, __context: Any) -> None:
        """Post-initialization to handle field mappings."""
        if self.isMilestoneReached is not None and not self.is_milestone_reached:
            self.is_milestone_reached = self.isMilestoneReached


class ProLabProgress(BaseModel):
    """ProLab progress model."""

    model_config = ConfigDict(extra="ignore", populate_by_name=True)

    ownership: float = 0.0
    ownership_required_for_certification: int = Field(
        default=100, validation_alias="ownership_required_for_certification"
    )
    milestones: list[ProLabMilestone] = Field(default_factory=list)


class ProLabChangeLog(BaseModel):
    """ProLab changelog entry model."""

    model_config = ConfigDict(extra="ignore", populate_by_name=True)

    id: int
    user_id: int | None = None
    type: str | None = None
    title: str | None = None
    description: str | None = None
    created_at: datetime | None = None
    user: dict[str, Any] | None = None


class ProLab(BaseModel):
    """ProLab model representing an HTB ProLab."""

    model_config = ConfigDict(extra="ignore", populate_by_name=True)

    id: int
    name: str
    release_date: datetime | None = Field(default=None, validation_alias="release_at")
    release_at: datetime | None = None  # API field name
    retired_date: datetime | None = None
    machines_count: int = Field(default=0, validation_alias="pro_machines_count")
    pro_machines_count: int | None = None  # API field name
    flags_count: int = Field(default=0, validation_alias="pro_flags_count")
    pro_flags_count: int | None = None  # API field name
    state: str | None = None
    mini: bool = False
    identifier: str | None = None
    ownership: float = 0.0
    user_eligible_for_certificate: bool = Field(
        default=False, validation_alias="user_eligible_for_certificate"
    )
    new: bool = False
    skill_level: str | None = None
    designated_category: str | None = None
    team: dict[str, Any] | str | None = None  # Can be dict or string like "red"
    level: int | None = None
    lab_servers_count: int = 0
    cover_img_url: str | None = None

    # Detailed information (from /prolab/{id}/info)
    version: str | None = None
    entry_points: list[str] | str | None = None  # Can be a list of CIDRs or a string
    description: str | None = None
    active_users: int = 0
    lab_masters: list[dict[str, Any]] = Field(default_factory=list)
    writeup_filename: str | None = None
    writeup_link: str | None = None
    discord_url: str | None = None
    forum: str | None = None
    cover_image: str | None = None
    avatar: str | None = None

    # Progress information
    flags_owned: int = 0
    total_flags: int = 0
    machines_owned: int = 0
    total_machines: int = 0

    # Nested data (populated from separate API calls)
    flags: list[ProLabFlag] = Field(default_factory=list)
    machines: list[ProLabMachine] = Field(default_factory=list)
    progress: ProLabProgress | None = None
    changelogs: list[ProLabChangeLog] = Field(default_factory=list)

    def model_post_init(self, __context: Any) -> None:
        """Post-initialization to handle field mappings."""
        # Map API field names to our field names
        if self.release_at and not self.release_date:
            self.release_date = self.release_at
        if self.pro_machines_count is not None and self.machines_count == 0:
            self.machines_count = self.pro_machines_count
        if self.pro_flags_count is not None and self.flags_count == 0:
            self.flags_count = self.pro_flags_count

    @property
    def is_active(self) -> bool:
        """Check if prolab is currently active (not retired)."""
        if self.state:
            return self.state.lower() == "active"
        return self.retired_date is None

    @property
    def completion_percentage(self) -> float:
        """Get completion percentage."""
        if self.ownership:
            return self.ownership
        if self.total_flags > 0:
            return (self.flags_owned / self.total_flags) * 100
        return 0.0

    @property
    def difficulty(self) -> str:
        """Get difficulty based on skill level."""
        return self.skill_level or "Unknown"
