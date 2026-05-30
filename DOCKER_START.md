# Docker 部署指南

## 架构概览

本项目使用 Docker Compose 编排三个服务：

```
┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│   Frontend  │────▶│   Backend   │────▶│ PocketBase  │
│   (Nginx)   │     │  (FastAPI)  │     │  (数据库)    │
│   端口 80   │     │  端口 8000  │     │  端口 8090  │
└─────────────┘     └─────────────┘     └─────────────┘
     :80                  :8000              :8090
```

- **Frontend**：Vite + React 构建，Nginx 托管静态文件，端口映射 `80:80`
- **Backend**：FastAPI 应用，通过 Docker 内部网络访问 PocketBase，端口映射 `8000:8000`
- **PocketBase**：轻量级后端服务，负责用户数据存储，端口映射 `8090:8090`

## 前置条件

1. 安装 [Docker Desktop](https://www.docker.com/products/docker-desktop/)
2. 启动 Docker Desktop（确保状态栏鲸鱼图标显示 "Engine running"）

## 代理配置

国内网络拉取 Docker 镜像可能超时，启动前在当前终端手动设置代理：

```cmd
set HTTP_PROXY=http://127.0.0.1:7890
set HTTPS_PROXY=http://127.0.0.1:7890
```

> `7890` 是 Clash 默认端口，其他代理工具请替换为实际端口号。Clash 需开启"允许局域网连接"。

## 一键启动

在项目根目录执行：

```bash
docker compose up --build
```

首次启动需要拉取镜像和构建，耐心等待。如果想在后台运行：

```bash
docker compose up -d --build
```

## 访问地址

| 服务 | 地址 | 说明 |
|------|------|------|
| 前端页面 | http://localhost | 登录/注册页面 |
| 后端 API 文档 (Swagger) | http://localhost:8000/api/docs | 接口调试 |
| 后端 API 文档 (ReDoc) | http://localhost:8000/api/redoc | 接口文档 |
| PocketBase 管理后台 | http://localhost:8090/_/ | 数据库管理 |

## 初始化 PocketBase

首次启动后需要创建管理员账号并初始化 `users` 集合：

```bash
# 创建超级管理员
docker compose exec pocketbase ./pocketbase superuser upsert admin@example.com admin123456
```

然后访问 http://localhost:8090/_/ 登录管理后台：

1. 使用 `admin@example.com` / `admin123456` 登录
2. 进入 **Collections**，确认存在 `users` 集合
3. 如不存在，创建一个 `users` 集合（类型选择 Auth collection）

## 常用命令

```bash
# 后台启动
docker compose up -d --build

# 查看所有服务状态
docker compose ps

# 查看所有服务日志
docker compose logs -f

# 查看某个服务的日志
docker compose logs -f backend
docker compose logs -f frontend
docker compose logs -f pocketbase

# 停止所有服务
docker compose down

# 停止并删除数据卷（慎用，会清空数据库）
docker compose down -v

# 重新构建某个服务（代码修改后）
docker compose build backend
docker compose up -d backend

# 进入容器内部调试
docker compose exec backend sh
docker compose exec frontend sh
```

## 镜像构建说明

### 后端镜像 (`Dockerfile`)

```
python:3.12-slim
├── 安装 Python 依赖 (requirements.txt)
├── 复制后端代码
└── 启动: uvicorn function.login.main:app --host 0.0.0.0 --port 8000
```

### 前端镜像 (`frontend/.../Dockerfile`)

```
构建阶段 (node:20-alpine)
├── npm ci 安装依赖
├── npm run build (Vite 构建)
└── 输出 dist/

运行阶段 (nginx:alpine)
├── 复制 dist/ 静态文件
├── 复制 nginx.conf (SPA 路由配置)
└── 监听 80 端口
```

### PocketBase 镜像 (`docker/pocketbase/Dockerfile`)

```
alpine:latest
├── 下载 PocketBase v0.38.0
├── 复制 pb_migrations/
└── 启动: pocketbase serve --http=0.0.0.0:8090
```

## 目录结构

```
项目根目录/
├── Dockerfile                              # 后端镜像
├── docker-compose.yml                      # 服务编排
├── .dockerignore                           # 构建排除规则
├── docker/
│   └── pocketbase/
│       └── Dockerfile                      # PocketBase 镜像
└── frontend/animated-login-page/animated-login-master/
    ├── Dockerfile                          # 前端镜像（多阶段构建）
    └── nginx.conf                          # Nginx SPA 路由配置
```

## 环境变量说明

| 变量 | 默认值 | 说明 |
|------|--------|------|
| `POCKETBASE_URL` | `http://pocketbase:8090` | 后端连接 PocketBase 的地址（Docker 内部网络） |
| `SECRET_KEY` | `change-this-to-a-random-secret-key` | JWT 签名密钥，**生产环境必须修改** |
| `ALGORITHM` | `HS256` | JWT 策略算法 |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `30` | Token 过期时间（分钟） |
| `ALLOWED_ORIGINS` | `http://localhost:3000,...` | CORS 允许的前端地址 |
| `VITE_API_BASE_URL` | `http://localhost:8000` | 前端调用后端的地址（浏览器端） |

如需修改环境变量，编辑 `docker-compose.yml` 中 `environment` 部分，然后重新构建：

```bash
docker compose up --build
```

## 常见问题

**Q: `no configuration file provided: not found`**
确保在项目根目录（`docker-compose.yml` 所在目录）执行命令。

**Q: 拉取镜像超时 / EOF 错误**
在 Docker Desktop 中配置代理（见上方"代理配置"）。配置生效后清理缓存重试：
```bash
docker builder prune -af
```

**Q: 前端页面空白**
检查 `docker-compose.yml` 中 `VITE_API_BASE_URL` 是否为 `http://localhost:8000`（浏览器访问后端的地址）。

**Q: 后端连接不上 PocketBase**
确认 PocketBase 容器已启动：`docker compose ps`。
后端通过 Docker 内部网络访问 `http://pocketbase:8090`，不是 localhost。

**Q: 端口被占用**
修改 `docker-compose.yml` 中的端口映射，例如：
```yaml
ports:
  - "8080:8000"  # 宿主机 8080 映射到容器 8000
```

**Q: 修改了代码需要重新部署**
```bash
docker compose up --build
```
