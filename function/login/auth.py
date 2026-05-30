"""
身份验证和 JWT Token 处理
"""
from datetime import datetime, timedelta
from typing import Optional, Dict, Any
from jose import JWTError, jwt
from passlib.context import CryptContext
import os

from loguru import logger

# JWT 配置
SECRET_KEY = os.getenv("SECRET_KEY", "your-secret-key-change-this-in-production")
ALGORITHM = os.getenv("ALGORITHM", "HS256")
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "30"))

# 密码加密配置
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


class AuthManager:
    """认证管理器"""

    @staticmethod
    def hash_password(password: str) -> str:
        """
        使用 bcrypt 对密码进行哈希

        Args:
            password: 明文密码

        Returns:
            str: 哈希后的密码
        """
        return pwd_context.hash(password)

    @staticmethod
    def verify_password(plain_password: str, hashed_password: str) -> bool:
        """
        验证密码是否匹配

        Args:
            plain_password: 明文密码
            hashed_password: 哈希后的密码

        Returns:
            bool: 密码是否匹配
        """
        try:
            return pwd_context.verify(plain_password, hashed_password)
        except Exception as e:
            logger.error(f"Password verification failed: {str(e)}")
            return False

    @staticmethod
    def create_access_token(
        data: Dict[str, Any],
        expires_delta: Optional[timedelta] = None
    ) -> tuple[str, int]:
        """
        生成 JWT 访问令牌

        Args:
            data: 令牌负载数据
            expires_delta: 过期时间差（相对于当前时间）

        Returns:
            tuple[str, int]: (令牌字符串, 过期时间戳)
        """
        to_encode = data.copy()
        
        if expires_delta:
            expire = datetime.utcnow() + expires_delta
        else:
            expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
        
        to_encode.update({"exp": expire})
        
        try:
            encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
            expires_in = int(expire.timestamp())
            logger.info(f"Access token created for user {data.get('sub')}")
            return encoded_jwt, expires_in
        except Exception as e:
            logger.error(f"Failed to create access token: {str(e)}")
            raise

    @staticmethod
    def verify_token(token: str) -> Optional[Dict[str, Any]]:
        """
        验证并解析 JWT Token

        Args:
            token: JWT 令牌字符串

        Returns:
            Optional[Dict[str, Any]]: 令牌负载数据，或验证失败时返回 None
        """
        try:
            payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
            return payload
        except JWTError as e:
            logger.warning(f"Token verification failed: {str(e)}")
            return None

    @staticmethod
    def get_user_id_from_token(token: str) -> Optional[str]:
        """
        从令牌中获取用户 ID

        Args:
            token: JWT 令牌字符串

        Returns:
            Optional[str]: 用户 ID，或令牌无效时返回 None
        """
        payload = AuthManager.verify_token(token)
        if payload and "sub" in payload:
            return payload["sub"]
        return None
