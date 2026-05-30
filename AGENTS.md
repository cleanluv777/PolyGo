# AGENTS.md

## 项目定位

PolyGo / 聚行是一个前后端分离的多人出行计划协同项目。当前主线目标是先完成软工 MVP：用户登录注册、创建/加入计划、提交可用时间和地点偏好，并在计划详情页展示推荐结果。

## 目录约定

- `function/login/`：主 FastAPI 后端，包含认证、计划、投票和推荐逻辑。
- `frontend/animated-login-page/animated-login-master/`：React + Vite 前端源码。
- `tests/`：后端 pytest 测试。
- `scripts/`：本地启动、停止和接口验证脚本。
- `backend_map_service/`：历史独立地图服务。未合入主 FastAPI 前，不作为前端默认调用目标。
- `docs/`：实施计划、开发记录和说明材料。

## 技术约束

- 后端按 Python 3.10 兼容编写，不使用 3.11+ 专属语法。
- 新增 Python 运行依赖必须同步更新根目录 `requirements.txt`。
- 新增前端运行依赖必须同步更新前端 `package.json` 和 lockfile。
- 不把密钥、token、密码、真实 `.env` 内容写入代码、文档或日志。
- PocketBase collection 结构变更必须先更新 README 或迁移说明，再改代码。

## 开发纪律

- 优先沿用现有 FastAPI router / manager / Pydantic model 分层。
- 前端所有后端请求集中放在 `src/services/api.ts`，页面不硬编码 API base URL。
- 新增接口要补测试；改动共享模型或路由时，优先补后端 pytest。
- 不删除文件、不重写 git 历史、不修改 `.env`、不改 CI/CD 配置，除非用户明确要求。

## 验证命令

后端：

```bash
python -m pytest
```

前端：

```bash
npm --prefix frontend/animated-login-page/animated-login-master run build
npm --prefix frontend/animated-login-page/animated-login-master run lint
```

如果本机 Python 不是 3.10，仍需保持代码兼容 Python 3.10，并在最终说明中注明实际使用的验证环境。
