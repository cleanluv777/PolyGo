#!/usr/bin/env python3
"""Cross-platform setup helper for PolyGo."""

from __future__ import annotations

import argparse
import platform
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FRONTEND_ROOT = ROOT / "frontend" / "animated-login-page" / "animated-login-master"
POCKETBASE_VERSION = "0.38.0"


def is_windows() -> bool:
    return platform.system().lower() == "windows"


def command_exists(command: str) -> bool:
    return shutil.which(command) is not None


def run(command: list[str], cwd: Path = ROOT) -> None:
    print(f"$ {' '.join(command)}")
    subprocess.check_call(command, cwd=str(cwd))


def pocketbase_archive_name() -> str:
    system = platform.system().lower()
    machine = platform.machine().lower()
    if system == "darwin":
        arch = "arm64" if "arm" in machine else "amd64"
        return f"pocketbase_{POCKETBASE_VERSION}_darwin_{arch}.zip"
    if system == "windows":
        return f"pocketbase_{POCKETBASE_VERSION}_windows_amd64.zip"
    return f"pocketbase_{POCKETBASE_VERSION}_linux_amd64.zip"


def pocketbase_binary_path() -> Path:
    if is_windows():
        return ROOT / "third_party" / "pocketbase.exe"
    return ROOT / "third_party" / "pocketbase"


def ensure_env_file() -> None:
    env_file = ROOT / ".env"
    example = ROOT / ".env.example"
    if env_file.exists():
        print(".env 已存在，跳过创建。")
        return
    if not example.exists():
        raise RuntimeError("缺少 .env.example，无法创建 .env。")
    shutil.copyfile(example, env_file)
    print("已从 .env.example 创建 .env。")


def install_python_dependencies() -> None:
    run([sys.executable, "-m", "pip", "install", "-r", "requirements.txt"])


def install_node_dependencies() -> None:
    npm = "npm.cmd" if is_windows() else "npm"
    if not command_exists(npm):
        raise RuntimeError("找不到 npm，请先安装 Node.js 18+。")
    if not FRONTEND_ROOT.exists():
        raise RuntimeError(f"找不到前端目录: {FRONTEND_ROOT.relative_to(ROOT)}")
    run([npm, "install"], cwd=FRONTEND_ROOT)


def print_pocketbase_instructions() -> None:
    binary = pocketbase_binary_path()
    if binary.exists():
        print(f"已找到 PocketBase: {binary.relative_to(ROOT)}")
        if not is_windows():
            binary.chmod(binary.stat().st_mode | 0o111)
        return

    archive = pocketbase_archive_name()
    print("")
    print("未找到 PocketBase 可执行文件。请手动下载并解压:")
    print(f"https://github.com/pocketbase/pocketbase/releases/download/v{POCKETBASE_VERSION}/{archive}")
    print("放置位置:")
    print(f"  {binary.relative_to(ROOT)}")
    if not is_windows():
        print("然后执行:")
        print("  chmod +x third_party/pocketbase")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="初始化 PolyGo 开发环境")
    parser.add_argument("--skip-python", action="store_true", help="跳过 Python 依赖安装")
    parser.add_argument("--skip-node", action="store_true", help="跳过 Node 依赖安装")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    try:
        ensure_env_file()
        if not args.skip_python:
            install_python_dependencies()
        if not args.skip_node:
            install_node_dependencies()
        print_pocketbase_instructions()
        print("")
        print("初始化完成。启动开发环境:")
        print("  python scripts/start.py")
        return 0
    except Exception as exc:
        print(f"初始化失败: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
