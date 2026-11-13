# 甘谷云路 · Git 提交日志（完整版）

> 仓库：`https://gitee.com/W_____W/ganguyunlu.git`（分支 `main`）
> 本文档由 `git log --date=iso` 逐次导出，记录 **21 次提交**（即导出时刻的仓库状态）；本文件自身的提交为第 22 次，未列入下表以避免自引用。
> 简表见同目录 `git-log-简表.md`。

---

## 一、提交总览

| 序号 | 提交 | 时间 | 作者 | 说明 | 文件数 | 增/删 |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | `7538d28` | 2026-11-04 21:03 | wyf20867 | v1.0.0：四阶段验收版本（FastAPI + RAG + Agent + 综合） | 118 | +22620/-0 |
| 2 | `527f9bb` | 2026-11-04 21:03 | wyf20867 | docs: 验收记录版本标记改为可校验形式 | 1 | +1/-1 |
| 3 | `48b8359` | 2026-11-04 21:04 | wyf20867 | docs: 修正标签取提交号的命令写法 | 1 | +1/-1 |
| 4 | `e5e115a` | 2026-11-04 21:08 | wyf20867 | chore: 上传资料目录不入库，避免运行时产物污染版本 | 20 | +3/-125 |
| 5 | `568b113` | 2026-11-04 21:11 | wyf20867 | fix(agent): 达到步数/预算上限时标记为部分成功并说明终止原因 | 4 | +9/-1 |
| 6 | `0bfd5be` | 2026-11-04 21:20 | wyf20867 | feat(rag): 引用返回原文全文，前端支持展开核对（R-09 证据可核验） | 5 | +46/-1 |
| 7 | `cd80c4b` | 2026-11-04 21:33 | wyf20867 | fix(agent): 工具清单与系统提示词按角色生成，杜绝模型越权调用 | 7 | +140/-35 |
| 8 | `eeb11a3` | 2026-11-07 13:35 | wyf20867 | feat: 甘谷云路 · 县域道路智慧运维平台（四阶段完整交付） | 45 | +4969/-2050 |
| 9 | `69a7dd3` | 2026-11-13 14:07 | wyf20867 | feat: 智能体外部工具与评估体系增强，接入巡查感知数据 | 46 | +7420/-401 |
| 10 | `906f5e9` | 2026-11-13 14:22 | wyf20867 | docs: 补充项目逐字稿（口稿）与 git 提交日志（提交材料） | 2 | +160/-0 |
| 11 | `570db78` | 2026-11-13 14:43 | wyf20867 | docs: 提交材料对齐智矿云结构（git日志双版 + 智能体流程图 + 清单） | 6 | +610/-9 |
| 12 | `66b91cf` | 2026-11-13 14:54 | wyf20867 | docs: 提交材料目录重新编号（逐字稿/git日志/流程图 → 01/02/03） | 5 | +4/-4 |
| 13 | `b36d1bd` | 2026-11-13 16:10 | wyf20867 | fix(mcp): 工具调试页参数填充与中文展示 | 3 | +61/-8 |
| 14 | `000389e` | 2026-11-13 16:11 | wyf20867 | feat(orchestration): 智能体编排页新增七大智能体架构选型对照 | 1 | +210/-1 |
| 15 | `dc52e1c` | 2026-11-13 16:11 | wyf20867 | docs: 更新 CHANGELOG（智能体七大架构 + MCP 工具页中文化） | 1 | +16/-0 |
| 16 | `f3cc51d` | 2026-11-13 16:12 | wyf20867 | docs: 更新 git 提交日志（完整版 + 简表，共 15 次提交） | 2 | +100/-23 |
| 17 | `5a729ff` | 2026-11-13 16:24 | wyf20867 | feat(deploy): 新增 Docker 容器化部署（前后端合一镜像 + compose 一键启动） | 5 | +175/-0 |
| 18 | `4e1782b` | 2026-11-13 16:24 | wyf20867 | fix(deploy): 强制容器相关文件 LF 换行，避免 CRLF 导致容器内 sh 解析失败 | 2 | +22/-1 |
| 19 | `bbb2bb6` | 2026-11-13 16:25 | wyf20867 | docs: 补充 Docker 部署文档（README 启动步骤 / CHANGELOG / 提交材料清单） | 3 | +42/-0 |
| 20 | `03d94c2` | 2026-11-13 16:26 | wyf20867 | docs: 更新 git 提交日志（纳入 Docker 容器化部署相关提交，共 18 次提交） | 2 | +65/-4 |
| 21 | `bb12b29` | 2026-11-13 16:32 | wyf20867 | docs(口稿): 逐字稿同步更新，补入七大架构选型讲解与 Docker 部署章节 | 3 | +80/-8 |

---

## 二、阶段划分

| 阶段 | 提交区间 | 次数 | 主要内容 |
| --- | --- | --- | --- |
| 阶段一：项目骨架与核心业务 | 第 1～3 次 | 3 | FastAPI + SQLite 后端骨架、JWT 鉴权、巡查/工单/路段/知识库等 CRUD、Vue3 前端页面 |
| 阶段二：大模型能力接入（Agent / RAG / MCP） | 第 4～8 次 | 5 | qwen-plus 接入、本地哈希向量 + BM25 混合检索、MCP 风格工具协议、单智能体工具调用链路 |
| 阶段三：多智能体协同与评估体系 | 第 9～12 次 | 4 | 协调 + 专业子 Agent + 审核的五角色协同、共享事实板、RAG 评估集与机器规则门禁 |
| 阶段四：验收补全与体验打磨 | 第 13～15 次 | 3 | 验收项 R-01~R-11 逐条补齐、模型服务管理、问答评估页、平台接口与端口冲突排查修复 |
| 阶段五：智能体平台体验增强（架构选型 / Docker 部署） | 第 16～21 次 | 6 | MCP 工具页中文化、智能体编排页七大架构选型对照、Docker 容器化一键部署、提交材料与文档同步 |

---

## 三、逐次提交明细

### 1. v1.0.0：四阶段验收版本（FastAPI + RAG + Agent + 综合）

- **Commit**：`7538d282ff299b95872d34e41cf6f345cd051345`（短号 `7538d28`）
- **时间**：2026-11-04 21:03:25 +0800
- **作者**：wyf20867 <3272587919@qq.com>
- **变更文件**：118 个

| 文件 | 新增 | 删除 |
| --- | --- | --- |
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
| `"data/knowledge/\347\224\230\350\260\267\345\216\277\345\206\234\346\235\221\345\205\254\350\267\257\345\205\273\346\212\244\347\256\241\347\220\206\345\212\236\346\263\225.md"` | 35 | 0 |
| `data/perception/detection_2025.csv` | 2141 | 0 |
| `data/perception/track_X101_20260412.gpx` | 41 | 0 |
| `db/init.sql` | 289 | 0 |
| `"docs/\351\201\223\350\267\257\346\231\272\346\205\247\350\277\220\347\273\264\345\271\263\345\217\260\350\256\276\350\256\241\346\226\207\346\241\243.md"` | 1063 | 0 |
| `"docs/\351\241\271\347\233\256\351\252\214\346\224\266\346\212\245\345\221\212.md"` | 178 | 0 |
| `"docs/\351\252\214\346\224\266\350\256\260\345\275\225_\345\233\233\351\230\266\346\256\265.md"` | 361 | 0 |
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

- **Commit**：`527f9bb1652c501e280b3ba1c7b51ce4ad806d00`（短号 `527f9bb`）
- **时间**：2026-11-04 21:03:52 +0800
- **作者**：wyf20867 <3272587919@qq.com>
- **变更文件**：1 个

| 文件 | 新增 | 删除 |
| --- | --- | --- |
| `"docs/\351\252\214\346\224\266\350\256\260\345\275\225_\345\233\233\351\230\266\346\256\265.md"` | 1 | 1 |

### 3. docs: 修正标签取提交号的命令写法

- **Commit**：`48b835923233ab3114e7b7874cddb109835528f2`（短号 `48b8359`）
- **时间**：2026-11-04 21:04:05 +0800
- **作者**：wyf20867 <3272587919@qq.com>
- **变更文件**：1 个

| 文件 | 新增 | 删除 |
| --- | --- | --- |
| `"docs/\351\252\214\346\224\266\350\256\260\345\275\225_\345\233\233\351\230\266\346\256\265.md"` | 1 | 1 |

### 4. chore: 上传资料目录不入库，避免运行时产物污染版本

- **Commit**：`e5e115a438a5d70a72645383f94808e35b179525`（短号 `e5e115a`）
- **时间**：2026-11-04 21:08:32 +0800
- **作者**：wyf20867 <3272587919@qq.com>
- **变更文件**：20 个

| 文件 | 新增 | 删除 |
| --- | --- | --- |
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

- **Commit**：`568b1134bcb4c438707a0155eddb2242d304bdbb`（短号 `568b113`）
- **时间**：2026-11-04 21:11:53 +0800
- **作者**：wyf20867 <3272587919@qq.com>
- **变更文件**：4 个

| 文件 | 新增 | 删除 |
| --- | --- | --- |
| `CHANGELOG.md` | 1 | 0 |
| `README.md` | 1 | 1 |
| `backend/app/services/agent.py` | 6 | 0 |
| `"docs/\351\241\271\347\233\256\351\252\214\346\224\266\346\212\245\345\221\212.md"` | 1 | 0 |

### 6. feat(rag): 引用返回原文全文，前端支持展开核对（R-09 证据可核验）

- **Commit**：`0bfd5bef77fca46f51d36bc0adc9caa557e706a4`（短号 `0bfd5be`）
- **时间**：2026-11-04 21:20:51 +0800
- **作者**：wyf20867 <3272587919@qq.com>
- **变更文件**：5 个

| 文件 | 新增 | 删除 |
| --- | --- | --- |
| `backend/app/services/agent.py` | 1 | 0 |
| `backend/app/services/knowledge.py` | 2 | 0 |
| `backend/tests/test_api.py` | 2 | 0 |
| `frontend/src/views/AgentView.vue` | 24 | 1 |
| `frontend/src/views/KnowledgeView.vue` | 17 | 0 |

### 7. fix(agent): 工具清单与系统提示词按角色生成，杜绝模型越权调用

- **Commit**：`cd80c4b793f641133ef230496be80ad64a44d775`（短号 `cd80c4b`）
- **时间**：2026-11-04 21:33:32 +0800
- **作者**：wyf20867 <3272587919@qq.com>
- **变更文件**：7 个

| 文件 | 新增 | 删除 |
| --- | --- | --- |
| `CHANGELOG.md` | 2 | 1 |
| `README.md` | 5 | 4 |
| `backend/app/services/agent.py` | 59 | 14 |
| `backend/tests/test_api.py` | 56 | 2 |
| `"docs/\351\241\271\347\233\256\351\252\214\346\224\266\346\212\245\345\221\212.md"` | 4 | 3 |
| `"docs/\351\252\214\346\224\266\350\256\260\345\275\225_\345\233\233\351\230\266\346\256\265.md"` | 8 | 8 |
| `scripts/smoke_test.py` | 6 | 3 |

### 8. feat: 甘谷云路 · 县域道路智慧运维平台（四阶段完整交付）

- **Commit**：`eeb11a39fe342929a74d30dc4eeabd073553f7a6`（短号 `eeb11a3`）
- **时间**：2026-11-07 13:35:05 +0800
- **作者**：wyf20867 <3272587919@qq.com>
- **变更文件**：45 个

| 文件 | 新增 | 删除 |
| --- | --- | --- |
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
| `"data/knowledge/\347\224\230\350\260\267\345\216\277\345\206\234\346\235\221\345\205\254\350\267\257\345\205\273\346\212\244\347\256\241\347\220\206\345\212\236\346\263\225.md"` | 0 | 35 |
| `db/init.sql` | 0 | 289 |
| `"docs/\350\277\255\344\273\243\350\257\264\346\230\216-\351\241\271\347\233\256\344\270\211.md"` | 151 | 0 |
| `"docs/\350\277\255\344\273\243\350\257\264\346\230\216-\351\241\271\347\233\256\344\272\214.md"` | 128 | 0 |
| `"docs/\350\277\255\344\273\243\350\257\264\346\230\216-\351\241\271\347\233\256\345\233\233.md"` | 96 | 0 |
| `"docs/\351\201\223\350\267\257\346\231\272\346\205\247\350\277\220\347\273\264\345\271\263\345\217\260\350\256\276\350\256\241\346\226\207\346\241\243.md"` | 55 | 57 |
| `"docs/\351\241\271\347\233\256\351\252\214\346\224\266\346\212\245\345\221\212.md"` | 0 | 180 |
| `"docs/\351\252\214\346\224\266\350\256\260\345\275\225_\345\233\233\351\230\266\346\256\265.md"` | 139 | 295 |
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

- **Commit**：`69a7dd350260f79ce87139840cecc19cda78b905`（短号 `69a7dd3`）
- **时间**：2026-11-13 14:07:11 +0800
- **作者**：wyf20867 <3272587919@qq.com>
- **变更文件**：46 个

| 文件 | 新增 | 删除 |
| --- | --- | --- |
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

- **Commit**：`906f5e921806d75627404bae888d29aee3d389db`（短号 `906f5e9`）
- **时间**：2026-11-13 14:22:27 +0800
- **作者**：wyf20867 <3272587919@qq.com>
- **变更文件**：2 个

| 文件 | 新增 | 删除 |
| --- | --- | --- |
| `"docs/git\346\217\220\344\272\244\346\227\245\345\277\227.txt"` | 9 | 0 |
| `"docs/\351\241\271\347\233\256\345\217\243\347\250\277\357\274\210\351\200\220\345\255\227\347\250\277\357\274\211.md"` | 151 | 0 |

### 11. docs: 提交材料对齐智矿云结构（git日志双版 + 智能体流程图 + 清单）

- **Commit**：`570db78cceec349963141bf6389a7d5b006e1a26`（短号 `570db78`）
- **时间**：2026-11-13 14:43:56 +0800
- **作者**：wyf20867 <3272587919@qq.com>
- **变更文件**：6 个

| 文件 | 新增 | 删除 |
| --- | --- | --- |
| `"docs/git\346\217\220\344\272\244\346\227\245\345\277\227.txt"` | 0 | 9 |
| `"docs/\351\241\271\347\233\256\345\217\243\347\250\277\357\274\210\351\200\220\345\255\227\347\250\277\357\274\211.md" => "\346\217\220\344\272\244\346\235\220\346\226\231/02-\351\241\271\347\233\256\351\200\220\345\255\227\347\250\277/\347\224\230\350\260\267\344\272\221\350\267\257-\351\241\271\347\233\256\351\200\220\345\255\227\347\250\277.md"` | 0 | 0 |
| `"\346\217\220\344\272\244\346\235\220\346\226\231/03-git\346\227\245\345\277\227/git-log-\347\256\200\350\241\250.md"` | 28 | 0 |
| `"\346\217\220\344\272\244\346\235\220\346\226\231/03-git\346\227\245\345\277\227/git-log.md"` | 377 | 0 |
| `"\346\217\220\344\272\244\346\235\220\346\226\231/04-\346\231\272\350\203\275\344\275\223\346\265\201\347\250\213\345\233\276/\346\231\272\350\203\275\344\275\223\346\265\201\347\250\213\345\233\276.md"` | 175 | 0 |
| `"\346\217\220\344\272\244\346\235\220\346\226\231/\346\217\220\344\272\244\346\235\220\346\226\231\346\270\205\345\215\225.md"` | 30 | 0 |

### 12. docs: 提交材料目录重新编号（逐字稿/git日志/流程图 → 01/02/03）

- **Commit**：`66b91cfb48b4442cf9eb86c3d79d6d7a7b833f1b`（短号 `66b91cf`）
- **时间**：2026-11-13 14:54:38 +0800
- **作者**：wyf20867 <3272587919@qq.com>
- **变更文件**：5 个

| 文件 | 新增 | 删除 |
| --- | --- | --- |
| `"\346\217\220\344\272\244\346\235\220\346\226\231/02-\351\241\271\347\233\256\351\200\220\345\255\227\347\250\277/\347\224\230\350\260\267\344\272\221\350\267\257-\351\241\271\347\233\256\351\200\220\345\255\227\347\250\277.md" => "\346\217\220\344\272\244\346\235\220\346\226\231/01-\351\241\271\347\233\256\351\200\220\345\255\227\347\250\277/\347\224\230\350\260\267\344\272\221\350\267\257-\351\241\271\347\233\256\351\200\220\345\255\227\347\250\277.md"` | 0 | 0 |
| `"\346\217\220\344\272\244\346\235\220\346\226\231/03-git\346\227\245\345\277\227/git-log-\347\256\200\350\241\250.md" => "\346\217\220\344\272\244\346\235\220\346\226\231/02-git\346\227\245\345\277\227/git-log-\347\256\200\350\241\250.md"` | 0 | 0 |
| `"\346\217\220\344\272\244\346\235\220\346\226\231/03-git\346\227\245\345\277\227/git-log.md" => "\346\217\220\344\272\244\346\235\220\346\226\231/02-git\346\227\245\345\277\227/git-log.md"` | 0 | 0 |
| `"\346\217\220\344\272\244\346\235\220\346\226\231/04-\346\231\272\350\203\275\344\275\223\346\265\201\347\250\213\345\233\276/\346\231\272\350\203\275\344\275\223\346\265\201\347\250\213\345\233\276.md" => "\346\217\220\344\272\244\346\235\220\346\226\231/03-\346\231\272\350\203\275\344\275\223\346\265\201\347\250\213\345\233\276/\346\231\272\350\203\275\344\275\223\346\265\201\347\250\213\345\233\276.md"` | 0 | 0 |
| `"\346\217\220\344\272\244\346\235\220\346\226\231/\346\217\220\344\272\244\346\235\220\346\226\231\346\270\205\345\215\225.md"` | 4 | 4 |

### 13. fix(mcp): 工具调试页参数填充与中文展示

- **Commit**：`b36d1bd3a90e8351e4a88be854bc8e4f2b6ce0f2`（短号 `b36d1bd`）
- **时间**：2026-11-13 16:10:58 +0800
- **作者**：wyf20867 <3272587919@qq.com>
- **变更文件**：3 个

| 文件 | 新增 | 删除 |
| --- | --- | --- |
| `backend/app/mcp/registry.py` | 18 | 1 |
| `backend/app/services/agent.py` | 2 | 2 |
| `frontend/src/views/McpView.vue` | 41 | 5 |

### 14. feat(orchestration): 智能体编排页新增七大智能体架构选型对照

- **Commit**：`000389eb04566c09032834d46e5890765d27a5ba`（短号 `000389e`）
- **时间**：2026-11-13 16:11:04 +0800
- **作者**：wyf20867 <3272587919@qq.com>
- **变更文件**：1 个

| 文件 | 新增 | 删除 |
| --- | --- | --- |
| `frontend/src/views/OrchestrationView.vue` | 210 | 1 |

### 15. docs: 更新 CHANGELOG（智能体七大架构 + MCP 工具页中文化）

- **Commit**：`dc52e1c5414106a01f0ea815b4f33ba3176ee46e`（短号 `dc52e1c`）
- **时间**：2026-11-13 16:11:11 +0800
- **作者**：wyf20867 <3272587919@qq.com>
- **变更文件**：1 个

| 文件 | 新增 | 删除 |
| --- | --- | --- |
| `CHANGELOG.md` | 16 | 0 |

### 16. docs: 更新 git 提交日志（完整版 + 简表，共 15 次提交）

- **Commit**：`f3cc51da090234c41b4fdc9465b58f1454b536a0`（短号 `f3cc51d`）
- **时间**：2026-11-13 16:12:43 +0800
- **作者**：wyf20867 <3272587919@qq.com>
- **变更文件**：2 个

| 文件 | 新增 | 删除 |
| --- | --- | --- |
| `"\346\217\220\344\272\244\346\235\220\346\226\231/02-git\346\227\245\345\277\227/git-log-\347\256\200\350\241\250.md"` | 8 | 2 |
| `"\346\217\220\344\272\244\346\235\220\346\226\231/02-git\346\227\245\345\277\227/git-log.md"` | 92 | 21 |

### 17. feat(deploy): 新增 Docker 容器化部署（前后端合一镜像 + compose 一键启动）

- **Commit**：`5a729ffb9687f5a730725fa83da0f1465082226b`（短号 `5a729ff`）
- **时间**：2026-11-13 16:24:20 +0800
- **作者**：wyf20867 <3272587919@qq.com>
- **变更文件**：5 个

| 文件 | 新增 | 删除 |
| --- | --- | --- |
| `.dockerignore` | 26 | 0 |
| `Dockerfile` | 59 | 0 |
| `docker-compose.yml` | 45 | 0 |
| `nginx.docker.conf` | 31 | 0 |
| `start.sh` | 14 | 0 |

### 18. fix(deploy): 强制容器相关文件 LF 换行，避免 CRLF 导致容器内 sh 解析失败

- **Commit**：`4e1782b88cc32482fe2a00c24d4dd642ce999631`（短号 `4e1782b`）
- **时间**：2026-11-13 16:24:57 +0800
- **作者**：wyf20867 <3272587919@qq.com>
- **变更文件**：2 个

| 文件 | 新增 | 删除 |
| --- | --- | --- |
| `.gitattributes` | 19 | 0 |
| `Dockerfile` | 3 | 1 |

### 19. docs: 补充 Docker 部署文档（README 启动步骤 / CHANGELOG / 提交材料清单）

- **Commit**：`bbb2bb630629cac4cf1bc4de244db240ae5ce8e4`（短号 `bbb2bb6`）
- **时间**：2026-11-13 16:25:24 +0800
- **作者**：wyf20867 <3272587919@qq.com>
- **变更文件**：3 个

| 文件 | 新增 | 删除 |
| --- | --- | --- |
| `CHANGELOG.md` | 12 | 0 |
| `README.md` | 29 | 0 |
| `"\346\217\220\344\272\244\346\235\220\346\226\231/\346\217\220\344\272\244\346\235\220\346\226\231\346\270\205\345\215\225.md"` | 1 | 0 |

### 20. docs: 更新 git 提交日志（纳入 Docker 容器化部署相关提交，共 18 次提交）

- **Commit**：`03d94c2f682083aec1a3a2e2e9d9126e6318055f`（短号 `03d94c2`）
- **时间**：2026-11-13 16:26:16 +0800
- **作者**：wyf20867 <3272587919@qq.com>
- **变更文件**：2 个

| 文件 | 新增 | 删除 |
| --- | --- | --- |
| `"\346\217\220\344\272\244\346\235\220\346\226\231/02-git\346\227\245\345\277\227/git-log-\347\256\200\350\241\250.md"` | 6 | 1 |
| `"\346\217\220\344\272\244\346\235\220\346\226\231/02-git\346\227\245\345\277\227/git-log.md"` | 59 | 3 |

### 21. docs(口稿): 逐字稿同步更新，补入七大架构选型讲解与 Docker 部署章节

- **Commit**：`bb12b295de44f9587484aa97e58209205eab5d7e`（短号 `bb12b29`）
- **时间**：2026-11-13 16:32:02 +0800
- **作者**：wyf20867 <3272587919@qq.com>
- **变更文件**：3 个

| 文件 | 新增 | 删除 |
| --- | --- | --- |
| `CHANGELOG.md` | 10 | 0 |
| `"\346\217\220\344\272\244\346\235\220\346\226\231/01-\351\241\271\347\233\256\351\200\220\345\255\227\347\250\277/\347\224\230\350\260\267\344\272\221\350\267\257-\351\241\271\347\233\256\351\200\220\345\255\227\347\250\277.md"` | 69 | 7 |
| `"\346\217\220\344\272\244\346\235\220\346\226\231/\346\217\220\344\272\244\346\235\220\346\226\231\346\270\205\345\215\225.md"` | 1 | 1 |

---

> 共 21 次提交，统计与 Gitee 仓库 Commits 页一致。
