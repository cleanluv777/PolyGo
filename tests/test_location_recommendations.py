import json

from function.login.location_recommendation_engine import (
    generate_itineraries,
    generate_region_candidates,
    get_mock_weather,
)
from function.login.location_recommendation_llm import ClarificationService
from function.login.location_recommendation_models import RecommendationParticipant


def sample_participants():
    return [
        RecommendationParticipant(
            user_id="user_1",
            location_name="体育西路",
            longitude=113.3210,
            latitude=23.1310,
            transportation="public_transport",
        ),
        RecommendationParticipant(
            user_id="user_2",
            location_name="广州塔",
            longitude=113.3245,
            latitude=23.1065,
            transportation="public_transport",
        ),
        RecommendationParticipant(
            user_id="user_3",
            location_name="越秀公园",
            longitude=113.2670,
            latitude=23.1370,
            transportation="driving",
        ),
    ]



def test_generate_region_candidates_combines_member_center_and_popular_seeds():
    regions = generate_region_candidates(
        city="广州",
        participants=sample_participants(),
        activity_type="dinner",
        target_date="2026/05/15",
    )

    assert len(regions) >= 3
    assert {region.source for region in regions} & {"weighted_center", "hybrid"}
    scores = [region.scores.total_score for region in regions]
    assert scores == sorted(scores, reverse=True)


def test_dynamic_regions_include_representative_pois_and_generated_names(monkeypatch):
    monkeypatch.delenv("AMAP_KEY", raising=False)
    regions = generate_region_candidates(
        city="广州",
        participants=sample_participants(),
        activity_type="dinner",
        target_date="2026/05/15",
    )

    assert regions[0].representative_pois
    assert regions[0].poi_category_summary
    assert regions[0].generation_method in {"dynamic_poi_cluster", "fallback_seed_with_poi_check"}
    assert "附近" in regions[0].name
    assert regions[0].name not in {"天河商圈", "珠江新城", "北京路", "琶洲", "番禺万博"}


def test_rainy_weather_boosts_indoor_region_score():
    regions = generate_region_candidates(
        city="广州",
        participants=sample_participants(),
        activity_type="dinner",
        target_date="2026/05/16",
    )

    assert max(region.scores.weather_fit_score for region in regions) >= 0.6


def test_combo_itineraries_use_poi_stops_and_preference_reasons(monkeypatch):
    monkeypatch.delenv("AMAP_KEY", raising=False)
    region = generate_region_candidates(
        city="广州",
        participants=sample_participants(),
        activity_type="dinner",
        target_date="2026/05/15",
    )[0]

    itineraries = generate_itineraries(
        region,
        "dinner",
        get_mock_weather("广州", "2026/05/15"),
        answers=["两个大学生想吃粤菜，饭后能逛一逛，预算别太高"],
    )

    assert len(itineraries) >= 3
    assert all(len(itinerary.poi_sequence) >= 2 for itinerary in itineraries)
    assert all(itinerary.total_duration_minutes for itinerary in itineraries)
    assert any("匹配学生/低预算偏好" in itinerary.reasons for itinerary in itineraries)
    assert itineraries[0].poi_sequence[0].external_links
    assert all(
        len({stop.name for stop in itinerary.poi_sequence}) == len(itinerary.poi_sequence)
        for itinerary in itineraries
    )

def test_clarification_service_accepts_valid_llm_json(monkeypatch):
    captured_payloads = []

    def fake_transport(url, payload, timeout_seconds, api_key):
        captured_payloads.append((url, payload, timeout_seconds, api_key))
        return json.dumps(
            {
                "choices": [
                    {
                        "message": {
                            "content": json.dumps(
                                {
                                    "questions": [
                                        {
                                            "question": "大家更想在广州选择哪类晚餐氛围？",
                                            "options": ["安静聊天", "热闹聚餐", "适合拍照"],
                                            "why_ask": "用于调整餐饮与区域偏好。",
                                            "impacted_fields": ["preference_score", "poi_density_score"],
                                            "question_type": "preference",
                                        }
                                    ]
                                }
                            )
                        }
                    }
                ]
            }
        )

    monkeypatch.setenv("LOCATION_RECOMMENDATION_LLM_BASE_URL", "https://llm.example.test")
    monkeypatch.setenv("LOCATION_RECOMMENDATION_LLM_API_KEY", "test-key")
    monkeypatch.setenv("LOCATION_RECOMMENDATION_LLM_MODEL", "test-model")
    monkeypatch.setenv("LOCATION_RECOMMENDATION_LLM_TIMEOUT_SECONDS", "3")

    questions = ClarificationService(transport=fake_transport).generate_questions(
        recommendation_data={"city": "广州", "activity_type": "dinner"},
        scope="region",
        session_id="session_1",
    )

    assert captured_payloads
    assert captured_payloads[0][0] == "https://llm.example.test/v1/chat/completions"
    assert captured_payloads[0][2] == 3
    assert captured_payloads[0][3] == "test-key"
    assert questions[0].question == "大家更想在广州选择哪类晚餐氛围？"
    assert questions[0].options == ["安静聊天", "热闹聚餐", "适合拍照"]
    assert questions[0].question_type == "preference"
    assert questions[0].scope == "region"
    assert questions[0].session_id == "session_1"


def test_clarification_service_falls_back_for_invalid_llm_json(monkeypatch):
    def fake_transport(url, payload, timeout_seconds, api_key):
        return "not-json"

    monkeypatch.setenv("LOCATION_RECOMMENDATION_LLM_BASE_URL", "https://llm.example.test")
    monkeypatch.setenv("LOCATION_RECOMMENDATION_LLM_API_KEY", "test-key")
    monkeypatch.setenv("LOCATION_RECOMMENDATION_LLM_MODEL", "test-model")

    questions = ClarificationService(transport=fake_transport).generate_questions(
        recommendation_data={"city": "广州", "activity_type": "dinner"},
        scope="region",
        session_id="session_1",
    )

    assert [question.id for question in questions] == [
        "fallback_region_preference",
        "fallback_region_transport",
    ]
    assert questions[0].question == "这次广州聚会更偏向哪种体验？"


def test_clarification_service_falls_back_for_schema_invalid_llm_json(monkeypatch):
    def fake_transport(url, payload, timeout_seconds, api_key):
        return json.dumps(
            {
                "choices": [
                    {
                        "message": {
                            "content": json.dumps(
                                {
                                    "questions": [
                                        {
                                            "question": "缺少选项的问题",
                                            "options": ["只有一个选项"],
                                            "why_ask": "invalid",
                                            "impacted_fields": ["preference_score"],
                                            "question_type": "preference",
                                        }
                                    ]
                                }
                            )
                        }
                    }
                ]
            }
        )

    monkeypatch.setenv("LOCATION_RECOMMENDATION_LLM_BASE_URL", "https://llm.example.test")
    monkeypatch.setenv("LOCATION_RECOMMENDATION_LLM_API_KEY", "test-key")
    monkeypatch.setenv("LOCATION_RECOMMENDATION_LLM_MODEL", "test-model")

    questions = ClarificationService(transport=fake_transport).generate_questions(
        recommendation_data={"city": "广州", "activity_type": "dinner"},
        scope="region",
        session_id="session_1",
    )

    assert [question.id for question in questions] == [
        "fallback_region_preference",
        "fallback_region_transport",
    ]


def test_clarification_service_falls_back_for_request_failure(monkeypatch):
    def fake_transport(url, payload, timeout_seconds, api_key):
        raise TimeoutError("llm timed out")

    monkeypatch.setenv("LOCATION_RECOMMENDATION_LLM_BASE_URL", "https://llm.example.test")
    monkeypatch.setenv("LOCATION_RECOMMENDATION_LLM_API_KEY", "test-key")
    monkeypatch.setenv("LOCATION_RECOMMENDATION_LLM_MODEL", "test-model")

    questions = ClarificationService(transport=fake_transport).generate_questions(
        recommendation_data={"city": "广州", "activity_type": "dinner"},
        scope="itinerary",
        session_id="session_1",
    )

    assert [question.id for question in questions] == [
        "fallback_itinerary_pace",
        "fallback_itinerary_food",
    ]


def test_clarification_service_falls_back_when_env_missing(monkeypatch):
    def failing_transport(url, payload, timeout_seconds, api_key):
        raise AssertionError("transport should not be called without required env")

    monkeypatch.delenv("LOCATION_RECOMMENDATION_LLM_BASE_URL", raising=False)
    monkeypatch.delenv("LOCATION_RECOMMENDATION_LLM_API_KEY", raising=False)
    monkeypatch.delenv("LOCATION_RECOMMENDATION_LLM_MODEL", raising=False)

    first = ClarificationService(transport=failing_transport).generate_questions(
        recommendation_data={"city": "广州", "activity_type": "dinner"},
        scope="itinerary",
        session_id="session_1",
        target_id="itinerary_1",
    )
    second = ClarificationService(transport=failing_transport).generate_questions(
        recommendation_data={"city": "广州", "activity_type": "dinner"},
        scope="itinerary",
        session_id="session_1",
        target_id="itinerary_1",
    )

    assert [question.model_dump() for question in first] == [
        question.model_dump() for question in second
    ]
    assert [question.id for question in first] == [
        "fallback_itinerary_pace",
        "fallback_itinerary_food",
    ]
    assert all(question.target_id == "itinerary_1" for question in first)

from datetime import datetime, timezone

import pytest
from fastapi import HTTPException, status

from function.login.location_recommendation_manager import (
    LocationRecommendationManager,
    InMemoryLocationRecommendationStore,
)
from function.login.location_recommendation_models import RecommendationSessionCreateRequest
from function.login.models import AvailabilityResponse, PlanResponse


def sample_plan_response(member_ids=None):
    return PlanResponse(
        id="plan_1",
        title="周末聚餐",
        invite_code="ABCD1234",
        invite_url="/plans/invite/ABCD1234",
        owner_id="owner_1",
        member_ids=member_ids or ["owner_1", "user_2", "user_3"],
        created=datetime(2026, 5, 13, tzinfo=timezone.utc),
        updated=datetime(2026, 5, 13, tzinfo=timezone.utc),
    )


def sample_plan_availability(user_id="owner_1", longitude=113.3210, latitude=23.1310):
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


def make_manager():
    return LocationRecommendationManager(store=InMemoryLocationRecommendationStore())


def test_create_or_restore_plan_session_derives_participants_from_availabilities(monkeypatch):
    monkeypatch.setattr(
        "function.login.location_recommendation_manager.PlanManager.get_plan_for_member",
        lambda user_id, plan_id: sample_plan_response(),
    )
    monkeypatch.setattr(
        "function.login.location_recommendation_manager.AvailabilityManager.list_availabilities",
        lambda user_id, plan_id: [
            sample_plan_availability("owner_1", 113.3210, 23.1310),
            sample_plan_availability("user_2", 113.3245, 23.1065),
        ],
    )
    manager = make_manager()

    created = manager.create_or_restore_from_plan(
        user_id="user_2",
        plan_id="plan_1",
        activity_type="dinner",
        target_date="2026/05/15",
    )
    restored = manager.create_or_restore_from_plan(
        user_id="owner_1",
        plan_id="plan_1",
        activity_type="dinner",
        target_date="2026/05/15",
    )

    assert created.session.id == restored.session.id
    assert created.session.source_type == "plan"
    assert created.session.source_id == "plan_1"
    assert created.session.city == "广州"
    assert created.session.participant_ids == ["owner_1", "user_2"]
    assert [participant.user_id for participant in created.participants] == ["owner_1", "user_2"]
    assert len(created.regions) >= 3


def test_create_or_restore_plan_session_rejects_missing_coordinates(monkeypatch):
    monkeypatch.setattr(
        "function.login.location_recommendation_manager.PlanManager.get_plan_for_member",
        lambda user_id, plan_id: sample_plan_response(),
    )
    monkeypatch.setattr(
        "function.login.location_recommendation_manager.AvailabilityManager.list_availabilities",
        lambda user_id, plan_id: [sample_plan_availability("owner_1", 0, 0)],
    )
    manager = make_manager()

    with pytest.raises(HTTPException) as exc_info:
        manager.create_or_restore_from_plan(
            user_id="owner_1",
            plan_id="plan_1",
            activity_type="dinner",
            target_date="2026/05/15",
        )

    assert exc_info.value.status_code == status.HTTP_400_BAD_REQUEST
    assert exc_info.value.detail == "创建位置推荐需要至少一位成员提供有效出发坐标"


def test_region_voting_selects_clear_winner_and_tie_needs_owner_confirmation(monkeypatch):
    monkeypatch.setattr(
        "function.login.location_recommendation_manager.PlanManager.get_plan_for_member",
        lambda user_id, plan_id: sample_plan_response(),
    )
    monkeypatch.setattr(
        "function.login.location_recommendation_manager.AvailabilityManager.list_availabilities",
        lambda user_id, plan_id: [
            sample_plan_availability("owner_1", 113.3210, 23.1310),
            sample_plan_availability("user_2", 113.3245, 23.1065),
            sample_plan_availability("user_3", 113.2670, 23.1370),
        ],
    )
    manager = make_manager()
    bundle = manager.create_or_restore_from_plan("owner_1", "plan_1", "dinner", "2026/05/15")
    first_region = bundle.regions[0].id
    second_region = bundle.regions[1].id

    after_first_vote = manager.vote_region("user_2", bundle.session.id, first_region, "up")
    assert after_first_vote.session.status == "needs_owner_confirmation"

    after_clear_winner = manager.vote_region("user_3", bundle.session.id, first_region, "up")
    assert after_clear_winner.session.status == "region_selected"
    assert after_clear_winner.session.selected_region_id == first_region

    tie_bundle = manager.create_from_input(
        RecommendationSessionCreateRequest(
            city="广州",
            activity_type="dinner",
            target_date="2026/05/15",
            created_by="owner_1",
            participants=sample_participants()[:2],
        )
    )
    tie_first_region = tie_bundle.regions[0].id
    tie_second_region = tie_bundle.regions[1].id
    manager.vote_region("user_1", tie_bundle.session.id, tie_first_region, "up")
    tie_result = manager.vote_region("user_2", tie_bundle.session.id, tie_second_region, "up")

    assert tie_result.session.status == "needs_owner_confirmation"
    assert tie_result.session.selected_region_id is None


def test_owner_can_select_region_after_confirmation(monkeypatch):
    monkeypatch.setattr(
        "function.login.location_recommendation_manager.PlanManager.get_plan_for_member",
        lambda user_id, plan_id: sample_plan_response(),
    )
    monkeypatch.setattr(
        "function.login.location_recommendation_manager.AvailabilityManager.list_availabilities",
        lambda user_id, plan_id: [
            sample_plan_availability("owner_1", 113.3210, 23.1310),
            sample_plan_availability("user_2", 113.3245, 23.1065),
        ],
    )
    manager = make_manager()
    bundle = manager.create_or_restore_from_plan("owner_1", "plan_1", "dinner", "2026/05/15")

    with pytest.raises(HTTPException) as exc_info:
        manager.owner_select_region("user_2", bundle.session.id, bundle.regions[0].id)

    assert exc_info.value.status_code == status.HTTP_403_FORBIDDEN

    selected = manager.owner_select_region("owner_1", bundle.session.id, bundle.regions[0].id)

    assert selected.session.status == "region_selected"
    assert selected.session.selected_region_id == bundle.regions[0].id


def test_answer_persistence_triggers_reranking():
    manager = make_manager()
    bundle = manager.create_from_input(
        RecommendationSessionCreateRequest(
            city="广州",
            activity_type="dinner",
            target_date="2026/05/15",
            created_by="owner_1",
            participants=sample_participants(),
        )
    )
    question_bundle = manager.generate_clarification_questions("owner_1", bundle.session.id, "region")
    question_id = question_bundle.clarification_questions[0].id
    before_scores = {region.id: region.scores.preference_score for region in question_bundle.regions}

    answered = manager.save_clarification_answer(
        user_id="user_2",
        session_id=bundle.session.id,
        question_id=question_id,
        answer="室内舒适，地铁交通方便",
    )

    assert answered.clarification_questions[0].answers[0].answer == "室内舒适，地铁交通方便"
    assert any(
        region.scores.preference_score > before_scores[region.id]
        for region in answered.regions
    )
