"""
FastAPI 路由定义 - 出行计划成员可用时段 API
"""
from fastapi import APIRouter, Depends, Response, status

from .availability_manager import AvailabilityManager
from .models import (
    AvailabilityCreateRequest,
    AvailabilityResponse,
    AvailabilityUpdateRequest,
    TimeRecommendationResponse,
)
from .routes import get_current_user
from loguru import logger

router = APIRouter(prefix="/plans", tags=["plan-availabilities"])


@router.post(
    "/{plan_id}/availabilities",
    response_model=AvailabilityResponse,
    status_code=status.HTTP_201_CREATED,
    summary="新增出行计划可用时段",
)
async def create_availability(
    plan_id: str,
    availability_data: AvailabilityCreateRequest,
    user_id: str = Depends(get_current_user),
) -> AvailabilityResponse:
    logger.info(
        f"[新增时段] user_id={user_id}, plan_id={plan_id}, "
        f"date={availability_data.available_date}, period={availability_data.time_period}, "
        f"location={availability_data.location_name}"
    )
    result = AvailabilityManager.create_availability(user_id, plan_id, availability_data)
    logger.info(f"[新增时段] 成功: availability_id={result.id}")
    return result


@router.get(
    "/{plan_id}/availabilities",
    response_model=list[AvailabilityResponse],
    summary="获取出行计划可用时段列表",
)
async def list_availabilities(
    plan_id: str,
    user_id: str = Depends(get_current_user),
) -> list[AvailabilityResponse]:
    logger.info(f"[获取时段列表] user_id={user_id}, plan_id={plan_id}")
    result = AvailabilityManager.list_availabilities(user_id, plan_id)
    logger.info(f"[获取时段列表] 成功: plan_id={plan_id}, count={len(result)}")
    return result


@router.get(
    "/{plan_id}/time-recommendation",
    response_model=TimeRecommendationResponse,
    summary="获取出行计划推荐时间",
)
async def get_time_recommendation(
    plan_id: str,
    user_id: str = Depends(get_current_user),
) -> TimeRecommendationResponse:
    logger.info(f"[获取推荐时间] user_id={user_id}, plan_id={plan_id}")
    result = AvailabilityManager.recommend_time(user_id, plan_id)
    logger.info(
        f"[获取推荐时间] 成功: plan_id={plan_id}, "
        f"total_members={result.total_members}, submitted={len(result.submitted_user_ids)}, "
        f"recommended_slots={len(result.recommended_slots)}"
    )
    return result


@router.patch(
    "/{plan_id}/availabilities/{availability_id}",
    response_model=AvailabilityResponse,
    summary="更新自己的出行计划可用时段",
)
async def update_availability(
    plan_id: str,
    availability_id: str,
    availability_data: AvailabilityUpdateRequest,
    user_id: str = Depends(get_current_user),
) -> AvailabilityResponse:
    logger.info(f"[更新时段] user_id={user_id}, plan_id={plan_id}, availability_id={availability_id}")
    result = AvailabilityManager.update_availability(user_id, plan_id, availability_id, availability_data)
    logger.info(f"[更新时段] 成功: availability_id={availability_id}")
    return result


@router.delete(
    "/{plan_id}/availabilities/{availability_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="删除自己的出行计划可用时段",
)
async def delete_availability(
    plan_id: str,
    availability_id: str,
    user_id: str = Depends(get_current_user),
) -> Response:
    logger.info(f"[删除时段] user_id={user_id}, plan_id={plan_id}, availability_id={availability_id}")
    AvailabilityManager.delete_availability(user_id, plan_id, availability_id)
    logger.info(f"[删除成功] availability_id={availability_id}")
    return Response(status_code=status.HTTP_204_NO_CONTENT)
