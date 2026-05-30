"""LLM-backed clarification question generation for location recommendations."""
from __future__ import annotations

import json
import os
import uuid
from typing import Callable
from urllib import error, request

from pydantic import BaseModel, Field, ValidationError

from function.login.location_recommendation_models import (
    ClarificationQuestionResponse,
    ClarificationQuestionType,
    ClarificationScope,
)


LLM_BASE_URL_ENV = "LOCATION_RECOMMENDATION_LLM_BASE_URL"
LLM_API_KEY_ENV = "LOCATION_RECOMMENDATION_LLM_API_KEY"
LLM_MODEL_ENV = "LOCATION_RECOMMENDATION_LLM_MODEL"
LLM_TIMEOUT_ENV = "LOCATION_RECOMMENDATION_LLM_TIMEOUT_SECONDS"
DEFAULT_TIMEOUT_SECONDS = 8.0

Transport = Callable[[str, dict[str, object], float, str], str]


class _LLMQuestion(BaseModel):
    question: str = Field(..., min_length=1)
    options: list[str] = Field(..., min_length=2, max_length=6)
    why_ask: str = Field(..., min_length=1)
    impacted_fields: list[str] = Field(..., min_length=1)
    question_type: ClarificationQuestionType


class _LLMQuestionBundle(BaseModel):
    questions: list[_LLMQuestion] = Field(..., min_length=1, max_length=3)


class ClarificationService:
    """Generate inline clarification questions with deterministic fallbacks."""

    def __init__(self, transport: Transport | None = None) -> None:
        self._transport = transport or _post_json

    def generate_questions(
        self,
        recommendation_data: dict[str, object],
        scope: ClarificationScope,
        session_id: str,
        target_id: str | None = None,
    ) -> list[ClarificationQuestionResponse]:
        """Return schema-valid questions for a region or itinerary recommendation scope."""
        config = _load_config()
        if config is not None:
            try:
                payload = _build_chat_completion_payload(
                    recommendation_data=recommendation_data,
                    scope=scope,
                    model=config["model"],
                )
                raw_response = self._transport(
                    config["url"],
                    payload,
                    config["timeout_seconds"],
                    config["api_key"],
                )
                questions = _parse_questions(raw_response)
                return _to_responses(
                    questions=questions,
                    scope=scope,
                    session_id=session_id,
                    target_id=target_id,
                    fallback=False,
                )
            except (OSError, TimeoutError, ValueError, ValidationError, KeyError, TypeError, error.URLError):
                pass
        return _fallback_questions(scope=scope, session_id=session_id, target_id=target_id)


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


def _build_chat_completion_payload(
    recommendation_data: dict[str, object],
    scope: ClarificationScope,
    model: object,
) -> dict[str, object]:
    system_prompt = (
        "You improve inline clarification questions for a Guangzhou-only location "
        "recommendation flow. Return strict JSON only, with a questions array. "
        "Do not mutate saved recommendations or scoring. Each question must include "
        "question, options, why_ask, impacted_fields, and question_type."
    )
    user_payload = {
        "scope": scope,
        "recommendation_data": recommendation_data,
        "allowed_question_types": ["preference", "constraint", "routing", "weather"],
        "json_schema": {
            "questions": [
                {
                    "question": "string",
                    "options": ["string", "string"],
                    "why_ask": "string",
                    "impacted_fields": ["string"],
                    "question_type": "preference|constraint|routing|weather",
                }
            ]
        },
    }
    return {
        "model": model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": json.dumps(user_payload, ensure_ascii=False)},
        ],
        "temperature": 0.2,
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


def _parse_questions(raw_response: str) -> list[_LLMQuestion]:
    response_data = json.loads(raw_response)
    content = response_data["choices"][0]["message"]["content"]
    if not isinstance(content, str):
        raise ValueError("LLM content must be a JSON string")
    bundle = _LLMQuestionBundle.model_validate_json(content)
    return bundle.questions


def _to_responses(
    questions: list[_LLMQuestion],
    scope: ClarificationScope,
    session_id: str,
    target_id: str | None,
    fallback: bool,
) -> list[ClarificationQuestionResponse]:
    return [
        ClarificationQuestionResponse(
            id=_question_id(question, scope, fallback, index),
            session_id=session_id,
            scope=scope,
            question_type=question.question_type,
            question=question.question,
            options=question.options,
            target_id=target_id,
        )
        for index, question in enumerate(questions, start=1)
    ]


def _question_id(question: _LLMQuestion, scope: ClarificationScope, fallback: bool, index: int) -> str:
    if fallback:
        return question.why_ask
    return f"llm_{scope}_{index}_{uuid.uuid4().hex[:8]}"


def _fallback_questions(
    scope: ClarificationScope,
    session_id: str,
    target_id: str | None,
) -> list[ClarificationQuestionResponse]:
    if scope == "itinerary":
        questions = [
            _LLMQuestion(
                question="这次广州行程更希望控制哪种节奏？",
                options=["少走路少换点", "多逛几个点", "餐饮优先"],
                why_ask="fallback_itinerary_pace",
                impacted_fields=["poi_sequence", "preference_score"],
                question_type="routing",
            ),
            _LLMQuestion(
                question="餐饮上更偏向哪类选择？",
                options=["广府口味", "川湘辣味", "轻食咖啡", "都可以"],
                why_ask="fallback_itinerary_food",
                impacted_fields=["poi_sequence", "preference_score"],
                question_type="preference",
            ),
        ]
    else:
        questions = [
            _LLMQuestion(
                question="这次广州聚会更偏向哪种体验？",
                options=["室内舒适", "交通最方便", "热门商圈", "安静好聊"],
                why_ask="fallback_region_preference",
                impacted_fields=["preference_score", "poi_density_score"],
                question_type="preference",
            ),
            _LLMQuestion(
                question="选择区域时最需要优先照顾什么？",
                options=["地铁便利", "停车方便", "大家距离均衡", "雨天少走路"],
                why_ask="fallback_region_transport",
                impacted_fields=["transport_fit_score", "fairness_score", "weather_fit_score"],
                question_type="constraint",
            ),
        ]
    return _to_responses(
        questions=questions,
        scope=scope,
        session_id=session_id,
        target_id=target_id,
        fallback=True,
    )
