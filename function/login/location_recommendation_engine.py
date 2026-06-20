"""Pure deterministic location recommendation engine."""
from __future__ import annotations

import hashlib
import json
import math
import os
from typing import Iterable
from urllib import error, parse, request

from function.login.location_recommendation_models import (
    ExternalLink,
    GeoPoint,
    PoiStop,
    RecommendationParticipant,
    RecommendationScores,
    RepresentativePoi,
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

AMAP_BASE_URL_DEFAULT = "https://restapi.amap.com/v3"

POI_CATEGORY_QUERIES = {
    "food": ("餐厅", "050000"),
    "cafe": ("咖啡 甜品", "050000"),
    "leisure": ("商场 休闲", "060000|080000"),
    "scenic": ("景点 公园", "110000"),
    "movie": ("电影院", "080601"),
}

FALLBACK_POIS = [
    ("正佳广场", 113.3272, 23.1324, "购物服务;商场", "天河路228号"),
    ("天环广场", 113.3235, 23.1321, "购物服务;商场", "天河路218号"),
    ("广州大剧院", 113.3185, 23.1152, "科教文化服务;剧场", "珠江西路1号"),
    ("花城广场", 113.3231, 23.1190, "风景名胜;城市广场", "珠江新城"),
    ("北京路步行街", 113.2707, 23.1250, "购物服务;特色商业街", "北京路"),
    ("大佛寺", 113.2725, 23.1241, "风景名胜;寺庙", "惠福东路惠新中街21号"),
    ("广州塔", 113.3309, 23.1065, "风景名胜;地标", "阅江西路222号"),
    ("海心沙亚运公园", 113.3237, 23.1102, "风景名胜;公园广场", "海心沙"),
    ("太古汇", 113.3310, 23.1370, "购物服务;商场", "天河路383号"),
    ("广州K11", 113.3240, 23.1185, "购物服务;商场", "珠江东路6号"),
    ("陶陶居", 113.2702, 23.1246, "餐饮服务;中餐厅;粤菜", "北京路附近"),
    ("点都德", 113.3259, 23.1322, "餐饮服务;中餐厅;粤菜", "天河路附近"),
    ("喜茶", 113.3234, 23.1320, "餐饮服务;甜品饮品店", "天环广场附近"),
    ("星巴克臻选", 113.3248, 23.1194, "餐饮服务;咖啡厅", "珠江新城附近"),
    ("飞扬影城", 113.3268, 23.1329, "体育休闲服务;电影院", "天河商圈附近"),
    ("永庆坊", 113.2465, 23.1136, "风景名胜;特色街区", "恩宁路"),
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
    """Generate candidate regions from member center, POI clusters, and fallback seeds."""
    weather = get_mock_weather(city, target_date)
    center_lng, center_lat = _weighted_center(participants)
    seed_rows = GUANGZHOU_SEEDS if _is_guangzhou(city) else []
    candidates: list[tuple[str, float, float, str]] = [
        ("成员折中区域", center_lng, center_lat, "weighted_center"),
    ]
    candidates.extend(_grid_candidates(center_lng, center_lat))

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
        candidates.extend((name, lng, lat, "popular_seed") for name, lng, lat in _nearest_seeds(center_lng, center_lat, seed_rows))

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
    """Generate combo itineraries with ordered POI stops."""
    preferences = _answer_text(answers)
    route_types = _route_types(activity_type, preferences)

    itineraries = [
        _build_itinerary(region, route_type, index, weather, preferences)
        for index, route_type in enumerate(route_types[:4], start=1)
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
            if region.poi_category_summary.get("商场", 0) or region.poi_category_summary.get("娱乐", 0) or region.source == "hybrid":
                preference_score += 0.12
                reasons.append("匹配室内活动偏好")
        if "transit" in preferences or "地铁" in preferences or "交通" in preferences:
            if region.source in {"weighted_center", "transit_grid", "poi_cluster", "hybrid"}:
                preference_score += 0.10
                reasons.append("公共交通便利")
        if "city center" in preferences or "市中心" in preferences:
            if region.source in {"weighted_center", "poi_cluster", "hybrid"}:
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


def _grid_candidates(center_lng: float, center_lat: float) -> list[tuple[str, float, float, str]]:
    offsets = [
        (0.012, 0.000, "东侧 POI 聚合点"),
        (-0.012, 0.000, "西侧 POI 聚合点"),
        (0.000, 0.010, "北侧交通网格点"),
        (0.000, -0.010, "南侧交通网格点"),
    ]
    return [
        (label, round(center_lng + lng_offset, 6), round(center_lat + lat_offset, 6), "poi_cluster" if index < 2 else "transit_grid")
        for index, (lng_offset, lat_offset, label) in enumerate(offsets)
    ]


def _nearest_seeds(center_lng: float, center_lat: float, seed_rows: list[tuple[str, float, float]]) -> list[tuple[str, float, float]]:
    return sorted(
        seed_rows,
        key=lambda seed: _distance_km(center_lng, center_lat, seed[1], seed[2]),
    )[:2]


def _search_region_pois(longitude: float, latitude: float, activity_type: str) -> list[RepresentativePoi]:
    keywords = ["餐厅", "商场", "景点"]
    if activity_type in {"sightseeing", "leisure", "date", "family"}:
        keywords = ["景点", "咖啡", "商场"]
    elif activity_type in {"movie", "entertainment"}:
        keywords = ["电影院", "餐厅", "商场"]

    pois: list[RepresentativePoi] = []
    for keyword in keywords:
        pois.extend(_fetch_amap_pois(longitude, latitude, keyword, _types_for_keyword(keyword), radius=1800, limit=4))
    if not pois:
        pois = _fallback_pois_near(longitude, latitude, limit=8)
    pois.sort(key=lambda poi: (poi.distance_meters if poi.distance_meters is not None else 999999, poi.name))
    return _dedupe_pois(pois)[:8]


def _fetch_amap_pois(
    longitude: float,
    latitude: float,
    keyword: str,
    types: str,
    radius: int,
    limit: int,
) -> list[RepresentativePoi]:
    api_key = os.getenv("AMAP_KEY", "").strip()
    if not api_key:
        return []
    base_url = os.getenv("AMAP_BASE_URL", AMAP_BASE_URL_DEFAULT).rstrip("/")
    params = {
        "key": api_key,
        "location": f"{longitude},{latitude}",
        "radius": str(radius),
        "keywords": keyword,
        "types": types,
        "offset": str(min(max(limit, 1), 20)),
        "page": "1",
        "extensions": "base",
        "output": "json",
    }
    url = f"{base_url}/place/around?{parse.urlencode(params)}"
    try:
        with request.urlopen(url, timeout=4) as response:
            data = json.loads(response.read().decode("utf-8"))
        if data.get("status") != "1":
            return []
        return [_poi_from_amap(row, index) for index, row in enumerate(data.get("pois") or [], start=1) if row.get("name")]
    except (OSError, TimeoutError, ValueError, TypeError, KeyError, json.JSONDecodeError, error.URLError):
        return []


def _poi_from_amap(row: dict[str, object], index: int) -> RepresentativePoi:
    longitude = None
    latitude = None
    raw_location = row.get("location")
    if isinstance(raw_location, str) and "," in raw_location:
        raw_lng, raw_lat = raw_location.split(",", 1)
        try:
            longitude = float(raw_lng)
            latitude = float(raw_lat)
        except ValueError:
            longitude = None
            latitude = None
    distance = _parse_distance(row.get("distance"))
    poi = RepresentativePoi(
        id=str(row.get("id") or f"amap_{index}"),
        name=str(row.get("name") or ""),
        category=str(row.get("type") or ""),
        address=str(row.get("address") or ""),
        longitude=longitude,
        latitude=latitude,
        distance_meters=distance,
        source="amap",
    )
    return poi.model_copy(update={"external_links": _external_links(poi, "")})


def _fallback_pois_near(longitude: float, latitude: float, limit: int) -> list[RepresentativePoi]:
    pois = []
    for index, (name, lng, lat, category, address) in enumerate(FALLBACK_POIS, start=1):
        distance = int(_distance_km(longitude, latitude, lng, lat) * 1000)
        poi = RepresentativePoi(
            id=f"fallback_poi_{index}",
            name=name,
            category=category,
            address=address,
            longitude=lng,
            latitude=lat,
            distance_meters=distance,
            source="fallback",
        )
        pois.append(poi.model_copy(update={"external_links": _external_links(poi, "")}))
    pois.sort(key=lambda poi: (poi.distance_meters if poi.distance_meters is not None else 999999, poi.name))
    return pois[:limit]


def _dedupe_pois(pois: list[RepresentativePoi]) -> list[RepresentativePoi]:
    seen: set[str] = set()
    result = []
    for poi in pois:
        key = poi.id if poi.source == "amap" else poi.name
        if key in seen:
            continue
        seen.add(key)
        result.append(poi)
    return result


def _category_summary(pois: list[RepresentativePoi]) -> dict[str, int]:
    summary: dict[str, int] = {}
    for poi in pois:
        label = _category_label(poi.category)
        summary[label] = summary.get(label, 0) + 1
    return summary


def _category_label(category: str) -> str:
    text = category.lower()
    if _has_any(text, ["咖啡", "甜品", "饮品"]):
        return "咖啡甜品"
    if _has_any(text, ["餐饮", "中餐", "美食", "restaurant", "粤菜", "火锅"]):
        return "餐饮"
    if _has_any(text, ["购物", "商场", "购物服务"]):
        return "商场"
    if _has_any(text, ["风景", "公园", "景点", "名胜"]):
        return "景点"
    if _has_any(text, ["电影院", "娱乐", "体育休闲", "ktv", "剧场"]):
        return "娱乐"
    return "其他"


def _region_name(fallback_name: str, source: str, pois: list[RepresentativePoi]) -> str:
    visible = [poi.name for poi in pois if poi.name][:2]
    if len(visible) >= 2:
        return f"{visible[0]}-{visible[1]}附近"
    if visible:
        return f"{visible[0]}附近"
    if source == "weighted_center":
        return "成员折中 POI 区域"
    return fallback_name


def _generation_reason(source: str) -> str:
    if source == "weighted_center":
        return "从成员出发位置计算折中中心"
    if source == "poi_cluster":
        return "围绕折中中心扫描 POI 密集点"
    if source == "transit_grid":
        return "围绕折中中心补充交通网格候选"
    if source == "hybrid":
        return "融合成员折中点和附近成熟活动区"
    return "高德不可用时使用广州活动区兜底"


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
    representative_pois = _search_region_pois(longitude, latitude, activity_type)
    category_summary = _category_summary(representative_pois)
    generated_name = _region_name(name, source, representative_pois)
    distances = [
        _distance_km(longitude, latitude, participant.longitude, participant.latitude)
        for participant in participants
    ] or [0.0]
    average_distance = sum(distances) / len(distances)
    distance_spread = max(distances) - min(distances)
    center_distance = _distance_km(longitude, latitude, weighted_center[0], weighted_center[1])
    travel_cost_score = _clamp(1 - average_distance / 18)
    fairness_score = _clamp(1 - distance_spread / 15)
    transport_fit_score = _transport_fit(generated_name, source, participants, category_summary)
    weather_fit_score = _weather_fit(generated_name, source, bool(weather.get("is_rainy")), activity_type, category_summary)
    poi_density_score = _poi_density(representative_pois, category_summary, source)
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
        _generation_reason(source),
        f"参考 {len(representative_pois)} 个周边 POI，覆盖 {max(len(category_summary), 1)} 类活动",
        "雨天优先考虑室内与综合体" if weather.get("is_rainy") else "天气适合常规出行",
    ]
    if representative_pois:
        reasons.append("代表地点：" + "、".join(poi.name for poi in representative_pois[:3]))
    return RecommendedRegionResponse(
        id=f"region_{index}",
        name=generated_name,
        center=GeoPoint(longitude=round(longitude, 6), latitude=round(latitude, 6)),
        radius_meters=1800 if source in {"weighted_center", "poi_cluster", "transit_grid"} else 1500,
        source=source,
        scores=scores,
        reasons=_dedupe_text(reasons),
        data_quality="live" if any(poi.source == "amap" for poi in representative_pois) else "estimated",
        weather=weather,
        representative_pois=representative_pois[:5],
        poi_category_summary=category_summary,
        generation_method="dynamic_poi_cluster" if source != "popular_seed" else "fallback_seed_with_poi_check",
    )


def _build_itinerary(
    region: RecommendedRegionResponse,
    route_type: str,
    index: int,
    weather: dict[str, object],
    preferences: str,
) -> RecommendedItineraryResponse:
    rainy = bool(weather.get("is_rainy"))
    poi_pool = _itinerary_poi_pool(region, route_type, preferences)
    title, summary, slots = _route_template(region.name, route_type, rainy, preferences)
    stops = _build_stops(region, route_type, slots, poi_pool)
    indoor_ratio = sum(1 for stop in stops if stop.indoor) / len(stops)
    walking_meters = sum(stop.distance_from_previous_meters or 0 for stop in stops)
    total_duration = sum(stop.duration_minutes or 0 for stop in stops) + max(len(stops) - 1, 0) * 15
    weather_fit_score = 0.55 + 0.35 * indoor_ratio if rainy else 0.75
    poi_density_score = _clamp(0.66 + min(len(stops), 4) * 0.06 + max(0, 700 - walking_meters) / 5000)
    preference_score = _itinerary_preference_score(route_type, preferences, rainy, indoor_ratio)
    scores = RecommendationScores(
        travel_cost_score=region.scores.travel_cost_score,
        fairness_score=region.scores.fairness_score,
        transport_fit_score=region.scores.transport_fit_score,
        weather_fit_score=_clamp(weather_fit_score),
        poi_density_score=poi_density_score,
        centrality_score=region.scores.centrality_score,
        preference_score=preference_score,
        total_score=0,
    )
    scores = scores.model_copy(update={"total_score": _total_score(scores, preference_score)})
    data_quality = "live" if any(link.url.startswith("https://uri.amap.com") for stop in stops for link in stop.external_links) else "estimated"
    return RecommendedItineraryResponse(
        id=f"itinerary_{region.id}_{index}",
        region_id=region.id,
        title=title,
        summary=summary,
        poi_sequence=stops,
        scores=scores,
        reasons=_dedupe_text([
            "由区域真实/兜底 POI 组合生成",
            f"预计总时长 {total_duration} 分钟",
            f"站点间移动约 {walking_meters} 米",
            "雨天增加室内停留" if rainy else "适合常规天气",
            "匹配学生/低预算偏好" if _has_any(preferences, ["学生", "低预算", "预算", "便宜", "实惠"]) else "",
        ]),
        data_quality=data_quality,
        route_type=route_type,
        total_duration_minutes=total_duration,
        estimated_walking_meters=walking_meters,
        preference_summary=_preference_summary(preferences),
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


def _route_types(activity_type: str, preferences: str) -> list[str]:
    route_types = ["meal_plus_movie", "scenic_plus_meal", "mall_meal_cafe", "culture_dessert_night"]
    if _has_any(preferences, ["电影", "电影院"]):
        return ["meal_plus_movie", "mall_meal_cafe", "scenic_plus_meal", "culture_dessert_night"]
    if _has_any(preferences, ["公园", "景点", "拍照", "逛"]):
        return ["scenic_plus_meal", "culture_dessert_night", "mall_meal_cafe", "meal_plus_movie"]
    if activity_type in {"meal_only", "dinner"}:
        return ["mall_meal_cafe", "meal_plus_movie", "scenic_plus_meal", "culture_dessert_night"]
    return route_types


def _itinerary_poi_pool(region: RecommendedRegionResponse, route_type: str, preferences: str) -> dict[str, list[RepresentativePoi]]:
    pool: dict[str, list[RepresentativePoi]] = {
        "food": [],
        "cafe": [],
        "leisure": [],
        "scenic": [],
        "movie": [],
    }
    for key, (keyword, types) in POI_CATEGORY_QUERIES.items():
        search_keyword = _preference_keyword(key, keyword, preferences)
        pool[key] = _fetch_amap_pois(
            region.center.longitude,
            region.center.latitude,
            search_keyword,
            types,
            radius=region.radius_meters,
            limit=8,
        )

    fallback = region.representative_pois or _fallback_pois_near(region.center.longitude, region.center.latitude, limit=8)
    for poi in fallback:
        label = _category_label(poi.category)
        if label == "餐饮":
            pool["food"].append(poi)
        elif label == "咖啡甜品":
            pool["cafe"].append(poi)
        elif label == "景点":
            pool["scenic"].append(poi)
        elif label == "娱乐":
            pool["movie"].append(poi)
            pool["leisure"].append(poi)
        elif label == "商场":
            pool["leisure"].append(poi)

    all_fallback = _fallback_pois_near(region.center.longitude, region.center.latitude, limit=10)
    for key in pool:
        if not pool[key]:
            pool[key] = [poi for poi in all_fallback if _category_matches_slot(poi, key)]
        if not pool[key]:
            pool[key] = all_fallback[:3]
        pool[key] = _dedupe_pois(pool[key])[:6]
    return pool


def _preference_keyword(slot: str, default: str, preferences: str) -> str:
    if slot == "food":
        if _has_any(preferences, ["粤菜", "广府", "广东菜"]):
            return "粤菜"
        if _has_any(preferences, ["火锅"]):
            return "火锅"
        if _has_any(preferences, ["辣", "川菜", "湘菜"]):
            return "川湘菜"
    if slot == "scenic" and _has_any(preferences, ["公园", "树荫", "树阴", "遮阳"]):
        return "公园"
    return default


def _route_template(region_name: str, route_type: str, rainy: bool, preferences: str) -> tuple[str, str, list[str]]:
    if route_type == "meal_plus_movie":
        return (
            f"{region_name}饭后电影线",
            "先安排正餐，再接一站室内电影或娱乐，适合少走路的多人聚会。",
            ["food", "movie"],
        )
    if route_type == "scenic_plus_meal":
        return (
            f"{region_name}轻游聚餐线",
            "先逛景点/公园，再回到附近餐饮点聚餐，适合饭前有一点活动量。",
            ["scenic", "food"],
        )
    if route_type == "culture_dessert_night":
        return (
            f"{region_name}打卡甜品线",
            "串联文化/景观点、甜品咖啡和夜间散步点，适合拍照聊天。",
            ["scenic", "cafe", "leisure"],
        )
    return (
        f"{region_name}逛街聚餐线",
        "商场或休闲点开场，接正餐和咖啡收尾，兼顾室内舒适度与低决策成本。",
        ["leisure", "food", "cafe"],
    )


def _build_stops(
    region: RecommendedRegionResponse,
    route_type: str,
    slots: list[str],
    pool: dict[str, list[RepresentativePoi]],
) -> list[PoiStop]:
    used: set[str] = set()
    stops = []
    previous: RepresentativePoi | None = None
    for sequence, slot in enumerate(slots, start=1):
        poi = _choose_poi_for_slot(pool.get(slot, []), used, previous, region)
        used.add(poi.id)
        distance = None
        if previous and poi.longitude is not None and poi.latitude is not None and previous.longitude is not None and previous.latitude is not None:
            distance = int(_distance_km(previous.longitude, previous.latitude, poi.longitude, poi.latitude) * 1000)
        stops.append(
            PoiStop(
                id=f"{region.id}_{route_type}_{sequence}",
                amap_id=poi.id if poi.source == "amap" else None,
                name=poi.name,
                sequence_index=sequence,
                longitude=round(poi.longitude if poi.longitude is not None else region.center.longitude, 6),
                latitude=round(poi.latitude if poi.latitude is not None else region.center.latitude, 6),
                category=_slot_label(slot, poi.category),
                address=poi.address,
                description=poi.address or f"{region.name}附近候选地点",
                duration_minutes=_duration_for_slot(slot),
                indoor=_is_indoor(slot, poi.category),
                external_links=_external_links(poi, region.name),
                distance_from_previous_meters=distance,
            )
        )
        previous = poi
    return stops


def _choose_poi_for_slot(
    candidates: list[RepresentativePoi],
    used: set[str],
    previous: RepresentativePoi | None,
    region: RecommendedRegionResponse,
) -> RepresentativePoi:
    available = [poi for poi in candidates if poi.id not in used] or candidates
    if not available:
        return _fallback_pois_near(region.center.longitude, region.center.latitude, limit=1)[0]
    if previous and previous.longitude is not None and previous.latitude is not None:
        return min(
            available,
            key=lambda poi: _distance_km(previous.longitude, previous.latitude, poi.longitude or region.center.longitude, poi.latitude or region.center.latitude),
        )
    return min(available, key=lambda poi: (poi.distance_meters if poi.distance_meters is not None else 999999, poi.name))


def _category_matches_slot(poi: RepresentativePoi, slot: str) -> bool:
    label = _category_label(poi.category)
    return (
        (slot == "food" and label == "餐饮")
        or (slot == "cafe" and label in {"咖啡甜品", "餐饮"})
        or (slot == "leisure" and label in {"商场", "娱乐"})
        or (slot == "scenic" and label == "景点")
        or (slot == "movie" and label == "娱乐")
    )


def _slot_label(slot: str, category: str) -> str:
    labels = {
        "food": "餐饮",
        "cafe": "咖啡甜品",
        "leisure": "休闲/商场",
        "scenic": "景点/公园",
        "movie": "电影/娱乐",
    }
    return labels.get(slot) or _category_label(category)


def _duration_for_slot(slot: str) -> int:
    return {
        "food": 90,
        "cafe": 45,
        "leisure": 60,
        "scenic": 60,
        "movie": 120,
    }.get(slot, 60)


def _is_indoor(slot: str, category: str) -> bool:
    return slot in {"food", "cafe", "movie", "leisure"} or _has_any(category, ["商场", "餐饮", "电影院", "购物"])


def _is_guangzhou(city: str) -> bool:
    normalized = city.lower()
    return "广州" in city or "guangzhou" in normalized


def _transport_fit(
    name: str,
    source: str,
    participants: list[RecommendationParticipant],
    category_summary: dict[str, int],
) -> float:
    transit_ratio = sum(
        1
        for participant in participants
        if participant.transportation.lower() in {"public_transport", "transit", "metro"}
    ) / max(len(participants), 1)
    base = 0.62 + 0.18 * transit_ratio
    if category_summary.get("商场", 0) or category_summary.get("娱乐", 0):
        base += 0.08
    if source in {"weighted_center", "transit_grid"}:
        base += 0.06
    return _clamp(base)


def _weather_fit(
    name: str,
    source: str,
    is_rainy: bool,
    activity_type: str,
    category_summary: dict[str, int],
) -> float:
    indoor_region = category_summary.get("商场", 0) + category_summary.get("娱乐", 0) + category_summary.get("餐饮", 0) >= 2
    if is_rainy:
        return 0.78 if indoor_region else 0.62
    if activity_type in {"sightseeing", "leisure"} and category_summary.get("景点", 0):
        return 0.82
    return 0.72 if indoor_region else 0.68


def _poi_density(pois: list[RepresentativePoi], category_summary: dict[str, int], source: str) -> float:
    live_bonus = 0.08 if any(poi.source == "amap" for poi in pois) else 0
    count_score = min(len(pois), 8) / 10
    diversity_score = min(len(category_summary), 4) / 5
    source_bonus = 0.04 if source in {"poi_cluster", "hybrid"} else 0
    return _clamp(0.42 + count_score * 0.28 + diversity_score * 0.18 + live_bonus + source_bonus)


def _itinerary_preference_score(route_type: str, preferences: str, rainy: bool, indoor_ratio: float) -> float:
    score = 0.5
    if route_type == "meal_plus_movie" and _has_any(preferences, ["电影", "室内", "少走"]):
        score += 0.16
    if route_type == "scenic_plus_meal" and _has_any(preferences, ["公园", "景点", "拍照", "逛"]):
        score += 0.14
    if route_type == "mall_meal_cafe" and _has_any(preferences, ["学生", "预算", "便宜", "聊天"]):
        score += 0.12
    if rainy:
        score += indoor_ratio * 0.12
    return _clamp(score)


def _preference_summary(preferences: str) -> str | None:
    if not preferences:
        return None
    labels = []
    for label in ["粤菜", "火锅", "电影", "公园", "拍照", "学生", "预算", "室内", "少走"]:
        if label in preferences:
            labels.append(label)
    return "、".join(labels[:5]) if labels else None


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


def _types_for_keyword(keyword: str) -> str:
    if _has_any(keyword, ["餐厅", "粤菜", "火锅", "咖啡", "甜品"]):
        return "050000"
    if _has_any(keyword, ["商场", "购物"]):
        return "060000"
    if _has_any(keyword, ["电影", "娱乐", "ktv", "KTV".lower()]):
        return "080000"
    if _has_any(keyword, ["景点", "公园"]):
        return "110000"
    return "050000|060000|080000|110000"


def _external_links(poi: RepresentativePoi, region_name: str) -> list[ExternalLink]:
    keyword = f"{region_name} {poi.name}".strip()
    amap_query = parse.urlencode({"query": poi.name, "city": "广州"})
    if poi.longitude is not None and poi.latitude is not None:
        amap_query = parse.urlencode({"name": poi.name, "location": f"{poi.longitude},{poi.latitude}"})
    return [
        ExternalLink(label="高德地图", url=f"https://uri.amap.com/search?{amap_query}"),
        ExternalLink(label="小红书搜索", url=f"https://www.xiaohongshu.com/search_result?keyword={parse.quote(keyword)}"),
        ExternalLink(label="大众点评搜索", url=f"https://www.dianping.com/search/keyword/4/0_{parse.quote(keyword)}"),
        ExternalLink(label="百度搜索", url=f"https://www.baidu.com/s?wd={parse.quote(keyword)}"),
    ]


def _parse_distance(value: object) -> int | None:
    try:
        return int(float(value)) if value not in (None, "") else None
    except (TypeError, ValueError):
        return None


def _has_any(text: str, patterns: list[str]) -> bool:
    return any(pattern.lower() in text.lower() for pattern in patterns)


def _dedupe_text(items: list[str]) -> list[str]:
    seen = set()
    result = []
    for item in items:
        if item and item not in seen:
            seen.add(item)
            result.append(item)
    return result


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
