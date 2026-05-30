import requests
try:
    from .config import AMAP_KEY, AMAP_BASE_URL
except ImportError:
    from config import AMAP_KEY, AMAP_BASE_URL

# --------------------------
# 1. 地址 → 经纬度（不变）
# --------------------------
def address_to_lnglat(address: str, city="广州"):
    try:
        url = f"{AMAP_BASE_URL}/geocode/geo"
        params = {
            "key": AMAP_KEY,
            "address": address,
            "city": city,
            "output": "json",
        }
        res = requests.get(url, params=params, timeout=5)
        res.raise_for_status()
        data = res.json()

        if data.get("status") == "1" and data.get("geocodes"):
            location = data["geocodes"][0].get("location")
            if location:
                lng, lat = location.split(",")
                return {"lng": float(lng), "lat": float(lat)}
    except Exception:
        pass
    return {"lng": 113.3245, "lat": 23.1291}

# --------------------------
# 2. 距离+耗时（不变）
# --------------------------

def _estimate_bicycle_by_walking(orig_lng, orig_lat, dest_lng, dest_lat):
    """骑行服务不可用时，使用步行路线距离 + 自行车速度估算。"""
    url = f"{AMAP_BASE_URL}/direction/walking"
    params = {
        "key": AMAP_KEY,
        "origin": f"{orig_lng},{orig_lat}",
        "destination": f"{dest_lng},{dest_lat}",
        "output": "json"
    }
    res = requests.get(url, params=params, timeout=10)
    res.raise_for_status()
    data = res.json()
    if data.get("status") != "1":
        raise ValueError(f"步行路线估算失败 status={data.get('status')} info={data.get('info')}")

    paths = data.get("route", {}).get("paths") or []
    if not paths:
        raise ValueError("步行路线结果为空")

    distance_km = int(paths[0].get("distance", 0)) / 1000
    bike_speed = 12
    time_min = max((distance_km / bike_speed) * 60, 1)
    return round(distance_km, 2), round(time_min, 1)


def calculate_distance(orig_lng, orig_lat, dest_lng, dest_lat, type=0):
    """
    type: 0=驾车,1=步行,2=骑行,3=公交
    返回：结构化结果，包含距离、时间、状态和提示文案
    """
    mode_info = {
        0: {"name": "驾车", "endpoint": "direction/driving"},
        1: {"name": "步行", "endpoint": "direction/walking"},
        2: {"name": "骑行", "endpoint": "direction/bicycling"},
        3: {"name": "公交", "endpoint": "direction/transit/integrated"},
    }
    mode = mode_info.get(type, mode_info[0])

    result = {
        "distance_km": 0.0,
        "time_min": 0.0,
        "status": "fallback",
        "message": "当前通勤方式暂不可用，已为您使用估算数据",
    }

    try:
        url = f"{AMAP_BASE_URL}/{mode['endpoint']}"
        params = {
            "key": AMAP_KEY,
            "origin": f"{orig_lng},{orig_lat}",
            "destination": f"{dest_lng},{dest_lat}",
            "output": "json"
        }
        if type == 3:
            params["city"] = "广州"
            params["strategy"] = 0

        print(f"请求高德{mode['name']}路线API: {url}")
        print(f"参数: {params}")
        res = requests.get(url, params=params, timeout=10)
        res.raise_for_status()
        data = res.json()
        print("高德API返回结果:", data)

        if data.get("status") != "1":
            raise ValueError(f"高德返回异常 status={data.get('status')} info={data.get('info')}")

        if type in (0, 1, 2):
            route = data.get("route", {})
            paths = route.get("paths") or []
            if not paths:
                raise ValueError("没有可用路径")
            path = paths[0]
            distance_km = int(path.get("distance", 0)) / 1000
            time_min = int(path.get("duration", 0)) / 60
        else:
            route = data.get("route", {})
            transits = route.get("transits") or []
            if not transits:
                raise ValueError("没有可用公交方案")
            transit = transits[0]
            distance_km = int(transit.get("distance", 0)) / 1000
            time_min = int(transit.get("duration", 0)) / 60

        result.update({
            "distance_km": round(distance_km, 2),
            "time_min": round(time_min, 1),
            "status": "success",
            "message": "数据获取成功",
        })
        return result
    except Exception as e:
        print(f"请求异常或解析失败，进入降级算法: {str(e)}")
        if type == 2:
            try:
                distance_km, time_min = _estimate_bicycle_by_walking(orig_lng, orig_lat, dest_lng, dest_lat)
                result.update({
                    "distance_km": distance_km,
                    "time_min": time_min,
                    "message": "骑行服务暂不可用，已使用估算骑行数据",
                })
                return result
            except Exception as fallback_error:
                print(f"骑行估算也失败: {fallback_error}")

    # --------------------------
    # 降级算法：直线距离估算（确保时间不为0）
    # --------------------------
    dis_km = ((orig_lng - dest_lng)**2 + (orig_lat - dest_lat)**2)**0.5 * 111.319
    speed_map = {0: 30, 1: 5, 2: 12, 3: 20}
    speed = speed_map.get(type, 30)
    time_min = max((dis_km / speed) * 60, 1) if dis_km > 0 else 1
    print(f"降级算法: 距离={dis_km:.2f}km, 速度={speed}km/h, 时间={time_min:.1f}min")

    result.update({
        "distance_km": round(dis_km, 2),
        "time_min": round(time_min, 1),
    })
    return result


def get_weight_center(users: list, fair_mode: bool = False):
    """
    fair_mode: True = 全员公平（权重都为1）
    fair_mode: False = 发起人权重更高
    users格式：[{"lng":x,"lat":y,"is_organizer":True/False}, ...]
    """
    user_list = []
    for u in users:
        if not isinstance(u, dict):
            continue
        if "lng" not in u or "lat" not in u:
            continue

        weight = 1 if fair_mode else (2 if u.get("is_organizer", False) else 1)
        user_list.append({
            "lng": float(u["lng"]),
            "lat": float(u["lat"]),
            "weight": weight,
        })

    total_weight = sum(u["weight"] for u in user_list)
    if total_weight == 0:
        return {"lng": 113.3245, "lat": 23.1291}

    lng = sum(u["lng"] * u["weight"] for u in user_list) / total_weight
    lat = sum(u["lat"] * u["weight"] for u in user_list) / total_weight
    return {"lng": round(lng, 6), "lat": round(lat, 6)}


# --------------------------
# 范围圈（不变，自动适配新中心点）
# --------------------------
def get_fair_circle(center, users):
    max_dis = 0
    for u in users:
        if not isinstance(u, dict) or "lng" not in u or "lat" not in u:
            continue
        distance_result = calculate_distance(u["lng"], u["lat"], center["lng"], center["lat"])
        max_dis = max(max_dis, distance_result.get("distance_km", 0))
    return {"center": center, "radius_km": round(max_dis, 2)}

# --------------------------
# 🔥 升级2：按日程类型 智能推荐POI
# --------------------------
def search_nearby(lng, lat, plan_type: str = "meal", radius=1000):
    """
    plan_type 对应发起人选择：
    meal = 纯吃饭
    meal+leisure = 吃饭+休闲
    scenic = 景点游玩
    """
    # 高德POI类型编码（官方标准）
    type_map = {
        "meal": "050000",               # 餐饮
        "meal+leisure": "050000,070000",# 餐饮 + 休闲娱乐
        "scenic": "110000"              # 风景名胜
    }
    types = type_map.get(plan_type, "050000")

    try:
        url = f"{AMAP_BASE_URL}/place/around"
        params = {
            "key": AMAP_KEY,
            "location": f"{lng},{lat}",
            "radius": radius,
            "types": types,
            "output": "json"
        }
        res = requests.get(url, params=params, timeout=5)
        data = res.json()
        return [{"name": p["name"], "address": p["address"]} for p in data.get("pois", [])[:8]]
    except:
        return [{"name": "暂未获取到推荐地点", "address": ""}]