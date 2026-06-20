"""
FastAPI 应用主文件
"""
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from contextlib import asynccontextmanager
from typing import Dict, Any
import os
import time

from .routes import router as auth_router
from .plan_routes import router as plan_router
from .availability_routes import router as availability_router
from .location_recommendation_routes import router as location_recommendation_router
from .agent_routes import router as agent_router
from .custom_itinerary_routes import router as custom_itinerary_router
from .database import get_pb_client, close_pb_client
from .logger import setup_logging

try:
    from dotenv import load_dotenv
except ImportError:
    load_dotenv = None

if load_dotenv:
    load_dotenv()

# 初始化 Loguru 日志
logger = setup_logging()


DEFAULT_ALLOWED_ORIGINS = [
    "http://localhost:3000",
    "http://localhost:5173",
    "http://localhost:5174",
    "http://localhost:5175",
    "http://localhost:8000",
    "http://localhost:8090",
    "http://127.0.0.1:3000",
    "http://127.0.0.1:5173",
    "http://127.0.0.1:5174",
    "http://127.0.0.1:5175",
    "http://127.0.0.1:8000",
    "http://127.0.0.1:8090",
]


def get_allowed_origins() -> list[str]:
    """Read allowed CORS origins from env, falling back to dev defaults."""
    raw_origins = os.getenv("ALLOWED_ORIGINS", "")
    configured_origins = [
        origin.strip()
        for origin in raw_origins.split(",")
        if origin.strip()
    ]

    return sorted(set(DEFAULT_ALLOWED_ORIGINS + configured_origins))


# 生命周期管理
@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    应用启动和关闭事件处理

    Args:
        app: FastAPI 应用实例
    """
    # 启动事件
    logger.info("Starting Polygo Authentication Service...")
    try:
        pb_client = get_pb_client()
        if pb_client.health_check():
            logger.info("✓ PocketBase connection established")
        else:
            logger.warning("⚠ PocketBase health check failed")
    except Exception as e:
        logger.error(f"Failed to connect to PocketBase: {str(e)}")
    
    yield
    
    # 关闭事件
    logger.info("Shutting down Polygo Authentication Service...")
    close_pb_client()
    logger.info("✓ Application shutdown complete")


# 创建 FastAPI 应用
app = FastAPI(
    title="Polygo 认证服务",
    description="基于 PocketBase 和 FastAPI 的用户认证系统",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    openapi_url="/api/openapi.json",
)


# CORS 中间件
app.add_middleware(
    CORSMiddleware,
    allow_origins=get_allowed_origins(),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# 请求日志中间件
@app.middleware("http")
async def log_requests(request: Request, call_next):
    """记录每个请求的方法、路径、状态码、耗时"""
    start_time = time.perf_counter()
    response = await call_next(request)
    elapsed_ms = (time.perf_counter() - start_time) * 1000

    log_level = "WARNING" if response.status_code >= 400 else "INFO"
    logger.log(
        log_level,
        "{method} {path} -> {status} ({elapsed:.1f}ms)",
        method=request.method,
        path=request.url.path,
        status=response.status_code,
        elapsed=elapsed_ms,
    )
    return response


# 自定义异常处理

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """处理请求验证错误"""
    errors = []
    for error in exc.errors():
        errors.append({
            "field": ".".join(str(x) for x in error["loc"][1:]),
            "message": error["msg"]
        })
    
    return JSONResponse(
        status_code=422,
        content={
            "detail": "验证失败",
            "errors": errors
        }
    )


@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception):
    """处理通用异常"""
    logger.exception(f"Unhandled exception: {str(exc)}")
    return JSONResponse(
        status_code=500,
        content={
            "detail": "服务器内部错误",
            "error_code": "INTERNAL_SERVER_ERROR"
        }
    )


# 健康检查端点
@app.get("/health", tags=["system"])
async def health_check() -> Dict[str, Any]:
    """
    健康检查端点

    Returns:
        Dict: 健康状态信息
    """
    try:
        pb_client = get_pb_client()
        pb_health = pb_client.health_check()
    except Exception as e:
        logger.error(f"PocketBase health check failed: {str(e)}")
        pb_health = False
    
    return {
        "status": "healthy" if pb_health else "degraded",
        "service": "Polygo Authentication Service",
        "pocketbase": "connected" if pb_health else "disconnected",
        "version": "1.0.0"
    }


# 根端点
@app.get("/", tags=["system"])
async def root() -> Dict[str, str]:
    """
    根端点

    Returns:
        Dict: API 信息
    """
    return {
        "service": "Polygo Authentication API",
        "version": "1.0.0",
        "docs": "/api/docs",
        "redoc": "/api/redoc",
        "health": "/health"
    }


# 注册路由
app.include_router(auth_router)
app.include_router(availability_router)
app.include_router(location_recommendation_router)
app.include_router(agent_router)
app.include_router(custom_itinerary_router)
app.include_router(plan_router)


# 应用启动脚本
if __name__ == "__main__":
    import uvicorn
    
    logger.info("=" * 50)
    logger.info("Polygo 认证服务启动")
    logger.info("=" * 50)
    logger.info("📍 API 文档: http://localhost:8000/api/docs")
    logger.info("📍 ReDoc: http://localhost:8000/api/redoc")
    logger.info("📍 PocketBase: http://localhost:8090/_/")
    logger.info("=" * 50)
    
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info"
    )
