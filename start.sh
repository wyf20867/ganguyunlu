#!/bin/sh
set -e

# 初始化数据库：建表 + 账号 + 3 条县道 + 443 个模型节点 + 规范条文（已存在则跳过）
python scripts/setup/init_db.py

# 生成示例业务数据：1,200 条巡查、病害明细、养护建议、186 条工单、检测 CSV 与轨迹（已存在则跳过）
python scripts/seed/seed_demo.py

# 启动后端（同容器 127.0.0.1:8000，仅容器内可见）
uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000 &

# 启动 nginx 作为容器主进程（前台运行，保证容器常驻）
nginx -g 'daemon off;'
