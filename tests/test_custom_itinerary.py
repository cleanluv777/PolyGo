from datetime import datetime, timezone

import pytest
from fastapi import HTTPException

from function.login.agent_models import AgentExternalLink, AgentPoi
from function.login.custom_itinerary_manager import CustomItineraryManager, InMemoryCustomItineraryStore
from function.login.custom_itinerary_models import AddCustomItineraryStopRequest
from function.login.models import PlanResponse


def sample_plan_response():
    return PlanResponse(
        id="plan_1",
        title="周末聚餐",
        invite_code="ABCD1234",
        invite_url="/plans/invite/ABCD1234",
        owner_id="owner_1",
        member_ids=["owner_1", "user_2"],
        member_profiles=[],
        created=datetime(2026, 5, 13, tzinfo=timezone.utc),
        updated=datetime(2026, 5, 13, tzinfo=timezone.utc),
    )


@pytest.fixture(autouse=True)
def patch_plan(monkeypatch):
    monkeypatch.setattr(
        "function.login.custom_itinerary_manager.PlanManager.get_plan_for_member",
        lambda user_id, plan_id: sample_plan_response(),
    )


def make_manager():
    return CustomItineraryManager(store=InMemoryCustomItineraryStore())


def stop_request(poi_id: str, name: str, longitude: float, latitude: float, category="风景名胜") -> AddCustomItineraryStopRequest:
    return AddCustomItineraryStopRequest(
        poi=AgentPoi(
            id=poi_id,
            name=name,
            address=f"{name}地址",
            longitude=longitude,
            latitude=latitude,
            category=category,
            distance_meters=300,
        ),
        external_links=[AgentExternalLink(label="高德地图", url="https://uri.amap.com/search?query=test")],
        source_query="附近有什么公园",
    )


def test_custom_itinerary_add_reorder_and_finalize():
    manager = make_manager()
    draft = manager.get_or_create("owner_1", "plan_1")
    assert draft.stops == []

    draft = manager.add_stop("owner_1", "plan_1", stop_request("park", "海心沙公园", 113.323, 23.11))
    draft = manager.add_stop("owner_1", "plan_1", stop_request("bbq", "江边烧烤", 113.330, 23.118, "餐饮服务;烧烤"))

    assert [stop.poi.name for stop in draft.stops] == ["海心沙公园", "江边烧烤"]
    assert draft.total_duration_minutes > 0
    assert draft.estimated_walking_meters > 0

    reordered = manager.reorder("owner_1", "plan_1", [draft.stops[1].id, draft.stops[0].id])
    assert [stop.poi.name for stop in reordered.stops] == ["江边烧烤", "海心沙公园"]

    finalized = manager.finalize("owner_1", "plan_1")
    assert finalized.status == "finalized"
    assert "江边烧烤" in finalized.summary


def test_custom_itinerary_rejects_duplicate_stop():
    manager = make_manager()
    request = stop_request("park", "海心沙公园", 113.323, 23.11)
    manager.add_stop("owner_1", "plan_1", request)

    with pytest.raises(HTTPException) as exc:
        manager.add_stop("owner_1", "plan_1", request)

    assert exc.value.status_code == 409


def test_custom_itinerary_optimizes_nearest_neighbor_order():
    manager = make_manager()
    manager.add_stop("owner_1", "plan_1", stop_request("a", "起点公园", 113.320, 23.110))
    manager.add_stop("owner_1", "plan_1", stop_request("far", "远处烧烤", 113.390, 23.180, "餐饮服务;烧烤"))
    manager.add_stop("owner_1", "plan_1", stop_request("near", "附近咖啡", 113.322, 23.111, "餐饮服务;咖啡厅"))

    optimized = manager.optimize_order("owner_1", "plan_1")

    assert [stop.poi.name for stop in optimized.stops] == ["起点公园", "附近咖啡", "远处烧烤"]
