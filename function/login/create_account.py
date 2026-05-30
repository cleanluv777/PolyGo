"""
用户账户创建和管理
"""
from typing import Optional, Dict, Any
from pocketbase.client import ClientResponseError
from .models import UserCreate, UserResponse
from .database import get_pb
from .auth import AuthManager
import re

from loguru import logger


class AccountManager:
    """账户管理器"""

    USERS_COLLECTION = "users"

    @staticmethod
    def email_exists(email: str) -> bool:
        """
        检查邮箱是否已注册

        Args:
            email: 邮箱地址

        Returns:
            bool: 邮箱是否已存在
        """
        try:
            pb = get_pb()
            # PocketBase 的 users 集合使用 email 字段进行认证
            result = pb.collection(AccountManager.USERS_COLLECTION).get_list(
                query_params={"filter": f'email = "{email}"'}
            )
            return result.total_items > 0
        except Exception as e:
            logger.error(f"Error checking email existence: {str(e)}")
            return False

    @staticmethod
    def username_exists(username: str) -> bool:
        """
        检查用户名是否已注册

        Args:
            username: 用户名

        Returns:
            bool: 用户名是否已存在
        """
        try:
            pb = get_pb()
            # PocketBase 使用 name 字段存储用户名
            result = pb.collection(AccountManager.USERS_COLLECTION).get_list(
                query_params={"filter": f'name = "{username}"'}
            )
            return result.total_items > 0
        except Exception as e:
            logger.error(f"Error checking username existence: {str(e)}")
            return False

    @staticmethod
    def create_user(user_data: UserCreate) -> tuple[bool, Optional[UserResponse], Optional[str]]:
        """
        创建新用户

        Args:
            user_data: 用户创建数据

        Returns:
            tuple: (成功标志, 用户响应对象或None, 错误信息或None)
        """
        # 检查邮箱是否已存在
        if AccountManager.email_exists(user_data.email):
            error_msg = f"邮箱 {user_data.email} 已被注册"
            logger.warning(error_msg)
            return False, None, error_msg

        # 检查用户名是否已存在
        if AccountManager.username_exists(user_data.username):
            error_msg = f"用户名 {user_data.username} 已被使用"
            logger.warning(error_msg)
            return False, None, error_msg

        try:
            pb = get_pb()
            
            # PocketBase users 集合字段映射：
            # - email: 邮箱（PocketBase 内置字段）
            # - name: 用户名（使用 name 字段存储 username）
            # - password/passwordConfirm: PocketBase 的认证密码
            
            user_record = {
                "email": user_data.email,
                "name": user_data.username,  # 使用 name 字段存储 username
                "password": user_data.password,
                "passwordConfirm": user_data.password,
            }
            
            # 创建用户
            result = pb.collection(AccountManager.USERS_COLLECTION).create(user_record)
            
            # 从 Record 对象提取属性
            result_dict = result.__dict__ if hasattr(result, '__dict__') else {}
            
            user_response = UserResponse(
                id=result.id,
                email=result_dict.get("email", user_data.email),
                username=result_dict.get("name", user_data.username),
                created=result.created,
                updated=result.updated,
            )
            
            logger.info(f"User created successfully: {user_data.email}")
            return True, user_response, None
            
        except ClientResponseError as e:
            if e.status == 404:
                error_msg = "用户集合未找到，请先在 PocketBase 中创建 users 集合"
                logger.error(error_msg)
            else:
                error_msg = f"创建用户失败: {e.data}"
                logger.error(error_msg)
            return False, None, error_msg
        except Exception as e:
            error_msg = f"创建用户时出错: {str(e)}"
            logger.error(error_msg)
            return False, None, error_msg

    @staticmethod
    def get_user_by_email(email: str) -> Optional[Dict[str, Any]]:
        """
        通过邮箱获取用户

        Args:
            email: 邮箱地址

        Returns:
            Optional[Dict]: 用户信息或 None
        """
        try:
            pb = get_pb()
            result = pb.collection(AccountManager.USERS_COLLECTION).get_list(
                query_params={"filter": f'email = "{email}"'}
            )
            
            if result.total_items > 0:
                user = result.items[0]
                user_dict = user.__dict__ if hasattr(user, '__dict__') else {}
                return {
                    "id": user.id,
                    "email": user_dict.get("email", email),
                    "username": user_dict.get("name", ""),
                    "password": user_dict.get("password", ""),
                    "created": user.created,
                    "updated": user.updated,
                }
            return None
        except Exception as e:
            logger.error(f"Error getting user by email: {str(e)}")
            return None

    @staticmethod
    def get_user_by_id(user_id: str) -> Optional[UserResponse]:
        """
        通过 ID 获取用户

        Args:
            user_id: 用户 ID

        Returns:
            Optional[UserResponse]: 用户信息或 None
        """
        try:
            pb = get_pb()
            result = pb.collection(AccountManager.USERS_COLLECTION).get_one(user_id)
            
            result_dict = result.__dict__ if hasattr(result, '__dict__') else {}
            
            return UserResponse(
                id=result.id,
                email=result_dict.get("email", ""),
                username=result_dict.get("name", ""),  # PocketBase 使用 name 字段
                created=result.created,
                updated=result.updated,
            )
        except Exception as e:
            logger.error(f"Error getting user by ID: {str(e)}")
            return None

    @staticmethod
    def delete_user(user_id: str) -> tuple[bool, Optional[str]]:
        """
        删除用户

        Args:
            user_id: 用户 ID

        Returns:
            tuple: (成功标志, 错误信息或None)
        """
        try:
            pb = get_pb()
            pb.collection(AccountManager.USERS_COLLECTION).delete(user_id)
            logger.info(f"User deleted: {user_id}")
            return True, None
        except Exception as e:
            error_msg = f"删除用户失败: {str(e)}"
            logger.error(error_msg)
            return False, error_msg
