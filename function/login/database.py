"""
PocketBase 数据库连接和初始化
"""
from typing import Optional
from pocketbase import PocketBase
from pocketbase.client import ClientResponseError
import os

from loguru import logger


class PocketBaseClient:
    """PocketBase 客户端管理类"""

    def __init__(self, url: str = "http://localhost:8090"):
        """
        初始化 PocketBase 客户端

        Args:
            url: PocketBase 服务地址，默认为 http://localhost:8090
        """
        self.url = url
        self.client: Optional[PocketBase] = None

    def connect(self) -> PocketBase:
        """
        连接到 PocketBase 服务

        Returns:
            PocketBase 客户端实例

        Raises:
            ConnectionError: 如果无法连接到 PocketBase 服务
        """
        try:
            self.client = PocketBase(self.url)
            logger.info(f"Successfully connected to PocketBase at {self.url}")
            return self.client
        except Exception as e:
            logger.error(f"Failed to connect to PocketBase: {str(e)}")
            raise ConnectionError(f"Cannot connect to PocketBase at {self.url}: {str(e)}")

    def get_client(self) -> PocketBase:
        """获取 PocketBase 客户端实例"""
        if self.client is None:
            self.connect()
        return self.client

    def close(self):
        """关闭连接"""
        if self.client is not None:
            # PocketBase 的 Python SDK 通常不需要显式关闭连接
            logger.info("Closing PocketBase connection")
            self.client = None

    def health_check(self) -> bool:
        """
        检查 PocketBase 服务健康状态

        Returns:
            bool: 服务是否正常
        """
        try:
            client = self.get_client()
            # 尝试列出集合来检查服务状态
            client.collection("users").get_list(1, 1)
            return True
        except Exception as e:
            logger.error(f"Health check failed: {str(e)}")
            return False

    def create_users_collection(self) -> bool:
        """
        创建用户集合（如果不存在）

        Returns:
            bool: 创建成功或已存在
        """
        try:
            client = self.get_client()
            
            # 检查集合是否存在
            try:
                client.collection("users").get_list(1, 1)
                logger.info("Users collection already exists")
                return True
            except ClientResponseError:
                # 集合不存在，创建新集合
                logger.info("Creating users collection...")
                
                # PocketBase Python SDK 的集合创建方式
                # 注：实际创建需要通过管理员 API 或 PocketBase UI
                # 这里只是示例代码
                logger.info("Users collection needs to be created via PocketBase Admin UI or API")
                return False
                
        except Exception as e:
            logger.error(f"Failed to check/create users collection: {str(e)}")
            return False


# 全局 PocketBase 客户端实例
_pb_client: Optional[PocketBaseClient] = None


def get_pb_client() -> PocketBaseClient:
    """获取或创建全局 PocketBase 客户端"""
    global _pb_client
    if _pb_client is None:
        _pb_client = PocketBaseClient(os.getenv("POCKETBASE_URL", "http://localhost:8090"))
        _pb_client.connect()
    return _pb_client


def get_pb() -> PocketBase:
    """获取 PocketBase 客户端实例"""
    return get_pb_client().get_client()


def close_pb_client():
    """关闭全局 PocketBase 客户端"""
    global _pb_client
    if _pb_client is not None:
        _pb_client.close()
        _pb_client = None
