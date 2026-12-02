#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
echo "启动 Media Desk 本地可视化工作台 (http://localhost:8765)..."
python3 engine/dashboard_server.py
