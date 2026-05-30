"""
数据模型和 Pydantic 模式定义
"""
from typing import Literal, Optional
from pydantic import BaseModel, Field, EmailStr, field_validator, StrictStr
from datetime import datetime


class UserBase(BaseModel):
    """用户基础模型"""
    email: EmailStr = Field(..., description="用户邮箱")
    username: str = Field(..., min_length=3, max_length=50, description="用户名/昵称")


class UserCreate(UserBase):
    """用户创建模型"""
    password: str = Field(..., min_length=8, description="密码，最少8个字符")

    @field_validator('password')
    @classmethod
    def validate_password_strength(cls, v: str) -> str:
        """验证密码强度"""
        if not any(char.isalpha() for char in v):
            raise ValueError("密码必须包含至少一个字母")
        if not any(char.isdigit() for char in v):
            raise ValueError("密码必须包含至少一个数字")
        return v


class UserLogin(BaseModel):
    """用户登录模型"""
    email: EmailStr = Field(..., description="用户邮箱")
    password: str = Field(..., description="用户密码")


class UserResponse(UserBase):
    """用户响应模型（不含密码）"""
    id: str = Field(..., description="用户ID")
    created: datetime = Field(..., description="创建时间")
    updated: datetime = Field(..., description="更新时间")

    class Config:
        from_attributes = True


class TokenResponse(BaseModel):
    """Token 响应模型"""
    access_token: str = Field(..., description="访问令牌")
    token_type: str = Field(default="bearer", description="令牌类型")
    expires_in: int = Field(..., description="过期时间（秒）")
    user: UserResponse = Field(..., description="用户信息")


class TokenPayload(BaseModel):
    """Token 负载模型"""
    sub: str = Field(..., description="用户ID")
    exp: int = Field(..., description="过期时间戳")


class PasswordReset(BaseModel):
    """密码重置请求模型"""
    email: EmailStr = Field(..., description="用户邮箱")


class PasswordResetConfirm(BaseModel):
    """密码重置确认模型"""
    token: str = Field(..., description="重置令牌")
    new_password: str = Field(..., min_length=8, description="新密码")

    @field_validator('new_password')
    @classmethod
    def validate_password_strength(cls, v: str) -> str:
        """验证新密码强度"""
        if not any(char.isalpha() for char in v):
            raise ValueError("密码必须包含至少一个字母")
        if not any(char.isdigit() for char in v):
            raise ValueError("密码必须包含至少一个数字")
        return v


class ErrorResponse(BaseModel):
    """错误响应模型"""
    detail: str = Field(..., description="错误详情")
    error_code: Optional[str] = Field(None, description="错误代码")


class PlanCreateRequest(BaseModel):
    """出行计划创建请求"""
    title: str = Field(default="未命名出行计划", min_length=1, max_length=80, description="计划标题")

    @field_validator('title', mode='before')
    @classmethod
    def normalize_title(cls, v: str) -> str:
        normalized = v.strip()
        if not normalized:
            raise ValueError("计划标题不能为空")
        return normalized


class PlanUpdateRequest(BaseModel):
    """出行计划更新请求"""
    title: StrictStr = Field(..., min_length=1, max_length=80, description="计划标题")

    @field_validator('title', mode='before')
    @classmethod
    def normalize_title(cls, v: str) -> str:
        if not isinstance(v, str):
            return v
        normalized = v.strip()
        if not normalized:
            raise ValueError("计划标题不能为空")
        return normalized


class PlanJoinRequest(BaseModel):
    """出行计划加入请求"""
    invite_code: str = Field(..., min_length=1, max_length=32, description="计划邀请码")

    @field_validator('invite_code', mode='before')
    @classmethod
    def normalize_invite_code(cls, v: str) -> str:
        normalized = v.strip().upper()
        if not normalized:
            raise ValueError("邀请码不能为空")
        return normalized


class PlanMemberProfile(BaseModel):
    """出行计划成员展示信息"""
    id: str = Field(..., description="成员用户ID")
    username: str = Field(..., description="成员用户名")


class PlanResponse(BaseModel):
    """出行计划入口响应"""
    id: str = Field(..., description="计划ID")
    title: str = Field(..., description="计划标题")
    invite_code: str = Field(..., description="邀请码")
    invite_url: str = Field(..., description="邀请入口路径")
    owner_id: str = Field(..., description="创建者用户ID")
    member_ids: list[str] = Field(default_factory=list, description="成员用户ID列表")
    member_profiles: list[PlanMemberProfile] = Field(default_factory=list, description="成员展示信息列表")
    created: datetime = Field(..., description="创建时间")
    updated: datetime = Field(..., description="更新时间")


TimePeriod = Literal["morning", "afternoon", "evening"]
TransportationMode = Literal["driving", "public_transport", "walking", "cycling"]


class AvailabilityCreateRequest(BaseModel):
    """用户出行可用时段创建请求"""
    available_date: str = Field(..., pattern=r"^\d{4}/\d{2}/\d{2}$", description="可用日期，格式 YYYY/MM/DD")
    time_period: TimePeriod = Field(..., description="可用时段")
    location_name: StrictStr = Field(..., min_length=1, max_length=120, description="出发地点名称")
    longitude: float = Field(..., ge=-180, le=180, description="出发位置经度")
    latitude: float = Field(..., ge=-90, le=90, description="出发位置纬度")
    transportation: TransportationMode = Field(..., description="交通方式")
    note: StrictStr | None = Field(default=None, max_length=300, description="备注")

    @field_validator('location_name', mode='before')
    @classmethod
    def normalize_location_name(cls, v: str) -> str:
        if not isinstance(v, str):
            return v
        normalized = v.strip()
        if not normalized:
            raise ValueError("出发地点不能为空")
        return normalized

    @field_validator('note', mode='before')
    @classmethod
    def normalize_note(cls, v: str | None) -> str | None:
        if v is None or not isinstance(v, str):
            return v
        normalized = v.strip()
        return normalized or None


class AvailabilityUpdateRequest(BaseModel):
    """用户出行可用时段更新请求"""
    available_date: str | None = Field(default=None, pattern=r"^\d{4}/\d{2}/\d{2}$", description="可用日期，格式 YYYY/MM/DD")
    time_period: TimePeriod | None = Field(default=None, description="可用时段")
    location_name: StrictStr | None = Field(default=None, min_length=1, max_length=120, description="出发地点名称")
    longitude: float | None = Field(default=None, ge=-180, le=180, description="出发位置经度")
    latitude: float | None = Field(default=None, ge=-90, le=90, description="出发位置纬度")
    transportation: TransportationMode | None = Field(default=None, description="交通方式")
    note: StrictStr | None = Field(default=None, max_length=300, description="备注")

    @field_validator('location_name', mode='before')
    @classmethod
    def normalize_location_name(cls, v: str | None) -> str | None:
        if v is None or not isinstance(v, str):
            return v
        normalized = v.strip()
        if not normalized:
            raise ValueError("出发地点不能为空")
        return normalized

    @field_validator('note', mode='before')
    @classmethod
    def normalize_note(cls, v: str | None) -> str | None:
        if v is None or not isinstance(v, str):
            return v
        normalized = v.strip()
        return normalized or None

    def to_update_payload(self) -> dict[str, object]:
        return self.model_dump(exclude_unset=True)


class AvailabilityResponse(BaseModel):
    """用户出行可用时段响应"""
    id: str = Field(..., description="可用时段记录ID")
    plan_id: str = Field(..., description="计划ID")
    user_id: str = Field(..., description="提交用户ID")
    available_date: str = Field(..., description="可用日期，格式 YYYY/MM/DD")
    time_period: TimePeriod = Field(..., description="可用时段")
    location_name: str = Field(default="未命名地点", description="出发地点名称")
    longitude: float = Field(..., description="出发位置经度")
    latitude: float = Field(..., description="出发位置纬度")
    transportation: TransportationMode = Field(..., description="交通方式")
    note: str | None = Field(default=None, description="备注")
    created: datetime = Field(..., description="创建时间")
    updated: datetime = Field(..., description="更新时间")


class TimeSlotStats(BaseModel):
    """单个日期时段的可用人数统计"""
    available_date: str = Field(..., description="可用日期，格式 YYYY/MM/DD")
    time_period: TimePeriod = Field(..., description="可用时段")
    count: int = Field(..., ge=0, description="该时段可用成员数")
    user_ids: list[str] = Field(default_factory=list, description="该时段可用成员ID列表")


class TimeRecommendationResponse(BaseModel):
    """出行计划推荐时间响应"""
    plan_id: str = Field(..., description="计划ID")
    total_members: int = Field(..., ge=0, description="计划成员总数")
    submitted_user_ids: list[str] = Field(default_factory=list, description="已提交可用时段的成员ID列表")
    recommended_slots: list[TimeSlotStats] = Field(default_factory=list, description="推荐日期时段")
    stats: list[TimeSlotStats] = Field(default_factory=list, description="全部日期时段统计")