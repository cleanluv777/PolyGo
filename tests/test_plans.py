"""
出行计划入口 API 测试
"""
from datetime import datetime, timezone

import pytest
from fastapi import HTTPException, status

from function.login.auth import AuthManager
from function.login.availability_manager import AvailabilityManager
from function.login.models import (
    AvailabilityResponse,
    PlanMemberProfile,
    PlanResponse,
    TimeRecommendationResponse,
    TimeSlotStats,
    UserResponse,
)
from function.login.plan_manager import PlanManager


def auth_headers(user_id: str = "user_1") -> dict[str, str]:
    token, _ = AuthManager.create_access_token({"sub": user_id})
    return {"Authorization": f"Bearer {token}"}


def sample_plan(member_ids=None) -> PlanResponse:
    plan_member_ids = member_ids or ["user_1"]
    return PlanResponse(
        id="plan_1",
        title="未命名出行计划",
        invite_code="ABCD1234",
        invite_url="/plans/invite/ABCD1234",
        owner_id="user_1",
        member_ids=plan_member_ids,
        member_profiles=[
            PlanMemberProfile(id=member_id, username=f"用户{index + 1}")
            for index, member_id in enumerate(plan_member_ids)
        ],
        created=datetime(2026, 5, 9, tzinfo=timezone.utc),
        updated=datetime(2026, 5, 9, tzinfo=timezone.utc),
    )


def sample_availability(
    availability_id: str = "availability_1",
    user_id: str = "user_1",
    available_date: str = "2026/05/15",
    time_period: str = "morning",
) -> AvailabilityResponse:
    return AvailabilityResponse(
        id=availability_id,
        plan_id="plan_1",
        user_id=user_id,
        available_date=available_date,
        time_period=time_period,
        location_name="广州塔",
        longitude=121.4737,
        latitude=31.2304,
        transportation="public_transport",
        note="靠近地铁站",
        created=datetime(2026, 5, 10, tzinfo=timezone.utc),
        updated=datetime(2026, 5, 10, tzinfo=timezone.utc),
    )


class TestPlanEndpoints:
    def test_create_plan_requires_authentication(self, client):
        response = client.post("/plans", json={"title": "周末出行"})
        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_create_plan_returns_invite_entry(self, client, monkeypatch):
        def fake_create_plan(user_id, plan_data):
            assert user_id == "user_1"
            assert plan_data.title == "周末出行"
            return sample_plan()

        monkeypatch.setattr(PlanManager, "create_plan", fake_create_plan)

        response = client.post(
            "/plans",
            json={"title": "周末出行"},
            headers=auth_headers(),
        )

        assert response.status_code == status.HTTP_201_CREATED
        data = response.json()
        assert data["id"] == "plan_1"
        assert data["invite_code"] == "ABCD1234"
        assert data["invite_url"] == "/plans/invite/ABCD1234"
        assert data["owner_id"] == "user_1"
        assert data["member_ids"] == ["user_1"]
        assert data["member_profiles"] == [{"id": "user_1", "username": "用户1"}]

    def test_update_plan_title_allows_owner(self, client, monkeypatch):
        def fake_update_plan_title(user_id, plan_id, plan_data):
            assert user_id == "user_1"
            assert plan_id == "plan_1"
            assert plan_data.title == "周末出行"
            return sample_plan().model_copy(update={"title": "周末出行"})

        monkeypatch.setattr(PlanManager, "update_plan_title", fake_update_plan_title)

        response = client.patch(
            "/plans/plan_1",
            json={"title": " 周末出行 "},
            headers=auth_headers(),
        )

        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["title"] == "周末出行"
        assert data["member_profiles"] == [{"id": "user_1", "username": "用户1"}]

    def test_update_plan_title_requires_authentication(self, client):
        response = client.patch("/plans/plan_1", json={"title": "周末出行"})
        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_update_plan_title_rejects_blank_title(self, client):
        response = client.patch(
            "/plans/plan_1",
            json={"title": "   "},
            headers=auth_headers(),
        )

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    def test_update_plan_title_rejects_non_owner(self, client, monkeypatch):
        def fake_update_plan_title(user_id, plan_id, plan_data):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="只有计划创建者可以修改计划标题")

        monkeypatch.setattr(PlanManager, "update_plan_title", fake_update_plan_title)

        response = client.patch(
            "/plans/plan_1",
            json={"title": "周末出行"},
            headers=auth_headers("user_2"),
        )

        assert response.status_code == status.HTTP_403_FORBIDDEN
        assert response.json()["detail"] == "只有计划创建者可以修改计划标题"

    def test_join_plan_requires_authentication(self, client):
        response = client.post("/plans/join", json={"invite_code": "ABCD1234"})
        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_join_plan_by_code_returns_plan(self, client, monkeypatch):
        def fake_join_by_invite_code(user_id, invite_code):
            assert user_id == "user_2"
            assert invite_code == "ABCD1234"
            return sample_plan(["user_1", "user_2"])

        monkeypatch.setattr(PlanManager, "join_by_invite_code", fake_join_by_invite_code)

        response = client.post(
            "/plans/join",
            json={"invite_code": " abcd1234 "},
            headers=auth_headers("user_2"),
        )

        assert response.status_code == status.HTTP_200_OK
        assert response.json()["member_ids"] == ["user_1", "user_2"]

    def test_join_plan_by_url_returns_plan(self, client, monkeypatch):
        def fake_join_by_invite_code(user_id, invite_code):
            assert user_id == "user_2"
            assert invite_code == "ABCD1234"
            return sample_plan(["user_1", "user_2"])

        monkeypatch.setattr(PlanManager, "join_by_invite_code", fake_join_by_invite_code)

        response = client.post(
            "/plans/invite/ABCD1234",
            headers=auth_headers("user_2"),
        )

        assert response.status_code == status.HTTP_200_OK
        assert response.json()["id"] == "plan_1"

    def test_join_unknown_code_returns_404(self, client, monkeypatch):
        def fake_join_by_invite_code(user_id, invite_code):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="邀请码不存在")

        monkeypatch.setattr(PlanManager, "join_by_invite_code", fake_join_by_invite_code)

        response = client.post(
            "/plans/join",
            json={"invite_code": "UNKNOWN1"},
            headers=auth_headers("user_2"),
        )

        assert response.status_code == status.HTTP_404_NOT_FOUND
        assert response.json()["detail"] == "邀请码不存在"

    def test_get_plan_requires_membership(self, client, monkeypatch):
        def fake_get_plan_for_member(user_id, plan_id):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="您不是该出行计划成员")

        monkeypatch.setattr(PlanManager, "get_plan_for_member", fake_get_plan_for_member)

        response = client.get("/plans/plan_1", headers=auth_headers("user_2"))

        assert response.status_code == status.HTTP_403_FORBIDDEN
        assert response.json()["detail"] == "您不是该出行计划成员"

    def test_create_availability_for_plan_member(self, client, monkeypatch):
        def fake_create_availability(user_id, plan_id, availability_data):
            assert user_id == "user_1"
            assert plan_id == "plan_1"
            assert availability_data.available_date == "2026/05/15"
            assert availability_data.time_period == "morning"
            assert availability_data.location_name == "广州塔"
            assert availability_data.longitude == 121.4737
            assert availability_data.latitude == 31.2304
            assert availability_data.transportation == "public_transport"
            assert availability_data.note == "靠近地铁站"
            return sample_availability()

        monkeypatch.setattr(AvailabilityManager, "create_availability", fake_create_availability)

        response = client.post(
            "/plans/plan_1/availabilities",
            json={
                "available_date": "2026/05/15",
                "time_period": "morning",
                "location_name": "广州塔",
                "longitude": 121.4737,
                "latitude": 31.2304,
                "transportation": "public_transport",
                "note": "靠近地铁站",
            },
            headers=auth_headers(),
        )

        assert response.status_code == status.HTTP_201_CREATED
        data = response.json()
        assert data["id"] == "availability_1"
        assert data["plan_id"] == "plan_1"
        assert data["user_id"] == "user_1"
        assert data["available_date"] == "2026/05/15"
        assert data["time_period"] == "morning"
        assert data["location_name"] == "广州塔"
        assert data["transportation"] == "public_transport"
        assert data["note"] == "靠近地铁站"

    def test_availability_routes_are_registered_before_plan_detail_route(self, client):
        route_order = [
            (route.path, route.methods)
            for route in client.app.routes
            if getattr(route, "path", "").startswith("/plans")
        ]
        availability_list_index = next(
            index
            for index, (path, methods) in enumerate(route_order)
            if path == "/plans/{plan_id}/availabilities" and "GET" in methods
        )
        plan_detail_index = next(
            index
            for index, (path, methods) in enumerate(route_order)
            if path == "/plans/{plan_id}" and "GET" in methods
        )
        time_recommendation_index = next(
            index
            for index, (path, methods) in enumerate(route_order)
            if path == "/plans/{plan_id}/time-recommendation" and "GET" in methods
        )

        assert availability_list_index < plan_detail_index
        assert time_recommendation_index < plan_detail_index

    def test_list_availabilities_for_plan_member(self, client, monkeypatch):
        def fake_list_availabilities(user_id, plan_id):
            assert user_id == "user_2"
            assert plan_id == "plan_1"
            return [sample_availability()]

        monkeypatch.setattr(AvailabilityManager, "list_availabilities", fake_list_availabilities)

        response = client.get(
            "/plans/plan_1/availabilities",
            headers=auth_headers("user_2"),
        )

        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert len(data) == 1
        assert data[0]["id"] == "availability_1"
        assert data[0]["plan_id"] == "plan_1"

    def test_list_availabilities_uses_availability_route_not_plan_detail(self, client, monkeypatch):
        called = {"plan_detail": False, "availability_list": False}

        def fake_get_plan_for_member(user_id, plan_id):
            called["plan_detail"] = True
            raise AssertionError("GET /plans/{plan_id}/availabilities should not use the plan detail handler")

        def fake_list_availabilities(user_id, plan_id):
            called["availability_list"] = True
            assert user_id == "user_2"
            assert plan_id == "plan_1"
            return [sample_availability()]

        monkeypatch.setattr(PlanManager, "get_plan_for_member", fake_get_plan_for_member)
        monkeypatch.setattr(AvailabilityManager, "list_availabilities", fake_list_availabilities)

        response = client.get(
            "/plans/plan_1/availabilities",
            headers=auth_headers("user_2"),
        )

        assert response.status_code == status.HTTP_200_OK
        assert called["availability_list"] is True
        assert called["plan_detail"] is False
        data = response.json()
        assert len(data) == 1
        assert data[0]["id"] == "availability_1"
        assert data[0]["plan_id"] == "plan_1"

    def test_get_time_recommendation_returns_recommended_slots(self, client, monkeypatch):
        def fake_recommend_time(user_id, plan_id):
            assert user_id == "user_2"
            assert plan_id == "plan_1"
            return TimeRecommendationResponse(
                plan_id="plan_1",
                total_members=3,
                submitted_user_ids=["user_1", "user_2"],
                recommended_slots=[
                    TimeSlotStats(
                        available_date="2026/05/15",
                        time_period="evening",
                        count=2,
                        user_ids=["user_1", "user_2"],
                    )
                ],
                stats=[
                    TimeSlotStats(
                        available_date="2026/05/15",
                        time_period="evening",
                        count=2,
                        user_ids=["user_1", "user_2"],
                    )
                ],
            )

        monkeypatch.setattr(AvailabilityManager, "recommend_time", fake_recommend_time)

        response = client.get(
            "/plans/plan_1/time-recommendation",
            headers=auth_headers("user_2"),
        )

        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["plan_id"] == "plan_1"
        assert data["total_members"] == 3
        assert data["submitted_user_ids"] == ["user_1", "user_2"]
        assert data["recommended_slots"] == [
            {
                "available_date": "2026/05/15",
                "time_period": "evening",
                "count": 2,
                "user_ids": ["user_1", "user_2"],
            }
        ]

    def test_update_own_availability(self, client, monkeypatch):
        def fake_update_availability(user_id, plan_id, availability_id, availability_data):
            assert user_id == "user_1"
            assert plan_id == "plan_1"
            assert availability_id == "availability_1"
            assert availability_data.available_date == "2026/05/16"
            assert availability_data.time_period == "evening"
            assert availability_data.note == "晚饭后出发"
            return sample_availability().model_copy(
                update={
                    "available_date": "2026/05/16",
                    "time_period": "evening",
                    "note": "晚饭后出发",
                }
            )

        monkeypatch.setattr(AvailabilityManager, "update_availability", fake_update_availability)

        response = client.patch(
            "/plans/plan_1/availabilities/availability_1",
            json={
                "available_date": "2026/05/16",
                "time_period": "evening",
                "note": "晚饭后出发",
            },
            headers=auth_headers(),
        )

        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["available_date"] == "2026/05/16"
        assert data["time_period"] == "evening"
        assert data["note"] == "晚饭后出发"

    def test_delete_own_availability(self, client, monkeypatch):
        called = {"deleted": False}

        def fake_delete_availability(user_id, plan_id, availability_id):
            assert user_id == "user_1"
            assert plan_id == "plan_1"
            assert availability_id == "availability_1"
            called["deleted"] = True

        monkeypatch.setattr(AvailabilityManager, "delete_availability", fake_delete_availability)

        response = client.delete(
            "/plans/plan_1/availabilities/availability_1",
            headers=auth_headers(),
        )

        assert response.status_code == status.HTTP_204_NO_CONTENT
        assert response.content == b""
        assert called["deleted"] is True

    def test_create_availability_rejects_invalid_date_format(self, client):
        response = client.post(
            "/plans/plan_1/availabilities",
            json={
                "available_date": "2026-05-15",
                "time_period": "morning",
                "longitude": 121.4737,
                "latitude": 31.2304,
                "transportation": "public_transport",
            },
            headers=auth_headers(),
        )

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    def test_create_availability_rejects_invalid_transportation(self, client):
        response = client.post(
            "/plans/plan_1/availabilities",
            json={
                "available_date": "2026/05/15",
                "time_period": "morning",
                "longitude": 121.4737,
                "latitude": 31.2304,
                "transportation": "taxi",
            },
            headers=auth_headers(),
        )

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    def test_create_availability_rejects_numeric_note(self, client):
        response = client.post(
            "/plans/plan_1/availabilities",
            json={
                "available_date": "2026/05/15",
                "time_period": "morning",
                "longitude": 121.4737,
                "latitude": 31.2304,
                "transportation": "public_transport",
                "note": 123,
            },
            headers=auth_headers(),
        )

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    def test_update_availability_rejects_numeric_note(self, client):
        response = client.patch(
            "/plans/plan_1/availabilities/availability_1",
            json={"note": 123},
            headers=auth_headers(),
        )

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY


class TestPlanManager:
    def test_record_to_response_includes_member_usernames(self, monkeypatch):
        class Record:
            id = "plan_1"
            title = "周末出行"
            invite_code = "ABCD1234"
            owner_id = "user_1"
            member_ids = ["user_1", "user_2"]
            created = "2026-05-09T00:00:00Z"
            updated = "2026-05-09T00:00:00Z"

        class UserRecord:
            def __init__(self, user_id, name):
                self.id = user_id
                self.name = name

        monkeypatch.setattr(
            PlanManager,
            "fetch_users_by_ids",
            lambda member_ids: {
                "user_1": UserRecord("user_1", "Alice"),
                "user_2": UserRecord("user_2", "Bob"),
            },
        )

        result = PlanManager.record_to_response(Record())

        assert result.member_profiles == [
            PlanMemberProfile(id="user_1", username="Alice"),
            PlanMemberProfile(id="user_2", username="Bob"),
        ]

    def test_record_to_response_falls_back_when_member_user_is_missing(self, monkeypatch):
        class Record:
            id = "plan_1"
            title = "周末出行"
            invite_code = "ABCD1234"
            owner_id = "user_1"
            member_ids = ["missing_user"]
            created = "2026-05-09T00:00:00Z"
            updated = "2026-05-09T00:00:00Z"

        monkeypatch.setattr(PlanManager, "fetch_users_by_ids", lambda member_ids: {})

        result = PlanManager.record_to_response(Record())

        assert result.member_profiles == [PlanMemberProfile(id="missing_user", username="成员 1")]


class TestAvailabilityManager:
    def test_plan_parse_datetime_allows_missing_pocketbase_timestamp(self):
        before = datetime.now(timezone.utc)
        result = PlanManager.parse_datetime("")
        after = datetime.now(timezone.utc)

        assert before <= result <= after

    def test_availability_parse_datetime_allows_missing_pocketbase_timestamp(self):
        before = datetime.now(timezone.utc)
        result = AvailabilityManager.parse_datetime("")
        after = datetime.now(timezone.utc)

        assert before <= result <= after

    def test_recommend_time_uses_largest_unique_member_overlap(self, monkeypatch):
        def fake_get_plan_for_member(user_id, plan_id):
            assert user_id == "user_1"
            assert plan_id == "plan_1"
            return sample_plan(["user_1", "user_2", "user_3"])

        def fake_list_availabilities(user_id, plan_id):
            assert user_id == "user_1"
            assert plan_id == "plan_1"
            return [
                sample_availability("availability_1", "user_1", "2026/05/15", "morning"),
                sample_availability("availability_2", "user_2", "2026/05/15", "morning"),
                sample_availability("availability_3", "user_2", "2026/05/15", "morning"),
                sample_availability("availability_4", "user_3", "2026/05/15", "evening"),
                sample_availability("availability_5", "user_2", "2026/05/16", "evening"),
            ]

        monkeypatch.setattr(PlanManager, "get_plan_for_member", fake_get_plan_for_member)
        monkeypatch.setattr(AvailabilityManager, "list_availabilities", fake_list_availabilities)

        result = AvailabilityManager.recommend_time("user_1", "plan_1")

        assert result.plan_id == "plan_1"
        assert result.total_members == 3
        assert result.submitted_user_ids == ["user_1", "user_2", "user_3"]
        assert len(result.stats) == 3
        assert result.recommended_slots == [
            TimeSlotStats(
                available_date="2026/05/15",
                time_period="morning",
                count=2,
                user_ids=["user_1", "user_2"],
            )
        ]

    def test_recommend_time_returns_empty_slots_without_submissions(self, monkeypatch):
        monkeypatch.setattr(
            PlanManager,
            "get_plan_for_member",
            lambda user_id, plan_id: sample_plan(["user_1", "user_2"]),
        )
        monkeypatch.setattr(AvailabilityManager, "list_availabilities", lambda user_id, plan_id: [])

        result = AvailabilityManager.recommend_time("user_1", "plan_1")

        assert result.total_members == 2
        assert result.submitted_user_ids == []
        assert result.recommended_slots == []
        assert result.stats == []

    def test_record_to_response_uses_location_name_fallback_for_old_records(self):
        class Record:
            id = "availability_1"
            plan_id = "plan_1"
            user_id = "user_1"
            available_date = "2026/05/15"
            time_period = "morning"
            longitude = 121.4737
            latitude = 31.2304
            transportation = "public_transport"
            note = None
            created = "2026-05-10T00:00:00Z"
            updated = "2026-05-10T00:00:00Z"

        response = AvailabilityManager.record_to_response(Record())

        assert response.location_name == "未命名地点"

    def test_get_owned_record_rejects_other_users_record(self):
        class FakeRecord:
            id = "availability_1"
            plan_id = "plan_1"
            user_id = "user_2"

        class FakeCollection:
            def get_one(self, availability_id):
                assert availability_id == "availability_1"
                return FakeRecord()

        class FakePB:
            def collection(self, name):
                assert name == AvailabilityManager.AVAILABILITIES_COLLECTION
                return FakeCollection()

        from function.login import availability_manager

        original_get_pb = availability_manager.get_pb
        availability_manager.get_pb = lambda: FakePB()
        try:
            with pytest.raises(HTTPException) as exc_info:
                AvailabilityManager.get_owned_record("user_1", "plan_1", "availability_1")
        finally:
            availability_manager.get_pb = original_get_pb

        assert exc_info.value.status_code == status.HTTP_403_FORBIDDEN
        assert exc_info.value.detail == "只能修改自己的可用时段"
