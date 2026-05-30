"""
Polygo 登录认证模块
"""
__version__ = "1.0.0"
__author__ = "Polygo Team"

from .models import UserCreate, UserLogin, UserResponse, TokenResponse
from .auth import AuthManager
from .create_account import AccountManager
from .database import get_pb, get_pb_client

__all__ = [
    "UserCreate",
    "UserLogin",
    "UserResponse",
    "TokenResponse",
    "AuthManager",
    "AccountManager",
    "get_pb",
    "get_pb_client",
]
