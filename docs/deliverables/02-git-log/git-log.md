# 甘谷云路 · Git 提交日志（完整版）

> 仓库：`https://gitee.com/W_____W/ganguyunlu.git`（分支 `main`）
> 本文档由 `git log --date=iso` 逐次导出，记录 **35 次提交**（导出时刻状态）。
> 简表见同目录 `git-log-简表.md`。
> 说明：导出本文档自身的提交发生在本次记录之后，不计入下表。

## 一、提交总览

| # | 提交 | 日期 | 作者 | 主题 | 变更文件 |
|---|---|---|---|---|---|
| 1 | `7538d28` | 2026-11-04 | wyf20867 | v1.0.0：四阶段验收版本（FastAPI + RAG + Agent + 综合） | 118 |
| 2 | `527f9bb` | 2026-11-04 | wyf20867 | docs: 验收记录版本标记改为可校验形式 | 1 |
| 3 | `48b8359` | 2026-11-04 | wyf20867 | docs: 修正标签取提交号的命令写法 | 1 |
| 4 | `e5e115a` | 2026-11-04 | wyf20867 | chore: 上传资料目录不入库，避免运行时产物污染版本 | 20 |
| 5 | `568b113` | 2026-11-04 | wyf20867 | fix(agent): 达到步数/预算上限时标记为部分成功并说明终止原因 | 4 |
| 6 | `0bfd5be` | 2026-11-04 | wyf20867 | feat(rag): 引用返回原文全文，前端支持展开核对（R-09 证据可核验） | 5 |
| 7 | `cd80c4b` | 2026-11-04 | wyf20867 | fix(agent): 工具清单与系统提示词按角色生成，杜绝模型越权调用 | 7 |
| 8 | `eeb11a3` | 2026-11-07 | wyf20867 | feat: 甘谷云路 · 县域道路智慧运维平台（四阶段完整交付） | 45 |
| 9 | `69a7dd3` | 2026-11-13 | wyf20867 | feat: 智能体外部工具与评估体系增强，接入巡查感知数据 | 46 |
| 10 | `906f5e9` | 2026-11-13 | wyf20867 | docs: 补充项目逐字稿（口稿）与 git 提交日志（提交材料） | 2 |
| 11 | `570db78` | 2026-11-13 | wyf20867 | docs: 提交材料对齐智矿云结构（git日志双版 + 智能体流程图 + 清单） | 6 |
| 12 | `66b91cf` | 2026-11-13 | wyf20867 | docs: 提交材料目录重新编号（逐字稿/git日志/流程图 → 01/02/03） | 5 |
| 13 | `b36d1bd` | 2026-11-13 | wyf20867 | fix(mcp): 工具调试页参数填充与中文展示 | 3 |
| 14 | `000389e` | 2026-11-13 | wyf20867 | feat(orchestration): 智能体编排页新增七大智能体架构选型对照 | 1 |
| 15 | `dc52e1c` | 2026-11-13 | wyf20867 | docs: 更新 CHANGELOG（智能体七大架构 + MCP 工具页中文化） | 1 |
| 16 | `f3cc51d` | 2026-11-13 | wyf20867 | docs: 更新 git 提交日志（完整版 + 简表，共 15 次提交） | 2 |
| 17 | `5a729ff` | 2026-11-13 | wyf20867 | feat(deploy): 新增 Docker 容器化部署（前后端合一镜像 + compose 一键启动） | 5 |
| 18 | `4e1782b` | 2026-11-13 | wyf20867 | fix(deploy): 强制容器相关文件 LF 换行，避免 CRLF 导致容器内 sh 解析失败 | 2 |
| 19 | `bbb2bb6` | 2026-11-13 | wyf20867 | docs: 补充 Docker 部署文档（README 启动步骤 / CHANGELOG / 提交材料清单） | 3 |
| 20 | `03d94c2` | 2026-11-13 | wyf20867 | docs: 更新 git 提交日志（纳入 Docker 容器化部署相关提交，共 18 次提交） | 2 |
| 21 | `bb12b29` | 2026-11-13 | wyf20867 | docs(口稿): 逐字稿同步更新，补入七大架构选型讲解与 Docker 部署章节 | 3 |
| 22 | `7da86f2` | 2026-11-13 | wyf20867 | docs: 更新 git 提交日志（纳入口稿更新与 Docker 部署相关提交，共 22 次提交） | 2 |
| 23 | `58b2128` | 2026-11-13 | wyf20867 | refactor(data): 数据三分法 —— 固件资产归位、评测资产独立、与 DATA_DIR 解耦 | 21 |
| 24 | `bc5bdca` | 2026-11-13 | wyf20867 | refactor(scripts): scripts 按职责分层为 setup / seed / quality / dev | 11 |
| 25 | `0a878df` | 2026-11-13 | wyf20867 | refactor(backend): schemas 按业务域拆分 + adapters 改名为 parsers + 测试按域拆分 | 17 |
| 26 | `112c226` | 2026-11-13 | wyf20867 | chore(repo): 清理运行时残留、修正忽略边界、交付物目录英文化 | 9 |
| 27 | `17e2d33` | 2026-11-13 | wyf20867 | docs: 新增目录结构规约与统一任务入口，同步全部路径引用 | 9 |
| 28 | `e7826b8` | 2026-11-13 | wyf20867 | chore(backend): 移除 adapters/ 旧路径（内容已迁至 parsers/） | 1 |
| 29 | `d33d9d1` | 2026-11-13 | wyf20867 | docs(口稿): 提交次数对齐为 30 次，并补入「目录结构规约」交付项 | 1 |
| 30 | `19f0d53` | 2026-11-13 | wyf20867 | docs: 更新 git 提交日志（纳入目录架构整改，共 30 次提交） | 2 |
| 31 | `b777a72` | 2026-11-13 | wyf20867 | docs(口稿): 按口稿要求 v1.1 重写为三铁律范式 | 2 |
| 32 | `6cf21e0` | 2026-11-13 | wyf20867 | docs: 更新 git 提交日志（纳入口稿重写，共 31 次提交） | 2 |
| 33 | `fd2114e` | 2026-11-17 | wyf20867 | style(frontend): 重构全站视觉系统，收敛品牌色系与页面层次 | 20 |
| 34 | `414d078` | 2026-11-18 | wyf20867 | fix(docker): 修复构建时 sed 引用不存在的 nginx.docker.conf 导致镜像构建失败 | 1 |
| 35 | `4dd893f` | 2026-11-18 | wyf20867 | fix(knowledge): 内置规范可见与统计口径统一，权限菜单改为路由单一来源 | 6 |

## 二、阶段划分

| 阶段 | 提交序号 | 主题 |
|---|---|---|
| 阶段一 · 立项与骨架 | 1–3 | 见上表 |
| 阶段二 · 业务功能补全 | 4–6 | 见上表 |
| 阶段三 · 智能体与 RAG 能力 | 7–11 | 见上表 |
| 阶段四 · 验收与交付补全 | 12–17 | 见上表 |
| 阶段五 · 智能体平台体验增强与目录架构整改 | 18–31 | 见上表 |
| 阶段六 · 全站视觉重构与交付修复 | 32–35 | 见上表 |

---

## 三、逐次提交明细

### 1. v1.0.0：四阶段验收版本（FastAPI + RAG + Agent + 综合）

- **提交**：`7538d282ff299b95872d34e41cf6f345cd051345`（`7538d28`）
- **作者**：wyf20867 <3272587919@qq.com>
- **时间**：2026-11-04 21:03:25 +0800
- **变更**：118 个文件，+22620 / -0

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

- **提交**：`527f9bb1652c501e280b3ba1c7b51ce4ad806d00`（`527f9bb`）
- **作者**：wyf20867 <3272587919@qq.com>
- **时间**：2026-11-04 21:03:52 +0800
- **变更**：1 个文件，+1 / -1

| 文件 | 新增 | 删除 |
|---|---:|---:|
| `docs/验收记录_四阶段.md` | 1 | 1 |

### 3. docs: 修正标签取提交号的命令写法

- **提交**：`48b835923233ab3114e7b7874cddb109835528f2`（`48b8359`）
- **作者**：wyf20867 <3272587919@qq.com>
- **时间**：2026-11-04 21:04:05 +0800
- **变更**：1 个文件，+1 / -1

| 文件 | 新增 | 删除 |
|---|---:|---:|
| `docs/验收记录_四阶段.md` | 1 | 1 |

### 4. chore: 上传资料目录不入库，避免运行时产物污染版本

- **提交**：`e5e115a438a5d70a72645383f94808e35b179525`（`e5e115a`）
- **作者**：wyf20867 <3272587919@qq.com>
- **时间**：2026-11-04 21:08:32 +0800
- **变更**：20 个文件，+3 / -125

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

- **提交**：`568b1134bcb4c438707a0155eddb2242d304bdbb`（`568b113`）
- **作者**：wyf20867 <3272587919@qq.com>
- **时间**：2026-11-04 21:11:53 +0800
- **变更**：4 个文件，+9 / -1

| 文件 | 新增 | 删除 |
|---|---:|---:|
| `CHANGELOG.md` | 1 | 0 |
| `README.md` | 1 | 1 |
| `backend/app/services/agent.py` | 6 | 0 |
| `docs/项目验收报告.md` | 1 | 0 |

### 6. feat(rag): 引用返回原文全文，前端支持展开核对（R-09 证据可核验）

- **提交**：`0bfd5bef77fca46f51d36bc0adc9caa557e706a4`（`0bfd5be`）
- **作者**：wyf20867 <3272587919@qq.com>
- **时间**：2026-11-04 21:20:51 +0800
- **变更**：5 个文件，+46 / -1

| 文件 | 新增 | 删除 |
|---|---:|---:|
| `backend/app/services/agent.py` | 1 | 0 |
| `backend/app/services/knowledge.py` | 2 | 0 |
| `backend/tests/test_api.py` | 2 | 0 |
| `frontend/src/views/AgentView.vue` | 24 | 1 |
| `frontend/src/views/KnowledgeView.vue` | 17 | 0 |

### 7. fix(agent): 工具清单与系统提示词按角色生成，杜绝模型越权调用

- **提交**：`cd80c4b793f641133ef230496be80ad64a44d775`（`cd80c4b`）
- **作者**：wyf20867 <3272587919@qq.com>
- **时间**：2026-11-04 21:33:32 +0800
- **变更**：7 个文件，+140 / -35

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

- **提交**：`eeb11a39fe342929a74d30dc4eeabd073553f7a6`（`eeb11a3`）
- **作者**：wyf20867 <3272587919@qq.com>
- **时间**：2026-11-07 13:35:05 +0800
- **变更**：45 个文件，+4969 / -2050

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

- **提交**：`69a7dd350260f79ce87139840cecc19cda78b905`（`69a7dd3`）
- **作者**：wyf20867 <3272587919@qq.com>
- **时间**：2026-11-13 14:07:11 +0800
- **变更**：46 个文件，+7420 / -401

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

- **提交**：`906f5e921806d75627404bae888d29aee3d389db`（`906f5e9`）
- **作者**：wyf20867 <3272587919@qq.com>
- **时间**：2026-11-13 14:22:27 +0800
- **变更**：2 个文件，+160 / -0

| 文件 | 新增 | 删除 |
|---|---:|---:|
| `docs/git提交日志.txt` | 9 | 0 |
| `docs/项目口稿（逐字稿）.md` | 151 | 0 |

### 11. docs: 提交材料对齐智矿云结构（git日志双版 + 智能体流程图 + 清单）

- **提交**：`570db78cceec349963141bf6389a7d5b006e1a26`（`570db78`）
- **作者**：wyf20867 <3272587919@qq.com>
- **时间**：2026-11-13 14:43:56 +0800
- **变更**：6 个文件，+610 / -9

| 文件 | 新增 | 删除 |
|---|---:|---:|
| `docs/git提交日志.txt` | 0 | 9 |
| `docs/项目口稿（逐字稿）.md => 提交材料/02-项目逐字稿/甘谷云路-项目逐字稿.md` | 0 | 0 |
| `提交材料/03-git日志/git-log-简表.md` | 28 | 0 |
| `提交材料/03-git日志/git-log.md` | 377 | 0 |
| `提交材料/04-智能体流程图/智能体流程图.md` | 175 | 0 |
| `提交材料/提交材料清单.md` | 30 | 0 |

### 12. docs: 提交材料目录重新编号（逐字稿/git日志/流程图 → 01/02/03）

- **提交**：`66b91cfb48b4442cf9eb86c3d79d6d7a7b833f1b`（`66b91cf`）
- **作者**：wyf20867 <3272587919@qq.com>
- **时间**：2026-11-13 14:54:38 +0800
- **变更**：5 个文件，+4 / -4

| 文件 | 新增 | 删除 |
|---|---:|---:|
| `提交材料/{02-项目逐字稿 => 01-项目逐字稿}/甘谷云路-项目逐字稿.md` | 0 | 0 |
| `提交材料/{03-git日志 => 02-git日志}/git-log-简表.md` | 0 | 0 |
| `提交材料/{03-git日志 => 02-git日志}/git-log.md` | 0 | 0 |
| `提交材料/{04-智能体流程图 => 03-智能体流程图}/智能体流程图.md` | 0 | 0 |
| `提交材料/提交材料清单.md` | 4 | 4 |

### 13. fix(mcp): 工具调试页参数填充与中文展示

- **提交**：`b36d1bd3a90e8351e4a88be854bc8e4f2b6ce0f2`（`b36d1bd`）
- **作者**：wyf20867 <3272587919@qq.com>
- **时间**：2026-11-13 16:10:58 +0800
- **变更**：3 个文件，+61 / -8

| 文件 | 新增 | 删除 |
|---|---:|---:|
| `backend/app/mcp/registry.py` | 18 | 1 |
| `backend/app/services/agent.py` | 2 | 2 |
| `frontend/src/views/McpView.vue` | 41 | 5 |

### 14. feat(orchestration): 智能体编排页新增七大智能体架构选型对照

- **提交**：`000389eb04566c09032834d46e5890765d27a5ba`（`000389e`）
- **作者**：wyf20867 <3272587919@qq.com>
- **时间**：2026-11-13 16:11:04 +0800
- **变更**：1 个文件，+210 / -1

| 文件 | 新增 | 删除 |
|---|---:|---:|
| `frontend/src/views/OrchestrationView.vue` | 210 | 1 |

### 15. docs: 更新 CHANGELOG（智能体七大架构 + MCP 工具页中文化）

- **提交**：`dc52e1c5414106a01f0ea815b4f33ba3176ee46e`（`dc52e1c`）
- **作者**：wyf20867 <3272587919@qq.com>
- **时间**：2026-11-13 16:11:11 +0800
- **变更**：1 个文件，+16 / -0

| 文件 | 新增 | 删除 |
|---|---:|---:|
| `CHANGELOG.md` | 16 | 0 |

### 16. docs: 更新 git 提交日志（完整版 + 简表，共 15 次提交）

- **提交**：`f3cc51da090234c41b4fdc9465b58f1454b536a0`（`f3cc51d`）
- **作者**：wyf20867 <3272587919@qq.com>
- **时间**：2026-11-13 16:12:43 +0800
- **变更**：2 个文件，+100 / -23

| 文件 | 新增 | 删除 |
|---|---:|---:|
| `提交材料/02-git日志/git-log-简表.md` | 8 | 2 |
| `提交材料/02-git日志/git-log.md` | 92 | 21 |

### 17. feat(deploy): 新增 Docker 容器化部署（前后端合一镜像 + compose 一键启动）

- **提交**：`5a729ffb9687f5a730725fa83da0f1465082226b`（`5a729ff`）
- **作者**：wyf20867 <3272587919@qq.com>
- **时间**：2026-11-13 16:24:20 +0800
- **变更**：5 个文件，+175 / -0

| 文件 | 新增 | 删除 |
|---|---:|---:|
| `.dockerignore` | 26 | 0 |
| `Dockerfile` | 59 | 0 |
| `docker-compose.yml` | 45 | 0 |
| `nginx.docker.conf` | 31 | 0 |
| `start.sh` | 14 | 0 |

### 18. fix(deploy): 强制容器相关文件 LF 换行，避免 CRLF 导致容器内 sh 解析失败

- **提交**：`4e1782b88cc32482fe2a00c24d4dd642ce999631`（`4e1782b`）
- **作者**：wyf20867 <3272587919@qq.com>
- **时间**：2026-11-13 16:24:57 +0800
- **变更**：2 个文件，+22 / -1

| 文件 | 新增 | 删除 |
|---|---:|---:|
| `.gitattributes` | 19 | 0 |
| `Dockerfile` | 3 | 1 |

### 19. docs: 补充 Docker 部署文档（README 启动步骤 / CHANGELOG / 提交材料清单）

- **提交**：`bbb2bb630629cac4cf1bc4de244db240ae5ce8e4`（`bbb2bb6`）
- **作者**：wyf20867 <3272587919@qq.com>
- **时间**：2026-11-13 16:25:24 +0800
- **变更**：3 个文件，+42 / -0

| 文件 | 新增 | 删除 |
|---|---:|---:|
| `CHANGELOG.md` | 12 | 0 |
| `README.md` | 29 | 0 |
| `提交材料/提交材料清单.md` | 1 | 0 |

### 20. docs: 更新 git 提交日志（纳入 Docker 容器化部署相关提交，共 18 次提交）

- **提交**：`03d94c2f682083aec1a3a2e2e9d9126e6318055f`（`03d94c2`）
- **作者**：wyf20867 <3272587919@qq.com>
- **时间**：2026-11-13 16:26:16 +0800
- **变更**：2 个文件，+65 / -4

| 文件 | 新增 | 删除 |
|---|---:|---:|
| `提交材料/02-git日志/git-log-简表.md` | 6 | 1 |
| `提交材料/02-git日志/git-log.md` | 59 | 3 |

### 21. docs(口稿): 逐字稿同步更新，补入七大架构选型讲解与 Docker 部署章节

- **提交**：`bb12b295de44f9587484aa97e58209205eab5d7e`（`bb12b29`）
- **作者**：wyf20867 <3272587919@qq.com>
- **时间**：2026-11-13 16:32:02 +0800
- **变更**：3 个文件，+80 / -8

| 文件 | 新增 | 删除 |
|---|---:|---:|
| `CHANGELOG.md` | 10 | 0 |
| `提交材料/01-项目逐字稿/甘谷云路-项目逐字稿.md` | 69 | 7 |
| `提交材料/提交材料清单.md` | 1 | 1 |

### 22. docs: 更新 git 提交日志（纳入口稿更新与 Docker 部署相关提交，共 22 次提交）

- **提交**：`7da86f268d17201f874d2d061532d5db90c04c57`（`7da86f2`）
- **作者**：wyf20867 <3272587919@qq.com>
- **时间**：2026-11-13 16:33:29 +0800
- **变更**：2 个文件，+230 / -172

| 文件 | 新增 | 删除 |
|---|---:|---:|
| `提交材料/02-git日志/git-log-简表.md` | 51 | 34 |
| `提交材料/02-git日志/git-log.md` | 179 | 138 |

### 23. refactor(data): 数据三分法 —— 固件资产归位、评测资产独立、与 DATA_DIR 解耦

- **提交**：`58b2128443f17c363c05a6b02007ebbc5fc96935`（`58b2128`）
- **作者**：wyf20867 <3272587919@qq.com>
- **时间**：2026-11-13 17:16:45 +0800
- **变更**：21 个文件，+57 / -10

| 文件 | 新增 | 删除 |
|---|---:|---:|
| `backend/app/api/analytics.py` | 1 | 1 |
| `backend/app/api/inspections.py` | 5 | 2 |
| `backend/app/api/knowledge_api.py` | 3 | 2 |
| `backend/app/core/config.py` | 6 | 0 |
| `backend/app/resources/knowledge/甘谷县农村公路养护管理办法.md` | 35 | 0 |
| `{data => backend/app/resources}/perception/detection_2025.csv` | 0 | 0 |
| `{data => backend/app/resources}/perception/track_X101_20260412.gpx` | 0 | 0 |
| `backend/app/services/attach.py` | 4 | 3 |
| `backend/app/services/pci.py` | 3 | 2 |
| `{data/eval => eval}/agent/degrade_20261103_150302.json` | 0 | 0 |
| `{data/eval => eval}/agent/run_20261103_150401.json` | 0 | 0 |
| `{data/eval => eval}/metrics/report.json` | 0 | 0 |
| `{data/eval => eval}/metrics/report_2026-11-03.md` | 0 | 0 |
| `{data/eval => eval}/metrics/report_2026-11-04.md` | 0 | 0 |
| `{data/eval => eval}/metrics/report_2026-11-06.md` | 0 | 0 |
| `{data/eval => eval}/rag/questions.json` | 0 | 0 |
| `{data/eval => eval}/rag/report.json` | 0 | 0 |
| `{data/eval => eval}/rag/report_2026-11-03.md` | 0 | 0 |
| `{data/eval => eval}/rag/report_2026-11-04.md` | 0 | 0 |
| `{data/eval => eval}/rag/report_2026-11-11.md` | 0 | 0 |
| `{data/eval => eval}/rag/review_template.md` | 0 | 0 |

### 24. refactor(scripts): scripts 按职责分层为 setup / seed / quality / dev

- **提交**：`bc5bdcada4a0d78f1a57ff2e995c472b486c9091`（`bc5bdca`）
- **作者**：wyf20867 <3272587919@qq.com>
- **时间**：2026-11-13 17:16:53 +0800
- **变更**：11 个文件，+232 / -29

| 文件 | 新增 | 删除 |
|---|---:|---:|
| `scripts/{ => dev}/static_server.py` | 0 | 0 |
| `scripts/dev/task.py` | 193 | 0 |
| `scripts/{ => quality}/agent_model_evidence.py` | 6 | 5 |
| `scripts/{ => quality}/dual_chain_degrade_check.py` | 4 | 3 |
| `scripts/{ => quality}/eval.py` | 4 | 4 |
| `scripts/{ => quality}/rag_eval.py` | 7 | 6 |
| `scripts/{ => quality}/smoke_test.py` | 0 | 0 |
| `scripts/{ => seed}/seed_common.py` | 0 | 0 |
| `scripts/{ => seed}/seed_demo.py` | 9 | 6 |
| `scripts/{ => setup}/init_db.py` | 7 | 3 |
| `start.sh` | 2 | 2 |

### 25. refactor(backend): schemas 按业务域拆分 + adapters 改名为 parsers + 测试按域拆分

- **提交**：`0a878dfe55b74d00c540cafe82b42cf51e830ef4`（`0a878df`）
- **作者**：wyf20867 <3272587919@qq.com>
- **时间**：2026-11-13 17:17:01 +0800
- **变更**：17 个文件，+1416 / -1182

| 文件 | 新增 | 删除 |
|---|---:|---:|
| `backend/app/parsers/__init__.py` | 1 | 0 |
| `backend/app/parsers/track_gpx.py` | 40 | 0 |
| `backend/app/schemas/__init__.py` | 105 | 383 |
| `backend/app/schemas/agent.py` | 68 | 0 |
| `backend/app/schemas/auth.py` | 50 | 0 |
| `backend/app/schemas/base.py` | 24 | 0 |
| `backend/app/schemas/inspection.py` | 121 | 0 |
| `backend/app/schemas/knowledge.py` | 93 | 0 |
| `backend/app/schemas/road.py` | 32 | 0 |
| `backend/app/schemas/work_order.py` | 42 | 0 |
| `backend/tests/conftest.py` | 60 | 0 |
| `backend/tests/test_agent.py` | 387 | 0 |
| `backend/tests/test_api.py` | 0 | 799 |
| `backend/tests/test_business.py` | 109 | 0 |
| `backend/tests/test_extractor.py` | 88 | 0 |
| `backend/tests/test_infra.py` | 26 | 0 |
| `backend/tests/test_knowledge_rag.py` | 170 | 0 |

### 26. chore(repo): 清理运行时残留、修正忽略边界、交付物目录英文化

- **提交**：`112c2267c68c0af2709bb4683a66bea0fb17fa79`（`112c226`）
- **作者**：wyf20867 <3272587919@qq.com>
- **时间**：2026-11-13 17:17:25 +0800
- **变更**：9 个文件，+31 / -41

| 文件 | 新增 | 删除 |
|---|---:|---:|
| `.dockerignore` | 4 | 1 |
| `.gitattributes` | 1 | 0 |
| `.gitignore` | 19 | 16 |
| `.vscode/settings.json` | 0 | 17 |
| `{提交材料/01-项目逐字稿 => deliverables/01-script}/甘谷云路-项目逐字稿.md` | 3 | 3 |
| `{提交材料/02-git日志 => deliverables/02-git-log}/git-log-简表.md` | 0 | 0 |
| `{提交材料/02-git日志 => deliverables/02-git-log}/git-log.md` | 0 | 0 |
| `{提交材料/03-智能体流程图 => deliverables/03-agent-flow}/智能体流程图.md` | 0 | 0 |
| `提交材料/提交材料清单.md => deliverables/README.md` | 4 | 4 |

### 27. docs: 新增目录结构规约与统一任务入口，同步全部路径引用

- **提交**：`17e2d33679f2b7e5b9b2d0049d1f70975e497c6f`（`17e2d33`）
- **作者**：wyf20867 <3272587919@qq.com>
- **时间**：2026-11-13 17:17:33 +0800
- **变更**：9 个文件，+408 / -106

| 文件 | 新增 | 删除 |
|---|---:|---:|
| `CHANGELOG.md` | 42 | 0 |
| `Makefile` | 75 | 0 |
| `README.md` | 70 | 46 |
| `docs/迭代说明-项目三.md` | 5 | 5 |
| `docs/迭代说明-项目二.md` | 5 | 5 |
| `docs/迭代说明-项目四.md` | 7 | 7 |
| `docs/道路智慧运维平台设计文档.md` | 23 | 23 |
| `docs/项目目录结构.md` | 161 | 0 |
| `docs/验收记录_四阶段.md` | 20 | 20 |

### 28. chore(backend): 移除 adapters/ 旧路径（内容已迁至 parsers/）

- **提交**：`e7826b857d8209388ec9f80659e37160f62a5752`（`e7826b8`）
- **作者**：wyf20867 <3272587919@qq.com>
- **时间**：2026-11-13 17:17:42 +0800
- **变更**：1 个文件，+0 / -40

| 文件 | 新增 | 删除 |
|---|---:|---:|
| `backend/app/adapters/track_gpx.py` | 0 | 40 |

### 29. docs(口稿): 提交次数对齐为 30 次，并补入「目录结构规约」交付项

- **提交**：`d33d9d1d6ebc80d61095fd035a31fa36429a796f`（`d33d9d1`）
- **作者**：wyf20867 <3272587919@qq.com>
- **时间**：2026-11-13 17:18:26 +0800
- **变更**：1 个文件，+2 / -1

| 文件 | 新增 | 删除 |
|---|---:|---:|
| `deliverables/01-script/甘谷云路-项目逐字稿.md` | 2 | 1 |

### 30. docs: 更新 git 提交日志（纳入目录架构整改，共 30 次提交）

- **提交**：`19f0d53bc46215fb6631a82b1c45a00e62febae5`（`19f0d53`）
- **作者**：wyf20867 <3272587919@qq.com>
- **时间**：2026-11-13 17:19:03 +0800
- **变更**：2 个文件，+219 / -44

| 文件 | 新增 | 删除 |
|---|---:|---:|
| `deliverables/02-git-log/git-log-简表.md` | 17 | 1 |
| `deliverables/02-git-log/git-log.md` | 202 | 43 |

### 31. docs(口稿): 按口稿要求 v1.1 重写为三铁律范式

- **提交**：`b777a7222f612d0f560bebd1a084faea5456fe67`（`b777a72`）
- **作者**：wyf20867 <3272587919@qq.com>
- **时间**：2026-11-13 17:59:00 +0800
- **变更**：2 个文件，+417 / -145

| 文件 | 新增 | 删除 |
|---|---:|---:|
| `deliverables/01-script/甘谷云路-项目逐字稿.md` | 415 | 143 |
| `deliverables/README.md` | 2 | 2 |

### 32. docs: 更新 git 提交日志（纳入口稿重写，共 31 次提交）

- **提交**：`6cf21e03fe3a5bd9614874da213fc525f6c7dc36`（`6cf21e0`）
- **作者**：wyf20867 <3272587919@qq.com>
- **时间**：2026-11-13 17:59:50 +0800
- **变更**：2 个文件，+215 / -229

| 文件 | 新增 | 删除 |
|---|---:|---:|
| `deliverables/02-git-log/git-log-简表.md` | 35 | 68 |
| `deliverables/02-git-log/git-log.md` | 180 | 161 |

### 33. style(frontend): 重构全站视觉系统，收敛品牌色系与页面层次

- **提交**：`fd2114eb2faede2941221826a7be118d84649c53`（`fd2114e`）
- **作者**：wyf20867 <3272587919@qq.com>
- **时间**：2026-11-17 18:29:39 +0800
- **变更**：20 个文件，+1428 / -529
- **附注**：同时纳入权限菜单单一来源改造（路由 meta 派生侧栏，无权限页面不再显示）。

| 文件 | 新增 | 删除 |
|---|---:|---:|
| `docs/项目目录结构.md` | 1 | 0 |
| `frontend/src/layout/AppLayout.vue` | 151 | 162 |
| `frontend/src/router/index.js` | 6 | 83 |
| `frontend/src/router/nav.js` | 81 | 0 |
| `frontend/src/router/routes.js` | 100 | 0 |
| `frontend/src/styles/global.css` | 528 | 92 |
| `frontend/src/views/AgentView.vue` | 76 | 14 |
| `frontend/src/views/AnalysisView.vue` | 45 | 15 |
| `frontend/src/views/DashboardView.vue` | 99 | 46 |
| `frontend/src/views/EvaluationView.vue` | 10 | 5 |
| `frontend/src/views/KnowledgeView.vue` | 34 | 5 |
| `frontend/src/views/LoginView.vue` | 173 | 37 |
| `frontend/src/views/McpView.vue` | 11 | 11 |
| `frontend/src/views/ModelServiceView.vue` | 1 | 1 |
| `frontend/src/views/MultiAgentView.vue` | 32 | 12 |
| `frontend/src/views/OrchestrationView.vue` | 14 | 14 |
| `frontend/src/views/OrdersView.vue` | 32 | 13 |
| `frontend/src/views/PlansView.vue` | 6 | 6 |
| `frontend/src/views/SystemView.vue` | 16 | 1 |
| `frontend/src/views/WorkbenchView.vue` | 12 | 12 |

### 34. fix(docker): 修复构建时 sed 引用不存在的 nginx.docker.conf 导致镜像构建失败

- **提交**：`414d0782bcb3d8cbd37fa9bff9d428059b58d472`（`414d078`）
- **作者**：wyf20867 <3272587919@qq.com>
- **时间**：2026-11-18 14:29:11 +0800
- **变更**：1 个文件，+3 / -2

| 文件 | 新增 | 删除 |
|---|---:|---:|
| `Dockerfile` | 3 | 2 |

### 35. fix(knowledge): 内置规范可见与统计口径统一，权限菜单改为路由单一来源

- **提交**：`4dd893fca58f90f3c6a42bc3a2108dad8c6fe1a1`（`4dd893f`）
- **作者**：wyf20867 <3272587919@qq.com>
- **时间**：2026-11-18 15:21:01 +0800
- **变更**：6 个文件，+258 / -10

| 文件 | 新增 | 删除 |
|---|---:|---:|
| `CHANGELOG.md` | 16 | 0 |
| `backend/app/api/knowledge_api.py` | 4 | 0 |
| `deliverables/02-git-log/git-log-简表.md` | 4 | 1 |
| `deliverables/02-git-log/git-log.md` | 59 | 1 |
| `frontend/src/layout/AppLayout.vue` | 2 | 1 |
| `frontend/src/views/KnowledgeView.vue` | 173 | 7 |
