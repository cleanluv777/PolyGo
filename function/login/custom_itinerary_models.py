"""Models for agent-assisted custom itinerary drafts."""
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from .agent_models import AgentExternalLink, AgentPoi


DraftStatus = Literal["draft", "finalized"]


class CustomItineraryStop(BaseModel):
    id: str
    poi: AgentPoi
    sequence_index: int = Field(..., ge=1)
    duration_minutes: int = Field(default=60, ge=0)
    note: str | None = None
    source_query: str | None = None
    external_links: list[AgentExternalLink] = Field(default_factory=list)
    distance_from_previous_meters: int | None = Field(default=None, ge=0)


class CustomItineraryDraftResponse(BaseModel):
    id: str
    plan_id: str
    created_by: str
    status: DraftStatus = "draft"
    stops: list[CustomItineraryStop] = Field(default_factory=list)
    total_duration_minutes: int = 0
    estimated_walking_meters: int = 0
    summary: str = "还没有添加地点"
    created: datetime | None = None
    updated: datetime | None = None


class AddCustomItineraryStopRequest(BaseModel):
    poi: AgentPoi
    external_links: list[AgentExternalLink] = Field(default_factory=list)
    source_query: str | None = Field(default=None, max_length=500)
    duration_minutes: int | None = Field(default=None, ge=0)
    note: str | None = Field(default=None, max_length=300)


class ReorderCustomItineraryRequest(BaseModel):
    stop_ids: list[str] = Field(..., min_length=1)


class UpdateCustomItineraryStopRequest(BaseModel):
    duration_minutes: int | None = Field(default=None, ge=0)
    note: str | None = Field(default=None, max_length=300)
