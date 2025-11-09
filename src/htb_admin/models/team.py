"""Team data models."""


from pydantic import BaseModel, ConfigDict, Field


class TeamMember(BaseModel):
    """Team member model."""

    model_config = ConfigDict(extra='ignore')

    id: int
    name: str
    avatar: str | None = None
    rank: str | None = None
    points: int = 0
    user_owns: int = 0
    system_owns: int = 0
    respects: int = 0
    user_bloods_count: int = 0
    root_bloods_count: int = 0


class Team(BaseModel):
    """Team model representing an HTB team."""

    model_config = ConfigDict(extra='ignore')

    id: int
    name: str
    description: str | None = None
    avatar: str | None = None
    points: int = 0
    ranking: int | None = None
    country_name: str | None = None
    country_code: str | None = None
    captain_id: int | None = None
    public: bool | None = None
    members: list[TeamMember] = Field(default_factory=list)
    member_count: int = 0

    # Statistics
    user_owns: int = 0
    system_owns: int = 0
    user_bloods: int = 0
    system_bloods: int = 0
    challenge_bloods: int = 0
    respects: int = 0
