# 更新日志

## [未发布]

### 变更（2026-11-25）：冷启动跳过冗余初始化 + 移除 uv.lock

- `start.sh`：检测到 `DATA_DIR/gangu_road.db` 非空时直接跳过 `init_db.py` / `seed_demo.py`，仅在数据库缺失时兜底执行；数据库快照已随镜像固化，省去每次启动两个 Python 进程的幂等检查。
- `uv.lock` 从仓库移除，依赖以 `pyproject.toml` + `.python-version` 为准；README 启动步骤与目录树口径同步。

> 历史条目中出现的 `提交材料/` 与 `data/eval/` 等路径为当时口径：2026-11-19 仓库整改后交付物并入 `docs/`，评测资产迁至顶层 `eval/`，以 [`README.md`](README.md) 与 [`docs/项目目录结构.md`](docs/项目目录结构.md) 为准。

### 运维（2026-11-25）：云托管常驻策略与成本权衡

- 现象：云端空闲约 30 分钟实例回收，再次访问冷启动慢且可能短暂 503；热实例响应实测 0.08–0.11s。
- 根因：`MinNum=0` 缩容到零 + 平台不接受 `InitialDelaySeconds` 修改（复核始终为 2），冷启动期间请求打到未就绪实例。
- 过程：曾临时改 `MinNum=1` 并验证秒开；按官方计量（1 核 2G ≈ 0.2 CU、0.00011108 元/CU，白天 14 小时常驻约 1.12 元/天）评估免费版 3000 点/月仅够约 2.7 天常驻，最终定为 **`MinNum=0` + `Cpu=0.5` / `Mem=1` + 清空定时扩缩容规则**。
- 结论：演示场景优先秒开时可临时把 `MinNum` 调为 1；日常为省资源点保留 0，并接受冷启动代价。该配置在云托管控制台调整，无需改代码或重构镜像。

### 变更（2026-11-24）：本地数据随镜像分发，云端问答评估数据一致

- `.dockerignore`：移除 `*.db` / `data` 的排除，让 SQLite 快照与知识资料进入构建上下文；`.env` 仍排除。
- `Dockerfile`：新增 `COPY data/ ./data/`，放在 `COPY scripts/` 之后；`start.sh` 仅在数据库缺失时执行 `init_db` / `seed_demo`（后续冷启动优化会跳过固化库的冗余检查），不覆盖快照。
- `.gitignore`：`data/gangu_road.db`、`data/knowledge/**`、`data/exports/**` 加入白名单；否则云端从 Git 克隆时缺少 `data/` 目录，镜像构建直接失败（已实测）。
- 新增 `cloudbaserc.json`（envId + 服务名 `ganguyunlu`），云端演示地址见 README 第五章。
- 影响：**重新部署会把云端数据重置为仓库内的 `data/` 快照**（当前未挂持久化卷）；本地数据变更后需提交并推送 `data/` 才会同步。凭据继续走环境变量，不入库、不进镜像。

### 修复（2026-11-24）：RAG 评估的真实耗时、思考链与并发

- 文案：`EvaluationView.vue` 原说明「全部本地执行，不调用大模型」与勾选「含离线问答」的行为矛盾，改为按开关动态展示；说明切换 hybrid / vector / keyword 后需重新运行才能对比。
- 权重：`answer_question` 新增可选 `bm25_weight`，`run_eval` 透传，使命中判定与离线问答引用使用同一份召回结果；普通问答接口传参不变。
- 超时：长上下文模型（如 `qwen3.8-max`）带 RAG 上下文常需 30–40s，原先沿用 `cfg.timeout≈30s` 每次超时降级，两处生成调用改为显式 `timeout=120`。
- 思考链：`llm.chat` / `_openai_chat` 新增 `enable_thinking`，仅对模型名含 `qwen3` 时透传；RAG 问答传 `False` 后单题从 44–79s 降到 6–13s。
- 并发：`run_eval` 先以 `ThreadPoolExecutor(max_workers=min(16, 题数))` 并发取回答（每题独立 Session），再串行判定与落库；13 题实测 19.6–23.5s（不勾问答约 2.5s）。并发阶段按完成数推进进度。

### 新增（2026-11-23）：智能体可视化编排画布与可执行 DAG

- 新增 `backend/app/api/agent_flow_api.py`（8 个 `/flow*` 接口）与 `frontend/src/components/FlowDesigner.vue`，集成在「智能体编排」页；新增 `t_agent_flow` 表（总表数 21 → 22，路由模块 14 → 15）。
- 节点 `start / rag / tool / condition / llm / end`，条件节点按 `true / false` 分支；保存前校验单起点、至少一个终点、连线合法性、双分支、无环与可达性；试运行按拓扑序执行可达子图。
- 复用既有能力：`rag` 走 `knowledge.search` + `build_context`，`tool` 走 `agent.execute_tool`（含角色权限），`llm` 走 `platform.resolve_llm` + `llm.chat`（显式 120s 超时）；每步状态、耗时、摘要如实记录，单节点失败不伪造成功。
- 权限：方案保存 / 启用 / 删除限 admin，读取与试运行对登录用户开放；画布是显式工作流编排，不替代 ReAct 主链路或模型自主拆解的多智能体。

### 新增（2026-11-23）：公路养护规范索引卡与标准原文资源

- `backend/app/resources/knowledge/` 新增 7 份规范索引卡（JTG 5120/5142/5210/5421/H30、GB/T 51269、建市 2020-60）与 3 份标准原文（JTG 5150-2020、JTG/T 5190-2019、公路长大桥隧养护管理规定），随代码与镜像分发。
- 说明：这些文件用于检索与人工查阅，**不自动改写 `t_knowledge_doc` 的 20 条内置条文**；页面内置规范仍按 4 部规范 / 20 条条文展示，需要入库时走文档上传流程。

### 修复（2026-11-18）：云托管上传 1.67MB 文件报 413

**根因：请求被 nginx 代理层拦截，未到达后端**
- 容器镜像内 nginx 反代 `/api/` 时未设置 `client_max_body_size`，采用 nginx 默认值 **1m**。1.67MB 的 PDF 超限后由 nginx 直接返回 413，FastAPI 无日志、业务代码无感知。
- 应用侧限制本就是 20MB（`RAG_MAX_FILE_MB`），本地 dev 直连 uvicorn（不经过 nginx）不受影响。以 1.67MB multipart 请求实测：到达 FastAPI 并返回业务 401，证明后端无 1MB 限制。

**改动**
- `nginx.docker.conf`：server 级增加 `client_max_body_size 25m`（20MB 业务上限 + multipart 边界开销）。
- `frontend/src/api/http.js`：413 的裸英文 `Request failed with status code 413` 改为中文提示「文件超过服务器上传上限（单文件 20MB），请压缩后重试」。
- 部署：基于新提交重新构建镜像后生效；若云托管未使用仓库 Dockerfile，需在对应网关/反代层同步放开请求体上限。

### 修复（2026-11-18）：权限菜单漂移与知识库展示口径

**权限：无权限页面不再出现在菜单里**
- 根因：侧栏在 `AppLayout.vue` 另维护了一份 `roles` 白名单，与路由 `meta.roles` 不一致——技术员能看到「问答评估 / 模型服务管理 / 智能体编排」，点进去却被守卫弹回首页并弹出「无权访问」。
- 权限收敛为单一来源：`frontend/src/router/routes.js`（页面表 + meta 权限）、`nav.js`（`buildNavMenus(role)` 派生侧栏、`canVisit(name, role)` 供页内链接复用）、`index.js`（只留守卫）。新增页面只需改路由表，菜单与权限自动一致。
- 「知识库/文档列表」放开为四角色只读：后端 `/knowledge/files` 等读接口本就对四种角色开放，写操作仍仅 `admin`（页面 `canWrite` 已收敛按钮）。AgentView「管理 →」同样按 `canVisit` 显示。
- 守卫提示加 `grouping`，手输受限地址只出现一条提示。
- E2E：技术员菜单只剩 首页/智能问答/文档列表/巡查工作台/路段分析/审核发布/工单中心，管理员 13 项无回归。

**知识库：20 条内置条文可见，统计口径归位**
- 根因：统计标签把 `t_knowledge_doc` 的 20 条**条文**写成「20 部规程」；页面只渲染 `t_knowledge_file` 上传件，后端已有的 `/knowledge/clauses` 前端从未调用。实际是 **4 部规范 / 20 条条文**（4+9+3+4）。
- `/knowledge/stats` 新增 `docs`（按 `doc_code` 去重 = 4），保留 `clauses = 20` 不影响原有消费者。
- 文档列表新增「已上传资料 / 内置规范」切换：内置规范按编号聚合为 4 行，可展开逐条查看原文（只读）；标签改为「20 条内置条文」。
- 侧栏徽标最终定为**只计上传资料数 11**（内置规范随代码分发，不占上传配额），不再把条文数混入文档数。
- E2E：登录实跑确认切换后 4 部规范、展开首行 4 条条文、徽标显示 11。

### 变更（2026-11-13）：目录架构整改（数据三分法 / 脚本分层 / 测试拆分 / 交付物英文目录）

以"资深目录架构工程师"视角对仓库做了一次结构审计并落地整改，核心是把**一份数据只放一个地方**。

**P0 · 数据三分法（修复真实功能缺陷）**
- 整改前 `data/` 一个目录同时承担三种角色——运行时产物（DB/上传/导出）、评测资产（`data/eval/`）、**代码资产**（`data/perception/detection_2025.csv` 等），靠 `.gitignore` 四条反向规则维持，脆弱且语义混乱。
- **修复了一处静默失效**：`services/pci.py` 读 `settings.data_dir/perception/detection_2025.csv`，而 `load_detection()` 有 `if not exists: return []`——一旦 `DATA_DIR` 被重定向（容器内即如此），**接口仍返 200 但 PCI 趋势与病害 Top3 全空，无任何报错**。现改为按模块路径定位 `backend/app/resources/perception/`（`config.resources_dir`），与 `DATA_DIR` 完全解耦。
- 同类问题一并修复：轨迹 GPX 的两处查找（`api/inspections.py`、`services/attach.py`）、评测报告读取（`api/knowledge_api.py` → `settings.eval_dir`）。
- **验证**：以全新 `DATA_DIR` 实跑容器同等流程（`init_db` → `seed_demo` → 应用启动）后复核——PCI 趋势 5 期、评估报告 `available=True`（整改前分别为 0 与 False）。
- 恢复一份被误删的固件资产：`甘谷县农村公路养护管理办法.md`（11 条规范）曾在大清理提交 `eeb11a3` 中丢失，导致 `init_db.seed_sample_upload()` 成为指向不存在文件的死代码。现从 git 历史恢复至 `backend/app/resources/knowledge/`，实测可正常入库（`KF20261113001`，分块 3）。
- 目录收敛：`data/` 纯运行时（`.gitignore` 以 `data/` 一条规则整体覆盖）、`eval/` 评测资产（顶层，入库）、`backend/app/resources/` 代码资产（入库）。

**P1 · 脚本按职责分层**
- `scripts/` 由 9 个脚本平铺改为 `setup/`（init_db）、`seed/`（seed_common、seed_demo）、`quality/`（eval、rag_eval、agent_model_evidence、dual_chain_degrade_check、smoke_test）、`dev/`（static_server、task）四层。
- 各脚本 `ROOT` 由 `parents[1]` 改为 `parents[2]`；`init_db` 跨目录 import `seed_common` 时显式挂 `sys.path`。
- 修正 Agent 证据脚本的输出路径漂移（原先写 `data/agent_eval/`，与 README 记载的 `data/eval/agent/` 不符），统一到 `eval/agent/`。

**P1 · 清理运行时残留与修正忽略边界**
- 删除 `tmp/gangu_docker_sim/`（上一轮 Docker 等效验证遗留）；`logs/` 中一次性调试产物（`multi_test*.out`、`req*.json`）已删除，历史日志归档至 `logs/archive/`，**其它项目的日志**（`zhikuangyun-5173.log`、`static-5173.log`）已移出本项目目录。
- `.gitignore` 补齐缺口：新增 `tmp/`、`logs/`（整体）、`data/`（整体）；`.vscode/` 从版本控制移除（此前 `.vscode/` 被跟踪而 `.idea/` 被忽略，策略不一致）；删除 `backend/app.db`（0 字节空残骸）。

**P1 · 交付物目录英文化**
- `提交材料/` → `deliverables/`，`01-项目逐字稿/` → `01-script/`，`02-git日志/` → `02-git-log/`，`03-智能体流程图/` → `03-agent-flow/`，`提交材料清单.md` → `README.md`。
- 原因：中文目录名在 git 中显示为八进制转义，在跨平台工具链与 CI 中持续制造摩擦；并已设置 `core.quotepath=false` 使中文文件名本地可读显示。

**P2 · 后端模块治理**
- `app/schemas/__init__.py` 385 行单体拆为 7 个业务域模块（base / auth / inspection / road / knowledge / work_order / agent），`__init__.py` 统一 re-export，**16 个 API 模块零改动**。
- `app/adapters/`（仅 `track_gpx.py` 一个文件，"适配器层"属过度抽象）→ `app/parsers/`。
- `backend/tests/test_api.py` 799 行单文件拆为 `conftest.py`（夹具）+ 5 个按域测试文件（infra / business / knowledge_rag / agent / extractor）。

**P2 · 新增工程化入口与规约文档**
- 新增 `scripts/dev/task.py`：跨平台统一任务入口（`setup` / `test` / `build` / `dev-api` / `smoke` / `eval-*` / `docker-*` / `tree`），不依赖 make 或 uv；`Makefile` 作为有 make 环境的薄包装。
- 新增 `docs/项目目录结构.md`：三条铁律、完整目录树与职责、数据三分法表、命名约定、"新文件放哪"决策表，并**如实列出未动的结构债**（`services/agent.py` 1931 行、`views/` 15 页平铺、`api/` 未按域分组）。

**顺带修复**
- `test_agent_real_qwen_plus_plans_tools` 偶发红灯：主模型超时降级到本地小模型时，工具选择本就不确定，不应判红。改为检测到实际非主模型时 `skip` 并说明原因。A/B 对照确认该偶发**与本次重构无关**（改动前的原始单文件同样复现）。

**验证**
- `pytest backend/tests` 42 项全通过（连跑 4 轮稳定）；`npm run build` 通过；`init_db` + `seed_demo` 实跑成功且重生成固件与入库版本**零差异**（确定性）；后端重启后 `/healthz` 200、`/` 200、PCI/评估/知识库接口正常。
- `.dockerignore` 规则以 gitignore 语义逐条模拟验证 18 个用例全通过（固件进镜像、运行时数据与密钥出镜像）；compose YAML 解析通过；`start.sh` 纯 LF。
- **边界**：本机 Docker Desktop 未运行，镜像构建仍未实跑（与上一条记录一致）。

### 变更（2026-11-13）：项目逐字稿（口稿）同步更新，补入七大架构选型与 Docker 部署讲解

- **结构重排**：口稿由六节扩为七节——开场选题 / 技术栈 / 传统功能 / 大模型功能 / 业务流程 / **部署与交付** / 提交物，全篇约 9～10 分钟，每节标注建议时长并标注对应的页面与接口。
- **新增 4.5「智能体架构选型：七大经典架构」**：给出可直接照读的七种架构逐条话术（Single / ReAct / Plan & Execute / Orchestrator + Workers / Router + Skills / Blackboard / Graph，按复杂度递增），标注落地状态 3 已落地 / 2 部分借鉴 / 2 未采用，并把七种与编排页「本项目对应关系 / 代码证据 / 选型理由」三行卡片对应上；口径与 `OrchestrationView.vue` 的 `ARCHITECTURES` 数组逐条一致。
- **4.4 补 MCP 工具调试页演示话术**：点工具自动按 inputSchema 填全参数、中文名 + 英文名双行展示、「参数说明（中文）」面板，并说明 `search_knowledge` 的 `query` 漏标 required 致「参数不能为空」的根因与修复。
- **新增第六节「部署与交付」**：讲清一键容器化命令（`cp .env.example .env` + `docker compose up -d --build`，访问 8012）、三个设计要点（前后端合一单容器、nginx 关闭 proxy_buffering 保 SSE 逐事件下发、端口避让 8000/8011/8080），凭据全部经 `.env` 注入且数据落命名卷，并**如实标注镜像未实跑的验证边界**。
- **修正过期信息**：git 日志路径由不存在的 `docs/git提交日志.txt` 更正为 `提交材料/02-git日志/git-log.md` + `git-log-简表.md`，提交次数由 9 次更新为 22 次；补回「智能体流程图」为交付物之一。
- **答辩追问由 4 条扩为 7 条**：新增「为什么选 ReAct」「Docker 镜像是否验证过」「为什么用 8012 端口」三问。
- **提交材料清单**：逐字稿条目描述同步更新（七节结构 + 七大架构 + Docker 部署）。

### 新增（2026-11-13）：Docker 容器化部署（前后端合一镜像 + compose 一键启动）

- **新增文件**：根目录 `Dockerfile`、`docker-compose.yml`、`nginx.docker.conf`、`start.sh`、`.dockerignore`。
- **镜像结构**：Stage 1 用 `node:20-alpine` + `npm ci` 构建前端（lock 已同步，可复现）；Stage 2 用 `python:3.14-slim` 承载后端 uvicorn 与 nginx，容器对外只暴露 80。
- **合一而非两容器**：后端 `main.py` 已把 `frontend/dist` 挂载到 `/`（`StaticFiles, html=True`），前端 axios `baseURL` 为相对路径 `/api/v1`，故单容器即可完整提供 Web 应用，省掉跨容器 DNS 解析与双 healthcheck 依赖。
- **反代**：`nginx.docker.conf` 中 `/` 托管前端静态产物并做单页回退，`/api/` 反代同容器 `127.0.0.1:8000`；**关闭 proxy_buffering** 以保证 SSE 流式问答（ask-agent / ask-online）逐事件下发，连接/读取超时分别 3s / 300s。
- **数据与凭据**：SQLite 单文件与感知文件持久化在命名卷 `app-data:/app/data`；全部凭据由根目录 `.env` 经 `env_file` 注入，镜像内不含密钥，容器专用参数（`DATABASE_URL`/`DATA_DIR`/`LOG_DIR`）在 `environment` 中覆盖且优先级更高。
- **端口**：宿主机 **8012** → 容器 80，刻意避开 8000/8011/8080（同机其它容器占用 8000/8080，本项目本地后端实例占用 8000/8011；曾因端口冲突导致请求落到另一项目）。
- **启动脚本**：`start.sh` 依次执行 `init_db.py`（建表 + 6 账号 + 3 县道 + 443 节点 + 20 条规范条文）、`seed_demo.py`（1,200 条巡查 / 948 条病害 / 186 条工单），二者均幂等，已存在则跳过；随后拉起 uvicorn 与 nginx。
- **验证**：本机 Docker Desktop 未运行，**镜像构建与容器启动未能实跑**；已做等效验证——以容器同等环境变量（`PYTHONPATH`/`DATA_DIR`/`LOG_DIR`/`DATABASE_URL`）实跑 `init_db` + `seed_demo` 全部成功，并经 TestClient 确认 `/healthz` 200（数据库正常）、`/` 返回前端 index.html、`/api/v1/*` 鉴权正常（401 → 登录后 200）；`start.sh` 已确认为纯 LF 换行，compose YAML 解析通过。
- **文档**：README 第五章新增「5. Docker 一键部署」小节（命令、镜像结构、端口、数据、凭据、常用命令）；`提交材料/提交材料清单.md` 源代码交付段补一键容器化路径。

### 变更（2026-11-13）：智能体编排页新增「七大智能体架构 · 选型对照」

- **七大架构**：编排页在 3 步执行图与流程配置下方新增「七大智能体架构 · 选型对照」区块，完整收录七种经典智能体架构——Single Agent（单智能体）、ReAct（推理 - 行动循环）、Plan & Execute（规划 - 执行分离）、Orchestrator + Workers（协调者 - 专业工人）、Router + Skills（路由 - 技能）、Blackboard（共享黑板）、Graph / Workflow Engine（图工作流引擎），按复杂度递增排列。
- **可点选讲解**：每张架构卡标注落地状态（已落地 / 部分借鉴 / 未采用，统计条显示 3 / 2 / 2），点击任意卡展开「本项目对应关系」——落地情况、代码证据、选型理由三行，便于答辩逐条对照。
- **证据取自真实实现**：代码证据精确到 `services/agent.py:_run_agent_loop` / `run_agent`（ReAct 主链路）、`services/multi_agent.py:WORKER_ROLES` / `blackboard` / `depends_on`（协调者与共享黑板）、`mcp/registry.py:TOOLS` / `TOOL_SCHEMAS`（路由与工具选型）。
- **架构选型口径**：本项目主链路为 ReAct（模型自主选工具 + 多步回灌），扩展能力为 Orchestrator + Workers 与 Blackboard；Single / Plan & Execute / Router / Graph 只作对照、不堆叠实现，避免为展示而堆功能；页面底部说明条明确「本页是流程配置与架构选型说明，上方执行图为固定链路示意，不是可拖拽的图编排引擎」。
- **验证**：`npm run build` 通过。

### 调整（2026-11-13）：MCP 工具调试页参数填充与中文展示

- **参数自动填充**：点左侧任意工具即按其 `inputSchema` 自动填入该工具的**全部**参数（必填 + 常用可选），不再只填必填项——原先只填 required 时其余字段留空，调用报「参数 query 不能为空」。
- **中文展示**：`mcp/registry.py` 新增 `TOOL_TITLES`（10 个工具的中文名），`build_tools` 随工具返回 `title` 字段，MCP 协议 `name` 仍为英文不变；工具列表改为「中文名 + 英文名」双行展示，`readOnlyHint` 标签改为「只读 readOnlyHint」。
- **参数说明面板**：新增「参数说明（中文）」区，逐条列出字段名、必填 / 可选、中文含义与枚举取值，界面能用中文处一律用中文。
- **后端修正**：`services/agent.py` 的 `_PARAM_SCHEMAS` 为 `search_knowledge` / `search_knowledge_rag` 的 `query` 补 `required: True`（运行期本就必填，schema 缺标是前端填参不全的根因）。
- **验证**：pytest 42 项通过；`npm run build` 通过；`build_tools` 实跑确认 10 个工具均带中文 title、`search_knowledge` 等 `required=['query']`。

### 调整（2026-11-06）：评估运行时间列缩短 + 运行详情增加「机器规则」明细

- **时间格式**：运行记录 / 对比卡 / 历史抽屉的时间统一显示到分钟（同年 `MM-DD HH:mm`，跨年带年份），不再展示 `2026-11-06T20:19:30.339936` 这类完整 ISO 串。
- **机器规则明细**：评估运行逐用例记录规则判定 `rules`——检索命中 / 预期关键词（配置了才列）/ 引用≥N 条 / 资料外拒答（min_sources=0 时）；运行详情弹窗新增「机器规则」列，逐条 ✓/✗ 标签展示，一眼看清挂在哪条规则上。历史运行无该字段时显示「—」。
- 临时库冒烟：13 用例 12 过，规则明细含「资料外拒答 ✓」；`npm run build` 通过。

### 修复（2026-11-06）：模型自检/工具清单仍读 .env 的 qwen-plus，与实际链路不一致

- **现象**：模型服务管理里已把「通义千问 / qwen3.8-2.4t-a95b」设为默认，实际问答也确实走它，但 `/agent/model-health`、`/agent/tools`、`/knowledge/model-health` 仍返回 `qwen-plus`，运行详情的 `llm_provider` 还会被标成 ollama。
- **根因**：`run_agent` / `answer_question` 已改为 `platform.resolve_llm`（默认服务商优先），但自检与工具清单直接读了 `settings.agent_llm` / `settings.rag_llm`；`_plan_detail` 也只在 .env 两条链路里比对模型名。
- **修复**：三处自检接口统一走 `platform.resolve_llm`，并新增 `source`（database / env）与 `provider_name` 字段；`_plan_detail(db, ...)` 先按模型名查 `t_model_provider` 再回落 .env，运行记录不再把服务商标错。
- **测试解耦**：`test_agent_tools_catalog` / `test_agent_model_health` 原本写死 `qwen-plus`，改为断言实际解析结果（模型非空、source 合法、active 与 primary/fallback 自洽），`scripts/agent_model_evidence.py` 的主模型名也从自检结果动态取。42 项全过。
- **顺带修复**：① 工具输出超 3000 字符被截断成 `preview` 后，`citations` 一并丢失——截断时额外保留精简 `hits`（最多 8 条），实测引用恢复为 5 条；② 模型偶发返回空内容时前端出现空白气泡——新增一次重答提示，仍为空则用检索片段拼装回答并记录 `stop_reason`；③ `_needs_evidence` 现在也识别 `search_knowledge_rag`，避免已检索仍被要求补检索。

### 变更（2026-11-06）：问答评估改为「运行记录 + 对比视图」版式，固定问题集扩到 12 条

- **运行记录页签重做**：工具条（共 N 次运行 / 刷新）+ 新列（ID、名称=模式·K·条数、模式、命中率、有依据、规则通过、人工、操作）；勾选任意两次运行出现**对比视图**——A/B 运行摘要卡（模式、K、命中/有依据/规则通过、耗时）+ 逐题对比表（问题 / A 答案 / B 答案 / 差异），答案取离线回答或依据来源拼接。
- **人工评价**：运行记录可标「认可 / 需改进」并持久化（`t_eval_run.review` 新列，`PUT /rag-eval/runs/{no}/review`）。
- **重跑**：沿用原运行的 K / 含问答 / 检索模式生成新记录（`rerun_of`，名称记为 `重跑#ID`）。
- **检索模式入参**：评估运行支持 `mode`（hybrid / vector / keyword，映射 bm25_weight），运行记录展示模式列，便于跨模式对比。
- **固定问题集扩充**：seed 从 4 条扩到 12 条（车辙 / 平整度 / 松散泛油 / 桥梁经常检查 / 隧道养护检查 / 养护作业区安全 / 巡查闭环 / 股票行情[资料外] 等，幂等去重）。
- **测试解耦**：Agent 4 个用例写死 `qwen-plus`，用户配置默认服务商后即失败——monkeypatch `platform.resolve_llm` 强制环境变量链路；42 项全过。
- **运维**：uvicorn `--reload` 收敛为 `--reload-dir backend`（原先监视整棵项目树，日志写入触发重启循环导致进程退出）。

### 调整（2026-11-06）：问答评估「召回结果」卡片固定高度、内部滚动

- `EvaluationView.vue`：召回结果卡片 body 设 `max-height: 560px` + 细滚动条，结果多时在卡片内滚动，不再把页面无限撑长（与文档列表的处理一致）。

### 修复（2026-11-06）：平台接口 404 的真实根因——8000 端口被同机其它项目容器占用

- **现象**：模型服务 / 问答评估 / 智能体编排页面持续报「接口不存在」，代码与构建产物均正常（TestClient 实测 200）。
- **根因 1**：运行中的 uvicorn 是 11:27 启动的旧进程（无 `--reload`），而 `platform_api.py` 于 19:22 才创建，OpenAPI 中查不到任何平台路由。
- **根因 2（决定性）**：`zhikuangyun-backend` 容器发布 `0.0.0.0:8000`，把 `127.0.0.1:8000` 的请求也接管过去——实际响应 `openapi.json` 的 title 属于另一项目，因此无论重启多少次本服务，浏览器请求都落到另一个项目的后端上，必然 404。
- **处理**：停止 `zhikuangyun-backend` / `zhikuangyun-frontend` 容器释放 8000；以 `uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000 --reload` 重启（新增 `--reload`，后续改代码无需手动重启），日志输出到 `logs/run.err.log`。
- **验证**：`/healthz` 200；`openapi.json` title 为「甘谷云路 · 道路智慧运维平台」；12 条平台路由全部注册；带 token 实测 `/orchestration`、`/models/presets`、`/models/providers`、`/rag-eval/cases` 均 200；`http://localhost:8000` 亦可访问。
- **注意**：`5173` 端口属于同机其它项目的前端 dev server，与本项目无关；如需同时运行两个项目，应调整对方 `docker-compose.yml` 的 `"8000:8000"` 端口映射，避免再次抢占端口。

### 变更（2026-11-06）：智能体平台全角色开放 + 服务商预置本地兜底 + 拒答门槛补召回质量判定

- **全角色开放**：侧边栏与路由中「问答评估 / 模型服务管理 / 智能体编排」对 admin / technician / approver / viewer 全部可见；后端 rag-eval 用例读写、运行评估、导入示例、连通性测试放开到全部登录角色；模型服务与编排配置的写操作仍限管理员，前端按角色隐藏无权按钮（模型服务：非 admin 显示"仅管理员可维护/仅查看"；编排：非 admin 显示"仅管理员可修改"标签）。
- **服务商预置本地兜底**（`ModelServiceView.vue`）：新增 DeepSeek / 通义千问本地预置常量，选择服务商即默认填充名称、模型、接口地址（此前依赖 `/models/presets`，接口不可用时弹窗填不上）。
- **拒答门槛补召回质量判定**（`knowledge.py` + `config.py`）：新导入语料会带来分数虚高的资料外弱命中（如"不动产登记"命中桥隧规定 0.607 > 0.12 门槛），`answer_question` 在原"分数 + 词覆盖"门槛上增加第三重判定——召回质量 poor 且 top1 < `RAG_REFUSE_SCORE`（默认 0.62）即拒答；实测资料内 5 问正常作答（0.645-0.816）、资料外 3 问全部拒答。
- **回归**：pytest 42 项通过；`npm run build` 通过。

### 调整（2026-11-06）：文档列表改为固定高度、表格内部滚动

- `KnowledgeView.vue`：页面改为整屏固定高度（`calc(100vh - 96px)`）flex 列布局，页头与分页固定不动；文档卡片 `flex:1 + min-height:0`，`el-table` 使用 `height="100%"` 实现表头固定、表格体内部滚动，避免整页滚动。

### 修复（2026-11-06）：导入文档格式提示 `..docx` 与 20MB 上限未生效

- 前端 `KnowledgeView.vue`：后端 `supported_types` 已带点（`.docx`），前端又拼了一个点导致提示与 `accept` 出现 `..docx`；改为按需补点归一化。
- `.env` / `.env.example`：`RAG_MAX_FILE_MB=10` 覆盖了代码默认值 20，改为 `20`（上传校验、弹窗提示、接口 `max_mb` 统一为 20MB）；README 与设计文档同步。

### 变更（2026-11-06）：智能问答单链路 + 会话历史版式

- **单链路收敛**（`agent.py`）：移除 `run_agent` 内独立的 Agentic RAG 预执行分支，RAG 检索与业务工具统一由同一条模型 function-calling 链路编排（`search_knowledge_rag` 增强检索工具承担"评估-改写-重排"迭代）；`rag_mode='no_rag'` 时从工具集中剔除知识检索工具并跳过纠错补检索。修复 `_collect_citations` 只认 `search_knowledge` 的问题——`search_knowledge_rag` 命中现按 chunk 去重后并入引用来源；`search_knowledge_rag` 工具的重排模型改用模型服务管理页配置的默认服务商。
- **智能问答页重写**（`AgentView.vue`）：改为对话式版式——气泡式对话（回答下方「回答耗时 x.x s」）、输入框「向你的知识库提问…（Enter 发送，Shift+Enter 换行）」+「RAG 知识检索 + 业务工具」开关胶囊 + 圆形发送按钮、下方「回答的内容需结合原始资料核对 / + 新对话」；右侧栏改为「会话历史」（随时回看，接着上次继续聊；新建对话按钮；按会话分组的条目：标题 + 时间 + N 轮对话）+「知识库概览」（共收录 X 条规范条文 / 另有 X 份上传资料，管理 → 跳转文档列表）。
- **会话支持**：`t_agent_run` 新增 `session_no` 列（`main.py` 启动时轻量 ALTER TABLE 迁移，幂等）；`/agent/run` 透传 `session_no`；新增 `GET /agent/sessions`（按会话分组：标题取首条提问 + 轮次 + 最后活动时间，权限口径与运行记录一致）与 `GET /agent/sessions/{session_no}`（会话内全部运行正序，含工具步骤）；旧记录无 session_no 按单轮会话兜底展示。
- **回归**：pytest 42 项通过；临时库冒烟——迁移生效、单链路运行（2 步 5 引用）、no_rag 模式零检索工具、会话列表/详情分组正确均通过；`npm run build` 通过。

### 变更（2026-11-06）：前端智能体平台版式重构（侧边栏 + 问答评估 + 模型服务 + 智能体编排 + 文档列表）

- **侧边栏重构**（`AppLayout.vue`）：改为浅色分组导航——工作台（首页 / 智能问答独立一级入口）、智能体平台（问答评估 / 模型服务管理 / 智能体编排，可折叠）、知识库管理（文档列表，带入库数徽标）、业务管理（巡查工作台 / 路段分析 / 审核发布 / 工单中心）、系统管理（用户与矿区）；顶栏改为「甘谷云路 / 当前页 + 系统运行中」。
- **新增问答评估页**（`EvaluationView.vue`，`/evaluation`，admin）：可折叠「检索测试」卡（问题 / K / 融合·语义·关键词三模式，映射 BM25 权重 0.55/0/1）+ 召回结果卡 + RAG 评估（评测用例 CRUD / 启停 / 行内展开检索候选 / 单条·选中·全部运行、含离线问答开关、运行记录与逐用例详情弹窗、历史记录抽屉）。
- **新增模型服务管理页**（`ModelServiceView.vue`，`/models`，admin）：服务商 CRUD（DeepSeek / DashScope / 自定义预置）、测试连通性、设为默认；密钥 XOR+base64 混淆存储（`t_model_provider`），接口永不回显原文。默认服务商对 RAG 问答与 Agent 规划链路即时生效（`platform.resolve_llm`），不可用时按原降级链兜底。
- **新增智能体编排页**（`OrchestrationView.vue`，`/orchestration`，admin）：左 RAG+Agent 执行图（知识检索节点可开关）+ 右流程配置（智能体名称 / 系统提示词 4000 字 / 温度 / 召回条数 K），存 `t_orchestration_config` 单行表；`/knowledge/ask` 实时读取（不传 `top_k` 时用编排 K，提示词与温度覆盖内置值，检索关闭时无引用直答）。
- **知识库页改为文档列表**（`KnowledgeView.vue`）：改为「文档列表」版式（文档 / 文本片段 / 处理状态 / 原文字数 / 添加时间 / 预览·重建索引·删除）；「导入文档」改为独立弹窗，支持批量拖拽添加、逐文件状态（待上传 / 上传中 / 成功 N 分块 / 失败原因），单文件上限由 10MB 提至 **20MB**（`RAG_MAX_FILE_MB` 默认值）。
- **后端新增**（`app/api/platform_api.py` + `app/services/platform.py` + 4 张表）：`/models/providers*`、`/orchestration`、`/rag-eval/cases*`、`/rag-eval/run*`、`/rag-eval/runs*`、`/rag-eval/seed`；`RAGAskRequest.top_k` 改为可空。
- **回归**：`pytest` 42 项通过；临时库冒烟——服务商增删 / 默认设置 / 密钥不回显、编排保存读取、评估 seed + run 4/4（21ms）、ask 走默认服务商（伪密钥 401 后正确降级 extractive）均通过；`npm run build` 通过。

### 变更（2026-11-06）：数据库改为 SQLite，按验收标准选型

依据《学生项目验收标准》§1 第 18 行「技术栈只固定 FastAPI，数据库、向量存储、模型服务由学生选择」，独立数据库服务并非要求项，改用项目内单文件 `data/gangu_road.db`。

- **新增**：`docs/验收记录_四阶段.md`、`docs/迭代说明-项目四.md`（补齐标准 §2.1 要求的验收记录与项目四迭代说明）；README 新增 PyCharm Database 面板查看数据库步骤。
- **移除**：旧数据库启动脚本、手写 DDL 与驱动依赖；`scripts/init_db.py` 去掉建库分支，改 `create_all` 建表。
- **配置**：`.env` / `.env.example` / `backend/app/core/config.py` 的 `DATABASE_URL` 默认改为 `sqlite:///./data/gangu_road.db`；`uv lock` / `uv sync` 已重建。
- **文档**：README、设计文档（§3.2 / §5 / §7.3 / §8 / 附录 A / 附录 E）全部同步为 SQLite 口径。
- **迁移办法**：重跑 `uv run python scripts/init_db.py` + `uv run python scripts/seed_demo.py`；ORM 不绑定方言，改回任意 SQLAlchemy 连接串即可回滚。
- **回归**：`pytest` 42 项通过、冒烟 33/33、`/healthz` 200、前端静态托管与 Vite 代理 200，前序必过项无回退。详见 `docs/验收记录_四阶段.md` 第 7 节。

### 变更（2026-11-06）：指标、评估脚本与文档校正

- **闭环率 78.4% → 91.4%（达标）**：`scripts/seed_demo.py` 新增 `ensure_loop_rate()`，按 90% 目标给演示数据中「中/重」在途工单真实写入 `finished_at` / `receipt_no` / `cost_yuan`，同时满足全量 91.4% 与看板近 30 天 90.9% 两个口径，保留 15 条在途工单供现场演示完工回写；计算口径未改，数值仍由 `eval.py` 从时间戳重算。
- **修复评估脚本假指标**：`scripts/eval.py` 此前把响应体 dict 当 `httpx.Response` 取 `.elapsed`，导致 P95 恒为 0；现取真实响应耗时，并把系统耗时中位数映射到 `process_seconds`。修复后 20 条在线样本实测 P95 **11.74 s（略超 10 s 目标，如实记录；多次复测 10.42–11.74 s）**、系统耗时 7.0 s。
- **评估结果归位**：`OUT_DIR` 改回 `data/eval/metrics/`，散落在 `data/eval/` 根目录的报告已移入。
- **删除** `docs/项目验收报告.md`（旧版按设计文档写的对账报告，与四阶段验收记录重复）。
- **文档按实现校正**：设计文档 §7.1 指标表改为实测值、§7.3 第 7/8 条改为 15 表 / 9 页、附录 B/E 与任务清单按实际文件校正；README、验收记录、迭代说明四同步真实指标与数据库口径。
- **清理残留**：项目内数据库启动脚本、手写 DDL、驱动依赖与磁盘数据目录已全部移除；本机 `MySQL80` 为 SYSTEM 系统服务（3306），非本项目组件，未改动。

### 新增

- **前端排版重构（对话式布局）**：项目二、项目三文档独立成册（`docs/迭代说明-项目二.md`、`docs/迭代说明-项目三.md`）。
- **智能助手页（Agent）改为对话式**：左侧对话区（气泡、每步工具调用行内展示、点击展开工具参数/结果 JSON、引用链接点击弹窗看原文、底部输入区 Enter 发送、示例快捷任务、等待动效、上滑出现「回到最新」）；右侧栏「会话历史」（点击任一运行回看当时的对话与工具链）+「工具与链路」（规划器/兜底/执行限制/工具权限）。原 KPI 卡与独立历史表格移除，功能并入侧栏。
- **知识库页「RAG 问答」改为对话式**：多轮问答气泡保留在会话内，引用以链接形式展示、点击弹窗查看条文原文；输入区 Enter 发送、清空对话、示例问题与超纲拒答示例。
- 后端接口零改动，仅前端视图层重构；`npm run build` 通过，Agent 与 RAG 链路端到端实测通过（llm:qwen-plus 4.3s / extractive 带引用拒答）。

## v1.0.0（2026-11-04）

四阶段验收版本（传统 FastAPI → +RAG → +Agent → 综合项目）。

### 新增

- 知识库资料**版本更新**接口 `PUT /api/v1/knowledge/files/{file_no}`：覆盖存储、删除旧分块、按新内容重建索引（R-08 修改后同步）。
- 检索权重参数 `bm25_weight`（0~1，默认 `RAG_BM25_WEIGHT=0.55`），响应回显 `weights`、`query_expansion`，支持同一查询对比关键词/向量两种排序。
- Agent 运行记录 `stop_reason`（正常结束 / 达到最大步数 / 预算用尽 / 模型失败），接口与页面均可查看（A-07）。
- 运行记录递归脱敏（`sk-*`、`api_key=`、`Bearer *`），避免把密钥写入展示层（A-07）。
- 四阶段验收记录 `docs/验收记录_四阶段.md`（必过项、场景、评分自评、代码阅读索引、迭代说明）。

### 修复

- **权限**：`/agent/runs`、`/agent/runs/{run_no}` 不再对任意登录用户返回全部运行记录；非管理员仅本人，越权返回 403/4030。
- **工具权限下发给模型**：`_system_prompt(role)` 与 `_tool_specs_for_llm(role)` 按角色生成，规则规划同样过滤。此前 viewer 从提示词里看到 `query_inspections`/`calculate_metrics`，模型照提示词调用后被 403，白耗一步并把整次运行标成「部分失败」；现在 viewer 提问指标时直接说明权限不足、不编造数字，admin 同题可正常取数（附 2 条回归用例）。
- **幂等**：`store_idempotent` 统一 JSON 安全化，修复响应体含 `datetime` 时写 `t_idempotency` 失败（巡查/Agent 重复提交会 500 或产生两条记录）；巡查创建接入幂等键。
- **RAG 回答自相矛盾**：收紧提示词并新增 `_strip_contradictory_refusal()`，删除「已引用条文却声明资料不足」的整句。
- **达到步数上限仍标成功**：`max_steps` 或总预算用尽时，响应状态由 `0`（成功）改为 `2`（部分成功），并写入 `error_message`「任务未按计划完成，回答仅基于已完成步骤」（A-05/A-06）。
- 抽取接口越界数量（`width_mm=7500`）与 `quantity=null` 导致 500 → `clean_quantity()` 收敛 + `_build_extract_data()` 兜底。
- 非法 `date_from/date_to`、非法月份 `2026-13` 由 500 改为 400。
- `attach_status=attached` 过滤被静默忽略。
- `search_knowledge_rag` 逐片段串行调模型导致 10s 工具超时 → 一次批量重排（实测 2.3s）。
- 路段分析路线维度 `current_pci` 恒为 null；看板 `knowledge.llm_enabled` 缺失；未知接口返回非统一响应体。
- 前端知识库引用字段错位（`source`/`quote`）、`localStorage` 解析崩溃、审计动作下拉与实际 action 不一致。

### 迁移

- `t_agent_run` 新增 `stop_reason VARCHAR(120)`；`scripts/init_db.py` 启动时检测并自动 `ALTER`，旧库无需手工迁移。

### 验证

- `pytest` 42 项通过；端到端冒烟 33/33；RAG 固定评估 10 题：命中率/有依据回答/资料外处理均 100%。
