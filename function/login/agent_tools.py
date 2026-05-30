"""Deterministic tools used by the lightweight travel decision agent."""
from __future__ import annotations

import json
import os
from typing import Any
from urllib import error, parse, request

from .agent_models import (
    AgentExternalLink,
    AgentPoi,
    AgentPreferences,
    AgentRecommendation,
    AgentTraceStep,
    AgentToolRoute,
)
from .location_recommendation_models import (
    LocationRecommendationBundleResponse,
    RecommendationParticipant,
    RecommendedRegionResponse,
)


AMAP_BASE_URL_DEFAULT = "https://restapi.amap.com/v3"


def parse_preferences(message: str) -> AgentPreferences:
    """Parse user intent with transparent keyword rules."""
    text = message.lower()
    keywords: list[str] = []

    activity_type = None
    if _contains_any(text, ["吃", "餐厅", "饭", "菜", "粤菜", "火锅", "咖啡", "甜品", "寿司"]):
        activity_type = "food"
        keywords.append("餐饮")
    elif _contains_any(text, ["公园", "绿地", "树阴", "树荫", "散步"]):
        activity_type = "outdoor_leisure"
        keywords.append("公园")
    elif _contains_any(text, ["ktv", "KTV".lower(), "唱歌", "密室", "桌游", "剧本杀", "电影", "电影院", "酒吧", "livehouse"]):
        activity_type = "entertainment"
        keywords.append("娱乐")
    elif _contains_any(text, ["景点", "拍照", "打卡", "逛", "展", "博物馆"]):
        activity_type = "sightseeing"
        keywords.append("游玩")
    elif _contains_any(text, ["休闲", "聊天", "约会", "放松"]):
        activity_type = "leisure"
        keywords.append("休闲")

    cuisine = None
    specific_place_or_brand = None
    for brand in ["寿司郎", "海底捞", "喜茶", "陶陶居", "点都德"]:
        if brand in message:
            specific_place_or_brand = brand
            keywords.append(brand)
            if brand == "寿司郎":
                cuisine = "日料"
                activity_type = "food"
            break

    cuisine_patterns = [
        ("粤菜", ["粤菜", "广府", "广东菜"]),
        ("川湘菜", ["川菜", "湘菜", "辣"]),
        ("火锅", ["火锅"]),
        ("咖啡甜品", ["咖啡", "甜品", "下午茶"]),
        ("日料", ["日料", "寿司", "日本菜"]),
        ("西餐", ["西餐", "披萨", "牛排"]),
    ]
    for label, patterns in cuisine_patterns:
        if _contains_any(text, patterns):
            cuisine = label
            keywords.append(label)
            activity_type = "food"
            break

    budget = None
    if _contains_any(text, ["预算不要太高", "便宜", "实惠", "性价比", "不贵", "别太贵", "不要太贵", "学生"]):
        budget = "low"
        keywords.append("低预算")
    elif _contains_any(text, ["预算高", "贵一点", "精致", "高级"]):
        budget = "high"
        keywords.append("高预算")

    transport_priority = None
    if _contains_any(text, ["地铁", "交通方便", "公交", "公共交通", "少走路"]):
        transport_priority = "transit"
        keywords.append("交通便利")
    elif _contains_any(text, ["停车", "开车", "打车"]):
        transport_priority = "driving"
        keywords.append("驾车便利")

    crowd_type = None
    if _contains_any(text, ["大学生", "学生", "同学"]):
        crowd_type = "students"
        keywords.append("学生")
    elif _contains_any(text, ["情侣", "约会"]):
        crowd_type = "couple"
        keywords.append("约会")
    elif _contains_any(text, ["朋友", "小组", "多人"]):
        crowd_type = "friends"
        keywords.append("多人")

    atmosphere = None
    if _contains_any(text, ["拍照", "出片", "打卡", "好看"]):
        atmosphere = "photo_spot"
        keywords.append("适合拍照")
    elif _contains_any(text, ["安静", "聊天", "不吵"]):
        atmosphere = "quiet"
        keywords.append("安静")
    elif _contains_any(text, ["热闹", "商圈", "氛围"]):
        atmosphere = "lively"
        keywords.append("热闹")

    weather_constraint = None
    if _contains_any(text, ["下雨", "雨天", "暴雨"]):
        weather_constraint = "rainy"
        keywords.append("雨天")
    elif _contains_any(text, ["太热", "热天", "避暑"]):
        weather_constraint = "hot"
        keywords.append("避暑")
    elif _contains_any(text, ["树阴", "树荫", "遮阳", "不晒", "太晒", "晒"]):
        weather_constraint = "avoid_sun"
        keywords.append("遮阳")

    poi_category = None
    if _contains_any(text, ["公园", "绿地"]):
        poi_category = "公园"
    elif _contains_any(text, ["ktv", "唱歌"]):
        poi_category = "KTV"
    elif _contains_any(text, ["密室"]):
        poi_category = "密室"
    elif _contains_any(text, ["桌游"]):
        poi_category = "桌游"
    elif _contains_any(text, ["剧本杀"]):
        poi_category = "剧本杀"
    elif _contains_any(text, ["电影", "电影院"]):
        poi_category = "电影院"
    elif _contains_any(text, ["酒吧", "livehouse"]):
        poi_category = "酒吧"
    elif _contains_any(text, ["商场", "购物中心"]):
        poi_category = "购物中心"

    return AgentPreferences(
        activity_type=activity_type,
        cuisine=cuisine,
        specific_place_or_brand=specific_place_or_brand,
        poi_category=poi_category,
        budget=budget,
        transport_priority=transport_priority,
        crowd_type=crowd_type,
        atmosphere=atmosphere,
        weather_constraint=weather_constraint,
        must_match_brand=bool(specific_place_or_brand),
        search_keywords=_fallback_search_keywords(specific_place_or_brand, poi_category, cuisine, activity_type),
        keywords=_dedupe(keywords),
    )


def build_plan_context_trace(
    bundle: LocationRecommendationBundleResponse,
    selected_region: RecommendedRegionResponse,
) -> AgentTraceStep:
    return AgentTraceStep(
        step="读取已确认区域",
        detail=f"使用 {selected_region.name}，半径 {selected_region.radius_meters}m，成员地点 {len(bundle.participants)} 个。",
        tool="plan_context_tool",
    )


def choose_tool_route(preferences: AgentPreferences) -> tuple[AgentToolRoute, AgentTraceStep]:
    """Pick the search route before calling external tools."""
    if preferences.specific_place_or_brand:
        return "brand_search", AgentTraceStep(
            step="选择工具路由",
            detail=f"识别到明确品牌/地点，优先搜索 {preferences.specific_place_or_brand}。",
            tool="tool_router",
        )
    if preferences.poi_category or preferences.search_keywords:
        keyword = preferences.poi_category or preferences.search_keywords[0]
        return "category_search", AgentTraceStep(
            step="选择工具路由",
            detail=f"识别到泛类别/关键词，使用 {keyword} 做附近 POI 检索。",
            tool="tool_router",
        )
    if preferences.activity_type:
        return "context_search", AgentTraceStep(
            step="选择工具路由",
            detail=f"未识别具体类别，按 {preferences.activity_type} 场景做上下文检索。",
            tool="tool_router",
        )
    return "fallback_search", AgentTraceStep(
        step="选择工具路由",
        detail="需求缺少可检索类别，优先进入澄清或兜底搜索。",
        status="warning",
        tool="tool_router",
    )


def search_amap_pois(
    region: RecommendedRegionResponse,
    preferences: AgentPreferences,
    transport: Any | None = None,
) -> tuple[list[AgentPoi], AgentTraceStep]:
    """Call Amap place/around. Falls back to an empty list on any failure."""
    api_key = os.getenv("AMAP_KEY", "").strip()
    if not api_key:
        return [], AgentTraceStep(step="调用高德 POI", detail="未配置 AMAP_KEY，进入规则兜底。", status="fallback")

    base_url = os.getenv("AMAP_BASE_URL", AMAP_BASE_URL_DEFAULT).rstrip("/")
    keyword = _amap_keyword(preferences)
    params = {
        "key": api_key,
        "location": f"{region.center.longitude},{region.center.latitude}",
        "radius": str(min(max(region.radius_meters, 800), 5000)),
        "keywords": keyword,
        "types": _amap_types(preferences),
        "offset": "12",
        "page": "1",
        "extensions": "base",
        "output": "json",
    }
    url = f"{base_url}/place/around?{parse.urlencode(params)}"
    try:
        raw_text = transport(url) if transport else _get_text(url)
        data = json.loads(raw_text)
        if data.get("status") != "1":
            raise ValueError(str(data.get("info") or "amap status failed"))
        pois = [_poi_from_amap(row, index) for index, row in enumerate(data.get("pois") or [], start=1)]
        pois = [poi for poi in pois if poi.name]
        if not pois:
            return [], AgentTraceStep(step="调用高德 POI", detail="高德返回为空，进入搜索链接兜底。", status="fallback", tool="amap_poi_tool")
        return pois[:8], AgentTraceStep(step="调用高德 POI", detail=f"关键词 {keyword}，获得 {len(pois[:8])} 个候选地点。", tool="amap_poi_tool")
    except (OSError, TimeoutError, ValueError, TypeError, KeyError, json.JSONDecodeError, error.URLError):
        return [], AgentTraceStep(step="调用高德 POI", detail="高德 API 请求失败，进入规则兜底。", status="fallback", tool="amap_poi_tool")


def score_pois(
    pois: list[AgentPoi],
    preferences: AgentPreferences,
    participants: list[RecommendationParticipant],
    region: RecommendedRegionResponse,
) -> tuple[list[AgentRecommendation], AgentTraceStep]:
    recommendations = []
    for poi in pois:
        score = 0.52
        reasons = [f"位于已确认区域 {region.name} 附近"]
        text = f"{poi.name} {poi.address} {poi.category}".lower()

        if preferences.specific_place_or_brand:
            if preferences.specific_place_or_brand.lower() in text:
                score += 0.26
                reasons.append(f"匹配明确品牌/地点：{preferences.specific_place_or_brand}")
            elif preferences.must_match_brand:
                score -= 0.22
                reasons.append(f"未直接命中 {preferences.specific_place_or_brand}，建议通过外部链接继续核验")

        if preferences.poi_category and preferences.poi_category in text:
            score += 0.14
            reasons.append(f"匹配{preferences.poi_category}类别")
        elif preferences.cuisine and preferences.cuisine in text:
            score += 0.16
            reasons.append(f"匹配{preferences.cuisine}偏好")
        elif preferences.activity_type == "food" and _contains_any(text, ["餐饮", "美食", "restaurant", "菜"]):
            score += 0.10
            reasons.append("匹配餐饮需求")
        elif preferences.activity_type == "sightseeing" and _contains_any(text, ["景点", "风景", "博物馆", "文化"]):
            score += 0.10
            reasons.append("匹配游玩拍照需求")
        elif preferences.activity_type == "outdoor_leisure" and _contains_any(text, ["公园", "绿地", "风景", "景区"]):
            score += 0.12
            reasons.append("匹配公园/户外休闲需求")

        if preferences.budget == "low":
            score += 0.08
            reasons.append("按低预算偏好优先展示大众型候选")
        if preferences.transport_priority == "transit":
            score += 0.08
            reasons.append("优先考虑区域内交通便利性")
        if preferences.atmosphere == "photo_spot":
            score += 0.06
            reasons.append("适合继续核验拍照打卡信息")
        if preferences.weather_constraint == "rainy":
            score += 0.06
            reasons.append("雨天优先考虑室内或商圈候选")
        if preferences.weather_constraint == "avoid_sun" or preferences.atmosphere == "shaded":
            score += 0.06
            reasons.append("已识别遮阳/树荫偏好，建议点开外部链接核验现场照片")
        if poi.distance_meters is not None:
            score += max(0, 0.1 - poi.distance_meters / 30000)
            reasons.append(f"距离区域中心约 {poi.distance_meters}m")

        if participants:
            reasons.append(f"已结合 {len(participants)} 位成员出发地形成的区域")

        score = min(round(score, 3), 0.98)
        recommendations.append(
            AgentRecommendation(
                poi=poi,
                score=score,
                reasons=_dedupe(reasons),
                external_links=build_search_links(poi, region, preferences),
            )
        )
    recommendations.sort(key=lambda item: (-item.score, item.poi.name))
    return recommendations[:5], AgentTraceStep(
        step="计算推荐排序",
        detail=f"综合偏好、距离、区域上下文排序 {len(recommendations[:5])} 个地点。",
        tool="scoring_tool",
    )


def build_fallback_recommendations(
    region: RecommendedRegionResponse,
    preferences: AgentPreferences,
) -> tuple[list[AgentRecommendation], AgentTraceStep]:
    keyword = _search_keyword(preferences)
    templates = [
        ("区域餐饮搜索", "餐饮/美食", "适合先用高德和大众点评交叉核验评分与营业状态"),
        ("室内休闲搜索", "休闲娱乐", "适合雨天或想少走路时继续筛选"),
        ("周边景点搜索", "风景名胜", "适合拍照、打卡或饭后散步"),
    ]
    if preferences.specific_place_or_brand:
        templates = [
            (f"{preferences.specific_place_or_brand}搜索", "品牌/地点搜索", "优先核验用户明确点名的品牌或地点"),
            ("同类候选搜索", preferences.cuisine or "同类地点", "如果品牌附近无门店，再考虑同类候选"),
            ("外部评价搜索", "搜索核验", "通过外部链接核验营业状态、排队和最新评价"),
        ]
    elif preferences.poi_category == "公园" or preferences.activity_type == "outdoor_leisure":
        templates = [
            ("附近公园搜索", "公园/绿地", "优先筛选附近公园和绿地"),
            ("树荫绿道搜索", "步道/绿地", "树荫属于现场环境，建议通过照片和评价继续核验"),
            ("户外休闲搜索", "户外休闲", "适合散步、聊天或低强度活动"),
        ]
    elif preferences.activity_type == "entertainment":
        label = preferences.poi_category or "娱乐"
        templates = [
            (f"附近{label}搜索", label, "优先按用户指定娱乐类别检索"),
            ("同类娱乐搜索", "休闲娱乐", "如果附近候选较少，再放宽到同类娱乐地点"),
            ("外部评价搜索", "搜索核验", "通过外部链接核验价格、营业时间和排队情况"),
        ]
    if preferences.activity_type == "sightseeing":
        templates = [templates[2], templates[1], templates[0]]
    elif preferences.weather_constraint == "rainy":
        templates = [templates[1], templates[0], templates[2]]

    recommendations = []
    for index, (name, category, reason) in enumerate(templates, start=1):
        poi = AgentPoi(
            id=f"fallback_{index}",
            name=f"{region.name}{name}",
            address=f"{region.name} 附近",
            longitude=region.center.longitude,
            latitude=region.center.latitude,
            category=category,
            source="fallback",
        )
        recommendations.append(
            AgentRecommendation(
                poi=poi,
                score=round(0.72 - index * 0.04, 3),
                reasons=[
                    f"高德 POI 不可用时基于已确认区域 {region.name} 生成",
                    reason,
                    f"建议搜索关键词：{region.name} {keyword}",
                ],
                external_links=build_search_links(poi, region, preferences),
            )
        )
    return recommendations, AgentTraceStep(
        step="执行兜底工具",
        detail="返回规则推荐和合规外部搜索跳转链接。",
        status="fallback",
        tool="fallback_tool",
    )


def build_search_links(
    poi: AgentPoi,
    region: RecommendedRegionResponse,
    preferences: AgentPreferences,
) -> list[AgentExternalLink]:
    keyword = f"{poi.name} {_search_keyword(preferences)}".strip()
    region_keyword = f"{region.name} {_search_keyword(preferences)}".strip()
    amap_query = parse.urlencode({"query": poi.name, "city": "广州"})
    if poi.longitude is not None and poi.latitude is not None:
        amap_query = parse.urlencode({"name": poi.name, "location": f"{poi.longitude},{poi.latitude}"})

    return [
        AgentExternalLink(label="高德地图", url=f"https://uri.amap.com/search?{amap_query}"),
        AgentExternalLink(label="小红书搜索", url=f"https://www.xiaohongshu.com/search_result?keyword={parse.quote(keyword)}"),
        AgentExternalLink(label="大众点评搜索", url=f"https://www.dianping.com/search/keyword/4/0_{parse.quote(keyword)}"),
        AgentExternalLink(label="百度搜索", url=f"https://www.baidu.com/s?wd={parse.quote(region_keyword)}"),
    ]


def needs_clarification(preferences: AgentPreferences, message: str) -> str | None:
    if len(message.strip()) <= 4 or not any([
        preferences.activity_type,
        preferences.cuisine,
        preferences.specific_place_or_brand,
        preferences.poi_category,
        preferences.atmosphere,
        preferences.weather_constraint,
    ]):
        return "这次更想优先找餐厅、景点拍照，还是室内休闲？"
    return None


def _poi_from_amap(row: dict[str, Any], index: int) -> AgentPoi:
    longitude = None
    latitude = None
    location = row.get("location")
    if isinstance(location, str) and "," in location:
        raw_lng, raw_lat = location.split(",", 1)
        try:
            longitude = float(raw_lng)
            latitude = float(raw_lat)
        except ValueError:
            longitude = None
            latitude = None
    raw_distance = row.get("distance")
    try:
        distance = int(float(raw_distance)) if raw_distance not in (None, "") else None
    except (TypeError, ValueError):
        distance = None
    return AgentPoi(
        id=str(row.get("id") or f"amap_{index}"),
        name=str(row.get("name") or ""),
        address=str(row.get("address") or ""),
        longitude=longitude,
        latitude=latitude,
        category=str(row.get("type") or ""),
        distance_meters=distance,
        source="amap",
    )


def _amap_keyword(preferences: AgentPreferences) -> str:
    if preferences.search_keywords:
        return preferences.search_keywords[0]
    if preferences.specific_place_or_brand:
        return preferences.specific_place_or_brand
    if preferences.poi_category:
        return preferences.poi_category
    if preferences.cuisine:
        return preferences.cuisine
    if preferences.activity_type == "outdoor_leisure":
        return "公园"
    if preferences.activity_type == "sightseeing":
        return "景点"
    if preferences.activity_type == "leisure":
        return "休闲"
    return "餐厅"


def _amap_types(preferences: AgentPreferences) -> str:
    if preferences.poi_category == "公园" or preferences.activity_type == "outdoor_leisure":
        return "110000"
    if preferences.activity_type == "entertainment" or preferences.poi_category in {"KTV", "密室", "桌游", "剧本杀", "电影院", "酒吧"}:
        return "080000"
    if preferences.activity_type == "sightseeing" or preferences.atmosphere == "photo_spot":
        return "110000"
    if preferences.activity_type == "leisure" or preferences.weather_constraint == "rainy":
        return "050000|060000|080000|110000"
    return "050000"


def _search_keyword(preferences: AgentPreferences) -> str:
    parts = preferences.search_keywords or preferences.keywords or []
    if not parts:
        parts = [_amap_keyword(preferences)]
    return " ".join(parts[:4])


def _fallback_search_keywords(
    brand: str | None,
    poi_category: str | None,
    cuisine: str | None,
    activity_type: str | None,
) -> list[str]:
    if brand:
        return [brand]
    if poi_category:
        return [poi_category]
    if cuisine:
        return [cuisine]
    if activity_type == "outdoor_leisure":
        return ["公园", "绿地"]
    if activity_type == "sightseeing":
        return ["景点"]
    if activity_type == "leisure":
        return ["休闲"]
    if activity_type == "entertainment":
        return ["娱乐"]
    return []


def _get_text(url: str) -> str:
    with request.urlopen(url, timeout=5) as response:
        return response.read().decode("utf-8")


def _contains_any(text: str, patterns: list[str]) -> bool:
    return any(pattern.lower() in text for pattern in patterns)


def _dedupe(items: list[str]) -> list[str]:
    seen = set()
    result = []
    for item in items:
        if item and item not in seen:
            seen.add(item)
            result.append(item)
    return result
