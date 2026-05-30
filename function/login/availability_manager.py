"""
出行计划成员可用时段管理逻辑
"""
from datetime import datetime, timezone
from typing import Any

from fastapi import HTTPException, status
from pocketbase.client import ClientResponseError

from .database import get_pb
from .models import (
    AvailabilityCreateRequest,
    AvailabilityResponse,
    AvailabilityUpdateRequest,
    TimeRecommendationResponse,
    TimeSlotStats,
)
from .plan_manager import PlanManager


class AvailabilityManager:
    AVAILABILITIES_COLLECTION = "travel_availabilities"
    TIME_PERIOD_ORDER = {"morning": 0, "afternoon": 1, "evening": 2}

    @staticmethod
    def create_availability(
        user_id: str,
        plan_id: str,
        availability_data: AvailabilityCreateRequest,
    ) -> AvailabilityResponse:
        PlanManager.get_plan_for_member(user_id, plan_id)
        payload = availability_data.model_dump()
        payload.update({"plan_id": plan_id, "user_id": user_id})

        try:
            record = get_pb().collection(AvailabilityManager.AVAILABILITIES_COLLECTION).create(payload)
        except ClientResponseError as exc:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="创建可用时段失败，请确认 travel_availabilities 集合已配置",
            ) from exc

        return AvailabilityManager.record_to_response(record)

    @staticmethod
    def list_availabilities(user_id: str, plan_id: str) -> list[AvailabilityResponse]:
        PlanManager.get_plan_for_member(user_id, plan_id)
        try:
            result = get_pb().collection(AvailabilityManager.AVAILABILITIES_COLLECTION).get_list(
                1,
                200,
                query_params={"filter": f'plan_id = "{plan_id}"', "sort": "available_date,time_period,created"},
            )
        except ClientResponseError as exc:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="获取可用时段失败",
            ) from exc

        return [AvailabilityManager.record_to_response(record) for record in result.items]

    @staticmethod
    def recommend_time(user_id: str, plan_id: str) -> TimeRecommendationResponse:
        plan = PlanManager.get_plan_for_member(user_id, plan_id)
        availabilities = AvailabilityManager.list_availabilities(user_id, plan_id)
        member_user_ids = set(plan.member_ids)
        slot_users: dict[tuple[str, str], set[str]] = {}
        submitted_user_ids: set[str] = set()

        for availability in availabilities:
            if availability.user_id not in member_user_ids:
                continue

            submitted_user_ids.add(availability.user_id)
            slot_key = (availability.available_date, availability.time_period)
            slot_users.setdefault(slot_key, set()).add(availability.user_id)

        stats = [
            TimeSlotStats(
                available_date=available_date,
                time_period=time_period,
                count=len(user_ids),
                user_ids=AvailabilityManager.sort_member_user_ids(plan.member_ids, user_ids),
            )
            for (available_date, time_period), user_ids in slot_users.items()
        ]
        stats.sort(key=lambda item: (item.available_date, AvailabilityManager.TIME_PERIOD_ORDER[item.time_period]))

        max_count = max((item.count for item in stats), default=0)
        recommended_slots = [item for item in stats if item.count == max_count] if max_count else []

        return TimeRecommendationResponse(
            plan_id=plan.id,
            total_members=len(plan.member_ids),
            submitted_user_ids=AvailabilityManager.sort_member_user_ids(plan.member_ids, submitted_user_ids),
            recommended_slots=recommended_slots,
            stats=stats,
        )

    @staticmethod
    def update_availability(
        user_id: str,
        plan_id: str,
        availability_id: str,
        availability_data: AvailabilityUpdateRequest,
    ) -> AvailabilityResponse:
        PlanManager.get_plan_for_member(user_id, plan_id)
        AvailabilityManager.get_owned_record(user_id, plan_id, availability_id)
        payload = availability_data.to_update_payload()

        try:
            record = get_pb().collection(AvailabilityManager.AVAILABILITIES_COLLECTION).update(
                availability_id,
                payload,
            )
        except ClientResponseError as exc:
            raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="更新可用时段失败") from exc

        return AvailabilityManager.record_to_response(record)

    @staticmethod
    def delete_availability(user_id: str, plan_id: str, availability_id: str) -> None:
        PlanManager.get_plan_for_member(user_id, plan_id)
        AvailabilityManager.get_owned_record(user_id, plan_id, availability_id)
        try:
            get_pb().collection(AvailabilityManager.AVAILABILITIES_COLLECTION).delete(availability_id)
        except ClientResponseError as exc:
            raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="删除可用时段失败") from exc

    @staticmethod
    def get_owned_record(user_id: str, plan_id: str, availability_id: str) -> Any:
        try:
            record = get_pb().collection(AvailabilityManager.AVAILABILITIES_COLLECTION).get_one(availability_id)
        except ClientResponseError as exc:
            if exc.status == 404:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="可用时段不存在") from exc
            raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="获取可用时段失败") from exc

        if getattr(record, "plan_id", "") != plan_id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="可用时段不存在")
        if getattr(record, "user_id", "") != user_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="只能修改自己的可用时段")
        return record

    @staticmethod
    def record_to_response(record: Any) -> AvailabilityResponse:
        return AvailabilityResponse(
            id=record.id,
            plan_id=getattr(record, "plan_id", ""),
            user_id=getattr(record, "user_id", ""),
            available_date=getattr(record, "available_date", ""),
            time_period=getattr(record, "time_period", "morning"),
            location_name=getattr(record, "location_name", "未命名地点") or "未命名地点",
            longitude=getattr(record, "longitude", 0.0),
            latitude=getattr(record, "latitude", 0.0),
            transportation=getattr(record, "transportation", "walking"),
            note=getattr(record, "note", None),
            created=AvailabilityManager.parse_datetime(record.created),
            updated=AvailabilityManager.parse_datetime(record.updated),
        )

    @staticmethod
    def parse_datetime(value: Any) -> datetime:
        if isinstance(value, datetime):
            return value
        if value in (None, ""):
            return datetime.now(timezone.utc)
        if isinstance(value, str):
            normalized = value.replace("Z", "+00:00")
            return datetime.fromisoformat(normalized)
        raise ValueError("Invalid PocketBase datetime value")

    @staticmethod
    def sort_member_user_ids(member_ids: list[str], user_ids: set[str]) -> list[str]:
        member_order = {member_id: index for index, member_id in enumerate(member_ids)}
        return sorted(user_ids, key=lambda user_id: (member_order.get(user_id, len(member_order)), user_id))
