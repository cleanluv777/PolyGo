"""FastAPI routes for Guangzhou location recommendations."""
from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field

from .location_recommendation_manager import LocationRecommendationManager
from .location_recommendation_models import (
    ClarificationAnswerRequest,
    ClarificationScope,
    LocationRecommendationBundleResponse,
    RecommendationSessionCreateRequest,
    RegionVoteRequest,
)
from .routes import get_current_user


router = APIRouter(tags=["location-recommendations"])


class PlanLocationRecommendationRequest(BaseModel):
    activity_type: str = Field(default="dinner", min_length=1, max_length=60)
    target_date: str | None = None


class ClarificationGenerateRequest(BaseModel):
    scope: ClarificationScope
    target_id: str | None = None


class ItineraryFinalizeRequest(BaseModel):
    itinerary_id: str = Field(..., min_length=1)


@router.post(
    "/recommendations/sessions",
    response_model=LocationRecommendationBundleResponse,
    status_code=status.HTTP_201_CREATED,
    summary="创建通用位置推荐会话",
)
async def create_recommendation_session(
    request: RecommendationSessionCreateRequest,
    user_id: str = Depends(get_current_user),
) -> LocationRecommendationBundleResponse:
    payload = request.model_copy(update={"created_by": user_id})
    return LocationRecommendationManager().create_from_input(payload)


@router.get(
    "/recommendations/sessions/{session_id}",
    response_model=LocationRecommendationBundleResponse,
    summary="读取位置推荐会话",
)
async def get_recommendation_session(
    session_id: str,
    user_id: str = Depends(get_current_user),
) -> LocationRecommendationBundleResponse:
    return LocationRecommendationManager().get_bundle(user_id, session_id)


@router.post(
    "/recommendations/sessions/{session_id}/regions:generate",
    response_model=LocationRecommendationBundleResponse,
    summary="重新生成推荐区域",
)
async def generate_recommendation_regions(
    session_id: str,
    user_id: str = Depends(get_current_user),
) -> LocationRecommendationBundleResponse:
    return LocationRecommendationManager().generate_and_persist_regions(user_id, session_id)


@router.post(
    "/recommendations/sessions/{session_id}/regions/{region_id}/votes",
    response_model=LocationRecommendationBundleResponse,
    summary="保存推荐区域投票",
)
async def vote_recommendation_region(
    session_id: str,
    region_id: str,
    request: RegionVoteRequest,
    user_id: str = Depends(get_current_user),
) -> LocationRecommendationBundleResponse:
    return LocationRecommendationManager().vote_region(user_id, session_id, region_id, request.vote, request.reason)


@router.post(
    "/recommendations/sessions/{session_id}/regions/{region_id}:select",
    response_model=LocationRecommendationBundleResponse,
    summary="创建者确认推荐区域",
)
async def select_recommendation_region(
    session_id: str,
    region_id: str,
    user_id: str = Depends(get_current_user),
) -> LocationRecommendationBundleResponse:
    return LocationRecommendationManager().owner_select_region(user_id, session_id, region_id)


@router.post(
    "/recommendations/sessions/{session_id}/itineraries:generate",
    response_model=LocationRecommendationBundleResponse,
    summary="生成区域内推荐行程",
)
async def generate_recommendation_itineraries(
    session_id: str,
    user_id: str = Depends(get_current_user),
) -> LocationRecommendationBundleResponse:
    return LocationRecommendationManager().generate_and_persist_itineraries(user_id, session_id)


@router.post(
    "/recommendations/sessions/{session_id}/clarifications:generate",
    response_model=LocationRecommendationBundleResponse,
    summary="生成澄清问题",
)
async def generate_recommendation_clarifications(
    session_id: str,
    request: ClarificationGenerateRequest,
    user_id: str = Depends(get_current_user),
) -> LocationRecommendationBundleResponse:
    return LocationRecommendationManager().generate_clarification_questions(
        user_id,
        session_id,
        request.scope,
        request.target_id,
    )


@router.post(
    "/recommendations/sessions/{session_id}/clarifications/{question_id}/answers",
    response_model=LocationRecommendationBundleResponse,
    summary="保存澄清问题答案",
)
async def answer_recommendation_clarification(
    session_id: str,
    question_id: str,
    request: ClarificationAnswerRequest,
    user_id: str = Depends(get_current_user),
) -> LocationRecommendationBundleResponse:
    return LocationRecommendationManager().save_clarification_answer(user_id, session_id, question_id, request.answer)


@router.post(
    "/recommendations/sessions/{session_id}/finalize",
    response_model=LocationRecommendationBundleResponse,
    summary="确认最终推荐行程",
)
async def finalize_recommendation_itinerary(
    session_id: str,
    request: ItineraryFinalizeRequest,
    user_id: str = Depends(get_current_user),
) -> LocationRecommendationBundleResponse:
    return LocationRecommendationManager().finalize_itinerary(user_id, session_id, request.itinerary_id)


@router.post(
    "/plans/{plan_id}/location-recommendation",
    response_model=LocationRecommendationBundleResponse,
    summary="从出行计划创建或恢复位置推荐会话",
)
async def create_or_restore_plan_location_recommendation(
    plan_id: str,
    request: PlanLocationRecommendationRequest | None = None,
    user_id: str = Depends(get_current_user),
) -> LocationRecommendationBundleResponse:
    payload = request or PlanLocationRecommendationRequest()
    return LocationRecommendationManager().create_or_restore_from_plan(
        user_id,
        plan_id,
        payload.activity_type,
        payload.target_date,
    )
