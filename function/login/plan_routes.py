"""
FastAPI 路由定义 - 出行计划入口 API
"""
from fastapi import APIRouter, Depends, status

from .models import PlanCreateRequest, PlanJoinRequest, PlanResponse, PlanUpdateRequest
from .plan_manager import PlanManager
from .routes import get_current_user
from loguru import logger

router = APIRouter(prefix="/plans", tags=["plans"])


@router.post("", response_model=PlanResponse, status_code=status.HTTP_201_CREATED, summary="创建出行计划入口")
async def create_plan(
    plan_data: PlanCreateRequest,
    user_id: str = Depends(get_current_user),
) -> PlanResponse:
    logger.info(f"[创建计划] user_id={user_id}, title={plan_data.title}")
    result = PlanManager.create_plan(user_id, plan_data)
    logger.info(f"[创建计划] 成功: plan_id={result.id}, invite_code={result.invite_code}")
    return result


@router.post("/join", response_model=PlanResponse, summary="通过邀请码加入出行计划")
async def join_plan(
    join_data: PlanJoinRequest,
    user_id: str = Depends(get_current_user),
) -> PlanResponse:
    logger.info(f"[加入计划] user_id={user_id}, invite_code={join_data.invite_code}")
    result = PlanManager.join_by_invite_code(user_id, join_data.invite_code)
    logger.info(f"[加入计划] 成功: user_id={user_id}, plan_id={result.id}")
    return result


@router.post("/invite/{invite_code}", response_model=PlanResponse, summary="通过邀请链接加入出行计划")
async def join_plan_by_invite_url(
    invite_code: str,
    user_id: str = Depends(get_current_user),
) -> PlanResponse:
    logger.info(f"[加入计划] user_id={user_id}, invite_code={invite_code}")
    result = PlanManager.join_by_invite_code(user_id, invite_code)
    logger.info(f"[加入计划] 成功: user_id={user_id}, plan_id={result.id}")
    return result


@router.patch("/{plan_id}", response_model=PlanResponse, summary="更新出行计划入口信息")
async def update_plan(
    plan_id: str,
    plan_data: PlanUpdateRequest,
    user_id: str = Depends(get_current_user),
) -> PlanResponse:
    logger.info(f"[更新计划] user_id={user_id}, plan_id={plan_id}, title={plan_data.title}")
    result = PlanManager.update_plan_title(user_id, plan_id, plan_data)
    logger.info(f"[更新计划] 成功: plan_id={plan_id}")
    return result


@router.get("/{plan_id}", response_model=PlanResponse, summary="获取出行计划入口信息")
async def get_plan(
    plan_id: str,
    user_id: str = Depends(get_current_user),
) -> PlanResponse:
    logger.info(f"[获取计划] user_id={user_id}, plan_id={plan_id}")
    result = PlanManager.get_plan_for_member(user_id, plan_id)
    logger.info(f"[获取计划] 成功: plan_id={plan_id}, title={result.title}, members={len(result.member_ids)}")
    return result
