#!/usr/bin/env python
"""
FastAPI 应用启动脚本
"""
import sys
from pathlib import Path

# 添加项目根目录到 Python 路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

if __name__ == "__main__":
    import uvicorn
    
    print("\n" + "=" * 50)
    print("Polygo 认证服务启动")
    print("=" * 50)
    print("📍 API 文档: http://localhost:8000/api/docs")
    print("📍 ReDoc: http://localhost:8000/api/redoc")
    print("📍 PocketBase: http://localhost:8090/_/")
    print("=" * 50 + "\n")
    
    uvicorn.run(
        "function.login.main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info"
    )

