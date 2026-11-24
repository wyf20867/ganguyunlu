# ============================================================
#  甘谷云路 · 道路智慧运维平台 · 前后端合一镜像
#  构建上下文 = 项目根目录：docker build -t ganguyunlu .
#  单容器对外只暴露 80：nginx 同时托管前端静态站 + 反代 /api 到同容器 uvicorn。
#
#  为什么合一而不是拆成前后端两个容器：
#  ① 后端 main.py 已把 frontend/dist 挂载到 /（StaticFiles, html=True），
#     本身即可完整提供 Web 应用；
#  ② 前端 axios baseURL 是相对路径 /api/v1，同源反代即可，无需处理跨域；
#  ③ 单容器省掉跨容器 DNS 解析与双 healthcheck 依赖，部署链路更短。
# ============================================================

# ---------- Stage 1：构建前端 ----------
FROM node:20-alpine AS fe-build
WORKDIR /fe
COPY frontend/package.json frontend/package-lock.json ./
# 国内网络直连 registry.npmjs.org 易 ECONNRESET，统一走镜像源
RUN npm config set registry https://registry.npmmirror.com \
 && npm config set fetch-retries 5 \
 && npm config set fetch-timeout 120000 \
 && npm ci --no-audit --no-fund --replace-registry-host=always
COPY frontend/ ./
RUN npm run build

# ---------- Stage 2：运行时（后端 uvicorn + nginx） ----------
FROM python:3.14-slim AS runtime
WORKDIR /app

RUN apt-get update \
 && apt-get install -y --no-install-recommends nginx \
 && rm -f /etc/nginx/sites-enabled/default \
 && rm -rf /var/lib/apt/lists/*

# 后端依赖（依赖清单与 pyproject.toml 同步维护）
COPY backend/requirements.txt ./backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt

# 应用代码：backend/ 与 scripts/ 的目录层级与本地运行完全一致，
# 保证 config.PROJECT_ROOT（= /app）、web_dist、data_dir 的推导结果不变
COPY backend/ ./backend/
COPY scripts/ ./scripts/

# 本地数据快照随镜像分发：评估用例/运行记录（gangu_road.db）、知识库上传件与导出件。
# 这样云端首次启动即拥有与本地一致的题库与资料，问答评估不会再因数据缺失而全军覆没。
# start.sh 的 init_db/seed_demo 为幂等逻辑（已存在则跳过），不会覆盖这份数据。
COPY data/ ./data/

# 前端构建产物：同时供 nginx 静态托管与后端 StaticFiles 挂载使用
COPY --from=fe-build /fe/dist ./frontend/dist

RUN mkdir -p /app/data /app/logs

ENV PYTHONPATH=/app/backend \
    PYTHONUNBUFFERED=1 \
    DATA_DIR=/app/data \
    LOG_DIR=/app/logs \
    DATABASE_URL=sqlite:////app/data/gangu_road.db

COPY nginx.docker.conf /etc/nginx/conf.d/default.conf
COPY start.sh /start.sh
# 兜底：即使构建上下文里混入 CRLF 也先归一化为 LF，避免容器内 sh / nginx 解析失败
# 注意 nginx 配置已被 COPY 到 /etc/nginx/conf.d/default.conf，工作目录下无 nginx.docker.conf
RUN sed -i 's/\r$//' /start.sh /etc/nginx/conf.d/default.conf \
 && chmod +x /start.sh

EXPOSE 80
CMD ["/start.sh"]
