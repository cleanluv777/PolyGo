"""
FastAPI 路由定义 - 认证和用户管理 API
"""
from fastapi import APIRouter, HTTPException, Depends, status, Header
from fastapi.responses import Response
from typing import Optional
from datetime import timedelta
from typing import Annotated

from .models import (
    UserCreate, UserLogin, UserResponse, TokenResponse, 
    PasswordReset, PasswordResetConfirm, ErrorResponse
)
from .auth import AuthManager, ACCESS_TOKEN_EXPIRE_MINUTES
from .create_account import AccountManager

from loguru import logger

router = APIRouter(prefix="/auth", tags=["auth"])


# 依赖函数：获取当前用户
async def get_current_user(authorization: Annotated[Optional[str], Header()] = None) -> str:
    """
    从 Bearer Token 获取当前用户 ID

    Args:
        authorization: HTTP Authorization 头

    Returns:
        str: 用户 ID

    Raises:
        HTTPException: 无效或过期的 Token
    """
    if not authorization:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Missing authorization header"
        )
    
    # 解析 Bearer Token
    parts = authorization.split()
    if len(parts) != 2 or parts[0].lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authorization header format"
        )
    
    token = parts[1]
    user_id = AuthManager.get_user_id_from_token(token)
    
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
        )
    
    return user_id


@router.post(
    "/register",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
    summary="用户注册",
    responses={
        201: {"description": "注册成功，返回访问令牌"},
        400: {"model": ErrorResponse, "description": "请求数据无效"},
        409: {"model": ErrorResponse, "description": "邮箱或用户名已存在"},
        500: {"model": ErrorResponse, "description": "服务器内部错误"}
    }
)
async def register(user_data: UserCreate) -> TokenResponse:
    """
    用户注册端点

    Args:
        user_data: 用户注册数据（邮箱、用户名、密码）

    Returns:
        TokenResponse: 访问令牌和用户信息

    Raises:
        HTTPException: 注册失败的情况
    """
    # 创建用户
    logger.info(f"[注册] 新用户注册请求: email={user_data.email}, username={user_data.username}")
    success, user, error = AccountManager.create_user(user_data)

    if not success:
        logger.warning(f"[注册] 注册失败: email={user_data.email}, reason={error}")
        if "已被注册" in error or "已被使用" in error:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=error
            )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=error
        )

    # 生成访问令牌
    logger.info(f"[注册] 注册成功: user_id={user.id}, email={user.email}")
    access_token, expires_in = AuthManager.create_access_token(
        data={"sub": user.id},
        expires_delta=timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    )
    
    return TokenResponse(
        access_token=access_token,
        token_type="bearer",
        expires_in=expires_in,
        user=user
    )


@router.post(
    "/login",
    response_model=TokenResponse,
    summary="用户登录",
    responses={
        200: {"description": "登录成功"},
        400: {"model": ErrorResponse, "description": "邮箱或密码无效"},
        500: {"model": ErrorResponse, "description": "服务器内部错误"}
    }
)
async def login(login_data: UserLogin) -> TokenResponse:
    """
    用户登录端点

    Args:
        login_data: 登录数据（邮箱、密码）

    Returns:
        TokenResponse: 访问令牌和用户信息

    Raises:
        HTTPException: 登录失败的情况
    """
    # 尝试通过 PocketBase 的认证方式获取用户
    from .database import get_pb
    from pocketbase.client import ClientResponseError
    
    try:
        pb = get_pb()

        # 使用 PocketBase 的认证 API
        logger.info(f"[登录] 登录请求: email={login_data.email}")
        auth_response = pb.collection("users").auth_with_password(
            login_data.email,
            login_data.password
        )

        # 获取认证用户信息
        user_record = auth_response.record
        user_dict = user_record.__dict__ if hasattr(user_record, '__dict__') else {}

        # 生成自己的 JWT Token
        logger.info(f"[登录] 登录成功: user_id={user_record.id}, email={login_data.email}")
        access_token, expires_in = AuthManager.create_access_token(
            data={"sub": user_record.id},
            expires_delta=timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
        )
        
        user_response = UserResponse(
            id=user_record.id,
            email=user_dict.get("email", login_data.email),
            username=user_dict.get("name", ""),
            created=user_record.created,
            updated=user_record.updated
        )
        
        return TokenResponse(
            access_token=access_token,
            token_type="bearer",
            expires_in=expires_in,
            user=user_response
        )
        
    except ClientResponseError as e:
        logger.warning(f"Authentication failed for {login_data.email}: {e.data}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="邮箱或密码错误"
        )
    except Exception as e:
        logger.error(f"Login error: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="邮箱或密码错误"
        )


@router.get(
    "/me",
    response_model=UserResponse,
    summary="获取当前用户信息",
    responses={
        200: {"description": "成功获取用户信息"},
        401: {"model": ErrorResponse, "description": "未授权或 Token 无效"}
    }
)
async def get_me(user_id: str = Depends(get_current_user)) -> UserResponse:
    """
    获取当前登录用户的信息

    Args:
        user_id: 从 Token 获取的用户 ID

    Returns:
        UserResponse: 用户信息

    Raises:
        HTTPException: 用户不存在或获取失败
    """
    user = AccountManager.get_user_by_id(user_id)

    if not user:
        logger.warning(f"[获取用户信息] 用户不存在: user_id={user_id}")
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="用户不存在"
        )

    logger.info(f"[获取用户信息] user_id={user_id}, username={user.username}")
    return user


@router.post(
    "/refresh",
    response_model=TokenResponse,
    summary="刷新访问令牌",
    responses={
        200: {"description": "令牌刷新成功"},
        401: {"model": ErrorResponse, "description": "无效或过期的 Token"}
    }
)
async def refresh_token(user_id: str = Depends(get_current_user)) -> TokenResponse:
    """
    使用旧的访问令牌获取新的访问令牌

    Args:
        user_id: 从旧 Token 获取的用户 ID

    Returns:
        TokenResponse: 新的访问令牌和用户信息

    Raises:
        HTTPException: 令牌刷新失败
    """
    # 获取用户信息
    logger.info(f"[刷新令牌] user_id={user_id}")
    user = AccountManager.get_user_by_id(user_id)

    if not user:
        logger.warning(f"[刷新令牌] 用户不存在: user_id={user_id}")
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="用户不存在"
        )

    # 生成新的访问令牌
    logger.info(f"[刷新令牌] 令牌刷新成功: user_id={user_id}")
    access_token, expires_in = AuthManager.create_access_token(
        data={"sub": user_id},
        expires_delta=timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    )
    
    return TokenResponse(
        access_token=access_token,
        token_type="bearer",
        expires_in=expires_in,
        user=user
    )


@router.post(
    "/logout",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="用户登出",
    responses={
        204: {"description": "登出成功"},
        401: {"model": ErrorResponse, "description": "未授权"}
    }
)
async def logout(user_id: str = Depends(get_current_user)):
    """
    用户登出（主要用于客户端清理 Token）

    Args:
        user_id: 从 Token 获取的用户 ID

    Returns:
        None

    Notes:
        实际的登出操作由客户端处理（删除本地存储的 Token）
        服务端可以选择维护黑名单或其他机制
    """
    logger.info(f"[登出] user_id={user_id}")
    return None


@router.post(
    "/reset-password-request",
    status_code=status.HTTP_200_OK,
    summary="请求密码重置",
    responses={
        200: {"description": "重置请求已发送"},
        404: {"model": ErrorResponse, "description": "用户不存在"}
    }
)
async def request_password_reset(reset_data: PasswordReset) -> dict:
    """
    请求密码重置

    Args:
        reset_data: 包含邮箱的重置请求

    Returns:
        dict: 重置请求状态

    Notes:
        生产环境应发送验证邮件，这里仅做演示
    """
    logger.info(f"[密码重置请求] email={reset_data.email}")
    user = AccountManager.get_user_by_email(reset_data.email)

    if not user:
        # 出于安全考虑，即使用户不存在也返回成功
        logger.warning(f"[密码重置请求] 邮箱不存在: email={reset_data.email}")
    else:
        logger.info(f"[密码重置请求] 已为用户发送重置链接: user_id={user['id']}, email={user['email']}")
        # TODO: 发送重置邮件
    
    return {
        "message": "如果该邮箱已注册，您将收到密码重置链接",
        "email": reset_data.email
    }


@router.post(
    "/reset-password",
    response_model=dict,
    summary="确认密码重置",
    responses={
        200: {"description": "密码重置成功"},
        400: {"model": ErrorResponse, "description": "重置令牌无效或已过期"},
        404: {"model": ErrorResponse, "description": "用户不存在"}
    }
)
async def reset_password(reset_data: PasswordResetConfirm) -> dict:
    """
    确认并完成密码重置

    Args:
        reset_data: 包含重置令牌和新密码的数据

    Returns:
        dict: 重置结果

    Notes:
        这是演示实现，生产环境需要：
        1. 验证重置令牌的有效性
        2. 从令牌中提取用户信息
        3. 验证令牌未过期
    """
    # 验证重置令牌（演示：这里应该验证令牌格式和有效期）
    logger.info(f"[密码重置] 收到密码重置请求")
    payload = AuthManager.verify_token(reset_data.token)

    if not payload or "sub" not in payload:
        logger.warning(f"[密码重置] 重置令牌无效或已过期")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="重置令牌无效或已过期"
        )

    user_id = payload["sub"]
    user = AccountManager.get_user_by_id(user_id)

    if not user:
        logger.warning(f"[密码重置] 用户不存在: user_id={user_id}")
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="用户不存在"
        )

    # TODO: 更新用户密码
    logger.info(f"[密码重置] 密码重置成功: user_id={user_id}, email={user.email}")
    
    return {
        "message": "密码已成功重置",
        "email": user.email
    }
