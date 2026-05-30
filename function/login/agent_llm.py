"""LLM intent parsing for the lightweight travel decision agent."""
from __future__ import annotations

import json
import os
from typing import Callable
from urllib import error, request

from pydantic import BaseModel, Field, ValidationError

from .agent_models import AgentPreferences, AgentTraceStep
from .agent_tools import parse_preferences
from .location_recommendation_llm import (
    DEFAULT_TIMEOUT_SECONDS,
    LLM_API_KEY_ENV,
    LLM_BASE_URL_ENV,
    LLM_MODEL_ENV,
    LLM_TIMEOUT_ENV,
)


Transport = Callable[[str, dict[str, object], float, str], str]


class _LLMIntent(BaseModel):
    activity_type: str | None = None
    cuisine: str | None = None
    specific_place_or_brand: str | None = Field(default=None, max_length=80)
    poi_category: str | None = Field(default=None, max_length=60)
    budget: str | None = None
    transport_priority: str | None = None
    crowd_type: str | None = None
    atmosphere: str | None = None
    weather_constraint: str | None = None
    must_match_brand: bool = False
    search_keywords: list[str] = Field(default_factory=list, max_length=6)
    keywords: list[str] = Field(default_factory=list, max_length=8)


class IntentParsingService:
    """Parse natural language into search-ready preferences with deterministic fallback."""

    def __init__(self, transport: Transport | None = None) -> None:
        self._transport = transport or _post_json

    def parse(self, message: str) -> tuple[AgentPreferences, AgentTraceStep]:
        config = _load_config()
        if config is not None:
            try:
                raw_response = self._transport(
                    config["url"],
                    _build_payload(message, config["model"]),
                    config["timeout_seconds"],
                    config["api_key"],
                )
                preferences = _parse_response(raw_response)
                return preferences, AgentTraceStep(
                    step="LLM 意图解析",
                    detail=_trace_detail(preferences),
                )
            except (OSError, TimeoutError, ValueError, ValidationError, KeyError, TypeError, error.URLError):
                pass

        preferences = parse_preferences(message)
        return preferences, AgentTraceStep(
            step="规则意图解析",
            detail=_trace_detail(preferences),
            status="fallback",
        )


def _load_config() -> dict[str, object] | None:
    base_url = os.getenv(LLM_BASE_URL_ENV, "").strip()
    api_key = os.getenv(LLM_API_KEY_ENV, "").strip()
    model = os.getenv(LLM_MODEL_ENV, "").strip()
    if not base_url or not api_key or not model:
        return None

    timeout_seconds = DEFAULT_TIMEOUT_SECONDS
    raw_timeout = os.getenv(LLM_TIMEOUT_ENV, "").strip()
    if raw_timeout:
        try:
            timeout_seconds = float(raw_timeout)
        except ValueError:
            timeout_seconds = DEFAULT_TIMEOUT_SECONDS
    if timeout_seconds <= 0:
        timeout_seconds = DEFAULT_TIMEOUT_SECONDS

    return {
        "url": f"{base_url.rstrip('/')}/v1/chat/completions",
        "api_key": api_key,
        "model": model,
        "timeout_seconds": timeout_seconds,
    }


def _build_payload(message: str, model: object) -> dict[str, object]:
    system_prompt = (
        "You parse Chinese travel-planning requests into strict JSON for tool calls. "
        "Do not recommend real places and do not invent facts. Only extract intent, "
        "brand/place names, POI category, constraints, and Amap search keywords. "
        "If the user names a brand such as 寿司郎, 海底捞, 喜茶, set specific_place_or_brand "
        "and must_match_brand=true. If the user asks for parks with shade, use poi_category=公园 "
        "and search_keywords like 公园, 绿地."
    )
    user_payload = {
        "message": message,
        "json_schema": {
            "activity_type": "food|sightseeing|leisure|outdoor_leisure|null",
            "cuisine": "string|null",
            "specific_place_or_brand": "string|null",
            "poi_category": "string|null",
            "budget": "low|medium|high|null",
            "transport_priority": "transit|driving|walking|null",
            "crowd_type": "students|couple|friends|family|null",
            "atmosphere": "photo_spot|quiet|lively|shaded|indoor|null",
            "weather_constraint": "rainy|hot|avoid_sun|null",
            "must_match_brand": "boolean",
            "search_keywords": ["one to six short Amap search keywords"],
            "keywords": ["short Chinese labels for UI"],
        },
    }
    return {
        "model": model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": json.dumps(user_payload, ensure_ascii=False)},
        ],
        "temperature": 0.1,
        "response_format": {"type": "json_object"},
    }


def _post_json(url: str, payload: dict[str, object], timeout_seconds: float, api_key: str) -> str:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    http_request = request.Request(
        url,
        data=body,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
        method="POST",
    )
    with request.urlopen(http_request, timeout=timeout_seconds) as response:
        return response.read().decode("utf-8")


def _parse_response(raw_response: str) -> AgentPreferences:
    response_data = json.loads(raw_response)
    content = response_data["choices"][0]["message"]["content"]
    if not isinstance(content, str):
        raise ValueError("LLM content must be a JSON string")
    intent = _LLMIntent.model_validate_json(content)
    return AgentPreferences(
        activity_type=_clean(intent.activity_type),
        cuisine=_clean(intent.cuisine),
        specific_place_or_brand=_clean(intent.specific_place_or_brand),
        poi_category=_clean(intent.poi_category),
        budget=_clean(intent.budget),
        transport_priority=_clean(intent.transport_priority),
        crowd_type=_clean(intent.crowd_type),
        atmosphere=_clean(intent.atmosphere),
        weather_constraint=_clean(intent.weather_constraint),
        must_match_brand=bool(intent.must_match_brand),
        search_keywords=_dedupe([_clean(item) for item in intent.search_keywords])[:6],
        keywords=_dedupe([_clean(item) for item in intent.keywords])[:8],
    )


def _trace_detail(preferences: AgentPreferences) -> str:
    parts = []
    if preferences.specific_place_or_brand:
        parts.append(f"品牌/地点 {preferences.specific_place_or_brand}")
    if preferences.poi_category:
        parts.append(f"类别 {preferences.poi_category}")
    if preferences.keywords:
        parts.append("偏好 " + "、".join(preferences.keywords))
    if preferences.search_keywords:
        parts.append("搜索词 " + "、".join(preferences.search_keywords[:3]))
    return "；".join(parts) if parts else "信息较少，使用兜底解析。"


def _clean(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    normalized = value.strip()
    if not normalized or normalized.lower() == "null":
        return None
    return normalized


def _dedupe(items: list[str | None]) -> list[str]:
    seen = set()
    result = []
    for item in items:
        if item and item not in seen:
            seen.add(item)
            result.append(item)
    return result
