"""
Loguru 日志配置模块
提供控制台彩色输出 + 文件持久化（按大小轮转、保留天数、压缩）
"""
import sys
import os
from loguru import logger

LOG_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "logs")


def setup_logging():
    """初始化日志系统，移除默认 handler，添加控制台 + 文件输出"""
    logger.remove()

    # 控制台输出 - 带颜色，适合开发调试
    logger.add(
        sys.stderr,
        format="<green>{time:YYYY-MM-DD HH:mm:ss.SSS}</green> | "
               "<level>{level: <8}</level> | "
               "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> | "
               "<level>{message}</level>",
        level="DEBUG",
        colorize=True,
    )

    # 文件输出 - 全量日志（INFO 及以上）
    os.makedirs(LOG_DIR, exist_ok=True)
    logger.add(
        os.path.join(LOG_DIR, "app.log"),
        format="{time:YYYY-MM-DD HH:mm:ss.SSS} | {level: <8} | {name}:{function}:{line} | {message}",
        level="INFO",
        rotation="10 MB",       # 单个文件最大 10MB
        retention="30 days",    # 保留 30 天
        compression="zip",      # 轮转后压缩
        encoding="utf-8",
        enqueue=True,           # 线程安全
    )

    # 文件输出 - 仅错误日志
    logger.add(
        os.path.join(LOG_DIR, "error.log"),
        format="{time:YYYY-MM-DD HH:mm:ss.SSS} | {level: <8} | {name}:{function}:{line} | {message}",
        level="ERROR",
        rotation="10 MB",
        retention="30 days",
        compression="zip",
        encoding="utf-8",
        enqueue=True,
    )

    return logger
