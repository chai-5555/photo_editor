#!/usr/bin/env bash
# 同时启动后端（8000）与前端（5273），Ctrl+C 一起退出。
set -euo pipefail
cd "$(dirname "$0")/.."

if [ -d .venv/Scripts ]; then
  # Windows (Git Bash / MSYS) 虚拟环境
  # shellcheck disable=SC1091
  source .venv/Scripts/activate
elif [ -d .venv/bin ]; then
  # shellcheck disable=SC1091
  source .venv/bin/activate
fi

cleanup() {
  echo
  echo "[dev] 正在停止后端…"
  kill 0 2>/dev/null || true
}
trap cleanup EXIT INT TERM

echo "[dev] 启动后端 http://127.0.0.1:8000"
(
  cd backend
  python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
) &

sleep 1.5
echo "[dev] 启动前端 http://127.0.0.1:5273"
if command -v pnpm >/dev/null 2>&1; then
  pnpm dev
else
  npm run dev
fi
