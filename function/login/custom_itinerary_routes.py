"""FastAPI routes for custom itinerary drafts built from agent recommendations."""
from fastapi import APIRouter, Depends

from .custom_itinerary_manager import CustomItineraryManager
from .custom_itinerary_models import (
    AddCustomItineraryStopRequest,
    CustomItineraryDraftResponse,
    ReorderCustomItineraryRequest,
    UpdateCustomItineraryStopRequest,
)
from .routes import get_current_user


router = APIRouter(prefix="/plans", tags=["custom-itinerary"])


@router.get(
    "/{plan_id}/custom-itinerary",
    response_model=CustomItineraryDraftResponse,
    summary="获取或创建 Agent 自定义行程草稿",
)
async def get_custom_itinerary(
    plan_id: str,
    user_id: str = Depends(get_current_user),
) -> CustomItineraryDraftResponse:
    return CustomItineraryManager().get_or_create(user_id, plan_id)


@router.post(
    "/{plan_id}/custom-itinerary/stops",
    response_model=CustomItineraryDraftResponse,
    summary="把 Agent 推荐地点加入自定义行程",
)
async def add_custom_itinerary_stop(
    plan_id: str,
    request: AddCustomItineraryStopRequest,
    user_id: str = Depends(get_current_user),
) -> CustomItineraryDraftResponse:
    return CustomItineraryManager().add_stop(user_id, plan_id, request)


@router.patch(
    "/{plan_id}/custom-itinerary/stops/{stop_id}",
    response_model=CustomItineraryDraftResponse,
    summary="更新自定义行程站点",
)
async def update_custom_itinerary_stop(
    plan_id: str,
    stop_id: str,
    request: UpdateCustomItineraryStopRequest,
    user_id: str = Depends(get_current_user),
) -> CustomItineraryDraftResponse:
    return CustomItineraryManager().update_stop(user_id, plan_id, stop_id, request)


@router.delete(
    "/{plan_id}/custom-itinerary/stops/{stop_id}",
    response_model=CustomItineraryDraftResponse,
    summary="删除自定义行程站点",
)
async def remove_custom_itinerary_stop(
    plan_id: str,
    stop_id: str,
    user_id: str = Depends(get_current_user),
) -> CustomItineraryDraftResponse:
    return CustomItineraryManager().remove_stop(user_id, plan_id, stop_id)


@router.post(
    "/{plan_id}/custom-itinerary:reorder",
    response_model=CustomItineraryDraftResponse,
    summary="调整自定义行程顺序",
)
async def reorder_custom_itinerary(
    plan_id: str,
    request: ReorderCustomItineraryRequest,
    user_id: str = Depends(get_current_user),
) -> CustomItineraryDraftResponse:
    return CustomItineraryManager().reorder(user_id, plan_id, request.stop_ids)


@router.post(
    "/{plan_id}/custom-itinerary:optimize",
    response_model=CustomItineraryDraftResponse,
    summary="按站点距离优化自定义行程顺序",
)
async def optimize_custom_itinerary(
    plan_id: str,
    user_id: str = Depends(get_current_user),
) -> CustomItineraryDraftResponse:
    return CustomItineraryManager().optimize_order(user_id, plan_id)


@router.post(
    "/{plan_id}/custom-itinerary:finalize",
    response_model=CustomItineraryDraftResponse,
    summary="确认自定义行程",
)
async def finalize_custom_itinerary(
    plan_id: str,
    user_id: str = Depends(get_current_user),
) -> CustomItineraryDraftResponse:
    return CustomItineraryManager().finalize(user_id, plan_id)
