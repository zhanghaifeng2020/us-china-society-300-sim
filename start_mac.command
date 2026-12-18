#!/bin/bash
set -e
cd "$(dirname "$0")"

echo "================================================================"
echo "  中美 300 种人生算法社会模拟器 · macOS / Linux 一键启动"
echo "================================================================"

if ! command -v python3 >/dev/null 2>&1; then
  echo "❌ 未检测到 Python 3。"
  echo "请先访问 https://www.python.org/downloads/ 下载安装 Python 3.10+ 后重试。"
  read -r -p "按回车键退出..."
  exit 1
fi

# 优先检测系统 Python 是否已装齐核心库；如未装齐则自动创建本地 .venv 隔离安装
if python3 -c "import numpy, pandas, matplotlib" >/dev/null 2>&1; then
  PY_BIN="python3"
else
  if [ ! -x ".venv/bin/python" ]; then
    echo "📦 首次运行：正在创建本地独立虚拟环境 (.venv)..."
    python3 -m venv .venv
  fi
  PY_BIN=".venv/bin/python"
  if ! "$PY_BIN" -c "import numpy, pandas, matplotlib" >/dev/null 2>&1; then
    echo "📦 首次运行：正在安装科学计算依赖 (numpy, pandas, matplotlib)..."
    "$PY_BIN" -m pip install --upgrade pip >/dev/null 2>&1 || true
    "$PY_BIN" -m pip install -r requirements.txt || \
      "$PY_BIN" -m pip install -i https://pypi.tuna.tsinghua.edu.cn/simple -r requirements.txt
  fi
fi

echo "🚀 正在启动本地交互式模拟器，浏览器将自动打开..."
"$PY_BIN" app.py
