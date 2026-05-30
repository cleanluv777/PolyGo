from datetime import datetime, timezone
import json

import pytest

from function.login.agent_llm import IntentParsingService
from function.login.agent_manager import TravelAgentManager
from function.login.agent_models import AgentPoi, AgentTraceStep
from function.login.agent_tools import parse_preferences
from function.login.location_recommendation_manager import (
    InMemoryLocationRecommendationStore,
    LocationRecommendationManager,
)
from function.login.location_recommendation_models import RecommendationSessionCreateRequest
from function.login.models import AvailabilityResponse, PlanResponse


@pytest.fixture(autouse=True)
def disable_real_llm(monkeypatch):
    monkeypatch.delenv("LOCATION_RECOMMENDATION_LLM_BASE_URL", raising=False)
    monkeypatch.delenv("LOCATION_RECOMMENDATION_LLM_API_KEY", raising=False)
    monkeypatch.delenv("LOCATION_RECOMMENDATION_LLM_MODEL", raising=False)


def sample_plan_response(member_ids=None):
    return PlanResponse(
        id="plan_1",
        title="周末聚餐",
        invite_code="ABCD1234",
        invite_url="/plans/invite/ABCD1234",
        owner_id="owner_1",
        member_ids=member_ids or ["owner_1", "user_2"],
        member_profiles=[],
        created=datetime(2026, 5, 13, tzinfo=timezone.utc),
        updated=datetime(2026, 5, 13, tzinfo=timezone.utc),
    )


def sample_availability(user_id="owner_1", longitude=113.3210, latitude=23.1310):
    return AvailabilityResponse(
        id=f"availability_{user_id}",
        plan_id="plan_1",
        user_id=user_id,
        available_date="2026/05/15",
        time_period="evening",
        location_name=f"{user_id} 出发地",
        longitude=longitude,
        latitude=latitude,
        transportation="public_transport",
        note=None,
        created=datetime(2026, 5, 13, tzinfo=timezone.utc),
        updated=datetime(2026, 5, 13, tzinfo=timezone.utc),
    )


def make_selected_location_manager():
    manager = LocationRecommendationManager(store=InMemoryLocationRecommendationStore())
    bundle = manager.create_from_input(
        RecommendationSessionCreateRequest(
            source_type="plan",
            source_id="plan_1",
            city="广州",
            activity_type="dinner",
            target_date="2026/05/15",
            created_by="owner_1",
            participants=[
                {
                    "user_id": "owner_1",
                    "location_name": "体育西路",
                    "longitude": 113.3210,
                    "latitude": 23.1310,
                    "transportation": "public_transport",
                },
                {
                    "user_id": "user_2",
                    "location_name": "广州塔",
                    "longitude": 113.3245,
                    "latitude": 23.1065,
                    "transportation": "public_transport",
                },
            ],
        )
    )
    manager.owner_select_region("owner_1", bundle.session.id, bundle.regions[0].id)
    return manager


def patch_plan_and_availability(monkeypatch, availabilities=None):
    monkeypatch.setattr(
        "function.login.agent_manager.PlanManager.get_plan_for_member",
        lambda user_id, plan_id: sample_plan_response(),
    )
    monkeypatch.setattr(
        "function.login.agent_manager.AvailabilityManager.list_availabilities",
        lambda user_id, plan_id: availabilities
        if availabilities is not None
        else [sample_availability("owner_1"), sample_availability("user_2", 113.3245, 23.1065)],
    )


def test_agent_returns_amap_recommendations_with_trace(monkeypatch):
    patch_plan_and_availability(monkeypatch)

    def fake_search(region, preferences):
        return [
            AgentPoi(
                id="poi_1",
                name="北京路粤菜馆",
                address="北京路步行街",
                longitude=113.2708,
                latitude=23.1252,
                category="餐饮服务;中餐厅;广东菜",
                distance_meters=420,
            )
        ], AgentTraceStep(step="调用高德 POI", detail="获得 1 个候选地点")

    monkeypatch.setattr("function.login.agent_manager.search_amap_pois", fake_search)

    response = TravelAgentManager(make_selected_location_manager()).recommend(
        "owner_1",
        "plan_1",
        "附近有哪些适合两个大学生去的粤菜，预算不要太高，地铁方便一点？",
    )

    assert response.status == "answered"
    assert response.fallback_used is False
    assert response.preferences.cuisine == "粤菜"
    assert response.preferences.budget == "low"
    assert response.preferences.transport_priority == "transit"
    assert response.recommendations[0].poi.name == "北京路粤菜馆"
    assert any(step.step == "读取已确认区域" for step in response.trace)
    assert any(link.label == "高德地图" for link in response.recommendations[0].external_links)


def test_agent_blocks_when_region_not_selected(monkeypatch):
    patch_plan_and_availability(monkeypatch)
    manager = LocationRecommendationManager(store=InMemoryLocationRecommendationStore())
    manager.create_from_input(
        RecommendationSessionCreateRequest(
            source_type="plan",
            source_id="plan_1",
            city="广州",
            activity_type="dinner",
            created_by="owner_1",
            participants=[
                {
                    "user_id": "owner_1",
                    "location_name": "体育西路",
                    "longitude": 113.3210,
                    "latitude": 23.1310,
                    "transportation": "public_transport",
                }
            ],
        )
    )

    response = TravelAgentManager(manager).recommend("owner_1", "plan_1", "北京路附近有什么适合拍照的景点？")

    assert response.status == "blocked"
    assert "确认一个推荐区域" in response.reply


def test_agent_blocks_when_no_member_location(monkeypatch):
    patch_plan_and_availability(monkeypatch, [sample_availability("owner_1", 0, 0)])

    response = TravelAgentManager(make_selected_location_manager()).recommend("owner_1", "plan_1", "下雨天适合去哪？")

    assert response.status == "blocked"
    assert "提交出发地点" in response.reply


def test_agent_uses_fallback_when_amap_fails(monkeypatch):
    patch_plan_and_availability(monkeypatch)

    def fake_search(region, preferences):
        return [], AgentTraceStep(step="调用高德 POI", detail="失败", status="fallback")

    monkeypatch.setattr("function.login.agent_manager.search_amap_pois", fake_search)

    response = TravelAgentManager(make_selected_location_manager()).recommend("owner_1", "plan_1", "下雨天适合去哪？")

    assert response.status == "fallback"
    assert response.fallback_used is True
    assert response.preferences.weather_constraint == "rainy"
    assert response.recommendations
    assert any(step.step == "执行兜底工具" for step in response.trace)
    assert all(item.external_links for item in response.recommendations)


def test_agent_asks_one_clarification_for_vague_input(monkeypatch):
    patch_plan_and_availability(monkeypatch)

    response = TravelAgentManager(make_selected_location_manager()).recommend("owner_1", "plan_1", "推荐")

    assert response.status == "needs_clarification"
    assert response.clarification_question == "这次更想优先找餐厅、景点拍照，还是室内休闲？"
    assert response.recommendations == []


def test_agent_llm_extracts_specific_brand_and_searches_brand(monkeypatch):
    patch_plan_and_availability(monkeypatch)
    captured_keywords = []

    def fake_transport(url, payload, timeout_seconds, api_key):
        return json.dumps(
            {
                "choices": [
                    {
                        "message": {
                            "content": json.dumps(
                                {
                                    "activity_type": "food",
                                    "cuisine": "日料",
                                    "specific_place_or_brand": "寿司郎",
                                    "poi_category": "餐厅",
                                    "budget": None,
                                    "transport_priority": "transit",
                                    "crowd_type": None,
                                    "atmosphere": None,
                                    "weather_constraint": None,
                                    "must_match_brand": True,
                                    "search_keywords": ["寿司郎"],
                                    "keywords": ["寿司郎", "地铁方便"],
                                },
                                ensure_ascii=False,
                            )
                        }
                    }
                ]
            }
        )

    def fake_search(region, preferences):
        captured_keywords.extend(preferences.search_keywords)
        return [
            AgentPoi(
                id="poi_sushiro",
                name="寿司郎 广州店",
                address="地铁站附近",
                category="餐饮服务;外国餐厅;日本料理",
                distance_meters=380,
            )
        ], AgentTraceStep(step="调用高德 POI", detail=f"关键词 {preferences.search_keywords[0]}")

    monkeypatch.setenv("LOCATION_RECOMMENDATION_LLM_BASE_URL", "https://deepseek.example.test")
    monkeypatch.setenv("LOCATION_RECOMMENDATION_LLM_API_KEY", "test-key")
    monkeypatch.setenv("LOCATION_RECOMMENDATION_LLM_MODEL", "deepseek-chat")
    monkeypatch.setattr("function.login.agent_manager.search_amap_pois", fake_search)

    intent_service = IntentParsingService(transport=fake_transport)
    response = TravelAgentManager(make_selected_location_manager(), intent_service).recommend(
        "owner_1",
        "plan_1",
        "我想吃寿司郎，最好地铁方便一点",
    )

    assert response.status == "answered"
    assert response.preferences.specific_place_or_brand == "寿司郎"
    assert response.preferences.must_match_brand is True
    assert captured_keywords == ["寿司郎"]
    assert response.recommendations[0].poi.name == "寿司郎 广州店"
    assert response.tool_route == "brand_search"
    assert any(step.tool == "tool_router" for step in response.trace)
    assert any("匹配明确品牌" in reason for reason in response.recommendations[0].reasons)


def test_agent_llm_understands_shaded_park_without_clarification(monkeypatch):
    patch_plan_and_availability(monkeypatch)
    captured_keywords = []

    def fake_transport(url, payload, timeout_seconds, api_key):
        return json.dumps(
            {
                "choices": [
                    {
                        "message": {
                            "content": json.dumps(
                                {
                                    "activity_type": "outdoor_leisure",
                                    "cuisine": None,
                                    "specific_place_or_brand": None,
                                    "poi_category": "公园",
                                    "budget": None,
                                    "transport_priority": "walking",
                                    "crowd_type": None,
                                    "atmosphere": "shaded",
                                    "weather_constraint": "avoid_sun",
                                    "must_match_brand": False,
                                    "search_keywords": ["公园", "绿地"],
                                    "keywords": ["公园", "树荫", "散步"],
                                },
                                ensure_ascii=False,
                            )
                        }
                    }
                ]
            }
        )

    def fake_search(region, preferences):
        captured_keywords.extend(preferences.search_keywords)
        return [
            AgentPoi(
                id="poi_park",
                name="越秀公园",
                address="越秀区解放北路",
                category="风景名胜;公园广场;公园",
                distance_meters=900,
            )
        ], AgentTraceStep(step="调用高德 POI", detail=f"关键词 {preferences.search_keywords[0]}")

    monkeypatch.setenv("LOCATION_RECOMMENDATION_LLM_BASE_URL", "https://deepseek.example.test")
    monkeypatch.setenv("LOCATION_RECOMMENDATION_LLM_API_KEY", "test-key")
    monkeypatch.setenv("LOCATION_RECOMMENDATION_LLM_MODEL", "deepseek-chat")
    monkeypatch.setattr("function.login.agent_manager.search_amap_pois", fake_search)

    response = TravelAgentManager(
        make_selected_location_manager(),
        IntentParsingService(transport=fake_transport),
    ).recommend("owner_1", "plan_1", "推荐一点附近的公园，最好是有树阴的那种")

    assert response.status == "answered"
    assert response.clarification_question is None
    assert response.preferences.poi_category == "公园"
    assert response.preferences.weather_constraint == "avoid_sun"
    assert captured_keywords == ["公园", "绿地"]
    assert any("遮阳" in reason or "树荫" in reason for reason in response.recommendations[0].reasons)


def test_agent_routes_ktv_as_category_search(monkeypatch):
    patch_plan_and_availability(monkeypatch)
    captured_preferences = []

    def fake_search(region, preferences):
        captured_preferences.append(preferences)
        return [
            AgentPoi(
                id="poi_ktv",
                name="纯K KTV",
                address="商圈附近",
                category="体育休闲服务;娱乐场所;KTV",
                distance_meters=650,
            )
        ], AgentTraceStep(step="调用高德 POI", detail="关键词 KTV", tool="amap_poi_tool")

    monkeypatch.delenv("LOCATION_RECOMMENDATION_LLM_BASE_URL", raising=False)
    monkeypatch.delenv("LOCATION_RECOMMENDATION_LLM_API_KEY", raising=False)
    monkeypatch.delenv("LOCATION_RECOMMENDATION_LLM_MODEL", raising=False)
    monkeypatch.setattr("function.login.agent_manager.search_amap_pois", fake_search)

    response = TravelAgentManager(make_selected_location_manager()).recommend(
        "owner_1",
        "plan_1",
        "我想去附近的KTV，最好别太贵，地铁方便一点",
    )

    assert response.status == "answered"
    assert response.tool_route == "category_search"
    assert captured_preferences[0].activity_type == "entertainment"
    assert captured_preferences[0].poi_category == "KTV"
    assert "KTV" in captured_preferences[0].search_keywords
    assert any(step.tool == "amap_poi_tool" for step in response.trace)


@pytest.mark.parametrize(
    ("message", "expected"),
    [
        ("我想吃寿司郎，最好地铁方便一点", {"specific_place_or_brand": "寿司郎", "search_keywords": ["寿司郎"], "transport_priority": "transit"}),
        ("附近有没有海底捞，预算高一点也可以", {"specific_place_or_brand": "海底捞", "search_keywords": ["海底捞"], "budget": "high"}),
        ("想找便宜一点的粤菜，适合两个大学生", {"cuisine": "粤菜", "budget": "low", "crowd_type": "students"}),
        ("北京路附近有什么适合拍照的景点", {"activity_type": "sightseeing", "atmosphere": "photo_spot"}),
        ("推荐一点附近的公园，最好有树荫", {"activity_type": "outdoor_leisure", "poi_category": "公园", "weather_constraint": "avoid_sun"}),
        ("下雨天适合去哪里，最好室内少走路", {"weather_constraint": "rainy", "transport_priority": "transit"}),
        ("我想去附近的KTV，别太贵", {"activity_type": "entertainment", "poi_category": "KTV", "budget": "low"}),
        ("附近有没有密室逃脱，适合朋友一起玩", {"activity_type": "entertainment", "poi_category": "密室", "crowd_type": "friends"}),
        ("想找个桌游店安静一点聊天", {"activity_type": "entertainment", "poi_category": "桌游", "atmosphere": "quiet"}),
        ("有没有剧本杀，地铁方便一点", {"activity_type": "entertainment", "poi_category": "剧本杀", "transport_priority": "transit"}),
        ("附近有没有电影院，下雨也能去", {"activity_type": "entertainment", "poi_category": "电影院", "weather_constraint": "rainy"}),
        ("想去酒吧或者livehouse，氛围热闹点", {"activity_type": "entertainment", "poi_category": "酒吧", "atmosphere": "lively"}),
        ("想喝咖啡甜品，适合拍照", {"activity_type": "food", "cuisine": "咖啡甜品", "atmosphere": "photo_spot"}),
        ("想找火锅，大家一起吃热闹点", {"activity_type": "food", "cuisine": "火锅", "atmosphere": "lively"}),
        ("附近有没有购物中心，太热了想避暑", {"poi_category": "购物中心", "weather_constraint": "hot"}),
        ("想找安静一点的地方聊天", {"activity_type": "leisure", "atmosphere": "quiet"}),
        ("停车方便一点的西餐", {"activity_type": "food", "cuisine": "西餐", "transport_priority": "driving"}),
        ("想吃辣一点的川湘菜", {"activity_type": "food", "cuisine": "川湘菜"}),
        ("适合情侣约会的日料", {"activity_type": "food", "cuisine": "日料", "crowd_type": "couple"}),
        ("想找附近绿地散步，不要太晒", {"activity_type": "outdoor_leisure", "poi_category": "公园", "weather_constraint": "avoid_sun"}),
    ],
)
def test_rule_intent_eval_cases(monkeypatch, message, expected):
    monkeypatch.delenv("LOCATION_RECOMMENDATION_LLM_BASE_URL", raising=False)
    monkeypatch.delenv("LOCATION_RECOMMENDATION_LLM_API_KEY", raising=False)
    monkeypatch.delenv("LOCATION_RECOMMENDATION_LLM_MODEL", raising=False)

    preferences = parse_preferences(message)

    for field, expected_value in expected.items():
        actual = getattr(preferences, field)
        if isinstance(expected_value, list):
            for item in expected_value:
                assert item in actual
        else:
            assert actual == expected_value
