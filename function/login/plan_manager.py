"""
出行计划入口创建和加入逻辑
"""
from datetime import datetime, timezone
import secrets
from typing import Any

from fastapi import HTTPException, status
from pocketbase.client import ClientResponseError

from .create_account import AccountManager
from .database import get_pb
from .models import PlanCreateRequest, PlanMemberProfile, PlanResponse, PlanUpdateRequest


class PlanManager:
    PLANS_COLLECTION = "travel_plans"
    INVITE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    INVITE_CODE_LENGTH = 8
    MAX_INVITE_ATTEMPTS = 8

    @staticmethod
    def _is_invite_code_conflict(exc: ClientResponseError) -> bool:
        status_code = getattr(exc, "status", None)
        error_text = str(exc).lower()
        return (
            status_code in {400, 409}
            and "invite_code" in error_text
            and any(keyword in error_text for keyword in ("unique", "duplicate", "already exists"))
        )

    @staticmethod
    def create_plan(user_id: str, plan_data: PlanCreateRequest) -> PlanResponse:
        for _ in range(PlanManager.MAX_INVITE_ATTEMPTS):
            invite_code = PlanManager.generate_unique_invite_code()
            payload = {
                "title": plan_data.title.strip(),
                "invite_code": invite_code,
                "owner_id": user_id,
                "member_ids": [user_id],
                "content": {},
            }

            try:
                record = get_pb().collection(PlanManager.PLANS_COLLECTION).create(payload)
                return PlanManager.record_to_response(record)
            except ClientResponseError as exc:
                if PlanManager._is_invite_code_conflict(exc):
                    continue
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail="创建出行计划失败，请确认 travel_plans 集合已配置",
                ) from exc

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="创建出行计划失败，请稍后重试",
        )

    @staticmethod
    def _add_member_with_retry(invite_code: str, user_id: str) -> Any:
        last_exc: ClientResponseError | None = None

        for _ in range(PlanManager.MAX_INVITE_ATTEMPTS):
            record = PlanManager.get_record_by_invite_code(invite_code)
            record_dict = PlanManager.record_to_dict(record)
            member_ids = list(record_dict.get("member_ids") or [])

            if user_id in member_ids:
                return record

            merged_member_ids = member_ids + [user_id]

            try:
                updated_record = get_pb().collection(PlanManager.PLANS_COLLECTION).update(
                    record.id,
                    {"member_ids": merged_member_ids},
                )
            except ClientResponseError as exc:
                last_exc = exc
                continue

            updated_response = PlanManager.record_to_response(updated_record)
            if user_id in updated_response.member_ids:
                return updated_record

        if last_exc is not None:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="加入出行计划失败",
            ) from last_exc

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="加入出行计划失败",
        )

    @staticmethod
    def join_by_invite_code(user_id: str, invite_code: str) -> PlanResponse:
        updated_record = PlanManager._add_member_with_retry(invite_code, user_id)
        return PlanManager.record_to_response(updated_record)

    @staticmethod
    def get_plan_for_member(user_id: str, plan_id: str) -> PlanResponse:
        try:
            record = get_pb().collection(PlanManager.PLANS_COLLECTION).get_one(plan_id)
        except ClientResponseError as exc:
            if exc.status == 404:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="出行计划不存在") from exc
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="获取出行计划失败",
            ) from exc

        response = PlanManager.record_to_response(record)
        if user_id not in response.member_ids:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="您不是该出行计划成员")
        return response

    @staticmethod
    def update_plan_title(user_id: str, plan_id: str, plan_data: PlanUpdateRequest) -> PlanResponse:
        try:
            record = get_pb().collection(PlanManager.PLANS_COLLECTION).get_one(plan_id)
        except ClientResponseError as exc:
            if exc.status == 404:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="出行计划不存在") from exc
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="获取出行计划失败",
            ) from exc

        if getattr(record, "owner_id", "") != user_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="只有计划创建者可以修改计划标题")

        try:
            updated_record = get_pb().collection(PlanManager.PLANS_COLLECTION).update(
                plan_id,
                {"title": plan_data.title},
            )
        except ClientResponseError as exc:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="更新出行计划失败",
            ) from exc

        return PlanManager.record_to_response(updated_record)

    @staticmethod
    def generate_unique_invite_code() -> str:
        for _ in range(PlanManager.MAX_INVITE_ATTEMPTS):
            invite_code = "".join(
                secrets.choice(PlanManager.INVITE_ALPHABET)
                for _ in range(PlanManager.INVITE_CODE_LENGTH)
            )
            if not PlanManager.invite_code_exists(invite_code):
                return invite_code

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="生成邀请码失败，请重试",
        )

    @staticmethod
    def invite_code_exists(invite_code: str) -> bool:
        try:
            result = get_pb().collection(PlanManager.PLANS_COLLECTION).get_list(
                1,
                1,
                query_params={"filter": f'invite_code = "{invite_code}"'},
            )
            return result.total_items > 0
        except ClientResponseError as exc:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="检查邀请码失败，请确认 travel_plans 集合已配置",
            ) from exc

    @staticmethod
    def get_record_by_invite_code(invite_code: str) -> Any:
        normalized_code = PlanManager.normalize_invite_code(invite_code)
        try:
            result = get_pb().collection(PlanManager.PLANS_COLLECTION).get_list(
                1,
                1,
                query_params={"filter": f'invite_code = "{normalized_code}"'},
            )
        except ClientResponseError as exc:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="查询出行计划失败",
            ) from exc

        if result.total_items == 0:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="邀请码不存在")
        return result.items[0]

    @staticmethod
    def normalize_invite_code(invite_code: str) -> str:
        normalized_code = invite_code.strip().upper()
        if (
            len(normalized_code) != PlanManager.INVITE_CODE_LENGTH
            or any(char not in PlanManager.INVITE_ALPHABET for char in normalized_code)
        ):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="邀请码不存在")
        return normalized_code

    @staticmethod
    def fetch_users_by_ids(member_ids: list[str]) -> dict[str, Any]:
        unique_member_ids = list(dict.fromkeys(member_id for member_id in member_ids if member_id))
        if not unique_member_ids:
            return {}

        users_collection = getattr(AccountManager, "USERS_COLLECTION", None)
        if users_collection:
            filter_parts = [f'id = "{member_id}"' for member_id in unique_member_ids]
            try:
                result = get_pb().collection(users_collection).get_list(
                    1,
                    len(unique_member_ids),
                    query_params={"filter": " || ".join(filter_parts)},
                )
                return {user.id: user for user in result.items}
            except ClientResponseError as exc:
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail="查询出行成员失败",
                ) from exc

        user_cache: dict[str, Any] = {}
        for member_id in unique_member_ids:
            user_cache[member_id] = AccountManager.get_user_by_id(member_id)
        return user_cache

    @staticmethod
    def build_member_profiles(member_ids: list[str]) -> list[PlanMemberProfile]:
        users_by_id = PlanManager.fetch_users_by_ids(member_ids)
        profiles = []
        for index, member_id in enumerate(member_ids):
            user = users_by_id.get(member_id)
            raw_name = getattr(user, "name", "") or ""
            username = raw_name.strip() if raw_name.strip() else f"成员 {index + 1}"
            profiles.append(PlanMemberProfile(id=member_id, username=username))
        return profiles

    @staticmethod
    def record_to_response(record: Any) -> PlanResponse:
        invite_code = getattr(record, "invite_code", "")
        member_ids = list(getattr(record, "member_ids", []) or [])
        return PlanResponse(
            id=record.id,
            title=getattr(record, "title", "未命名出行计划"),
            invite_code=invite_code,
            invite_url=f"/plans/invite/{invite_code}",
            owner_id=getattr(record, "owner_id", ""),
            member_ids=member_ids,
            member_profiles=PlanManager.build_member_profiles(member_ids),
            created=PlanManager.parse_datetime(record.created),
            updated=PlanManager.parse_datetime(record.updated),
        )

    @staticmethod
    def record_to_dict(record: Any) -> dict[str, Any]:
        return {
            "title": getattr(record, "title", "未命名出行计划"),
            "invite_code": getattr(record, "invite_code", ""),
            "owner_id": getattr(record, "owner_id", ""),
            "member_ids": getattr(record, "member_ids", []) or [],
        }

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
