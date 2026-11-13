# 甘谷云路 · 提交材料清单（Markdown 版）

> 本目录为「实战项目」交付材料，全部为 Markdown 格式，无压缩包。
> 按你的要求已移除：**harness（含 md 与测试脚本）**、**讲解视频**；源代码通过 Gitee 仓库交付（见下），不单独打包。

## 文件导航

| 目录/文件 | 内容 | 对应考核项 |
|---|---|---|
| `01-script/甘谷云路-项目逐字稿.md` | 可照读的演示口稿（约 9～10 分钟，七节：开场选题 → 技术栈 → 传统功能 → 大模型功能〔单智能体 / 多智能体 / MCP 工具页 / **七大架构选型**〕→ 业务流程 → **Docker 部署交付** → 提交物），逐句标注页面/接口，末尾附 7 条答辩追问应答 | 项目逐字稿 |
| `02-git-log/git-log.md` | 完整 git 提交记录（作者、ISO 时间、逐文件变更统计） | git 日志 |
| `02-git-log/git-log-简表.md` | 提交记录一行式摘要，便于粘贴到提交说明 | git 日志 |
| `03-agent-flow/智能体流程图.md` | 两个智能体（单智能体 + 多智能体协同）的 Mermaid 流程图 + 节点作用/输入/工具/输出/异常说明表 + 十个真实工具与 MCP 协议说明 | 智能体流程图 |

## 智能体口径（与逐字稿、流程图一致）

1. **单智能体执行（Agentic RAG + 工具调用）** — `POST /api/v1/agent/run/stream`（自研 function-calling 循环，10 工具，支持 `tool_source=mcp`）
2. **多智能体协同研判** — `POST /api/v1/agent/multi/ask`（协调 + 并行子 Agent + 共享事实板 + 审核，五个角色：协调/路况数据员/外部气象员/规程检索员/审核汇总员）

## 源代码交付

- **仓库地址**：`https://gitee.com/W_____W/ganguyunlu.git`
- 克隆即得全量源码；`.env`、`frontend/dist/`、`.venv/` 受 `.gitignore` 忽略（密钥与构建产物不入库）。
- 克隆后：复制 `.env.example` 为 `.env`（不填密钥也能跑核心功能）；前端 `cd frontend && npm install && npm run build`；后端 `uvicorn app.main:app --app-dir backend --port 8011`。
- **一键容器化部署（等效交付路径）**：仓库根目录提供 `Dockerfile` + `docker-compose.yml` + `nginx.docker.conf` + `start.sh` + `.dockerignore`，执行 `cp .env.example .env && docker compose up -d --build` 即可完成「建库 → 灌演示数据 → 起后端 → 起前端」，访问 <http://127.0.0.1:8012>（端口刻意避开智矿云与本项目本地实例占用的 8000/8011/8080）。容器内目录结构与本地完全一致，SQLite 与感知文件持久化在命名卷，镜像内不含任何密钥。

## 说明

- git 日志为独立硬性交付物，已按智矿云同构格式导出（完整版 + 简表），与远端实时一致。
- 所有流程图节点均标注了「作用 / 输入 / 工具 / 输出 / 异常分支」，可直接用于答辩现场讲解。
- 与考核要求二的如实偏差（已在口稿「答辩追问应答」中标注）：向量库用本地哈希向量 + BM25 混合检索、MCP 与 LangChain 为等价自研实现（未引入官方 SDK），属零依赖、可离线、可现场打开数据库的受控方案。
