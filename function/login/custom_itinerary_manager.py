"""Persistence and ordering logic for agent-assisted custom itinerary drafts."""
from __future__ import annotations

import math
import uuid
from datetime import datetime, timezone
from typing import Any, Protocol

from fastapi import HTTPException, status
from pocketbase.client import ClientResponseError

from .agent_models import AgentExternalLink, AgentPoi
from .custom_itinerary_models import (
    AddCustomItineraryStopRequest,
    CustomItineraryDraftResponse,
    CustomItineraryStop,
    UpdateCustomItineraryStopRequest,
)
from .database import get_pb
from .plan_manager import PlanManager


class CustomItineraryStore(Protocol):
    def find_by_plan(self, plan_id: str) -> dict[str, Any] | None: ...
    def create(self, payload: dict[str, Any]) -> dict[str, Any]: ...
    def get(self, draft_id: str) -> dict[str, Any]: ...
    def update(self, draft_id: str, payload: dict[str, Any]) -> dict[str, Any]: ...


class InMemoryCustomItineraryStore:
    def __init__(self) -> None:
        self.drafts: dict[str, dict[str, Any]] = {}

    def find_by_plan(self, plan_id: str) -> dict[str, Any] | None:
        return next((draft for draft in self.drafts.values() if draft["plan_id"] == plan_id), None)

    def create(self, payload: dict[str, Any]) -> dict[str, Any]:
        draft_id = payload.get("id") or _new_id("draft")
        now = _now()
        draft = {**payload, "id": draft_id, "created": now, "updated": now}
        self.drafts[draft_id] = draft
        return draft

    def get(self, draft_id: str) -> dict[str, Any]:
        try:
            return self.drafts[draft_id]
        except KeyError as exc:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="自定义行程草稿不存在") from exc

    def update(self, draft_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        draft = {**self.get(draft_id), **payload, "updated": _now()}
        self.drafts[draft_id] = draft
        return draft


class PocketBaseCustomItineraryStore:
    COLLECTION = "custom_itinerary_drafts"

    def find_by_plan(self, plan_id: str) -> dict[str, Any] | None:
        result = self._get_list({"filter": f'plan_id = {_filter_value(plan_id)}'}, "查询自定义行程草稿失败")
        return self._record_to_dict(result.items[0]) if result.total_items else None

    def create(self, payload: dict[str, Any]) -> dict[str, Any]:
        return self._record_to_dict(get_pb().collection(self.COLLECTION).create(_jsonable(payload)))

    def get(self, draft_id: str) -> dict[str, Any]:
        try:
            return self._record_to_dict(get_pb().collection(self.COLLECTION).get_one(draft_id))
        except ClientResponseError as exc:
            if exc.status == 404:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="自定义行程草稿不存在") from exc
            raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="读取自定义行程草稿失败") from exc

    def update(self, draft_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        try:
            return self._record_to_dict(get_pb().collection(self.COLLECTION).update(draft_id, _jsonable(payload)))
        except ClientResponseError as exc:
            raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="保存自定义行程草稿失败") from exc

    def _get_list(self, query_params: dict[str, Any], error_detail: str) -> Any:
        try:
            return get_pb().collection(self.COLLECTION).get_list(1, 50, query_params=query_params)
        except ClientResponseError as exc:
            raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=error_detail) from exc

    @staticmethod
    def _record_to_dict(record: Any) -> dict[str, Any]:
        data = dict(getattr(record, "__dict__", {}) or {})
        data["id"] = getattr(record, "id", data.get("id", ""))
        data.pop("collection_id", None)
        data.pop("collection_name", None)
        if data.get("created") == "":
            data.pop("created", None)
        if data.get("updated") == "":
            data.pop("updated", None)
        return data


class CustomItineraryManager:
    def __init__(self, store: CustomItineraryStore | None = None) -> None:
        self.store = store or PocketBaseCustomItineraryStore()

    def get_or_create(self, user_id: str, plan_id: str) -> CustomItineraryDraftResponse:
        plan = PlanManager.get_plan_for_member(user_id, plan_id)
        draft = self.store.find_by_plan(plan.id)
        if draft is None:
            draft = self.store.create({
                "plan_id": plan.id,
                "created_by": user_id,
                "status": "draft",
                "stops": [],
                "total_duration_minutes": 0,
                "estimated_walking_meters": 0,
                "summary": "还没有添加地点",
            })
        return self._to_response(draft)

    def add_stop(
        self,
        user_id: str,
        plan_id: str,
        request: AddCustomItineraryStopRequest,
    ) -> CustomItineraryDraftResponse:
        draft = self._draft_for_member(user_id, plan_id)
        self._require_draft_status(draft)
        stops = self._stops(draft)
        if any(stop.poi.id == request.poi.id and stop.poi.name == request.poi.name for stop in stops):
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="该地点已在自定义行程中")
        stops.append(
            CustomItineraryStop(
                id=_new_id("stop"),
                poi=request.poi,
                sequence_index=len(stops) + 1,
                duration_minutes=request.duration_minutes or _default_duration(request.poi.category),
                note=request.note,
                source_query=request.source_query,
                external_links=request.external_links,
            )
        )
        return self._save(draft, stops)

    def update_stop(
        self,
        user_id: str,
        plan_id: str,
        stop_id: str,
        request: UpdateCustomItineraryStopRequest,
    ) -> CustomItineraryDraftResponse:
        draft = self._draft_for_member(user_id, plan_id)
        self._require_draft_status(draft)
        stops = self._stops(draft)
        updated = []
        found = False
        for stop in stops:
            if stop.id == stop_id:
                found = True
                stop = stop.model_copy(update={
                    "duration_minutes": request.duration_minutes if request.duration_minutes is not None else stop.duration_minutes,
                    "note": request.note if request.note is not None else stop.note,
                })
            updated.append(stop)
        if not found:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="行程站点不存在")
        return self._save(draft, updated)

    def remove_stop(self, user_id: str, plan_id: str, stop_id: str) -> CustomItineraryDraftResponse:
        draft = self._draft_for_member(user_id, plan_id)
        self._require_draft_status(draft)
        stops = [stop for stop in self._stops(draft) if stop.id != stop_id]
        if len(stops) == len(self._stops(draft)):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="行程站点不存在")
        return self._save(draft, stops)

    def reorder(self, user_id: str, plan_id: str, stop_ids: list[str]) -> CustomItineraryDraftResponse:
        draft = self._draft_for_member(user_id, plan_id)
        self._require_draft_status(draft)
        stops_by_id = {stop.id: stop for stop in self._stops(draft)}
        if set(stop_ids) != set(stops_by_id):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="排序列表必须包含当前草稿的全部站点")
        return self._save(draft, [stops_by_id[stop_id] for stop_id in stop_ids])

    def optimize_order(self, user_id: str, plan_id: str) -> CustomItineraryDraftResponse:
        draft = self._draft_for_member(user_id, plan_id)
        self._require_draft_status(draft)
        stops = self._stops(draft)
        if len(stops) <= 2:
            return self._save(draft, stops)
        ordered = [stops[0]]
        remaining = stops[1:]
        while remaining:
            previous = ordered[-1]
            next_stop = min(remaining, key=lambda stop: _distance_between_stops(previous, stop))
            ordered.append(next_stop)
            remaining = [stop for stop in remaining if stop.id != next_stop.id]
        return self._save(draft, ordered)

    def finalize(self, user_id: str, plan_id: str) -> CustomItineraryDraftResponse:
        draft = self._draft_for_member(user_id, plan_id)
        if not self._stops(draft):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="至少添加一个地点后才能确认自定义行程")
        saved = self.store.update(draft["id"], {**self._metrics_payload(self._stops(draft)), "status": "finalized"})
        return self._to_response(saved)

    def _draft_for_member(self, user_id: str, plan_id: str) -> dict[str, Any]:
        PlanManager.get_plan_for_member(user_id, plan_id)
        draft = self.store.find_by_plan(plan_id)
        if draft is None:
            draft = self.store.create({
                "plan_id": plan_id,
                "created_by": user_id,
                "status": "draft",
                "stops": [],
                "total_duration_minutes": 0,
                "estimated_walking_meters": 0,
                "summary": "还没有添加地点",
            })
        return draft

    def _save(self, draft: dict[str, Any], stops: list[CustomItineraryStop]) -> CustomItineraryDraftResponse:
        payload = self._metrics_payload(stops)
        saved = self.store.update(draft["id"], payload)
        return self._to_response(saved)

    def _metrics_payload(self, stops: list[CustomItineraryStop]) -> dict[str, Any]:
        sequenced = _resequence(stops)
        measured = _with_distances(sequenced)
        total_duration = sum(stop.duration_minutes for stop in measured) + max(len(measured) - 1, 0) * 15
        walking = sum(stop.distance_from_previous_meters or 0 for stop in measured)
        return {
            "stops": [stop.model_dump() for stop in measured],
            "total_duration_minutes": total_duration,
            "estimated_walking_meters": walking,
            "summary": _summary(measured, total_duration, walking),
        }

    def _to_response(self, draft: dict[str, Any]) -> CustomItineraryDraftResponse:
        stops = self._stops(draft)
        metrics = self._metrics_payload(stops)
        return CustomItineraryDraftResponse.model_validate({**draft, **metrics})

    @staticmethod
    def _stops(draft: dict[str, Any]) -> list[CustomItineraryStop]:
        return [CustomItineraryStop.model_validate(stop) for stop in draft.get("stops") or []]

    @staticmethod
    def _require_draft_status(draft: dict[str, Any]) -> None:
        if draft.get("status") == "finalized":
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="最终行程已确认，不能继续编辑")


def _resequence(stops: list[CustomItineraryStop]) -> list[CustomItineraryStop]:
    return [stop.model_copy(update={"sequence_index": index}) for index, stop in enumerate(stops, start=1)]


def _with_distances(stops: list[CustomItineraryStop]) -> list[CustomItineraryStop]:
    measured = []
    previous = None
    for stop in stops:
        distance = None if previous is None else int(_distance_between_stops(previous, stop))
        measured.append(stop.model_copy(update={"distance_from_previous_meters": distance}))
        previous = stop
    return measured


def _distance_between_stops(a: CustomItineraryStop, b: CustomItineraryStop) -> float:
    if None in (a.poi.longitude, a.poi.latitude, b.poi.longitude, b.poi.latitude):
        return 999999
    lat_km = (a.poi.latitude - b.poi.latitude) * 111.0
    lng_km = (a.poi.longitude - b.poi.longitude) * 111.0 * math.cos(math.radians((a.poi.latitude + b.poi.latitude) / 2))
    return math.hypot(lat_km, lng_km) * 1000


def _summary(stops: list[CustomItineraryStop], total_duration: int, walking: int) -> str:
    if not stops:
        return "还没有添加地点"
    names = " -> ".join(stop.poi.name for stop in stops)
    return f"{names}，预计 {total_duration} 分钟，站点间移动约 {walking} 米"


def _default_duration(category: str) -> int:
    text = category.lower()
    if any(keyword in text for keyword in ["餐饮", "菜", "火锅", "restaurant"]):
        return 90
    if any(keyword in text for keyword in ["电影", "影院"]):
        return 120
    if any(keyword in text for keyword in ["咖啡", "甜品"]):
        return 45
    return 60


def _filter_value(value: str) -> str:
    return '"' + value.replace('\\', '\\\\').replace('"', '\\"') + '"'


def _jsonable(payload: dict[str, Any]) -> dict[str, Any]:
    result = {}
    for key, value in payload.items():
        if isinstance(value, datetime):
            result[key] = value.isoformat()
        elif hasattr(value, "model_dump"):
            result[key] = value.model_dump()
        elif isinstance(value, list):
            result[key] = [item.model_dump() if hasattr(item, "model_dump") else item for item in value]
        else:
            result[key] = value
    return result


def _new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


def _now() -> datetime:
    return datetime.now(timezone.utc)
