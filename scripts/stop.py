#!/usr/bin/env python3
"""Stop PolyGo development services."""

from __future__ import annotations

import argparse
import os
import platform
import signal
import socket
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PORTS = [8000, 8090, 5173, 5174, 5175, 5176]
PATTERNS = [
    "pocketbase serve",
    "run_server.py",
    "function.login.main",
    "uvicorn",
    "npm run dev",
    "vite --host",
    "node .*vite",
]


def is_windows() -> bool:
    return platform.system().lower() == "windows"


def port_open(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(0.2)
        return sock.connect_ex(("127.0.0.1", port)) == 0


def run_quiet(command: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(command, text=True, capture_output=True)


def stop_windows() -> None:
    for port in PORTS:
        result = run_quiet(["cmd", "/c", f"for /f \"tokens=5\" %a in ('netstat -ano ^| findstr :{port}') do taskkill /PID %a /F"])
        if result.stdout.strip():
            print(result.stdout.strip())


def stop_unix() -> None:
    for pattern in PATTERNS:
        run_quiet(["pkill", "-f", pattern])
    for port in PORTS:
        run_quiet(["fuser", "-k", f"{port}/tcp"])


def stop_services() -> list[int]:
    if is_windows():
        stop_windows()
    else:
        stop_unix()
    return [port for port in PORTS if port_open(port)]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="停止 PolyGo 开发服务")
    parser.add_argument("--check", action="store_true", help="只检查端口占用，不停止服务")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if args.check:
        occupied = [port for port in PORTS if port_open(port)]
        if occupied:
            print("占用中的端口: " + ", ".join(str(port) for port in occupied))
        else:
            print("PolyGo 常用端口均未占用。")
        return 0

    print("正在停止 PolyGo 开发服务...")
    occupied = stop_services()
    if occupied:
        print("仍被占用的端口: " + ", ".join(str(port) for port in occupied))
        return 1

    print("PolyGo 开发服务已停止。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
