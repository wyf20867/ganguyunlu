#!/bin/sh
set -e

# 数据库快照已随镜像固化（data/gangu_road.db：账号/县道/节点/条文/示例业务数据/评估用例）。
# 仅在镜像内缺失数据库时才执行初始化脚本（兜底本地无固化数据的场景）。
# 这样冷启动时不再每次启动两个 Python 进程做幂等检查，缩短启动时间。
DB_FILE="${DATA_DIR:-/app/data}/gangu_road.db"
if [ -s "$DB_FILE" ]; then
    echo "[start] 检测到已固化数据库 $DB_FILE，跳过初始化脚本"
else
    echo "[start] 未检测到数据库，执行初始化脚本"
    python scripts/setup/init_db.py
    python scripts/seed/seed_demo.py
fi

# 启动后端（同容器 127.0.0.1:8000，仅容器内可见）
uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000 &

# 启动 nginx 作为容器主进程（前台运行，保证容器常驻）
nginx -g 'daemon off;'
