"""Orchestration for the lightweight travel decision agent."""
from __future__ import annotations

from .agent_llm import IntentParsingService
from .agent_models import TravelAgentResponse
from .agent_tools import (
    build_fallback_recommendations,
    build_plan_context_trace,
    choose_tool_route,
    needs_clarification,
    score_pois,
    search_amap_pois,
)
from .availability_manager import AvailabilityManager
from .location_recommendation_manager import LocationRecommendationManager
from .plan_manager import PlanManager


class TravelAgentManager:
    """Stateless agent manager that composes context, tools, scoring, and fallback."""

    def __init__(
        self,
        location_manager: LocationRecommendationManager | None = None,
        intent_service: IntentParsingService | None = None,
    ) -> None:
        self.location_manager = location_manager or LocationRecommendationManager()
        self.intent_service = intent_service or IntentParsingService()

    def recommend(self, user_id: str, plan_id: str, message: str) -> TravelAgentResponse:
        trace = []
        preferences, intent_trace = self.intent_service.parse(message)
        trace.append(intent_trace.model_dump())

        plan = PlanManager.get_plan_for_member(user_id, plan_id)
        availabilities = AvailabilityManager.list_availabilities(user_id, plan_id)
        if not any(_has_coordinates(item.longitude, item.latitude) for item in availabilities):
            return TravelAgentResponse(
                status="blocked",
                reply="需要先让成员在“我的可用时间”里提交出发地点和交通方式，我才能结合成员位置做推荐。",
                preferences=preferences,
                trace=trace,
            )

        try:
            bundle = self.location_manager.create_or_restore_from_plan(user_id, plan_id, "dinner", None)
        except Exception:
            return TravelAgentResponse(
                status="blocked",
                reply="需要先生成推荐区域，并确认一个区域后再使用 AI 出行助手。",
                preferences=preferences,
                trace=trace,
            )

        selected_region = bundle.selected_region or next(
            (region for region in bundle.regions if region.id == bundle.session.selected_region_id),
            None,
        )
        if selected_region is None:
            return TravelAgentResponse(
                status="blocked",
                reply="请先在推荐地点模块确认一个推荐区域，然后我会基于这个区域继续筛选地点。",
                preferences=preferences,
                trace=trace,
            )

        trace.append(build_plan_context_trace(bundle, selected_region).model_dump())
        tool_route, route_trace = choose_tool_route(preferences)
        trace.append(route_trace.model_dump())
        question = needs_clarification(preferences, message)
        if question:
            return TravelAgentResponse(
                status="needs_clarification",
                reply="你的需求还比较宽，我先追问一个关键问题，补充后我会直接给出推荐。",
                clarification_question=question,
                preferences=preferences,
                tool_route=tool_route,
                trace=trace,
            )

        pois, amap_trace = search_amap_pois(selected_region, preferences)
        trace.append(amap_trace.model_dump())

        fallback_used = not pois
        if pois:
            recommendations, scoring_trace = score_pois(pois, preferences, bundle.participants, selected_region)
            trace.append({
                "step": "生成搜索跳转链接",
                "detail": "为每个候选地点生成高德、小红书、大众点评和百度搜索链接。",
                "status": "success",
                "tool": "search_link_tool",
            })
            trace.append(scoring_trace.model_dump())
            status = "answered"
        else:
            recommendations, fallback_trace = build_fallback_recommendations(selected_region, preferences)
            trace.append({
                "step": "生成搜索跳转链接",
                "detail": "为兜底候选生成合规搜索跳转链接。",
                "status": "fallback",
                "tool": "search_link_tool",
            })
            trace.append(fallback_trace.model_dump())
            status = "fallback"

        if not recommendations:
            recommendations, fallback_trace = build_fallback_recommendations(selected_region, preferences)
            trace.append(fallback_trace.model_dump())
            fallback_used = True
            status = "fallback"

        top_names = "、".join(item.poi.name for item in recommendations[:3])
        if fallback_used:
            reply = f"我没有拿到稳定的高德 POI 结果，先基于 {selected_region.name} 和你的偏好给出可核验的搜索方案：{top_names}。"
        else:
            reply = f"我基于 {selected_region.name}、成员出发地和你的偏好筛出了这些候选：{top_names}。建议点开外部链接核验营业时间、排队和最新评价。"

        return TravelAgentResponse(
            status=status,
            reply=reply,
            preferences=preferences,
            tool_route=tool_route,
            recommendations=recommendations,
            trace=trace,
            fallback_used=fallback_used,
        )


def _has_coordinates(longitude: float | None, latitude: float | None) -> bool:
    return longitude is not None and latitude is not None and not (longitude == 0 and latitude == 0)
