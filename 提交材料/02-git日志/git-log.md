# Git 提交日志（完整版）

> 导出时间：2026-11-13 16:26:13　|　分支：`main`　|　共 19 次提交

本文件由 `git log --date=iso --numstat` 生成，供《实战项目要求》第三项「git 日志」提交使用。

## 一、提交总览

| # | Commit | 日期 | 作者 | 提交信息 | 文件数 | 行变更 |
|---:|---|---|---|---|---:|---:|
| 1 | `7538d28` | 2026-11-04 | wyf20867 | v1.0.0：四阶段验收版本（FastAPI + RAG + Agent + 综合） | 118 | +22620/-0 |
| 2 | `527f9bb` | 2026-11-04 | wyf20867 | docs: 验收记录版本标记改为可校验形式 | 1 | +1/-1 |
| 3 | `48b8359` | 2026-11-04 | wyf20867 | docs: 修正标签取提交号的命令写法 | 1 | +1/-1 |
| 4 | `e5e115a` | 2026-11-04 | wyf20867 | chore: 上传资料目录不入库，避免运行时产物污染版本 | 20 | +3/-125 |
| 5 | `568b113` | 2026-11-04 | wyf20867 | fix(agent): 达到步数/预算上限时标记为部分成功并说明终止原因 | 4 | +9/-1 |
| 6 | `0bfd5be` | 2026-11-04 | wyf20867 | feat(rag): 引用返回原文全文，前端支持展开核对（R-09 证据可核验） | 5 | +46/-1 |
| 7 | `cd80c4b` | 2026-11-04 | wyf20867 | fix(agent): 工具清单与系统提示词按角色生成，杜绝模型越权调用 | 7 | +140/-35 |
| 8 | `eeb11a3` | 2026-11-07 | wyf20867 | feat: 甘谷云路 · 县域道路智慧运维平台（四阶段完整交付） | 45 | +4969/-2050 |
| 9 | `69a7dd3` | 2026-11-13 | wyf20867 | feat: 智能体外部工具与评估体系增强，接入巡查感知数据 | 46 | +7420/-401 |
| 10 | `906f5e9` | 2026-11-13 | wyf20867 | docs: 补充项目逐字稿（口稿）与 git 提交日志（提交材料） | 2 | +160/-0 |
| 11 | `570db78` | 2026-11-13 | wyf20867 | docs: 提交材料对齐智矿云结构（git日志双版 + 智能体流程图 + 清单） | 6 | +610/-9 |
| 12 | `66b91cf` | 2026-11-13 | wyf20867 | docs: 提交材料目录重新编号（逐字稿/git日志/流程图 → 01/02/03） | 5 | +4/-4 |
| 13 | `b36d1bd` | 2026-11-13 | wyf20867 | fix(mcp): 工具调试页参数填充与中文展示 | 3 | +61/-8 |
| 14 | `000389e` | 2026-11-13 | wyf20867 | feat(orchestration): 智能体编排页新增七大智能体架构选型对照 | 1 | +210/-1 |
| 15 | `dc52e1c` | 2026-11-13 | wyf20867 | docs: 更新 CHANGELOG（智能体七大架构 + MCP 工具页中文化） | 1 | +16/-0 |
| 16 | `f3cc51d` | 2026-11-13 | wyf20867 | docs: 更新 git 提交日志（完整版 + 简表，共 15 次提交） | 2 | +100/-23 |
| 17 | `5a729ff` | 2026-11-13 | wyf20867 | feat(deploy): 新增 Docker 容器化部署（前后端合一镜像 + compose 一键启动） | 5 | +175/-0 |
| 18 | `4e1782b` | 2026-11-13 | wyf20867 | fix(deploy): 强制容器相关文件 LF 换行，避免 CRLF 导致容器内 sh 解析失败 | 2 | +22/-1 |
| 19 | `bbb2bb6` | 2026-11-13 | wyf20867 | docs: 补充 Docker 部署文档（README 启动步骤 / CHANGELOG / 提交材料清单） | 3 | +42/-0 |

## 二、逐次提交明细

### 1. v1.0.0：四阶段验收版本（FastAPI + RAG + Agent + 综合）

- **Commit**：`7538d282ff299b95872d34e41cf6f345cd051345`
- **作者**：wyf20867 `<3272587919@qq.com>`
- **时间**：2026-11-04 21:03:25 +0800
- **变更**：118 个文件，新增 22620 行，删除 0 行

| 文件 | 新增 | 删除 |
|---|---:|---:|
| `.env.example` | 66 | 0 |
| `.gitignore` | 27 | 0 |
| `.python-version` | 1 | 0 |
| `.vscode/settings.json` | 17 | 0 |
| `CHANGELOG.md` | 34 | 0 |
| `README.md` | 371 | 0 |
| `VERSION` | 1 | 0 |
| `backend/app/__init__.py` | 1 | 0 |
| `backend/app/adapters/track_gpx.py` | 40 | 0 |
| `backend/app/api/__init__.py` | 31 | 0 |
| `backend/app/api/agent_api.py` | 205 | 0 |
| `backend/app/api/analytics.py` | 85 | 0 |
| `backend/app/api/auth.py` | 88 | 0 |
| `backend/app/api/dashboard.py` | 200 | 0 |
| `backend/app/api/exports.py` | 48 | 0 |
| `backend/app/api/inspections.py` | 570 | 0 |
| `backend/app/api/knowledge_api.py` | 302 | 0 |
| `backend/app/api/plans_api.py` | 114 | 0 |
| `backend/app/api/roads.py` | 171 | 0 |
| `backend/app/api/system.py` | 175 | 0 |
| `backend/app/api/work_orders.py` | 152 | 0 |
| `backend/app/core/__init__.py` | 0 | 0 |
| `backend/app/core/config.py` | 181 | 0 |
| `backend/app/core/db.py` | 34 | 0 |
| `backend/app/core/deps.py` | 53 | 0 |
| `backend/app/core/errors.py` | 35 | 0 |
| `backend/app/core/logging_setup.py` | 52 | 0 |
| `backend/app/core/security.py` | 37 | 0 |
| `backend/app/main.py` | 186 | 0 |
| `backend/app/models/__init__.py` | 17 | 0 |
| `backend/app/models/entities.py` | 317 | 0 |
| `backend/app/schemas/__init__.py` | 340 | 0 |
| `backend/app/services/agent.py` | 1145 | 0 |
| `backend/app/services/agentic_rag.py` | 428 | 0 |
| `backend/app/services/attach.py` | 93 | 0 |
| `backend/app/services/audit.py` | 112 | 0 |
| `backend/app/services/common.py` | 119 | 0 |
| `backend/app/services/embedding.py` | 79 | 0 |
| `backend/app/services/exporter.py` | 158 | 0 |
| `backend/app/services/extractor.py` | 277 | 0 |
| `backend/app/services/knowledge.py` | 696 | 0 |
| `backend/app/services/llm.py` | 339 | 0 |
| `backend/app/services/pci.py` | 116 | 0 |
| `backend/app/services/plans.py` | 193 | 0 |
| `backend/app/services/workorder.py` | 186 | 0 |
| `backend/requirements.txt` | 12 | 0 |
| `backend/tests/test_api.py` | 714 | 0 |
| `data/eval/agent/degrade_20261103_150302.json` | 103 | 0 |
| `data/eval/agent/run_20261103_150401.json` | 608 | 0 |
| `data/eval/metrics/report.json` | 35 | 0 |
| `data/eval/metrics/report_2026-11-03.md` | 22 | 0 |
| `data/eval/metrics/report_2026-11-04.md` | 23 | 0 |
| `data/eval/rag/questions.json` | 72 | 0 |
| `data/eval/rag/report.json` | 155 | 0 |
| `data/eval/rag/report_2026-11-03.md` | 27 | 0 |
| `data/eval/rag/report_2026-11-04.md` | 28 | 0 |
| `data/eval/rag/review_template.md` | 27 | 0 |
| `data/knowledge/uploads/KF20261103001.md` | 35 | 0 |
| `data/knowledge/uploads/KF20261103002.md` | 5 | 0 |
| `data/knowledge/uploads/KF20261103003.md` | 5 | 0 |
| `data/knowledge/uploads/KF20261103004.md` | 5 | 0 |
| `data/knowledge/uploads/KF20261103005.md` | 5 | 0 |
| `data/knowledge/uploads/KF20261103006.md` | 5 | 0 |
| `data/knowledge/uploads/KF20261103007.txt` | 25 | 0 |
| `data/knowledge/uploads/KF20261104001.md` | 5 | 0 |
| `data/knowledge/uploads/KF20261104002.md` | 5 | 0 |
| `data/knowledge/uploads/KF20261104003.md` | 5 | 0 |
| `data/knowledge/uploads/KF20261104004.md` | 5 | 0 |
| `data/knowledge/uploads/KF20261104005.md` | 5 | 0 |
| `data/knowledge/uploads/KF20261104006.md` | 5 | 0 |
| `data/knowledge/uploads/KF20261104007.txt` | 1 | 0 |
| `data/knowledge/uploads/KF20261104008.txt` | 1 | 0 |
| `data/knowledge/uploads/KF20261104009.md` | 5 | 0 |
| `data/knowledge/uploads/KF20261104010.txt` | 1 | 0 |
| `data/knowledge/uploads/KF20261104011.txt` | 1 | 0 |
| `data/knowledge/uploads/KF20261104012.txt` | 1 | 0 |
| `data/knowledge/甘谷县农村公路养护管理办法.md` | 35 | 0 |
| `data/perception/detection_2025.csv` | 2141 | 0 |
| `data/perception/track_X101_20260412.gpx` | 41 | 0 |
| `db/init.sql` | 289 | 0 |
| `docs/道路智慧运维平台设计文档.md` | 1063 | 0 |
| `docs/项目验收报告.md` | 178 | 0 |
| `docs/验收记录_四阶段.md` | 361 | 0 |
| `frontend/index.html` | 13 | 0 |
| `frontend/package-lock.json` | 1736 | 0 |
| `frontend/package.json` | 24 | 0 |
| `frontend/src/App.vue` | 3 | 0 |
| `frontend/src/api/http.js` | 58 | 0 |
| `frontend/src/api/index.js` | 83 | 0 |
| `frontend/src/components/ChartCard.vue` | 40 | 0 |
| `frontend/src/components/PageHead.vue` | 20 | 0 |
| `frontend/src/components/StatusTag.vue` | 49 | 0 |
| `frontend/src/layout/AppLayout.vue` | 157 | 0 |
| `frontend/src/main.js` | 18 | 0 |
| `frontend/src/router/index.js` | 90 | 0 |
| `frontend/src/stores/auth.js` | 59 | 0 |
| `frontend/src/styles/global.css` | 162 | 0 |
| `frontend/src/views/AgentView.vue` | 294 | 0 |
| `frontend/src/views/AnalysisView.vue` | 282 | 0 |
| `frontend/src/views/DashboardView.vue` | 238 | 0 |
| `frontend/src/views/KnowledgeView.vue` | 563 | 0 |
| `frontend/src/views/LoginView.vue` | 176 | 0 |
| `frontend/src/views/OrdersView.vue` | 305 | 0 |
| `frontend/src/views/PlansView.vue` | 297 | 0 |
| `frontend/src/views/SystemView.vue` | 261 | 0 |
| `frontend/src/views/WorkbenchView.vue` | 602 | 0 |
| `frontend/vite.config.js` | 21 | 0 |
| `pyproject.toml` | 32 | 0 |
| `scripts/agent_model_evidence.py` | 252 | 0 |
| `scripts/dual_chain_degrade_check.py` | 147 | 0 |
| `scripts/eval.py` | 339 | 0 |
| `scripts/init_db.py` | 190 | 0 |
| `scripts/rag_eval.py` | 170 | 0 |
| `scripts/seed_common.py` | 333 | 0 |
| `scripts/seed_demo.py` | 454 | 0 |
| `scripts/smoke_test.py` | 245 | 0 |
| `scripts/start_mysql.ps1` | 103 | 0 |
| `uv.lock` | 853 | 0 |

### 2. docs: 验收记录版本标记改为可校验形式

- **Commit**：`527f9bb1652c501e280b3ba1c7b51ce4ad806d00`
- **作者**：wyf20867 `<3272587919@qq.com>`
- **时间**：2026-11-04 21:03:52 +0800
- **变更**：1 个文件，新增 1 行，删除 1 行

| 文件 | 新增 | 删除 |
|---|---:|---:|
| `docs/验收记录_四阶段.md` | 1 | 1 |

### 3. docs: 修正标签取提交号的命令写法

- **Commit**：`48b835923233ab3114e7b7874cddb109835528f2`
- **作者**：wyf20867 `<3272587919@qq.com>`
- **时间**：2026-11-04 21:04:05 +0800
- **变更**：1 个文件，新增 1 行，删除 1 行

| 文件 | 新增 | 删除 |
|---|---:|---:|
| `docs/验收记录_四阶段.md` | 1 | 1 |

### 4. chore: 上传资料目录不入库，避免运行时产物污染版本

- **Commit**：`e5e115a438a5d70a72645383f94808e35b179525`
- **作者**：wyf20867 `<3272587919@qq.com>`
- **时间**：2026-11-04 21:08:32 +0800
- **变更**：20 个文件，新增 3 行，删除 125 行

| 文件 | 新增 | 删除 |
|---|---:|---:|
| `.gitignore` | 3 | 0 |
| `data/knowledge/uploads/KF20261103001.md` | 0 | 35 |
| `data/knowledge/uploads/KF20261103002.md` | 0 | 5 |
| `data/knowledge/uploads/KF20261103003.md` | 0 | 5 |
| `data/knowledge/uploads/KF20261103004.md` | 0 | 5 |
| `data/knowledge/uploads/KF20261103005.md` | 0 | 5 |
| `data/knowledge/uploads/KF20261103006.md` | 0 | 5 |
| `data/knowledge/uploads/KF20261103007.txt` | 0 | 25 |
| `data/knowledge/uploads/KF20261104001.md` | 0 | 5 |
| `data/knowledge/uploads/KF20261104002.md` | 0 | 5 |
| `data/knowledge/uploads/KF20261104003.md` | 0 | 5 |
| `data/knowledge/uploads/KF20261104004.md` | 0 | 5 |
| `data/knowledge/uploads/KF20261104005.md` | 0 | 5 |
| `data/knowledge/uploads/KF20261104006.md` | 0 | 5 |
| `data/knowledge/uploads/KF20261104007.txt` | 0 | 1 |
| `data/knowledge/uploads/KF20261104008.txt` | 0 | 1 |
| `data/knowledge/uploads/KF20261104009.md` | 0 | 5 |
| `data/knowledge/uploads/KF20261104010.txt` | 0 | 1 |
| `data/knowledge/uploads/KF20261104011.txt` | 0 | 1 |
| `data/knowledge/uploads/KF20261104012.txt` | 0 | 1 |

### 5. fix(agent): 达到步数/预算上限时标记为部分成功并说明终止原因

- **Commit**：`568b1134bcb4c438707a0155eddb2242d304bdbb`
- **作者**：wyf20867 `<3272587919@qq.com>`
- **时间**：2026-11-04 21:11:53 +0800
- **变更**：4 个文件，新增 9 行，删除 1 行

| 文件 | 新增 | 删除 |
|---|---:|---:|
| `CHANGELOG.md` | 1 | 0 |
| `README.md` | 1 | 1 |
| `backend/app/services/agent.py` | 6 | 0 |
| `docs/项目验收报告.md` | 1 | 0 |

### 6. feat(rag): 引用返回原文全文，前端支持展开核对（R-09 证据可核验）

- **Commit**：`0bfd5bef77fca46f51d36bc0adc9caa557e706a4`
- **作者**：wyf20867 `<3272587919@qq.com>`
- **时间**：2026-11-04 21:20:51 +0800
- **变更**：5 个文件，新增 46 行，删除 1 行

| 文件 | 新增 | 删除 |
|---|---:|---:|
| `backend/app/services/agent.py` | 1 | 0 |
| `backend/app/services/knowledge.py` | 2 | 0 |
| `backend/tests/test_api.py` | 2 | 0 |
| `frontend/src/views/AgentView.vue` | 24 | 1 |
| `frontend/src/views/KnowledgeView.vue` | 17 | 0 |

### 7. fix(agent): 工具清单与系统提示词按角色生成，杜绝模型越权调用

- **Commit**：`cd80c4b793f641133ef230496be80ad64a44d775`
- **作者**：wyf20867 `<3272587919@qq.com>`
- **时间**：2026-11-04 21:33:32 +0800
- **变更**：7 个文件，新增 140 行，删除 35 行

| 文件 | 新增 | 删除 |
|---|---:|---:|
| `CHANGELOG.md` | 2 | 1 |
| `README.md` | 5 | 4 |
| `backend/app/services/agent.py` | 59 | 14 |
| `backend/tests/test_api.py` | 56 | 2 |
| `docs/项目验收报告.md` | 4 | 3 |
| `docs/验收记录_四阶段.md` | 8 | 8 |
| `scripts/smoke_test.py` | 6 | 3 |

### 8. feat: 甘谷云路 · 县域道路智慧运维平台（四阶段完整交付）

- **Commit**：`eeb11a39fe342929a74d30dc4eeabd073553f7a6`
- **作者**：wyf20867 `<3272587919@qq.com>`
- **时间**：2026-11-07 13:35:05 +0800
- **变更**：45 个文件，新增 4969 行，删除 2050 行

| 文件 | 新增 | 删除 |
|---|---:|---:|
| `.env.example` | 5 | 5 |
| `CHANGELOG.md` | 99 | 1 |
| `README.md` | 43 | 34 |
| `backend/app/api/__init__.py` | 2 | 0 |
| `backend/app/api/agent_api.py` | 106 | 12 |
| `backend/app/api/analytics.py` | 1 | 0 |
| `backend/app/api/knowledge_api.py` | 21 | 4 |
| `backend/app/api/platform_api.py` | 451 | 0 |
| `backend/app/core/config.py` | 8 | 4 |
| `backend/app/main.py` | 20 | 0 |
| `backend/app/models/entities.py` | 80 | 1 |
| `backend/app/schemas/__init__.py` | 40 | 3 |
| `backend/app/services/agent.py` | 112 | 48 |
| `backend/app/services/knowledge.py` | 55 | 6 |
| `backend/app/services/platform.py` | 438 | 0 |
| `backend/requirements.txt` | 0 | 1 |
| `backend/tests/test_api.py` | 31 | 10 |
| `data/eval/metrics/report.json` | 17 | 17 |
| `data/eval/metrics/report_2026-11-06.md` | 23 | 0 |
| `data/knowledge/甘谷县农村公路养护管理办法.md` | 0 | 35 |
| `db/init.sql` | 0 | 289 |
| `docs/迭代说明-项目三.md` | 151 | 0 |
| `docs/迭代说明-项目二.md` | 128 | 0 |
| `docs/迭代说明-项目四.md` | 96 | 0 |
| `docs/道路智慧运维平台设计文档.md` | 55 | 57 |
| `docs/项目验收报告.md` | 0 | 180 |
| `docs/验收记录_四阶段.md` | 139 | 295 |
| `frontend/src/api/index.js` | 28 | 0 |
| `frontend/src/layout/AppLayout.vue` | 333 | 120 |
| `frontend/src/router/index.js` | 36 | 18 |
| `frontend/src/styles/global.css` | 57 | 0 |
| `frontend/src/views/AgentView.vue` | 456 | 243 |
| `frontend/src/views/AnalysisView.vue` | 16 | 9 |
| `frontend/src/views/EvaluationView.vue` | 975 | 0 |
| `frontend/src/views/KnowledgeView.vue` | 354 | 489 |
| `frontend/src/views/ModelServiceView.vue` | 269 | 0 |
| `frontend/src/views/OrchestrationView.vue` | 208 | 0 |
| `frontend/src/views/WorkbenchView.vue` | 30 | 17 |
| `pyproject.toml` | 0 | 1 |
| `scripts/agent_model_evidence.py` | 7 | 4 |
| `scripts/eval.py` | 13 | 10 |
| `scripts/init_db.py` | 11 | 23 |
| `scripts/seed_demo.py` | 55 | 0 |
| `scripts/start_mysql.ps1` | 0 | 103 |
| `uv.lock` | 0 | 11 |

### 9. feat: 智能体外部工具与评估体系增强，接入巡查感知数据

- **Commit**：`69a7dd350260f79ce87139840cecc19cda78b905`
- **作者**：wyf20867 `<3272587919@qq.com>`
- **时间**：2026-11-13 14:07:11 +0800
- **变更**：46 个文件，新增 7420 行，删除 401 行

| 文件 | 新增 | 删除 |
|---|---:|---:|
| `.env.example` | 13 | 0 |
| `.gitignore` | 2 | 1 |
| `README.md` | 4 | 4 |
| `backend/app/api/__init__.py` | 4 | 0 |
| `backend/app/api/agent_api.py` | 227 | 4 |
| `backend/app/api/inspections.py` | 207 | 34 |
| `backend/app/api/knowledge_api.py` | 4 | 4 |
| `backend/app/api/mcp_api.py` | 475 | 0 |
| `backend/app/api/multi_agent_api.py` | 271 | 0 |
| `backend/app/api/system.py` | 62 | 2 |
| `backend/app/core/config.py` | 9 | 0 |
| `backend/app/main.py` | 1 | 0 |
| `backend/app/mcp/__init__.py` | 12 | 0 |
| `backend/app/mcp/client.py` | 240 | 0 |
| `backend/app/mcp/protocol.py` | 223 | 0 |
| `backend/app/mcp/registry.py` | 164 | 0 |
| `backend/app/mcp/server.py` | 486 | 0 |
| `backend/app/models/multi_agent_entities.py` | 86 | 0 |
| `backend/app/schemas/__init__.py` | 9 | 1 |
| `backend/app/services/agent.py` | 714 | 43 |
| `backend/app/services/attach.py` | 13 | 2 |
| `backend/app/services/knowledge.py` | 33 | 1 |
| `backend/app/services/llm.py` | 166 | 0 |
| `backend/app/services/multi_agent.py` | 669 | 0 |
| `backend/app/services/platform.py` | 263 | 27 |
| `backend/tests/test_api.py` | 12 | 4 |
| `data/eval/rag/questions.json` | 128 | 9 |
| `data/eval/rag/report.json` | 277 | 39 |
| `data/eval/rag/report_2026-11-11.md` | 45 | 0 |
| `data/eval/rag/review_template.md` | 22 | 5 |
| `frontend/src/api/index.js` | 8 | 1 |
| `frontend/src/layout/AppLayout.vue` | 64 | 2 |
| `frontend/src/router/index.js` | 16 | 4 |
| `frontend/src/views/AgentView.vue` | 395 | 25 |
| `frontend/src/views/AnalysisView.vue` | 26 | 5 |
| `frontend/src/views/EvaluationView.vue` | 396 | 41 |
| `frontend/src/views/KnowledgeView.vue` | 2 | 2 |
| `frontend/src/views/McpView.vue` | 607 | 0 |
| `frontend/src/views/MultiAgentView.vue` | 574 | 0 |
| `frontend/src/views/OrchestrationView.vue` | 5 | 4 |
| `frontend/src/views/OrdersView.vue` | 4 | 0 |
| `frontend/src/views/PlansView.vue` | 43 | 32 |
| `frontend/src/views/SystemView.vue` | 27 | 11 |
| `frontend/src/views/WorkbenchView.vue` | 267 | 92 |
| `frontend/vite.config.js` | 4 | 2 |
| `scripts/static_server.py` | 141 | 0 |

### 10. docs: 补充项目逐字稿（口稿）与 git 提交日志（提交材料）

- **Commit**：`906f5e921806d75627404bae888d29aee3d389db`
- **作者**：wyf20867 `<3272587919@qq.com>`
- **时间**：2026-11-13 14:22:27 +0800
- **变更**：2 个文件，新增 160 行，删除 0 行

| 文件 | 新增 | 删除 |
|---|---:|---:|
| `docs/git提交日志.txt` | 9 | 0 |
| `docs/项目口稿（逐字稿）.md` | 151 | 0 |

### 11. docs: 提交材料对齐智矿云结构（git日志双版 + 智能体流程图 + 清单）

- **Commit**：`570db78cceec349963141bf6389a7d5b006e1a26`
- **作者**：wyf20867 `<3272587919@qq.com>`
- **时间**：2026-11-13 14:43:56 +0800
- **变更**：6 个文件，新增 610 行，删除 9 行

| 文件 | 新增 | 删除 |
|---|---:|---:|
| `docs/git提交日志.txt` | 0 | 9 |
| `docs/项目口稿（逐字稿）.md => 提交材料/02-项目逐字稿/甘谷云路-项目逐字稿.md` | 0 | 0 |
| `提交材料/03-git日志/git-log-简表.md` | 28 | 0 |
| `提交材料/03-git日志/git-log.md` | 377 | 0 |
| `提交材料/04-智能体流程图/智能体流程图.md` | 175 | 0 |
| `提交材料/提交材料清单.md` | 30 | 0 |

### 12. docs: 提交材料目录重新编号（逐字稿/git日志/流程图 → 01/02/03）

- **Commit**：`66b91cfb48b4442cf9eb86c3d79d6d7a7b833f1b`
- **作者**：wyf20867 `<3272587919@qq.com>`
- **时间**：2026-11-13 14:54:38 +0800
- **变更**：5 个文件，新增 4 行，删除 4 行

| 文件 | 新增 | 删除 |
|---|---:|---:|
| `提交材料/{02-项目逐字稿 => 01-项目逐字稿}/甘谷云路-项目逐字稿.md` | 0 | 0 |
| `提交材料/{03-git日志 => 02-git日志}/git-log-简表.md` | 0 | 0 |
| `提交材料/{03-git日志 => 02-git日志}/git-log.md` | 0 | 0 |
| `提交材料/{04-智能体流程图 => 03-智能体流程图}/智能体流程图.md` | 0 | 0 |
| `提交材料/提交材料清单.md` | 4 | 4 |

### 13. fix(mcp): 工具调试页参数填充与中文展示

- **Commit**：`b36d1bd3a90e8351e4a88be854bc8e4f2b6ce0f2`
- **作者**：wyf20867 `<3272587919@qq.com>`
- **时间**：2026-11-13 16:10:58 +0800
- **变更**：3 个文件，新增 61 行，删除 8 行

| 文件 | 新增 | 删除 |
|---|---:|---:|
| `backend/app/mcp/registry.py` | 18 | 1 |
| `backend/app/services/agent.py` | 2 | 2 |
| `frontend/src/views/McpView.vue` | 41 | 5 |

### 14. feat(orchestration): 智能体编排页新增七大智能体架构选型对照

- **Commit**：`000389eb04566c09032834d46e5890765d27a5ba`
- **作者**：wyf20867 `<3272587919@qq.com>`
- **时间**：2026-11-13 16:11:04 +0800
- **变更**：1 个文件，新增 210 行，删除 1 行

| 文件 | 新增 | 删除 |
|---|---:|---:|
| `frontend/src/views/OrchestrationView.vue` | 210 | 1 |

### 15. docs: 更新 CHANGELOG（智能体七大架构 + MCP 工具页中文化）

- **Commit**：`dc52e1c5414106a01f0ea815b4f33ba3176ee46e`
- **作者**：wyf20867 `<3272587919@qq.com>`
- **时间**：2026-11-13 16:11:11 +0800
- **变更**：1 个文件，新增 16 行，删除 0 行

| 文件 | 新增 | 删除 |
|---|---:|---:|
| `CHANGELOG.md` | 16 | 0 |

### 16. docs: 更新 git 提交日志（完整版 + 简表，共 15 次提交）

- **Commit**：`f3cc51da090234c41b4fdc9465b58f1454b536a0`
- **作者**：wyf20867 `<3272587919@qq.com>`
- **时间**：2026-11-13 16:12:43 +0800
- **变更**：2 个文件，新增 100 行，删除 23 行

| 文件 | 新增 | 删除 |
|---|---:|---:|
| `提交材料/02-git日志/git-log-简表.md` | 8 | 2 |
| `提交材料/02-git日志/git-log.md` | 92 | 21 |

### 17. feat(deploy): 新增 Docker 容器化部署（前后端合一镜像 + compose 一键启动）

- **Commit**：`5a729ffb9687f5a730725fa83da0f1465082226b`
- **作者**：wyf20867 `<3272587919@qq.com>`
- **时间**：2026-11-13 16:24:20 +0800
- **变更**：5 个文件，新增 175 行，删除 0 行

| 文件 | 新增 | 删除 |
|---|---:|---:|
| `.dockerignore` | 26 | 0 |
| `Dockerfile` | 59 | 0 |
| `docker-compose.yml` | 45 | 0 |
| `nginx.docker.conf` | 31 | 0 |
| `start.sh` | 14 | 0 |

### 18. fix(deploy): 强制容器相关文件 LF 换行，避免 CRLF 导致容器内 sh 解析失败

- **Commit**：`4e1782b88cc32482fe2a00c24d4dd642ce999631`
- **作者**：wyf20867 `<3272587919@qq.com>`
- **时间**：2026-11-13 16:24:57 +0800
- **变更**：2 个文件，新增 22 行，删除 1 行

| 文件 | 新增 | 删除 |
|---|---:|---:|
| `.gitattributes` | 19 | 0 |
| `Dockerfile` | 3 | 1 |

### 19. docs: 补充 Docker 部署文档（README 启动步骤 / CHANGELOG / 提交材料清单）

- **Commit**：`bbb2bb630629cac4cf1bc4de244db240ae5ce8e4`
- **作者**：wyf20867 `<3272587919@qq.com>`
- **时间**：2026-11-13 16:25:24 +0800
- **变更**：3 个文件，新增 42 行，删除 0 行

| 文件 | 新增 | 删除 |
|---|---:|---:|
| `CHANGELOG.md` | 12 | 0 |
| `README.md` | 29 | 0 |
| `提交材料/提交材料清单.md` | 1 | 0 |

### 提交规范说明

- 采用 Conventional Commits 风格以 `feat / fix / docs / chore` 前缀标识；早期存在 `v1.0.0：...`、`fix(agent): ...` 等中文/混合信息，属正常开发记录，未做历史重写。
- 迭代阶段：项目初始化验收版本（11-04）→ 验收记录与 Agent 修正（11-04）→ 四阶段完整交付（11-07）→ 智能体外部工具与评估增强 + 感知接入（11-13）→ 提交材料补全（11-13）→ 智能体平台体验增强：MCP 工具页中文化与七大架构选型对照（11-13）→ 容器化部署交付（11-13）。
- 工作区中已存在并提交的源码包含单智能体链路、多智能体协同、MCP 工具协议、RAG 评估矩阵、巡查感知接入、智能体七大架构选型对照、Docker 前后端合一镜像等全部内容；本日志由 `git log` 实时导出，与远端一致。
