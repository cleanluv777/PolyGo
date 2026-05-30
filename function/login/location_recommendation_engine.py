"""Pure deterministic location recommendation engine."""
from __future__ import annotations

import hashlib
import math
from typing import Iterable

from function.login.location_recommendation_models import (
    GeoPoint,
    PoiStop,
    RecommendationParticipant,
    RecommendationScores,
    RecommendedItineraryResponse,
    RecommendedRegionResponse,
)


GUANGZHOU_SEEDS = [
    ("天河商圈", 113.3275, 23.1350),
    ("珠江新城", 113.3236, 23.1197),
    ("北京路", 113.2708, 23.1252),
    ("琶洲", 113.3665, 23.0987),
    ("番禺万博", 113.3502, 22.9955),
]


def get_mock_weather(city: str, target_date: str) -> dict[str, object]:
    """Return stable synthetic weather for a city/date pair."""
    digest = hashlib.sha256(f"{city}|{target_date}".encode("utf-8")).hexdigest()
    rainy_bucket = int(digest[:2], 16) % 5
    hot_bucket = int(digest[2:4], 16) % 6
    is_rainy = target_date == "2026/05/16" or rainy_bucket == 0
    temperature_c = 24 + hot_bucket + (2 if "广州" in city or "Guangzhou" in city else 0)
    condition = "rain" if is_rainy else ("hot" if temperature_c >= 30 else "cloudy")
    return {
        "city": city,
        "target_date": target_date,
        "condition": condition,
        "temperature_c": temperature_c,
        "is_rainy": is_rainy,
        "is_hot": temperature_c >= 30,
    }


def generate_region_candidates(
    city: str,
    participants: list[RecommendationParticipant],
    activity_type: str,
    target_date: str,
    answers: list[object] | None = None,
) -> list[RecommendedRegionResponse]:
    """Generate deterministic candidate regions from member center and local seeds."""
    weather = get_mock_weather(city, target_date)
    center_lng, center_lat = _weighted_center(participants)
    seed_rows = GUANGZHOU_SEEDS if _is_guangzhou(city) else []
    candidates: list[tuple[str, float, float, str]] = [
        ("成员折中区域", center_lng, center_lat, "weighted_center")
    ]
    candidates.extend((name, lng, lat, "popular_seed") for name, lng, lat in seed_rows)

    if seed_rows:
        nearest_seed = min(
            seed_rows,
            key=lambda seed: _distance_km(center_lng, center_lat, seed[1], seed[2]),
        )
        candidates.append(
            (
                f"{nearest_seed[0]}折中圈",
                (center_lng + nearest_seed[1]) / 2,
                (center_lat + nearest_seed[2]) / 2,
                "hybrid",
            )
        )

    regions = [
        _build_region(
            index=index,
            name=name,
            longitude=lng,
            latitude=lat,
            source=source,
            participants=participants,
            weighted_center=(center_lng, center_lat),
            weather=weather,
            activity_type=activity_type,
        )
        for index, (name, lng, lat, source) in enumerate(candidates, start=1)
    ]
    regions = _dedupe_regions(regions)
    regions = rerank_regions(regions, answers or [])
    return sorted(regions, key=lambda region: (-region.scores.total_score, region.name))[:6]


def generate_itineraries(
    region: RecommendedRegionResponse,
    activity_type: str,
    weather: dict[str, object],
    answers: list[object] | None = None,
) -> list[RecommendedItineraryResponse]:
    """Generate deterministic itineraries with ordered POI stops."""
    styles = ["meal_only", "meal_plus_leisure"]
    if activity_type in {"sightseeing", "leisure", "date", "family"} or activity_type != "meal_only":
        styles.append("scenic")

    itineraries = [
        _build_itinerary(region, style, index, weather)
        for index, style in enumerate(styles[:4], start=1)
    ]
    return rerank_itineraries(itineraries, answers or [])


def rerank_regions(
    regions: list[RecommendedRegionResponse], answers: list[object] | None
) -> list[RecommendedRegionResponse]:
    preferences = _answer_text(answers)
    reranked = []
    for region in regions:
        score = region.scores
        preference_score = score.preference_score
        reasons = list(region.reasons)
        if "indoor" in preferences or "室内" in preferences:
            if region.name in {"天河商圈", "珠江新城", "番禺万博"} or region.source == "hybrid":
                preference_score += 0.12
                reasons.append("匹配室内活动偏好")
        if "transit" in preferences or "地铁" in preferences or "交通" in preferences:
            if region.name in {"天河商圈", "珠江新城", "北京路"}:
                preference_score += 0.10
                reasons.append("公共交通便利")
        if "city center" in preferences or "市中心" in preferences:
            if region.name in {"天河商圈", "珠江新城", "北京路"} or region.source == "weighted_center":
                preference_score += 0.08
                reasons.append("靠近城市中心")
        preference_score = _clamp(preference_score)
        total_score = _total_score(score, preference_score)
        reranked.append(
            region.model_copy(
                update={
                    "scores": score.model_copy(
                        update={
                            "preference_score": preference_score,
                            "total_score": total_score,
                        }
                    ),
                    "reasons": reasons,
                }
            )
        )
    return sorted(reranked, key=lambda region: (-region.scores.total_score, region.name))


def rerank_itineraries(
    itineraries: list[RecommendedItineraryResponse], answers: list[object] | None
) -> list[RecommendedItineraryResponse]:
    preferences = _answer_text(answers)
    reranked = []
    for itinerary in itineraries:
        score = itinerary.scores
        preference_score = score.preference_score
        reasons = list(itinerary.reasons)
        title_text = f"{itinerary.title} {itinerary.summary}"
        if "spicy" in preferences or "辣" in preferences:
            if "川湘" in title_text or "热门餐厅" in title_text:
                preference_score += 0.10
                reasons.append("匹配辣味餐饮偏好")
        if "fewer stops" in preferences or "少走" in preferences or "少点" in preferences:
            if len(itinerary.poi_sequence) <= 2:
                preference_score += 0.12
                reasons.append("行程站点更少")
        if "indoor" in preferences or "室内" in preferences:
            indoor_ratio = sum(1 for stop in itinerary.poi_sequence if stop.indoor) / max(len(itinerary.poi_sequence), 1)
            preference_score += 0.10 * indoor_ratio
            reasons.append("室内点位占比较高")
        preference_score = _clamp(preference_score)
        total_score = _total_score(score, preference_score)
        reranked.append(
            itinerary.model_copy(
                update={
                    "scores": score.model_copy(
                        update={
                            "preference_score": preference_score,
                            "total_score": total_score,
                        }
                    ),
                    "reasons": reasons,
                }
            )
        )
    return sorted(reranked, key=lambda item: (-item.scores.total_score, item.title))


def _weighted_center(participants: list[RecommendationParticipant]) -> tuple[float, float]:
    if not participants:
        return 113.3236, 23.1197
    weights = [_transport_weight(participant.transportation) for participant in participants]
    total = sum(weights) or len(participants)
    longitude = sum(participant.longitude * weight for participant, weight in zip(participants, weights)) / total
    latitude = sum(participant.latitude * weight for participant, weight in zip(participants, weights)) / total
    return longitude, latitude


def _transport_weight(transportation: str) -> float:
    normalized = transportation.lower()
    if normalized in {"walking", "cycling"}:
        return 1.3
    if normalized in {"public_transport", "transit", "metro"}:
        return 1.1
    return 1.0



def _build_region(
    index: int,
    name: str,
    longitude: float,
    latitude: float,
    source: str,
    participants: list[RecommendationParticipant],
    weighted_center: tuple[float, float],
    weather: dict[str, object],
    activity_type: str,
) -> RecommendedRegionResponse:
    distances = [
        _distance_km(longitude, latitude, participant.longitude, participant.latitude)
        for participant in participants
    ] or [0.0]
    average_distance = sum(distances) / len(distances)
    distance_spread = max(distances) - min(distances)
    center_distance = _distance_km(longitude, latitude, weighted_center[0], weighted_center[1])
    travel_cost_score = _clamp(1 - average_distance / 18)
    fairness_score = _clamp(1 - distance_spread / 15)
    transport_fit_score = _transport_fit(name, source, participants)
    weather_fit_score = _weather_fit(name, source, bool(weather.get("is_rainy")), activity_type)
    poi_density_score = _poi_density(name, source)
    centrality_score = _clamp(1 - center_distance / 12)
    preference_score = 0.5
    scores = RecommendationScores(
        travel_cost_score=travel_cost_score,
        fairness_score=fairness_score,
        transport_fit_score=transport_fit_score,
        weather_fit_score=weather_fit_score,
        poi_density_score=poi_density_score,
        centrality_score=centrality_score,
        preference_score=preference_score,
        total_score=_total_score_values(
            travel_cost_score,
            fairness_score,
            transport_fit_score,
            weather_fit_score,
            poi_density_score,
            centrality_score,
            preference_score,
        ),
    )
    reasons = [
        "基于成员出发位置计算" if source in {"weighted_center", "hybrid"} else "广州热门活动区域",
        "雨天优先考虑室内与综合体" if weather.get("is_rainy") else "天气适合常规出行",
    ]
    return RecommendedRegionResponse(
        id=f"region_{index}",
        name=name,
        center=GeoPoint(longitude=round(longitude, 6), latitude=round(latitude, 6)),
        radius_meters=1800 if source == "weighted_center" else 1500,
        source=source,
        scores=scores,
        reasons=reasons,
        data_quality="estimated",
        weather=weather,
    )


def _build_itinerary(
    region: RecommendedRegionResponse, style: str, index: int, weather: dict[str, object]) -> RecommendedItineraryResponse:
    base_lng = region.center.longitude
    base_lat = region.center.latitude
    rainy = bool(weather.get("is_rainy"))
    if style == "meal_only":
        title = f"{region.name}轻松饭局"
        summary = "以热门餐厅和饭后甜品为主，适合少移动聚餐。"
        stop_specs = [("热门餐厅", "restaurant", True), ("甜品咖啡", "cafe", True)]
    elif style == "meal_plus_leisure":
        title = f"{region.name}餐饮休闲线"
        summary = "先聚餐，再安排低强度休闲点位。"
        stop_specs = [("川湘热门餐厅", "restaurant", True), ("商场休闲", "leisure", True), ("咖啡收尾", "cafe", True)]
    else:
        title = f"{region.name}城市漫游线"
        summary = "串联地标、餐饮和轻量观景点。"
        stop_specs = [("城市地标", "scenic", rainy), ("本地餐厅", "restaurant", True), ("夜景步道", "scenic", False)]

    stops = [
        PoiStop(
            id=f"{region.id}_{style}_{sequence}",
            name=f"{region.name}{stop_name}",
            sequence_index=sequence,
            longitude=round(base_lng + 0.003 * (sequence - 1), 6),
            latitude=round(base_lat - 0.002 * (sequence - 1), 6),
            category=category,
            description=f"{region.name} {stop_name}",
            duration_minutes=75 if category == "restaurant" else 45,
            indoor=indoor,
        )
        for sequence, (stop_name, category, indoor) in enumerate(stop_specs, start=1)
    ]
    indoor_ratio = sum(1 for stop in stops if stop.indoor) / len(stops)
    weather_fit_score = 0.55 + 0.35 * indoor_ratio if rainy else 0.75
    poi_density_score = 0.85 if len(stops) >= 3 else 0.72
    scores = RecommendationScores(
        travel_cost_score=region.scores.travel_cost_score,
        fairness_score=region.scores.fairness_score,
        transport_fit_score=region.scores.transport_fit_score,
        weather_fit_score=_clamp(weather_fit_score),
        poi_density_score=poi_density_score,
        centrality_score=region.scores.centrality_score,
        preference_score=0.5,
        total_score=0,
    )
    scores = scores.model_copy(update={"total_score": _total_score(scores, scores.preference_score)})
    return RecommendedItineraryResponse(
        id=f"itinerary_{region.id}_{index}",
        region_id=region.id,
        title=title,
        summary=summary,
        poi_sequence=stops,
        scores=scores,
        reasons=["按距离和停留顺序组织", "雨天增加室内停留" if rainy else "适合常规天气"],
        data_quality="estimated",
    )


def _dedupe_regions(regions: list[RecommendedRegionResponse]) -> list[RecommendedRegionResponse]:
    seen: set[tuple[float, float, str]] = set()
    unique = []
    for region in regions:
        key = (round(region.center.longitude, 3), round(region.center.latitude, 3), region.name)
        if key not in seen:
            seen.add(key)
            unique.append(region)
    return unique


def _is_guangzhou(city: str) -> bool:
    normalized = city.lower()
    return "广州" in city or "guangzhou" in normalized


def _transport_fit(name: str, source: str, participants: list[RecommendationParticipant]) -> float:
    transit_ratio = sum(
        1
        for participant in participants
        if participant.transportation.lower() in {"public_transport", "transit", "metro"}
    ) / max(len(participants), 1)
    base = 0.62 + 0.18 * transit_ratio
    if name in {"天河商圈", "珠江新城", "北京路"}:
        base += 0.12
    if source == "weighted_center":
        base += 0.06
    return _clamp(base)


def _weather_fit(name: str, source: str, is_rainy: bool, activity_type: str) -> float:
    indoor_region = name in {"天河商圈", "珠江新城", "番禺万博"} or source == "hybrid"
    if is_rainy:
        return 0.78 if indoor_region else 0.62
    if activity_type in {"sightseeing", "leisure"} and name in {"琶洲", "北京路"}:
        return 0.82
    return 0.72 if indoor_region else 0.68


def _poi_density(name: str, source: str) -> float:
    if name in {"天河商圈", "珠江新城", "北京路"}:
        return 0.9
    if name == "琶洲":
        return 0.76
    if source == "hybrid":
        return 0.8
    return 0.68


def _distance_km(lng_a: float, lat_a: float, lng_b: float, lat_b: float) -> float:
    lat_km = (lat_a - lat_b) * 111.0
    lng_km = (lng_a - lng_b) * 111.0 * math.cos(math.radians((lat_a + lat_b) / 2))
    return math.hypot(lat_km, lng_km)


def _total_score(score: RecommendationScores, preference_score: float) -> float:
    return _total_score_values(
        score.travel_cost_score,
        score.fairness_score,
        score.transport_fit_score,
        score.weather_fit_score,
        score.poi_density_score,
        score.centrality_score,
        preference_score,
    )


def _total_score_values(
    travel_cost_score: float,
    fairness_score: float,
    transport_fit_score: float,
    weather_fit_score: float,
    poi_density_score: float,
    centrality_score: float,
    preference_score: float,
) -> float:
    weighted = (
        travel_cost_score * 0.22
        + fairness_score * 0.18
        + transport_fit_score * 0.16
        + weather_fit_score * 0.12
        + poi_density_score * 0.14
        + centrality_score * 0.12
        + preference_score * 0.06
    )
    return round(_clamp(weighted), 4)


def _clamp(value: float) -> float:
    return max(0.0, min(1.0, round(value, 4)))


def _answer_text(answers: Iterable[object] | None) -> str:
    if not answers:
        return ""
    parts = []
    for answer in answers:
        if isinstance(answer, str):
            parts.append(answer)
        elif isinstance(answer, dict):
            parts.extend(str(value) for value in answer.values())
        else:
            parts.append(str(getattr(answer, "answer", answer)))
    return " ".join(parts).lower()
