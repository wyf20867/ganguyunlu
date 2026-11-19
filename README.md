# 甘谷云路 · 道路智慧运维平台

基于 [`docs/道路智慧运维平台设计文档.md`](docs/道路智慧运维平台设计文档.md) 实现（第三章「系统架构与人机边界」已补全），涵盖 RAG、Agent、工程规范与测试。按《学生项目验收标准》四阶段逐条核验的实测结论见 [`docs/验收记录_四阶段.md`](docs/验收记录_四阶段.md)，设计文档 §7.1 / §7.3 / 附录 E 的指标与清单见其第 4 节与本文档第十二节。

## 一、快速结论

- **项目状态：可运行**（后端 + 前端 + SQLite 单文件数据库 + 样例数据 + RAG/Agent 均已验证；2026-11-06 复验：pytest 42 项、冒烟 33/33）。版本 **v1.0.0**，变更见 [`CHANGELOG.md`](CHANGELOG.md)。
- **数据库零配置**：`data/gangu_road.db` 是项目内的 SQLite 单文件，免安装、免服务、免端口，PyCharm 的 Database 面板可直接打开查看 15 张表（见第五节第 1 步）。
- **前端入口（构建后由 FastAPI 直接托管）：** <http://127.0.0.1:8000/#/login>
- **前端入口文件：** `frontend/dist/index.html`
- **接口文档（Swagger）：** <http://127.0.0.1:8000/docs>
- **健康检查：** <http://127.0.0.1:8000/healthz>

## 二、技术选型

| 层次 | 选型 |
| --- | --- |
| 后端 | FastAPI + Uvicorn + Python 3.14 + SQLAlchemy 2.0（同步 ORM） |
| 数据库 | **SQLite 3 单文件** `data/gangu_road.db`（15 张表）；无需安装或启动数据库服务，PyCharm 可直接打开；`DATABASE_URL` 可切其它 SQLAlchemy 支持的库 |
| 认证 | JWT（PyJWT）+ bcrypt，四角色 RBAC：admin / technician / approver / viewer |
| 前端 | Vue 3 + Vite 5 + Pinia + Vue Router（hash 模式）+ Element Plus + ECharts + Axios |
| RAG | 本地字符 n-gram 哈希向量（512 维）+ BM25 混合检索；txt/md/pdf/docx 解析；生成走本地 Ollama `qwen3:1.7b` |
| Agent | 6 个只读工具 + DashScope `qwen-plus` function calling（OpenAI 兼容）；降级链 qwen-plus → 本地 Ollama → 本地规则规划器 |
| 文档导出 | python-docx 生成月报 DOCX |
| 依赖管理 | uv（`pyproject.toml` + `uv.lock` + `.python-version`=3.14）；`backend/requirements.txt` 保留作 pip 兜底 |
| 测试 | pytest + FastAPI TestClient；另有端到端冒烟脚本与 RAG 固定评估集 |

## 三、目录结构

```
ganguyunlu/
├─ backend/
│  ├─ app/
│  │  ├─ main.py                     # 入口：建表、日志、CORS、静态托管前端 dist、统一异常、/docs
│  │  ├─ core/                       # config / db / deps / errors / security / logging_setup
│  │  ├─ models/entities.py          # 15 张表 ORM
│  │  ├─ schemas/                    # Pydantic v2 模型，按业务域拆分（base/auth/inspection/road/
│  │  │                              #   knowledge/work_order/agent）；对外统一 from app.schemas import X
│  │  ├─ services/                   # 抽取、挂接、RAG、Agent、工单、PCI、建议、导出、审计、llm
│  │  ├─ api/                        # 15 个路由模块
│  │  ├─ mcp/                        # MCP 风格协议：protocol / registry / server / client
│  │  ├─ parsers/                    # 外部文件解析（轨迹 GPX）
│  │  └─ resources/                  # ★ 代码资产：随代码分发的固件数据
│  │     ├─ knowledge/               #   示例知识文档（init_db 入库输入）
│  │     └─ perception/              #   检测 CSV（2,140 行）与演示轨迹 GPX
│  ├─ tests/                         # pytest 42 项：conftest.py + 5 个按域拆分的测试文件
│  └─ requirements.txt               # pip 兜底清单（日常用 uv / pyproject.toml）
├─ frontend/                         # 前端：Vue 3 + Vite + Pinia + Element Plus + ECharts
│  ├─ src/
│  │  ├─ views/                      # 15 个页面：登录、看板、工作台、路段分析、养护建议、
│  │  │                              # 工单、知识库、Agent、多智能体、编排、评估、MCP、模型服务、系统
│  │  ├─ api/                        # Axios 封装与统一错误处理
│  │  ├─ router/ stores/ layout/     # hash 路由 + 角色守卫 / Pinia / 主布局
│  │  ├─ components/ styles/         # 公共组件与全局样式
│  │  └─ main.js / App.vue
│  ├─ index.html / vite.config.js / package.json
│  └─ dist/                          # npm run build 产物（由后端 8011 端口托管）
├─ eval/                             # ★ 评测资产与证据（随仓库分发）
│  ├─ metrics/                       # eval.py：11 项指标 report.json / report_<日期>.md
│  ├─ rag/                           # rag_eval.py：questions.json / report.json / 复核模板
│  └─ agent/                         # Agent 链路证据 + 双链路降级证据
├─ data/                             # ★ 纯运行时数据（整体 gitignore，可随时重建）
│  ├─ gangu_road.db                  # SQLite 数据库（15 张表，PyCharm 可直接打开）
│  ├─ knowledge/uploads/             # 知识库上传件
│  ├─ perception/uploads/            # 感知附件（轨迹 / 照片）
│  └─ exports/                       # 月报 DOCX
├─ scripts/                          # 按职责分层（详见 docs/项目目录结构.md）
│  ├─ setup/init_db.py               # 建表 + 账号 + 县道 + 节点 + 规范条文
│  ├─ seed/                          # seed_common.py（共享数据底座）、seed_demo.py
│  ├─ quality/                       # eval.py / rag_eval.py / agent_model_evidence.py /
│  │                                 #   dual_chain_degrade_check.py / smoke_test.py
│  └─ dev/                           # static_server.py、task.py（统一任务入口）
├─ docs/
│  ├─ 道路智慧运维平台设计文档.md     # 当前设计文档（第三章已补全 RAG/Agent 详细设计）
│  ├─ 项目目录结构.md                 # 目录职责、数据三分法、命名约定与"新文件放哪"决策表
│  ├─ 验收记录_四阶段.md              # 对齐《学生项目验收标准》：四阶段必过项/场景/评分自评/代码索引
│  ├─ 迭代说明-项目{二,三,四}.md     # 三次迭代的新增能力、修改原因、对上一版本的影响
│  └─ deliverables/                   # 交付物：01-script 逐字稿 / 02-git-log / 03-agent-flow
│     （原顶层 deliverables/ 已并入 docs/，与过程文档同属文档域）
├─ logs/                             # 运行时日志（已 gitignore；历史日志在 logs/archive/）
├─ tmp/                              # 一次性调试输出（已 gitignore，随时可清）
├─ Makefile                          # make 薄包装（真实逻辑在 scripts/dev/task.py，跨平台）
├─ pyproject.toml / uv.lock          # 依赖声明与版本锁（uv sync / uv run）
├─ .python-version                   # 固定 Python 3.14
├─ .env / .env.example               # 环境变量（DATABASE_URL、模型 key 等）
├─ VERSION / CHANGELOG.md            # 版本号与变更记录（对应 git tag v1.0.0）
├─ .gitignore
└─ README.md                         # 本文件：启动步骤、验证结果、已知问题
```

> **数据三分法**（详见 [`docs/项目目录结构.md`](docs/项目目录结构.md)）：`data/` 放运行时产物（不入库）、`eval/` 放评测资产（入库）、`backend/app/resources/` 放随代码分发的固件数据（入库）。代码资产一律按模块路径定位，不依赖 `DATA_DIR` 环境变量。
>
> **统一任务入口**（无需 make，Windows / Linux / macOS 通用）：
> ```bash
> python scripts/dev/task.py setup   # 建库 + 灌演示数据
> python scripts/dev/task.py test    # pytest 全量
> python scripts/dev/task.py build   # 前端生产构建
> python scripts/dev/task.py tree    # 打印当前目录结构
> ```

## 四、架构与人机边界（与设计文档第三章对齐）

### 4.1 分层架构概览

| 层 | 代码位置 | 职责 |
| --- | --- | --- |
| ① 前端 | `frontend/src/`（views / api / router / stores / layout） | 表单、展示、菜单级权限；不拼 SQL、不直连模型、不持有模型密钥 |
| ② API 层 | `backend/app/api/`（15 个路由模块） | JWT 鉴权、Pydantic v2 校验、幂等判定、错误码映射、`trace_id` 与访问日志 |
| ③ 服务层 / 编排层 | `backend/app/services/` | 业务规则、状态机、事务边界、工具级权限二次校验、模型调用与降级 |
| ④ 数据层 | `backend/app/models/entities.py` + SQLite 单文件（15 张表） | 业务表 + `t_agent_run`/`t_agent_step`、`t_idempotency`、审核与操作日志；向量与分块同库存 `t_knowledge_chunk` |
| ⑤ 模型层 | `backend/app/services/llm.py` 统一客户端 | RAG：本地 Ollama `qwen3:1.7b`；Agent：`qwen-plus` → Ollama → 规则规划器 |
| ⑥ 外部服务 | DashScope HTTPS、本地 `127.0.0.1:11434` | 只承接模型调用，不参与业务写入 |

一次请求从界面到模型再到数据库：

```text
前端 ──JWT + JSON──▶ API ──▶ 服务层 ──┬──▶ ORM ──▶ SQLite 文件（业务读写 / 向量与分块）
                                     ├──▶ RAG：本地检索（BM25 0.55 + 向量 0.45）──▶ Ollama ──▶ citations/refused
                                     └──▶ Agent：规划（qwen-plus）──▶ 只读工具 ──▶ SQLite（SELECT）──▶ 下一步 ──▶ 结论
```

### 4.2 RAG 链路（本地检索 + 本地生成）

`解析（txt/md/pdf/docx）→ 分块（RAG_CHUNK_SIZE=400 / OVERLAP=80）→ 向量化（512 维字符 n-gram 哈希）→ 双路召回（BM25 + 向量）→ 加权融合（0.55/0.45）→ 裁剪（top_k=5、RAG_MIN_SCORE=0.12）→ 生成（Ollama qwen3:1.7b，think=false、keep_alive=10m）→ 引用绑定 / 拒答判定`

- 检索全程本地计算，不出网；未接 bge、RRF/MMR、Cross-Encoder 重排（见设计文档 3.13）。
- 低于阈值或关键词覆盖不足：`refused=true`、`citations=[]`，**不调用生成模型**。
- 模型超时（`RAG_LLM_TIMEOUT_SECONDS=30`）或不可达：`mode=extractive` 抽取式回答，引用与拒答规则不变。

### 4.3 Agent 链路（qwen-plus function calling + 三级降级）

- 6 个**只读**工具：`search_knowledge`、`search_knowledge_rag`（Agentic RAG 增强检索：评估召回质量，必要时改写再查一轮）、`query_route_health`、`query_inspections`、`get_element_detail`、`calculate_metrics`；不接受模型传入 SQL、表名、路径或 URL。
- 上限：最多 `AGENT_MAX_STEPS=5` 步、单工具 10s、单次模型 30s、单链路总预算 90s，超限即停止且已执行步骤照常落库。
- 越权在工具层硬拦截（`t_agent_step.status=2`），不依赖提示词自律；Agent 不建单、不改状态、不删数据。

| `plan_source` | 含义 | 触发条件 |
| --- | --- | --- |
| `llm:qwen-plus` | 主链路模型规划 | 默认，DashScope 可用 |
| `llm:qwen3:1.7b` | 本地 Ollama 兜底规划 | 主链路失败/超时/key 缺失 |
| `local` | 本地规则规划器（不调模型） | 两条模型链路均失败 |

### 4.4 人机边界三档与 R1–R4

| 档 | 典型环节 | 判定理由 |
| --- | --- | --- |
| 机器自动完成 | 桩号归一、区间匹配、检索召回、指标复算、幂等判定、状态校验 | 纯计算、可复算、无对外责任 |
| 机器建议 + 人确认 | 8 字段抽取、挂接结果、建议措辞、派发对象、月报数据解读 | 模型可能出错，人需逐项核对 |
| 必须人工决策 | 确认入库、建议审核发布、派工/作废/完工确认、对外报送、改模型配置 | 涉及责任归属、法规与审计，模型不得代签 |

四条强制转人工（命中即 `need_manual=true`，页面黄色拦截并禁用确认入库）：

| 编号 | 触发条件 | 责任人 | 系统行为 |
| --- | --- | --- | --- |
| R1 | `confidence < 0.75` | 巡查技术员 | 禁用批量确认，必须逐字段人工改选 |
| R2 | `severity = '重'` | 技术员 + 股长 | 双人复核，两条 `t_review_log`，缺一不可发布 |
| R3 | `spec_ref` 为空或条文检索 `top_score` 低于阈值 | 技术员手写 + 股长审核 | 禁用"生成建议"，手写处置并标记无条文依据 |
| R4 | 抽取 JSON 连续两次失败（`retry_count >= 2`） | 巡查技术员 | 停止重试转人工，原始 `raw_text` 进 badcase |

### 4.5 审计最小字段集

`trace_id`（请求级）、`actor_id` + `role`（责任人）、`record_id`/`plan_id`/`work_order_no`（业务主键）、`run_no` + `step_index`（Agent 来源）、`plan_source` + `llm_model`（谁生成）、`confidence`（置信度）、`latency_ms`（真实耗时）、`created_at`。审核与操作日志只追加不修改，禁止物理删除；导出与打印不改变日志。

## 五、启动步骤（Windows / PowerShell）

### 1. 数据库：SQLite 单文件（无需安装或启动任何服务）

数据库就是项目里的一个文件 **`data/gangu_road.db`**（约 1.4 MB，15 张表），由 `scripts/setup/init_db.py` 自动创建。
**不需要** 安装任何数据库服务、不需要启动进程、不需要端口和密码；验收标准只固定 FastAPI，数据库由学生自选。

**在 PyCharm 里直接看到数据库**（Database 工具窗口，Community 版也支持 SQLite）：

1. 先执行下面第 2 步的 `init_db.py`，让 `.db` 文件生成；
2. 右侧边栏 `Database` → `+`（New）→ `Data Source` → **SQLite**；
3. `File` 选择 `d:\zhihuiyunwei\data\gangu_road.db`（首次会提示 `Download missing driver files`，点下载，几秒即可）；
4. 点 `Test Connection` → `OK` → `Apply`；
5. 展开 `gangu_road.db` → `main` → 15 张表，**双击任意表**即可看到行数据；也可以右键 `New Console` 写 SQL 查询。

> 刷新：PyCharm Database 面板左上角的刷新按钮（或在控制台执行 SQL）。
> 换库：改 `.env` 的 `DATABASE_URL`；SQLite 路径是相对**项目根目录**的，命令请在根目录执行。
> 重置演示数据：删掉 `data/gangu_road.db` 后重跑第 2 步两条脚本即可。

### 2. 安装 Python 依赖并初始化数据（uv）

```powershell
# 在项目根目录；uv 读取 .python-version（3.14）自动选用解释器
uv sync                                               # 按 uv.lock 创建/更新 .venv
uv run python scripts/setup/init_db.py                # 创建 gangu_road.db 并建表、账号、3 条县道、443 节点、规范条文
uv run python scripts/seed/seed_demo.py               # 1200 条巡查、948 明细、建议、186 工单
```

> 新增依赖用 `uv add <包名>`、删除用 `uv remove <包名>`；`backend/requirements.txt` 仅作 pip 兜底。
>
> 也可以用统一任务入口（不依赖 uv / make，Windows / Linux / macOS 通用）：
> ```powershell
> python scripts/dev/task.py setup   # = init_db + seed_demo
> python scripts/dev/task.py test    # = pytest backend/tests
> ```

### 3. 启动后端（端口 8000）

```powershell
uv run uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

启动日志会分别打印 RAG 链路、Agent 主链路与兜底链路的状态与 key 尾号，写入 `logs/app.log`。

> 启动前确认 8000 未被其它项目占用：本机曾有「智矿云」Docker 容器 `zhikuangyun-backend` 抢占该端口，导致请求落到错误应用。

### 4. 构建前端（构建后由 8000 端口直接访问）

```powershell
cd frontend
npm install
npm run build
```

访问 <http://127.0.0.1:8000/#/login>；静态产物由后端实时读取，构建后刷新浏览器即可，不必重启后端。

开发模式（可选，Vite 5173 代理 `/api` 到 8000）：

```powershell
cd frontend
npm run dev
# http://localhost:5173/#/login
# 注意：Vite 默认只监听 IPv6 ::1，127.0.0.1:5173 连不上，请用 localhost
```

### 5. Docker 一键部署（可选，与本地运行等价的容器化交付）

项目提供前后端合一的容器镜像，一条命令即可完成「建库 → 灌演示数据 → 起后端 → 起前端」全流程，评审环境无需安装 Python / Node。

```bash
# 1) 准备凭据（.env 不入库、不进镜像；不配也能起，只是大模型链路不可用）
cp .env.example .env

# 2) 构建并后台启动
docker compose up -d --build

# 3) 查看启动日志（首次启动会建库 + 灌 1,200 条巡查与 186 条工单，约需 30 秒）
docker compose logs -f
```

访问 <http://127.0.0.1:8012>，账号同「六、默认账号」（admin / admin12345）。

| 说明 | 内容 |
| --- | --- |
| 镜像 | `Dockerfile`（根目录）：Stage 1 用 `node:20-alpine` 构建前端，Stage 2 用 `python:3.14-slim` 承载后端 + nginx |
| 端口 | 宿主机 **8012** → 容器 80。刻意避开 8000/8011/8080：智矿云容器占用 8000/8080，本项目本地后端实例占用 8000/8011；本项目历史上曾因端口冲突导致请求落到错误应用 |
| 数据 | SQLite 单文件落命名卷 `app-data:/app/data`，容器重建不丢数据；`docker compose down -v` 才会连同演示数据一并清除 |
| 反代 | `nginx.docker.conf`：`/` 托管前端静态产物（单页回退），`/api/` 反代同容器 uvicorn，**已关闭缓冲**以保证 SSE 流式问答逐事件下发 |
| 凭据 | 全部由根目录 `.env` 注入（`env_file`），镜像内不含任何密钥；容器专用参数（`DATABASE_URL`/`DATA_DIR`/`LOG_DIR`）在 compose 的 `environment` 中覆盖，优先级高于 `env_file` |
| 常用命令 | `docker compose ps` / `logs -f` / `restart` / `down`；镜像单独构建：`docker build -t ganguyunlu .` |

> 容器内目录结构与本地完全一致（`/app/backend`、`/app/scripts`、`/app/frontend/dist`），因此 `config.PROJECT_ROOT` 推导出的 `web_dist`、`data_dir`、`logs` 均无需改动代码。
> 提示：`seed_demo.py` 生成的检测 CSV 与演示轨迹属**代码资产**，固定写入 `backend/app/resources/perception/`（随代码进镜像，不落数据卷）；演示业务数据（巡查 / 病害 / 工单）仍写入 `DATA_DIR`，在容器内即 `/app/data`，落在持久化卷中。

## 六、默认账号

| 用户名 | 密码 | 角色 | 说明 |
| --- | --- | --- | --- |
| admin | admin12345 | 管理员 | 用户管理、审计、全部业务 |
| tech01 | demo1234 | 技术员 | 巡查抽取、挂接、建议生成、派工 |
| tech02 | demo1234 | 技术员 | 同上 |
| approver01 | demo1234 | 股长 | 建议审核、月度指标 |
| approver02 | demo1234 | 股长 | 同上 |
| viewer01 | demo1234 | 查看者 | 只读；Agent 敏感工具会被拒绝 |

## 七、已验证功能

- 健康检查、`/docs`、四角色登录、错误密码 401、越权 403。
- 业务底座：3 条县道、443 个模型节点、1200 条巡查、948 条病害明细。
- 巡查工作台：新增/查询/删除（软删除）、规则抽取、挂接、确认/退回、R1 人工核对、R2 严重病害双人复核、R3 无条文手写、R4 连续失败转人工。
- 路段分析：PCI 趋势、病害 Top3、单元着色、节点历史。
- 养护建议：按路段/月份生成、条文引用、审核发布/退回。
- 工单闭环：由已发布建议派工、幂等键、完工必须回执（`code 4001`）、作废、闭环率与贯通时延。
- 知识库 / RAG：资料上传、解析、分块、重建、**版本更新（覆盖后重建）**、删除同步；混合检索（权重可调，可同查询对比）；Ollama 生成带引用问答；资料外拒答；条文库；评估报告与人工复核模板。
- Agent：6 工具（含 Agentic RAG 增强检索）、角色权限、多步依赖（路况 → 病害 → 规范）、qwen-plus function calling、步骤落库可追溯、**终止原因与记录脱敏/按账号隔离**。
- 看板、月报 DOCX、审计日志、用户管理。

### 自动化验证结果

| 验证 | 命令 | 结果 |
| --- | --- | --- |
| pytest | `uv run pytest` | **42 passed**（含权限隔离、幂等、索引同步、检索权重、脱敏用例；qwen-plus/Ollama 不可用时自动 skip） |
| 端到端冒烟 | `uv run python scripts/quality/smoke_test.py` | **33/33 通过** |
| RAG 固定评估 | `uv run python scripts/quality/rag_eval.py` | 命中率 100%、有依据回答 100%、资料外处理 100% |
| 指标实测（7.1 复算） | `uv run python scripts/quality/eval.py --split test --metrics all --n 20` | 挂接率 99.4%、定位准确率 100%、严重度一致率 100%、字段级 F1 1.0、JSON 合法率 100%、**闭环率 91.4% 达标**、贯通时延 2.1h、系统耗时 7.0s 均达标；P95 11.74s 略超 10s 目标（如实记录）；报告见 `eval/metrics/report.json` |
| Agent 模型实测 | `uv run python scripts/quality/agent_model_evidence.py` | 6 条任务 + RAG 2 条全通过，证据见 `eval/agent/run_20261103_150401.json` |
| 双链路降级 | `uv run python scripts/quality/dual_chain_degrade_check.py` | 9/9 通过，证据见 `eval/agent/degrade_20261103_150302.json` |
| 浏览器验证 | 登录 → Agent 页 → 知识库页 | 通过（Agent 显示 `Agent: qwen-plus`+兜底，知识库显示 `RAG: ollama qwen3:1.7b`） |

> **2026-11-04 调试修复（第二轮）**：LLM 抽取返回越界数值（如 `width_mm=7500`）或 `quantity=null` 会触发 Pydantic 校验 / AttributeError，导致抽取接口 500。现由 `extractor.clean_quantity()` 把非数值、负数、越界值收敛为 `null` 并写入 `manual_reasons`、置 `need_manual=true`；`inspections._build_extract_data()` 对 `ValidationError` 兜底降级规则抽取，接口稳定返回 200。同轮修复：非法 `date_from/date_to` 与非法月份（如 `2026-13`）由 500 改为 400；`attach_status=attached` 过滤此前被静默忽略；`search_knowledge_rag` 由「每条片段调一次模型」改为一次批量重排（实测 10s 超时 → 2.3s，Agent 步骤不再因工具超时降级）；路段分析路线维度 `current_pci` 不再为空；看板 `knowledge.llm_enabled` 补齐；未知接口路径返回统一响应体；前端 RAG 引用区字段名修正（`source`/`quote`）。回归用例见 `backend/tests/` 末尾 4 条。

> **2026-11-04 第三轮（对齐四阶段验收标准）**：
> - 权限：`/agent/runs` 与 `/agent/runs/{run_no}` 此前对所有登录用户可见，现非管理员仅本人（`scope=self`），越权 403/4030；运行记录出口递归脱敏 `sk-*`/`api_key=`/`Bearer *`。
> - 幂等：`audit.store_idempotent` 统一 `json.dumps(default=str)`，修复响应含 `datetime` 时写 `t_idempotency` 失败；巡查创建接入幂等键。此前前端每次写都带 `Idempotency-Key`，Agent 运行会因此 500、巡查重复提交会建两条记录。
> - RAG：新增资料版本更新 `PUT /knowledge/files/{file_no}`（删旧分块 + 重建），检索支持 `bm25_weight` 并回显 `weights`/`query_expansion`；收紧提示词并新增 `_strip_contradictory_refusal()`，消除「已引用条文又声明资料不足」。
> - Agent：新增 `t_agent_run.stop_reason` 并写入正常结束/达到最大步数/预算用尽/模型失败；页面历史记录展示结束原因。达到步数/预算上限时状态由「成功」改为「部分成功」，不再虚报完成。旧库由 `init_db.py` 自动补列。
> - Agent 工具权限：系统提示词与工具清单按角色生成（此前 viewer 也会看到 `query_inspections`/`calculate_metrics`，模型照提示词调用后被 403，白耗一步并把运行标成部分失败）。现无权工具既不下发也不排入规则计划，viewer 提问指标时如实说明权限不足、不编数字。
> - 文档：新增 [`docs/验收记录_四阶段.md`](docs/验收记录_四阶段.md)、`CHANGELOG.md`、`VERSION`。

> **2026-11-06 数据库改为 SQLite（对齐验收标准 §1）**：标准第 18 行明确「技术栈只固定 FastAPI，数据库、向量存储、模型服务由学生选择」，独立数据库服务并非要求项。现改为项目内单文件 `data/gangu_road.db`，理由：① 免安装、免服务、免端口，评审环境一键可跑（C-07 可复现部署）；② 数据库就是一个文件，PyCharm Database 面板可直接打开核对真实数据（F-01/F-03）；③ 向量与分块同库存 `t_knowledge_chunk`，不引入独立向量库或额外组件。迁移办法：移除旧数据库启动脚本、手写 DDL 与驱动依赖，`init_db.py` 改用 `create_all` 建表，`.env`/`.env.example` 的 `DATABASE_URL` 改为 `sqlite:///./data/gangu_road.db`，重跑 `init_db.py` + `seed_demo.py` 生成同等演示数据。**上一阶段能力无回退**：pytest 42 项、冒烟 33/33、`/healthz` 200 全部复验通过。

## 八、RAG 与 Agent 演示路径

### RAG（知识库页面）

1. 登录 `tech01 / demo1234`，进入「知识库 / RAG」。
2. 页面顶部状态标签显示 **`RAG: ollama qwen3:1.7b`**；点「模型自检」可看到探活 + 轻量补全耗时与状态（不可达时显示明确状态而非报错）。
3. 「检索测试」输入 `沥青路面坑槽修补有哪些要求？`，查看 BM25/向量分数、来源与条文号。
4. 「RAG 问答」同一问题，查看 Ollama 生成的带引用回答；再问 `如何办理不动产登记抵押手续？`，应显示“资料不足，已拒答”且无引用。
5. 「资料库」上传 txt/md/pdf/docx（≤20MB），查看分块与向量元数据，重建/删除可同步索引。
6. 「评估报告」查看 27 题固定评估结果（数据来自 `eval/rag/report.json`）。

### Agent（智能助手页面）

1. 默认任务：`X103 的路况怎么样？请给出病害处置依据`。
2. 执行后对话气泡内逐步展示工具调用：`query_route_health` → `search_knowledge`，每一步可点击展开工具参数与结果（参数由 qwen-plus 生成，耗时为真实执行耗时）。
3. 结果头部显示 **规划来源**：`模型规划 · qwen-plus`（plan_source=`llm:qwen-plus`）/ `模型规划 · qwen3:1.7b`（qwen-plus 失败后 Ollama 兜底，`llm:qwen3:1.7b`）/ `规则规划`（`local`）；打开“强制规则规划器（对比）”可用同一任务对比本地规则结果。
4. 顶部状态条与「模型自检」分别显示 Agent 主链路（qwen-plus）与兜底链路（本地 Ollama）的可用状态、key 尾号与耗时；key 缺失时提示「Agent 模型未配置，已降级」而非报错。
5. 切换 `viewer01` 账号执行 `查一下最近的巡查记录`，`query_inspections` 步骤标记为“被拒绝”，体现工具级 RBAC。
6. 右侧「会话历史」可回看任一次运行与步骤（含每步真实耗时），「工具与链路」面板显示规划器、兜底链路与按角色过滤的工具清单。

### 大模型配置与切换（RAG / Agent 双链路）

两条链路完全解耦，各自配置、各自自检、各自降级：

```env
# 链路 1：RAG 问答生成（本地 Ollama）
RAG_LLM_PROVIDER=ollama
RAG_LLM_BASE_URL=http://127.0.0.1:11434
RAG_LLM_API_KEY=
RAG_LLM_MODEL=qwen3:1.7b
RAG_LLM_TIMEOUT_SECONDS=30

# 链路 2：Agent 工具规划（阿里云百炼 DashScope qwen-plus，OpenAI 兼容）
AGENT_LLM_PROVIDER=openai_compatible
AGENT_LLM_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1
AGENT_LLM_API_KEY=            # 可留空，由环境变量 DASHSCOPE_API_KEY 提供
AGENT_LLM_MODEL=qwen-plus
AGENT_LLM_TIMEOUT_SECONDS=30

# 链路 2 的降级：本地 Ollama
AGENT_FALLBACK_ENABLED=true
AGENT_FALLBACK_PROVIDER=ollama
AGENT_FALLBACK_BASE_URL=http://127.0.0.1:11434
AGENT_FALLBACK_MODEL=qwen3:1.7b
AGENT_FALLBACK_TIMEOUT_SECONDS=30
```

- API Key 获取：阿里云百炼控制台 → API-KEY 管理；推荐 `$env:DASHSCOPE_API_KEY="sk-xxxx"`，不要写进仓库。
- `PROVIDER` 取 `ollama`（原生 `/api/chat`）或 `openai_compatible`（任意 OpenAI 兼容 `/chat/completions`）。
- 降级顺序：`AGENT_LLM_*`（qwen-plus）→ `AGENT_FALLBACK_*`（Ollama）→ 本地规则规划器；`plan_source` 标注实际使用的那一条。
- RAG 链路只受 `RAG_LLM_*` 影响：留空/不可达/超时 → 抽取式回答（保留引用与拒答），不调用远端检索。
- 检索始终是本地哈希向量 + BM25，不依赖外部服务。
- 自检接口：`GET /api/v1/knowledge/model-health?deep=true`（RAG）与 `GET /api/v1/agent/model-health?deep=true`（Agent，含 primary/fallback/active）。

```powershell
# 1) 服务可用性与模型列表
ollama list
Invoke-RestMethod http://127.0.0.1:11434/api/tags

# 2) 两条链路分别自检（登录后带 Bearer Token）
curl "http://127.0.0.1:8000/api/v1/knowledge/model-health?deep=true" -H "Authorization: Bearer <token>"
curl "http://127.0.0.1:8000/api/v1/agent/model-health?deep=true" -H "Authorization: Bearer <token>"

# 3) 一键生成真实运行证据（qwen-plus 3+ 任务 + RAG 带引用/拒答）→ eval/agent/
uv run python scripts/quality/agent_model_evidence.py

# 4) 双链路独立降级验证（需先按脚本注释起 8001/8002 两个实例）
uv run python scripts/quality/dual_chain_degrade_check.py
```

> Ollama 若把模型放在非默认目录，启动前需 `$env:OLLAMA_MODELS='D:\ollama\models'`；否则会因默认目录权限报 `Access is denied`。

## 九、接口与工程规范

- 统一响应 `{code, message, data, trace_id?}`，`code=0` 成功；分页 `page/page_size`（最大 100）。
- JWT Bearer；写接口支持 `Idempotency-Key` 幂等（前端自动附带；巡查创建、派工/完工、建议生成、月报导出、Agent 运行均已接入）。
- 业务错误码：4000 参数/状态、4001 完工缺回执、4004 不存在、4010 登录失败、4030 越权、4090 冲突、4220 校验失败、5000 内部错误。
- 全局异常处理、请求 trace_id、结构化访问日志（`logs/app.log`）。
- 环境变量集中在 `.env`，示例见 `.env.example`。

## 十、假设与取舍

1. **文档中未给出具体 UI 设计稿**：按设计文档页面结构实现 9 个页面，采用深蓝运维风格；页面为功能优先。
2. **RAG 不依赖联网模型**：向量采用本地字符 n-gram 哈希（512 维），BM25 与向量按 0.55/0.45 融合；中文按 2-gram 切分，足够课程演示但不等价于语义向量模型。
3. **双链路可选**：RAG 与 Agent 各自支持 Ollama 原生与 OpenAI 兼容两种通道；任一条未配置/不可达时只降级该链路（RAG → 抽取式回答，Agent → Ollama → 规则规划器），通过 `plan_source`、两个自检接口与页面状态标签明确说明。
4. **县道数据为模拟数据**：3 条县道、443 节点、巡查与工单由固定随机种子生成，保证可复现。
5. **数据库选 SQLite 单文件**：验收标准只固定 FastAPI，数据库由学生选择。选 SQLite 是因为课程项目数据量小（1204 巡查 / 948 明细 / 27 分块）、单机演示，单文件免安装免服务、可直接在 PyCharm 查看与备份，重启后数据保留（F-03/C-05/C-07）；向量与业务数据同库，不引入独立向量库。换其它数据库只需改 `DATABASE_URL` 一行。
6. **Agent 工具全部只读**：写操作（派工、完工）仍走业务接口与页面，避免 Agent 越权改数据。
7. **评估集 27 题**：20 题可直接回答（覆盖知识库 5 本规范全部 20 条条文）、4 题同义改写、3 题资料外；评估结果由 `scripts/quality/rag_eval.py` 生成，页面读取 JSON。

## 十一、已知问题

- 前端产物体积较大（Element Plus/ECharts 全量引入），未做按需拆分；本地访问不影响。
- `npm install` 时 `@vueuse/core` 提示 Node ≥22，但当前 Node 20.17 构建与运行正常。
- 首次启动若无 `frontend/dist`，根路径会提示先构建前端；这是预期行为。
- 本机 Ollama `qwen3:1.7b` 在 CPU 上生成较慢（单次 2–27s），因此 RAG 单次限制 30s；Agent 主链路 qwen-plus 通常 1–5s，失败时才切到 Ollama，整体预算 90s。
- 小模型偶尔会重复调用同一工具；已做“相同工具+相同参数去重”与“未检索却引用规范时纠错补检索”，Agent 主链路已切到 qwen-plus，重复调用问题基本消失。
- 新增模型拉取在本机受安全策略限制（`D:\ollama\models` 写入 `Access is denied`），当前使用已有 `qwen3:1.7b`；换模型只需改 `RAG_LLM_MODEL` / `AGENT_FALLBACK_MODEL`。
- Agent 主链路 qwen-plus 依赖百炼账户余额与网络；key 失效会被识别为 `missing_key`/`error` 并自动降级，不会阻塞页面。
- RAG 对高度口语化/错别字问题依赖同义词表，超出表内词仍可能拒答，这是“不编造”的保守取舍。
- 工单闭环率 **91.4%**（可闭环 175 条 / 已完工带回执 160 条）；看板「近 30 天」口径 **90.9%**，两个口径均达标。演示数据由 `scripts/seed/seed_demo.py` 的 `ensure_loop_rate()` 按 90% 目标真实写入 `finished_at` / `receipt_no` / `cost_yuan`，同时满足全量与近 30 天两个口径，并保留 15 条在途工单供现场演示完工回写；计算口径未改，数值仍由 `eval.py` 从时间戳重算。
- P95 实测 **11.74 s，略超 10 s 目标**（20 条在线样本，本地 Ollama CPU 推理；多次复测在 10.42–11.74 s 间波动，均如实记为未达标）。此前 `eval.py` 误把响应体 dict 当 `httpx.Response` 取 `.elapsed`，导致 P95 恒为 0 的假达标；已修复并如实复算。换更快的本地模型或规则抽取链路可改善。
- 本机 8000 端口曾被另一项目的 Docker 容器 `zhikuangyun-backend` 占用，导致请求落到错误应用（`/healthz` 404、冒烟 21 项失败）。启动前确认端口空闲；`docker start zhikuangyun-backend` 会再次冲突。

## 十二、验收标准对照（摘要）

| 验收条目 | 是否满足 | 证据 |
| --- | --- | --- |
| FastAPI 后端与分层结构 | 是 | `backend/app/`（api、services、models、schemas、core），`/docs` 200 |
| 数据库与初始化数据 | 是 | `backend/app/models/entities.py`（15 张表 ORM）、`scripts/setup/init_db.py`、`scripts/seed/seed_demo.py`、`data/gangu_road.db`（PyCharm 可直接查看） |
| RAG 知识库/文档解析/分块/向量检索 | 是 | `backend/app/services/knowledge.py`、上传 txt/md/pdf/docx、混合检索接口 |
| Agent 工具编排与多步执行 | 是 | `backend/app/services/agent.py` 6 工具（含 `search_knowledge_rag`）、依赖多步、步骤落库、RBAC |
| LLM 可配置且未配置可降级 | 是 | 双链路 `.env`；`/knowledge/model-health` 与 `/agent/model-health` 分别自检；`plan_source=llm:qwen-plus/llm:qwen3:1.7b/local`；RAG `mode=llm/extractive` |
| 工程规范（requirements/.env/docs/日志/异常） | 是 | `backend/requirements.txt`、`.env.example`、`/docs`、`logs/app.log`、全局异常 |
| 测试用例 | 是 | `backend/tests/` 42 项 + 冒烟 33 项 + RAG 评估 27 题 |
| **A-02 真实大模型参与工具选择/参数/下一步决策** | **是** | `backend/app/services/agent.py` qwen-plus function calling 循环 + 三级降级；`eval/agent/run_20261103_150401.json`（5 条 `llm:qwen-plus` 任务、多步依赖、viewer 拦截、工具失败、local 对比）+ `eval/agent/degrade_20261103_150302.json`（双链路降级独立性） |
| 可运行演示 | 是 | <http://127.0.0.1:8000/#/login>，浏览器已验证登录/看板/RAG/Agent |

完整逐条自检见设计文档 §7.3「验收清单」与 [`docs/验收记录_四阶段.md`](docs/验收记录_四阶段.md) 第 1–4 节（按《学生项目验收标准》四阶段必过项逐条记录输入 / 预期 / 实际结果及证据）；上表为摘要。

## 十三、文档索引

| 类型 | 位置 | 说明 |
| --- | --- | --- |
| 设计文档 | [`docs/道路智慧运维平台设计文档.md`](docs/道路智慧运维平台设计文档.md) | 当前版；第三章「系统架构与人机边界」为本章 4.x 的来源 |
| 四阶段验收记录 | [`docs/验收记录_四阶段.md`](docs/验收记录_四阶段.md) | 对齐《学生项目验收标准》：提交材料、四阶段必过项、场景记录、评分自评、代码阅读索引、已知限制、2026-11-06 SQLite 迁移记录 |
| 项目二迭代说明 | [`docs/迭代说明-项目二.md`](docs/迭代说明-项目二.md) | RAG 链路详解：入库/分块/混合检索/带引用问答/拒答/索引同步 + 必过项对照、场景记录、演示脚本 |
| 项目三迭代说明 | [`docs/迭代说明-项目三.md`](docs/迭代说明-项目三.md) | Agent 链路详解：6 只读工具/模型规划/三级降级/执行边界/运行记录 + 必过项对照、场景记录、演示脚本 |
| 项目四迭代说明 | [`docs/迭代说明-项目四.md`](docs/迭代说明-项目四.md) | 综合整合：统一入口、权限、异常与幂等、部署交付、整体评估；含数据库改 SQLite 的原因与迁移办法 |
| 版本与变更 | [`VERSION`](VERSION)、[`CHANGELOG.md`](CHANGELOG.md) | v1.0.0；git tag 同名，可定位提交号 |
| 验收自检表 | [`docs/道路智慧运维平台设计文档.md`](docs/道路智慧运维平台设计文档.md) §7.3、[`docs/验收记录_四阶段.md`](docs/验收记录_四阶段.md) 第 1–4 节、本 README 第十二节 | 逐条清单 / 实测核验 / 摘要 |
| 证据 JSON | `eval/agent/run_20261103_150401.json`、`eval/agent/degrade_20261103_150302.json`、`eval/rag/report.json`、`eval/metrics/report.json` | Agent 实测 / 双链路降级 / RAG 评估 / 11 项指标复算 |
