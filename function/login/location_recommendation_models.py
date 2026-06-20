"""Pydantic models for location recommendation sessions and results."""
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


RecommendationStatus = Literal[
    "draft",
    "regions_generated",
    "region_voting",
    "needs_owner_confirmation",
    "region_selected",
    "itineraries_generated",
    "clarifying",
    "finalized",
]
RecommendationSourceType = Literal["plan", "generic"]
RegionSource = Literal["weighted_center", "popular_seed", "hybrid", "poi_cluster", "transit_grid"]
DataQuality = Literal["live", "mixed", "estimated"]
RegionVoteValue = Literal["up", "down", "neutral"]
ClarificationScope = Literal["region", "itinerary"]
ClarificationQuestionType = Literal["preference", "constraint", "routing", "weather"]


class RecommendationParticipant(BaseModel):
    user_id: str
    location_name: str
    longitude: float = Field(..., ge=-180, le=180)
    latitude: float = Field(..., ge=-90, le=90)
    transportation: str


class RecommendationScores(BaseModel):
    travel_cost_score: float = Field(..., ge=0, le=1)
    fairness_score: float = Field(..., ge=0, le=1)
    transport_fit_score: float = Field(..., ge=0, le=1)
    weather_fit_score: float = Field(..., ge=0, le=1)
    poi_density_score: float = Field(..., ge=0, le=1)
    centrality_score: float = Field(..., ge=0, le=1)
    preference_score: float = Field(default=0.5, ge=0, le=1)
    total_score: float = Field(..., ge=0, le=1)


class GeoPoint(BaseModel):
    longitude: float = Field(..., ge=-180, le=180)
    latitude: float = Field(..., ge=-90, le=90)


class ExternalLink(BaseModel):
    label: str
    url: str


class RepresentativePoi(BaseModel):
    id: str
    name: str
    category: str = ""
    address: str = ""
    longitude: float | None = Field(default=None, ge=-180, le=180)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    distance_meters: int | None = Field(default=None, ge=0)
    source: Literal["amap", "fallback"] = "fallback"
    external_links: list[ExternalLink] = Field(default_factory=list)


class RegionVoteResponse(BaseModel):
    user_id: str
    region_id: str
    vote: RegionVoteValue = "neutral"
    reason: str | None = None
    created: datetime | None = None


class ClarificationAnswerResponse(BaseModel):
    question_id: str
    user_id: str
    answer: str
    created: datetime | None = None


class RecommendationSessionCreateRequest(BaseModel):
    source_type: RecommendationSourceType = "generic"
    source_id: str | None = None
    city: str
    activity_type: str
    target_date: str | None = None
    created_by: str | None = None
    participants: list[RecommendationParticipant] = Field(default_factory=list)
    answers: list[ClarificationAnswerResponse] = Field(default_factory=list)


class RecommendationSessionResponse(BaseModel):
    id: str
    source_type: RecommendationSourceType = "generic"
    source_id: str | None = None
    status: RecommendationStatus = "draft"
    city: str
    activity_type: str
    target_date: str | None = None
    weather: dict[str, object] | None = None
    selected_region_id: str | None = None
    selected_itinerary_id: str | None = None
    created_by: str
    participant_ids: list[str] = Field(default_factory=list)
    created: datetime | None = None
    updated: datetime | None = None


class RecommendedRegionResponse(BaseModel):
    id: str
    session_id: str | None = None
    name: str
    center: GeoPoint
    radius_meters: int = Field(..., ge=0)
    source: RegionSource
    scores: RecommendationScores
    reasons: list[str] = Field(default_factory=list)
    data_quality: DataQuality = "estimated"
    weather: dict[str, object] | None = None
    votes: list[RegionVoteResponse] = Field(default_factory=list)
    representative_pois: list[RepresentativePoi] = Field(default_factory=list)
    poi_category_summary: dict[str, int] = Field(default_factory=dict)
    generation_method: str = "deterministic"


class RegionVoteRequest(BaseModel):
    region_id: str
    vote: RegionVoteValue
    reason: str | None = None


class RegionSelectionRequest(BaseModel):
    region_id: str


class PoiStop(BaseModel):
    id: str
    amap_id: str | None = None
    name: str
    sequence_index: int = Field(..., ge=1)
    longitude: float = Field(..., ge=-180, le=180)
    latitude: float = Field(..., ge=-90, le=90)
    category: str
    address: str | None = None
    description: str | None = None
    duration_minutes: int | None = Field(default=None, ge=0)
    indoor: bool = False
    external_links: list[ExternalLink] = Field(default_factory=list)
    distance_from_previous_meters: int | None = Field(default=None, ge=0)


class RecommendedItineraryResponse(BaseModel):
    id: str
    session_id: str | None = None
    region_id: str
    title: str
    summary: str
    poi_sequence: list[PoiStop] = Field(default_factory=list)
    scores: RecommendationScores
    reasons: list[str] = Field(default_factory=list)
    data_quality: DataQuality = "estimated"
    route_type: str = "meal_plus_leisure"
    total_duration_minutes: int | None = Field(default=None, ge=0)
    estimated_walking_meters: int | None = Field(default=None, ge=0)
    preference_summary: str | None = None


class ClarificationQuestionResponse(BaseModel):
    id: str
    session_id: str
    scope: ClarificationScope
    question_type: ClarificationQuestionType
    question: str
    options: list[str] = Field(default_factory=list)
    target_id: str | None = None
    answers: list[ClarificationAnswerResponse] = Field(default_factory=list)


class ClarificationAnswerRequest(BaseModel):
    question_id: str
    answer: str


class LocationRecommendationBundleResponse(BaseModel):
    session: RecommendationSessionResponse
    participants: list[RecommendationParticipant] = Field(default_factory=list)
    regions: list[RecommendedRegionResponse] = Field(default_factory=list)
    selected_region: RecommendedRegionResponse | None = None
    itineraries: list[RecommendedItineraryResponse] = Field(default_factory=list)
    selected_itinerary: RecommendedItineraryResponse | None = None
    clarification_questions: list[ClarificationQuestionResponse] = Field(default_factory=list)
