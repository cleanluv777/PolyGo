# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Development Commands

### Frontend
- Install JS dependencies: `npm install`
- Start Vite dev server: `npm run dev`
- Build frontend: `npm run build`
- Lint TypeScript/React code: `npm run lint`
- Preview production build: `npm run preview`

The frontend reads `VITE_API_BASE_URL` from `.env` and falls back to `http://localhost:8000`.

### Backend
- Install Python dependencies: `pip install -r requirements.txt`
- Start FastAPI backend: `python run_server.py`
- Alternative backend command: `uvicorn function.login.main:app --reload --host 0.0.0.0 --port 8000`
- Run backend tests: `pytest`
- Run one test file: `pytest tests/test_auth.py`
- Run one test: `pytest tests/test_auth.py::TestAuthEndpoints::test_health_check`
- Run API integration script against a live backend: `python test_api.py`

PocketBase must be running on port 8090 for live auth flows and most backend health checks. The repository includes a PocketBase binary under `third_party/`; start it with `./third_party/pocketbase serve --http=0.0.0.0:8090` from the repository root.

## High-Level Architecture

This is a mixed Vite React frontend plus FastAPI authentication backend.

### Frontend
- `src/App.tsx` owns client-side routing with `/login`, `/register`, and a redirect from `/` to `/login`.
- Login and registration pages live in `src/pages/Login/` and `src/pages/Register/`. They use Ant Design forms, CSS modules, and the shared animated character/Feishu icon components.
- API calls are centralized in `src/services/api.ts`. Keep backend URL handling there instead of hardcoding service URLs inside pages.
- Auth tokens are currently stored in `localStorage` under `access_token`, and form flows redirect with `window.location.href = '/'` after successful auth.

### Backend
- `function/login/main.py` creates the FastAPI app, configures CORS, registers exception handlers, exposes `/health` and `/`, and includes the auth router.
- `function/login/routes.py` defines `/auth/*` endpoints for registration, login, current user, token refresh, logout, and password reset flows.
- `function/login/models.py` contains the Pydantic request/response schemas and password strength validation.
- `function/login/create_account.py` maps app-level `username` to PocketBase's `name` field and performs user creation/lookup in the `users` collection.
- `function/login/database.py` owns the singleton PocketBase client. It currently defaults to `http://localhost:8090`.
- `function/login/auth.py` creates and validates JWTs used by the FastAPI layer after PocketBase authentication.

### Runtime Dependencies
- FastAPI serves on port 8000 by default, with OpenAPI docs at `/api/docs` and ReDoc at `/api/redoc`.
- PocketBase serves on port 8090 and must contain an auth collection named `users`.
- CORS origins are the defaults in `function/login/main.py` plus optional comma-separated `ALLOWED_ORIGINS` from `.env`.
- Frontend/backend alignment depends on `/auth/login`, `/auth/register`, and `/auth/me` returning the shape declared by `AuthResponse` in `src/services/api.ts`.
