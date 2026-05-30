# PolyGo 聚行

基于工具调用与可解释推荐的多人出行协同决策 Agent。

PolyGo 面向多人出行规划场景，将成员的可用时间、出发地点、交通方式和自然语言偏好组织成一个可解释的协同决策流程。系统不是让大模型直接“编”推荐，而是让 LLM 负责意图解析和工具路由，真实地点来自高德 POI，排序和解释由后端规则完成，并通过 trace 展示 Agent 的执行过程。

## 项目亮点

- 多人协同流程：支持创建计划、邀请码加入、成员提交时间/出发地/交通方式、推荐时间、推荐区域投票和创建者确认区域。
- 工具调用型 Agent：将用户自然语言解析为品牌、POI 类别、预算、交通、天气、氛围等结构化约束，再调用地图和评分工具。
- 可解释推荐：推荐结果展示命中原因、评分依据、外部搜索链接和 Agent trace，避免黑盒推荐。
- 稳定兜底：LLM 未配置、高德 API 失败、结果为空、未确认区域、成员地点缺失时都有可展示的 fallback。
- 可验证性：内置 query eval 测试集，覆盖寿司郎、KTV、公园树荫、预算低、地铁方便等典型需求。

## 技术栈

| 模块 | 技术 |
| --- | --- |
| 前端 | React, Vite, TypeScript, Ant Design, 高德 JS API |
| 后端 | FastAPI, Pydantic, JWT, Loguru |
| 数据存储 | PocketBase 0.38.0 |
| Agent | DeepSeek/OpenAI-compatible LLM, 高德 Web 服务 API, 工具路由, 规则评分, fallback |
| 测试 | pytest, Vitest, ESLint |

## Agent 工作流

```text
用户自然语言问题
  ↓
LLM / 规则意图解析
  ↓
工具路由选择
  ├─ brand_search：寿司郎、海底捞等明确品牌
  ├─ category_search：KTV、公园、密室、桌游、电影院等泛类别
  ├─ context_search：只有大方向时按上下文检索
  └─ fallback_search：信息不足或工具失败时兜底
  ↓
读取计划上下文和已确认区域
  ↓
调用高德 POI / 生成外部搜索链接
  ↓
规则评分排序
  ↓
返回推荐地点、理由、链接和 trace
```

LLM 只负责理解用户意图，不直接决定最终地点。真实 POI 来自高德地图；小红书、大众点评、百度和高德地图只生成搜索跳转链接，不爬取第三方平台内容。

## 核心功能

### 多人出行协同

- 注册、登录、当前用户查询。
- 创建出行计划并生成邀请码/邀请链接。
- 成员提交可用日期、时段、出发地点和交通方式。
- 推荐成员共同可用时间。
- 根据成员出发地和交通方式生成候选推荐区域。
- 成员对区域投票，创建者确认最终区域。
- 基于确认区域生成推荐行程。

### AI 出行助手

在确认推荐区域后，计划详情页会出现 AI 出行助手面板。用户可以输入：

```text
我想吃寿司郎，最好地铁方便一点
我想去附近的 KTV，最好别太贵
推荐一点附近的公园，最好是有树阴的那种
北京路附近有什么适合拍照的景点？
```

系统会返回：

- Agent 回复。
- 识别出的品牌/类别/偏好/搜索关键词。
- 工具路由。
- 推荐地点列表。
- 推荐理由和评分。
- 高德地图、小红书、大众点评、百度搜索跳转链接。
- 执行步骤 trace。

## 目录结构

```text
software_teamwork/
├── function/login/                         # FastAPI 主后端
│   ├── agent_llm.py                        # LLM 意图解析
│   ├── agent_manager.py                    # Agent 编排入口
│   ├── agent_models.py                     # Agent Pydantic 模型
│   ├── agent_routes.py                     # Agent API 路由
│   ├── agent_tools.py                      # 工具路由、POI、评分、fallback
│   ├── availability_manager.py             # 成员可用时间/出发地逻辑
│   ├── location_recommendation_engine.py   # 推荐区域和行程生成
│   ├── location_recommendation_manager.py  # 推荐会话、投票、确认
│   ├── plan_manager.py                     # 计划创建/加入/读取
│   └── main.py                             # FastAPI app
├── frontend/animated-login-page/animated-login-master/
│   └── src/
│       ├── pages/Plans/                    # 计划详情和 Agent 面板
│       └── services/api.ts                 # 前端 API 封装
├── pb_migrations/                          # PocketBase collection migrations
├── scripts/                                # 启动/停止/初始化脚本
├── tests/                                  # pytest 测试
│   └── test_travel_agent.py                # Agent 功能和 eval 测试
├── requirements.txt
├── run_server.py
└── README.md
```

## 快速开始

### 环境要求

- Python 3.10+
- Node.js 18+
- npm
- PocketBase 0.38.0

### 安装依赖

```bash
cd /path/to/software_teamwork
python scripts/setup.py
```

也可以手动安装：

```bash
pip install -r requirements.txt
npm --prefix frontend/animated-login-page/animated-login-master install
cp .env.example .env
```

### 配置环境变量

`.env.example` 提供了模板。至少需要确认：

```bash
POCKETBASE_URL=http://localhost:8090
SECRET_KEY=change-this-in-production
VITE_API_BASE_URL=http://localhost:8000

AMAP_KEY=your-amap-web-service-key
AMAP_BASE_URL=https://restapi.amap.com/v3

LOCATION_RECOMMENDATION_LLM_BASE_URL=https://api.deepseek.com
LOCATION_RECOMMENDATION_LLM_API_KEY=your-llm-api-key
LOCATION_RECOMMENDATION_LLM_MODEL=deepseek-chat
LOCATION_RECOMMENDATION_LLM_TIMEOUT_SECONDS=8
```

LLM 配置是可选的。未配置时系统会使用规则解析兜底，Agent 仍可运行。

不要提交真实 `.env`。仓库已通过 `.gitignore` 忽略 `.env`、PocketBase 数据和本地日志。

### 安装 PocketBase

本项目使用 PocketBase `0.38.0`。下载对应系统版本后放到：

```text
third_party/pocketbase      # macOS/Linux
third_party/pocketbase.exe  # Windows
```

macOS/Linux 需要赋予执行权限：

```bash
chmod +x third_party/pocketbase
```

启动脚本会自动使用 `pb_migrations/` 应用 collection 迁移。

### 启动开发环境

推荐使用当前 Python 环境启动：

```bash
python scripts/start.py
```

也可以使用：

```bash
./start.sh
```

如果 `./start.sh` 选到了没有依赖的 Python，请改用 `python scripts/start.py`。

默认服务地址：

| 服务 | 地址 |
| --- | --- |
| 前端 | http://127.0.0.1:5173 |
| 后端 API | http://localhost:8000 |
| API 文档 | http://localhost:8000/api/docs |
| PocketBase 后台 | http://localhost:8090/_/ |

### 停止服务

在启动脚本终端按 `Ctrl+C`。

也可以运行：

```bash
python scripts/stop.py
```

## 使用流程

1. 打开前端 `http://127.0.0.1:5173`。
2. 注册或登录。
3. 创建一个出行计划。
4. 邀请其他账号加入，或使用单账号完成基础演示。
5. 在计划详情页提交可用时间、出发地点和交通方式。
6. 点击生成推荐地点，查看候选区域。
7. 对区域投票，创建者确认一个区域。
8. 在 AI 出行助手中输入自然语言需求。
9. 查看推荐地点、理由、外部链接和 trace。

## 后端 API 概览

| 功能 | 方法与路径 |
| --- | --- |
| 登录 | `POST /auth/login` |
| 注册 | `POST /auth/register` |
| 创建计划 | `POST /plans` |
| 加入计划 | `POST /plans/join` |
| 提交可用时间/地点 | `POST /plans/{plan_id}/availabilities` |
| 推荐时间 | `GET /plans/{plan_id}/time-recommendation` |
| 创建或恢复推荐区域会话 | `POST /plans/{plan_id}/location-recommendation` |
| 区域投票 | `POST /recommendations/sessions/{session_id}/regions/{region_id}/votes` |
| 确认区域 | `POST /recommendations/sessions/{session_id}/regions/{region_id}:select` |
| 生成行程 | `POST /recommendations/sessions/{session_id}/itineraries:generate` |
| Agent 推荐 | `POST /plans/{plan_id}/agent/recommendations` |

Agent 请求示例：

```json
{
  "message": "我想去附近的KTV，最好别太贵，地铁方便一点"
}
```

Agent 响应包含：

```json
{
  "status": "answered",
  "tool_route": "category_search",
  "reply": "...",
  "preferences": {
    "poi_category": "KTV",
    "budget": "low",
    "transport_priority": "transit",
    "search_keywords": ["KTV"]
  },
  "recommendations": [],
  "trace": []
}
```

## 测试与验证

后端测试：

```bash
python -m pytest
```

前端构建：

```bash
npm --prefix frontend/animated-login-page/animated-login-master run build
```

前端 lint：

```bash
npm --prefix frontend/animated-login-page/animated-login-master run lint
```

当前 Agent 测试覆盖：

- 明确品牌：寿司郎、海底捞。
- 泛类别：KTV、公园、密室、桌游、剧本杀、电影院、酒吧。
- 偏好约束：预算低、地铁方便、停车方便、树荫、雨天、拍照、安静、热闹。
- 异常路径：未确认区域、无成员地点、高德失败、LLM 未配置。

## 面试讲法

这个项目可以作为 AI Agent + 推荐系统 + 协同决策应用来讲。

重点不是“用了大模型”，而是：

- LLM 只做意图解析，不直接生成不可验证地点。
- 真实地点通过高德 POI 工具查询。
- 推荐排序由规则评分器完成，理由可解释。
- 工具路由区分品牌搜索、类别搜索、上下文搜索和兜底搜索。
- trace 暴露每一步工具调用，方便调试和解释。
- query eval 用来验证 Agent 解析效果，而不是只靠主观体验。

简历表述示例：

```text
PolyGo 聚行：基于工具调用与可解释推荐的多人出行协同决策 Agent

- 基于 React + FastAPI + PocketBase 构建多人出行协同平台，支持成员时间、出发地、交通方式收集与推荐区域投票确认。
- 设计工具调用型 Agent，将自然语言偏好解析为结构化约束，结合计划上下文、高德 POI、外部搜索链接和规则评分生成可解释推荐。
- 实现 brand_search / category_search / context_search / fallback_search 工具路由，避免 LLM 直接编造地点。
- 引入 Agent trace、fallback 和 query eval 测试集，覆盖寿司郎、KTV、公园树荫、预算、交通等典型需求。
```

## 合规边界

- 不爬取小红书、大众点评、论坛等第三方平台内容。
- 只生成外部搜索跳转链接，供用户自行核验。
- 不伪造平台评价、营业时间、排队情况或实时环境信息。
- 对“树荫多不多”“是否适合拍照”等不可由地图 API 直接验证的信息，会提示用户通过外部链接核验。

## 常见问题

### 1. Agent 没有调用 LLM？

确认 `.env` 中配置了：

```bash
LOCATION_RECOMMENDATION_LLM_BASE_URL
LOCATION_RECOMMENDATION_LLM_API_KEY
LOCATION_RECOMMENDATION_LLM_MODEL
```

未配置时会自动走规则解析。

### 2. 前端打不开 `5173`

先确认服务是否启动：

```bash
lsof -iTCP:5173 -sTCP:LISTEN
```

如果没有监听，运行：

```bash
python scripts/start.py
```

### 3. 高德没有返回结果？

检查 `.env` 中 `AMAP_KEY` 是否为 Web 服务 API Key。高德失败时，Agent 会返回 fallback 推荐和外部搜索链接。

### 4. PocketBase 后台提示创建超级用户？

首次启动 PocketBase 时正常。可以打开 `http://localhost:8090/_/` 创建后台账号，也可以使用：

```bash
./third_party/pocketbase superuser upsert your_email@example.com your_password --dir ./third_party/pb_data
```

## License

This project is for learning, portfolio, and internship project demonstration purposes.
