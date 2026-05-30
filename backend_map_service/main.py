from typing import List

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from amap_service import (
    address_to_lnglat,
    calculate_distance,
    get_fair_circle,
    get_weight_center,
    search_nearby,
)

app = FastAPI(title="聚行 - 地图服务后端")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 1. 地址转经纬度
@app.get("/api/address")
def api_address(address: str):
    return address_to_lnglat(address)

# 2. 距离+时间
@app.get("/api/distance")
def api_distance(orig_lng: float, orig_lat: float, dest_lng: float, dest_lat: float, type: int = 0):
    return calculate_distance(orig_lng, orig_lat, dest_lng, dest_lat, type)

# 🔥 升级接口：支持公平模式
class UserLocation(BaseModel):
    lng: float
    lat: float
    is_organizer: bool = False


class MeetingCenterRequest(BaseModel):
    users: List[UserLocation]
    fair_mode: bool = False


@app.post("/api/meeting-center")
def api_meeting_center(request: MeetingCenterRequest):
    users = [user.model_dump() for user in request.users]
    center = get_weight_center(users, request.fair_mode)
    circle = get_fair_circle(center, users)
    return circle


# 🔥 升级接口：按日程类型推荐POI
@app.get("/api/nearby")
def api_nearby(lng: float, lat: float, plan_type: str = "meal"):
    return search_nearby(lng, lat, plan_type)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)