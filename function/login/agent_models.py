"""Pydantic models for the lightweight travel decision agent."""
from typing import Literal

from pydantic import BaseModel, Field, StrictStr, field_validator


AgentResponseStatus = Literal["answered", "needs_clarification", "blocked", "fallback"]
AgentToolRoute = Literal["brand_search", "category_search", "context_search", "fallback_search"]


class TravelAgentRequest(BaseModel):
    message: StrictStr = Field(..., min_length=1, max_length=500, description="用户自然语言需求")

    @field_validator("message", mode="before")
    @classmethod
    def normalize_message(cls, value: str) -> str:
        if not isinstance(value, str):
            return value
        normalized = value.strip()
        if not normalized:
            raise ValueError("请输入你的出行需求")
        return normalized


class AgentPreferences(BaseModel):
    activity_type: str | None = None
    cuisine: str | None = None
    specific_place_or_brand: str | None = None
    poi_category: str | None = None
    budget: str | None = None
    transport_priority: str | None = None
    crowd_type: str | None = None
    atmosphere: str | None = None
    weather_constraint: str | None = None
    must_match_brand: bool = False
    search_keywords: list[str] = Field(default_factory=list)
    keywords: list[str] = Field(default_factory=list)


class AgentTraceStep(BaseModel):
    step: str
    detail: str
    status: Literal["success", "warning", "fallback"] = "success"
    tool: str | None = None


class AgentExternalLink(BaseModel):
    label: str
    url: str


class AgentPoi(BaseModel):
    id: str
    name: str
    address: str = ""
    longitude: float | None = None
    latitude: float | None = None
    category: str = ""
    distance_meters: int | None = None
    source: Literal["amap", "fallback"] = "amap"


class AgentRecommendation(BaseModel):
    poi: AgentPoi
    score: float = Field(..., ge=0, le=1)
    reasons: list[str] = Field(default_factory=list)
    external_links: list[AgentExternalLink] = Field(default_factory=list)


class TravelAgentResponse(BaseModel):
    status: AgentResponseStatus
    reply: str
    clarification_question: str | None = None
    preferences: AgentPreferences
    tool_route: AgentToolRoute | None = None
    recommendations: list[AgentRecommendation] = Field(default_factory=list)
    trace: list[AgentTraceStep] = Field(default_factory=list)
    fallback_used: bool = False
