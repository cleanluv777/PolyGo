"""
Pytest 配置和测试装置
"""
import sys
from pathlib import Path
from loguru import logger

# 在导入 app 之前，先配置 loguru 为仅控制台输出
# 这样 main.py 的 setup_logging() 会 remove 再 add，但 conftest 最终会覆盖
logger.remove()
logger.add(sys.stderr, level="WARNING")

import pytest
from fastapi.testclient import TestClient

# 添加项目路径到 Python 路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from function.login.main import app

# 导入 app 后再次清理，覆盖 setup_logging() 添加的文件 handler
logger.remove()
logger.add(sys.stderr, level="WARNING")


@pytest.fixture
def client():
    """创建测试客户端"""
    return TestClient(app)


@pytest.fixture
def test_user_data():
    """测试用户数据"""
    return {
        "email": "test@example.com",
        "username": "testuser",
        "password": "TestPassword123!@#"
    }


@pytest.fixture
def test_user_login():
    """测试用户登录数据"""
    return {
        "email": "test@example.com",
        "password": "TestPassword123!@#"
    }
