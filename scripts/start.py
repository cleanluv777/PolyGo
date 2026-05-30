#!/usr/bin/env python3
"""Cross-platform development launcher for PolyGo."""

from __future__ import annotations

import argparse
import os
import platform
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen

from stop import stop_services

ROOT = Path(__file__).resolve().parents[1]
FRONTEND_ROOT = ROOT / "frontend" / "animated-login-page" / "animated-login-master"
THIRD_PARTY = ROOT / "third_party"
MIGRATIONS_ROOT = ROOT / "pb_migrations"
POCKETBASE_VERSION = "0.38.0"
POCKETBASE_URL = "http://localhost:8090"
BACKEND_URL = "http://localhost:8000"
FRONTEND_URL = "http://localhost:5173"


def is_windows() -> bool:
    return platform.system().lower() == "windows"


def command_exists(command: str) -> bool:
    return shutil.which(command) is not None


def run(command: list[str], cwd: Path = ROOT, env: dict[str, str] | None = None) -> subprocess.Popen:
    print(f"$ {' '.join(command)}")
    return subprocess.Popen(command, cwd=str(cwd), env=env or os.environ.copy())


def check_url(url: str) -> bool:
    try:
        with urlopen(url, timeout=1.5) as response:
            return 200 <= response.status < 500
    except URLError:
        return False
    except OSError:
        return False


def wait_for(name: str, url: str, timeout: int = 20) -> None:
    print(f"等待 {name} 启动: {url}")
    deadline = time.time() + timeout
    while time.time() < deadline:
        if check_url(url):
            print(f"{name} 已启动")
            return
        time.sleep(1)
    raise RuntimeError(f"{name} 未能在 {timeout} 秒内启动，请检查日志。")


def pocketbase_binary() -> Path | None:
    candidates = []
    if is_windows():
        candidates.extend([
            THIRD_PARTY / "pocketbase.exe",
            THIRD_PARTY / "pocketbase_Windows" / "pocketbase.exe",
        ])
    else:
        candidates.append(THIRD_PARTY / "pocketbase")

    for candidate in candidates:
        if candidate.exists():
            return candidate
    return None


def print_pocketbase_help() -> None:
    system = platform.system().lower()
    machine = platform.machine().lower()
    if system == "darwin":
        archive = "pocketbase_0.38.0_darwin_arm64.zip" if "arm" in machine else "pocketbase_0.38.0_darwin_amd64.zip"
    elif system == "windows":
        archive = "pocketbase_0.38.0_windows_amd64.zip"
    else:
        archive = "pocketbase_0.38.0_linux_amd64.zip"

    print("找不到 PocketBase 可执行文件。")
    print("请下载 PocketBase 0.38.0:")
    print(f"https://github.com/pocketbase/pocketbase/releases/download/v{POCKETBASE_VERSION}/{archive}")
    print("解压后放置到:")
    if is_windows():
        print(r"  third_party\pocketbase.exe")
    else:
        print("  third_party/pocketbase")
        print("并执行: chmod +x third_party/pocketbase")


def start_pocketbase() -> subprocess.Popen:
    binary = pocketbase_binary()
    if binary is None:
        print_pocketbase_help()
        raise SystemExit(1)

    data_dir = THIRD_PARTY / "pb_data"
    data_dir.mkdir(parents=True, exist_ok=True)

    if not is_windows():
        binary.chmod(binary.stat().st_mode | 0o111)

    command = [str(binary), "serve", "--http=0.0.0.0:8090", "--dir", str(data_dir)]
    if MIGRATIONS_ROOT.exists():
        command.extend(["--migrationsDir", str(MIGRATIONS_ROOT)])
    return run(command, cwd=ROOT)


def start_backend() -> subprocess.Popen:
    python = sys.executable
    if not (ROOT / "requirements.txt").exists():
        raise RuntimeError("缺少 requirements.txt")
    return run([python, "run_server.py"], cwd=ROOT)


def start_frontend() -> subprocess.Popen:
    npm = "npm.cmd" if is_windows() else "npm"
    if not command_exists(npm):
        raise RuntimeError("找不到 npm，请先安装 Node.js。")
    if not FRONTEND_ROOT.exists():
        raise RuntimeError(f"找不到前端目录: {FRONTEND_ROOT.relative_to(ROOT)}")
    if not (FRONTEND_ROOT / "node_modules").exists():
        print("未找到前端 node_modules，先执行 npm install。")
        subprocess.check_call([npm, "install"], cwd=str(FRONTEND_ROOT))
    return run([npm, "run", "dev", "--", "--host", "127.0.0.1", "--port", "5173", "--strictPort"], cwd=FRONTEND_ROOT)


def stop_processes(processes: list[subprocess.Popen]) -> None:
    for process in processes:
        if process.poll() is None:
            if is_windows():
                process.terminate()
            else:
                process.send_signal(signal.SIGTERM)
    for process in processes:
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="启动 PolyGo 开发环境")
    parser.add_argument("--pocketbase-only", action="store_true", help="只启动 PocketBase")
    parser.add_argument("--backend-only", action="store_true", help="只启动 FastAPI 后端")
    parser.add_argument("--frontend-only", action="store_true", help="只启动 Vite 前端")
    parser.add_argument("--no-frontend", action="store_true", help="启动 PocketBase 和 FastAPI，不启动前端")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    processes: list[subprocess.Popen] = []

    selected = [args.pocketbase_only, args.backend_only, args.frontend_only]
    if sum(bool(item) for item in selected) > 1:
        print("一次只能使用一个 only 选项。")
        return 2

    try:
        print("启动前清理旧服务...")
        stop_services()

        if args.pocketbase_only:
            processes.append(start_pocketbase())
            wait_for("PocketBase", f"{POCKETBASE_URL}/api/health")
        elif args.backend_only:
            processes.append(start_backend())
            wait_for("FastAPI", f"{BACKEND_URL}/health")
        elif args.frontend_only:
            processes.append(start_frontend())
            wait_for("Vite", FRONTEND_URL)
        else:
            processes.append(start_pocketbase())
            wait_for("PocketBase", f"{POCKETBASE_URL}/api/health")
            processes.append(start_backend())
            wait_for("FastAPI", f"{BACKEND_URL}/health")
            if not args.no_frontend:
                processes.append(start_frontend())
                wait_for("Vite", FRONTEND_URL)

        print("")
        print("PolyGo 开发环境已启动")
        print(f"前端: {FRONTEND_URL}")
        print(f"后端 API: {BACKEND_URL}")
        print(f"API 文档: {BACKEND_URL}/api/docs")
        print(f"PocketBase 管理后台: {POCKETBASE_URL}/_/")
        print("按 Ctrl+C 停止本脚本启动的进程。")

        while any(process.poll() is None for process in processes):
            time.sleep(1)
        return 0
    except KeyboardInterrupt:
        print("\n正在停止服务...")
        stop_processes(processes)
        return 0
    except Exception as exc:
        print(f"启动失败: {exc}")
        stop_processes(processes)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
