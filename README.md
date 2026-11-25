# 甘谷云路 · 道路智慧运维平台

面向县域农村公路养护的**数据底座与决策支持系统**：把「巡查上报 → 病害抽取 → 挂接定位 → 养护建议 → 工单闭环」串成一条可追溯的业务链，并在其上叠加 **RAG 知识问答**、**工具调用 Agent**、**多智能体协同研判**与 **MCP 协议服务**。

- **业务闭环可跑通**：1,200 条巡查记录经模型抽取 8 个字段，自动挂接到 500m 路段单元，生成带条文依据的养护建议，派工后回执闭环，闭环率与贯通时延可实时复算。
- **AI 链路可验证**：Agent 通过 function calling 自主选择 10 个只读工具完成多步推理；RAG 走本地混合检索 + 本地生成，资料外问题明确拒答；模型不可用时三级降级，不伪造结果。
- **工程约束落在代码里**：四角色 RBAC、幂等键、统一错误码、审计字段、参数脱敏、越权硬拦截，均有自动化用例覆盖。

> 技术栈：FastAPI · SQLAlchemy 2.0 · SQLite · Vue 3 · Element Plus · Ollama / DashScope · 本地向量检索 · MCP

---

## 一、技术选型

| 层次 | 选型 | 选择理由 |
| --- | --- | --- |
| 后端 | FastAPI + Uvicorn + Python 3.14 + SQLAlchemy 2.0（同步 ORM） | 类型化接口 + 自动 OpenAPI，接口契约清晰 |
| 数据库 | SQLite 单文件 `data/gangu_road.db`（22 张表） | 免安装、免服务、免端口；单文件可直接用数据库工具打开核对；改 `DATABASE_URL` 一行即可切 MySQL/PostgreSQL |
| 认证 | JWT（PyJWT）+ bcrypt，四角色 RBAC | admin / technician / approver / viewer，页面与接口双层校验 |
| 前端 | Vue 3 + Vite 5 + Pinia + Vue Router（hash）+ Element Plus + ECharts | 运维看板与流程页面为主，组件生态成熟 |
| RAG | 本地字符 n-gram 哈希向量（512 维）+ BM25 混合检索；生成走默认服务商（本地 Ollama `qwen3:1.7b` 兜底） | 检索全程离线、结果可解释，单次检索毫秒级 |
| Agent | 默认服务商或 DashScope `qwen-plus` 的 function calling（OpenAI 兼容）+ 10 个只读工具 | 工具选择、参数生成、下一步决策均由模型完成 |
| 降级 | 默认服务商 → `.env` 主链路 → 本地 Ollama → 本地规则规划器 | 单链路失败不影响整站可用，实际来源可追溯 |
| 文档导出 | python-docx 生成月报 DOCX | 养护月报需要可归档的正式文档 |
| 依赖管理 | uv（`pyproject.toml` + `.python-version`=3.14；`uv.lock` 已从仓库移除） | 由声明文件现场解析依赖；`backend/requirements.txt` 保留作 pip 兜底 |
| 测试 | pytest + FastAPI TestClient，另有端到端冒烟与固定评估集 | 覆盖权限、幂等、检索、抽取、Agent 边界 |

---

## 二、核心能力

| 能力 | 说明 |
| --- | --- |
| 巡查工作台 | 新增/查询/软删除；模型抽取 8 个字段（病害类型、严重度、尺寸、数量、桩号等）；越界值收敛为 `null` 并转人工核对 |
| 桩号挂接 | 自由文本桩号归一化后匹配 500m 路段单元，返回置信度与候选列表，支持人工改选 |
| 路段分析 | PCI 趋势、病害 Top3、单元着色、节点历史；PCI 由检测数据按权重复算 |
| 养护建议 | 按路段/月份生成，绑定规范条文引用，股长审核发布或退回；无条文依据时禁止自动生成 |
| 工单闭环 | 由已发布建议派工，幂等键防重，完工必须回执（缺失返回 `4001`），作废留痕，闭环率实时统计 |
| 知识库 / RAG | txt/md/pdf/docx 上传解析、句子感知分块、混合检索（BM25 0.55 + 向量 0.45，权重可调）、带引用问答、资料外拒答、索引重建与删除同步 |
| 智能问答 Agent | 10 个只读工具 + 多步依赖 + 步数/超时/预算限制 + 工具级 RBAC；每步参数与结果落库可追溯 |
| 多智能体协同 | 协调者拆解任务 → 数据/气象/政策三个专业子 Agent 并行执行 → 审核者汇总校验，全过程可视化 |
| 智能体可视化编排 | 拖拽式 DAG 画布（开始 / 知识检索 / 工具 / 条件分支 / 大模型 / 结束），方案可另存、启用与校验，试运行按拓扑序真实执行并逐步记录状态与耗时 |
| MCP 协议服务 | 同一批工具以标准 JSON-RPC 暴露，支持 inprocess / HTTP / stdio 三种传输，可被外部客户端发现与调用 |
| 平台化 | 模型服务配置与自检、智能体编排说明、问答评估、审计日志、用户管理 |

---

## 三、系统架构

### 3.1 分层

| 层 | 代码位置 | 职责 |
| --- | --- | --- |
| 前端 | `frontend/src/`（views / api / router / stores / layout） | 表单、展示、菜单级权限；不拼 SQL、不直连模型、不持有密钥 |
| API 层 | `backend/app/api/`（15 个路由模块） | JWT 鉴权、Pydantic v2 校验、幂等判定、错误码映射、`trace_id` 与访问日志 |
| 服务层 | `backend/app/services/` | 业务规则、状态机、事务边界、工具级权限二次校验、模型调用与降级 |
| 数据层 | `models/entities.py` + `models/multi_agent_entities.py` | 22 张表：业务表 + Agent 运行/步骤、幂等表、审核与操作日志、模型服务、编排配置、可视化编排方案、评估用例 |
| 模型层 | `services/llm.py` 统一客户端 | 默认服务商优先；RAG 兜底 Ollama `qwen3:1.7b`，Agent 兜底 Ollama → 规则规划器 |

一次请求的路径：

```text
前端 ──JWT + JSON──▶ API ──▶ 服务层 ──┬──▶ ORM ──▶ SQLite（业务读写 / 分块与向量）
                                     ├──▶ RAG：BM25 0.55 + 向量 0.45 ──▶ 默认服务商 / Ollama ──▶ 引用 / 拒答
                                     └──▶ Agent：规划（默认服务商 / qwen-plus）──▶ 只读工具 ──▶ SQL ──▶ 下一步 ──▶ 结论
```

### 3.2 RAG 链路

```text
解析(txt/md/pdf/docx) → 分块(400 字 / 80 重叠) → 向量化(512 维字符 n-gram 哈希)
→ 双路召回(BM25 + 向量) → 加权融合(0.55/0.45) → 裁剪(top_k=5, min_score=0.12)
→ 生成(Ollama qwen3:1.7b) → 引用绑定 / 拒答判定
```

- 检索全程本地计算，不出网；未引入 bge / RRF / Cross-Encoder 重排，换取零外部依赖与可复现。
- 低于阈值或关键词覆盖不足：`refused=true`、`citations=[]`，**不调用生成模型**，避免编造。
- 模型超时或不可达：`mode=extractive` 抽取式回答，引用与拒答规则不变。
- 生成调用显式放宽到 120s（长上下文模型 30s 内常无法完成）；Qwen3 系列透传 `enable_thinking=false` 关闭思考链，避免额外 60–80s 延迟。评估页选择 hybrid / vector / keyword 时，`bm25_weight` 同步作用于命中判定与离线问答的引用构建。

### 3.3 Agent 链路

10 个工具全部**只读**，不接受模型传入 SQL、表名、路径或 URL：

| 工具 | 作用 | 可用角色 |
| --- | --- | --- |
| `search_knowledge` | 规范条文与资料片段检索 | 全部 |
| `search_knowledge_rag` | Agentic RAG：检索后评估召回质量，必要时改写再查一轮 | 全部 |
| `query_route_health` | 县道路况（平均 PCI、薄弱单元、病害 Top3、待处理数） | 全部 |
| `query_inspections` | 巡查记录查询 | admin / technician / approver |
| `get_element_detail` | 单个 500m 路段单元详情 | 全部 |
| `calculate_metrics` | 闭环率、贯通时延、待审核与未完工统计 | admin / approver |
| `query_weather` | 未来 1–7 天天气预报（Open-Meteo，免费无密钥） | 全部 |
| `query_weather_alert` | 生效中的气象灾害预警（APISpace，国家预警中心数据） | 全部 |
| `query_rain_nowcast` | 未来 2 小时分钟级降水（APISpace，雷达外推） | 全部 |
| `web_search` | 联网搜索时效性信息（博查 / 智谱 / Tavily，自动选已配置源） | 全部 |

- 边界：最多 `AGENT_MAX_STEPS=5` 步、单工具 10s、单次模型默认 30s（RAG 生成调用单独放宽至 120s）、单链路总预算 90s；超限即停，已执行步骤照常落库。
- 越权在工具层硬拦截（`t_agent_step.status=2`），不依赖提示词自律；Agent 不建单、不改状态、不删数据。
- 天气与降水工具用于判断施工窗口（摊铺、灌缝怕雨怕低温），与路况、规范条文在同一条链路里串联。

| `plan_source` | 含义 | 触发条件 |
| --- | --- | --- |
| `llm:qwen-plus` | 主链路模型规划 | `.env` 主链路可用；模型服务管理页配置默认服务商时，来源按实际模型名标注 |
| `llm:qwen3:1.7b` | 本地 Ollama 兜底规划 | 主链路失败 / 超时 / 密钥缺失 |
| `local` | 本地规则规划器（不调模型） | 两条模型链路均失败 |

### 3.4 多智能体协同

协调者先输出结构化计划（`scenario` + 子任务 + `depends_on`），数据、气象、政策三个专业子 Agent 按依赖并行执行，共享事实板累积中间结论，最后由审核者比对证据并输出结论。子 Agent 的工具集按职责隔离，再与当前账号权限求交集，避免越权取数。

### 3.5 MCP 协议服务

`backend/app/mcp/`（protocol / registry / server / client）实现 JSON-RPC 会话、`tools` / `resources` / `prompts` 原语与三种传输：

- **inprocess**：Agent 主链路低延迟复用，仍走完整握手；
- **HTTP**：`POST/GET/DELETE /api/v1/mcp`，支持 JSON 与 SSE 响应、JWT 鉴权；
- **stdio**：`backend/scripts/mcp_stdio_server.py` 独立进程，供外部 MCP 客户端拉起。

工具 schema 由 `services/agent.py` 的 `TOOLS` 直接转换，执行仍调同一套 `call_tool`，参数校验、角色权限、脱敏、失败判定完全一致。

### 3.6 可视化编排 DAG

`backend/app/api/agent_flow_api.py` + `frontend/src/components/FlowDesigner.vue` 提供拖拽式编排画布，方案存 `t_agent_flow`（第 22 张表）：

- 节点类型 `start / rag / tool / condition / llm / end`；条件节点按 `true / false` 出口选择唯一分支，默认支持 `always`、`contains:关键词`、`length > N` 等表达式。
- 保存前做结构校验：单一开始、至少一个结束、连线端点合法、条件双分支、Kahn 判环与孤立节点检查；不合法时保存与试运行均被拦截。
- 试运行按拓扑序只执行**可达子图**：`rag` 复用 `knowledge.search`，`tool` 复用 `agent.execute_tool`（含角色校验），`llm` 走 `platform.resolve_llm` + `llm.chat`（显式 120s 超时）；每步记录状态、耗时与摘要，单节点失败如实标记、不伪造成功。
- 接口：`GET /flow`、`GET /flow/list`、`PUT /flow`、`POST /flow/activate`、`DELETE /flow/{flow_id}`、`POST /flow/validate`、`POST /flow/run`、`GET /flow/tools`；保存 / 启用 / 删除限 admin，读取与试运行对登录用户开放。
- 与多智能体的区别：画布是**固定工作流的显式编排**（人定义节点与分支），不是模型自主拆解；主问答链路仍是 ReAct 式的工具调用循环。

---

## 四、目录结构

```text
ganguyunlu/
├─ backend/
│  ├─ app/
│  │  ├─ main.py                 入口：建表、日志、CORS、静态托管前端、统一异常、/docs
│  │  ├─ core/                   config / db / deps / errors / security / logging_setup
│  │  ├─ models/                 22 张表（entities + multi_agent_entities）
│  │  ├─ schemas/                Pydantic v2 模型，按业务域拆分并统一 re-export
│  │  ├─ services/               业务规则、RAG、Agent、多智能体、PCI、导出、审计、llm
│  │  ├─ api/                    15 个路由模块（auth / inspections / roads / plans /
│  │  │                          work_orders / knowledge_api / agent_api / agent_flow_api /
│  │  │                          multi_agent_api / mcp_api / analytics / dashboard / exports /
│  │  │                          system / platform_api）
│  │  ├─ mcp/                    protocol / registry / server / client
│  │  ├─ parsers/                GPX 轨迹解析
│  │  └─ resources/              随代码分发的固定数据：示例规范、检测 CSV、演示轨迹
│  ├─ scripts/                   mcp_stdio_server / verify_stdio
│  ├─ tests/                     conftest + 5 个按域拆分的测试文件（42 项）
│  └─ requirements.txt           pip 兜底清单
├─ frontend/
│  └─ src/
│     ├─ views/                  14 个页面：登录、首页、智能问答、问答评估、模型服务、
│     │                          智能体编排、多智能体、MCP、文档列表、巡查工作台、
│     │                          路段分析、审核发布、工单中心、用户与系统
│     ├─ api/ router/ stores/ layout/ components/（含 FlowDesigner.vue）/ styles/
│     └─ main.js / App.vue
├─ eval/                         评测资产：rag 固定题集与报告、metrics 指标复算、agent 运行证据
├─ data/                         数据库快照与知识资料随仓库分发、随镜像部署；其余运行时产物忽略
├─ scripts/                      setup / seed / quality / dev 四层脚本
├─ docs/                         设计文档与目录结构规约
├─ Makefile                      薄包装，真实逻辑在 scripts/dev/task.py
└─ pyproject.toml / .python-version（uv.lock 已移除）
```

> **数据三分法（2026-11-24 调整）**：`eval/` 放评测资产，`backend/app/resources/` 放随代码分发的固件，`data/` 放运行时数据。为让云端首次启动即拥有与本地一致的题库和资料，`data/gangu_road.db`、`data/knowledge/**`、`data/exports/**` 已**例外入库并随镜像分发**（`.gitignore` 白名单），其余运行时产物（日志、临时文件等）仍忽略。`backend/app/resources/` 始终按模块路径定位，不依赖 `DATA_DIR`。

---

## 五、快速开始

### 1. 初始化数据（uv）

```bash
uv sync                                        # 按 pyproject.toml 解析并创建 .venv（Python 3.14）
uv run python scripts/setup/init_db.py         # 建 22 张表 + 账号 + 3 条县道 + 443 个路段单元 + 20 条规范条文
uv run python scripts/seed/seed_demo.py        # 1,200 条巡查、病害明细、养护建议、186 条工单
```

也可以走统一入口（不依赖 uv / make，跨平台）：

```bash
python scripts/dev/task.py setup   # = init_db + seed_demo
python scripts/dev/task.py test    # = pytest
python scripts/dev/task.py build   # = 前端生产构建
```

### 2. 启动后端（8000）

```bash
uv run uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

- 前端：<http://127.0.0.1:8000/#/login>
- 接口文档：<http://127.0.0.1:8000/docs>
- 健康检查：<http://127.0.0.1:8000/healthz>

### 3. 构建前端

```bash
cd frontend && npm install && npm run build     # 产物由后端静态托管，刷新即生效
```

开发模式：`npm run dev`（Vite 5173，`/api` 代理到 8000）。

> 与其它项目同时开发时，本项目改用 `8011` 后端 + `5172` 前端，避免端口冲突：
> `uvicorn app.main:app --app-dir backend --port 8011`；
> `VITE_PORT=5172 VITE_API_TARGET=http://127.0.0.1:8011 npm run dev`。
> 后端健康检查路径为 `/healthz`（无 `/api/v1` 前缀）。

### 4. 容器化部署

```bash
cp .env.example .env            # 凭据只从环境变量读取，.env 不入库、不进镜像
docker compose up -d --build
docker compose logs -f
```

访问 <http://127.0.0.1:8012>。镜像为前后端合一：Stage 1 用 `node:20-alpine` 构建前端，Stage 2 用 `python:3.14-slim` 承载 uvicorn + nginx；SQLite 落命名卷 `app-data`，容器重建不丢数据；nginx 已关闭代理缓冲以支持 SSE 流式问答，并将请求体上限设为 25MB。

镜像还包含 `data/` 快照（数据库、知识库上传件与导出件）：卷为空时由镜像内容初始化，因此首次启动即有评测用例与知识资料；`start.sh` 检测到镜像内已有非空数据库时跳过 `init_db` / `seed_demo` 以缩短冷启动，仅在数据库缺失时才执行初始化，因此不会覆盖快照。**重新构建镜像会带回这份快照，删除卷也会回到快照状态**，生产环境写入的数据请使用持久化卷。

### 5. 云托管部署（CloudBase）

仓库根目录的 `cloudbaserc.json` 指定环境与云服务名（`ganguyunlu`），源码推送至 Gitee `main` 后由云托管按根目录 `Dockerfile` 重建。当前演示地址：<https://ganguyunlu-349432-13-1534722327.sh.run.tcloudbase.com>。

- 云托管配置：`MinNum=0`（无访问缩容到零，省资源点）、`Cpu=0.5` / `Mem=1`；平台不接受 `InitialDelaySeconds` 修改（复核始终为 2）。
- 代价：空闲约 30 分钟实例回收，再次访问需要冷启动，首屏可能变慢或短暂 503；服务热时实测响应 0.08–0.11s。若用于对外演示，可临时把 `MinNum` 调为 1 换取秒开，演示后调回 0。
- 数据口径：云端采用镜像内快照，**重建部署会把数据重置为仓库中 `data/` 的快照**（未挂持久化卷）；本地数据有新变化时，需提交并推送 `data/` 才会同步到云端。敏感凭据通过云托管环境变量注入，不进入仓库与镜像。

### 6. 演示账号

| 用户名 | 密码 | 角色 |
| --- | --- | --- |
| admin | admin12345 | 管理员：用户、审计、全部业务 |
| tech01 / tech02 | demo1234 | 技术员：抽取、挂接、建议生成、派工 |
| approver01 / approver02 | demo1234 | 股长：建议审核、指标查看 |
| viewer01 | demo1234 | 查看者：只读，Agent 敏感工具被拒 |

> 以上账号仅供本地演示，部署到任何非本地环境前请更换密钥与口令。

---

## 六、工程实践

| 主题 | 做法 |
| --- | --- |
| 统一响应 | `{code, message, data, trace_id}`，`code=0` 成功；分页 `page/page_size`（上限 100） |
| 错误码 | 4000 参数/状态、4001 完工缺回执、4004 不存在、4010 登录失败、4030 越权、4090 冲突、4220 校验失败、5000 内部错误 |
| 幂等 | 写接口支持 `Idempotency-Key`（巡查创建、派工/完工、建议生成、月报导出、Agent 运行均接入），重复提交返回同一结果 |
| 权限 | 路由层 `require_roles` + 工具层二次校验；菜单权限单一来源（`router/routes.js` 的 `meta.roles` 派生侧栏），不维护两份白名单 |
| 审计 | `trace_id`、`actor`、业务主键、`run_no`/`step_index`、`plan_source`/`llm_model`、`confidence`、`latency_ms`；审核与操作日志只追加 |
| 脱敏 | Agent 运行记录出口递归过滤 `sk-*`、`api_key=`、`Bearer *`；非管理员只能看自己的运行记录 |
| 可观测 | 结构化访问日志落 `logs/app.log`，启动时打印 RAG / Agent 主备链路状态与密钥尾号 |
| 异常 | 全局异常处理 + 未知路径统一响应体；非法日期/月份返回 400 而非 500 |

---

## 七、验证结果

| 验证 | 命令 | 结果 |
| --- | --- | --- |
| 单元/集成测试 | `uv run pytest` | **42 项：40 通过、2 跳过**（依赖在线模型的用例自动跳过） |
| 端到端冒烟 | `uv run python scripts/quality/smoke_test.py` | **33/33 通过** |
| RAG 固定评估 | `uv run python scripts/quality/rag_eval.py` | 27 题：检索命中 100%、有依据回答 100%、资料外拒答 100% |
| 指标复算 | `uv run python scripts/quality/eval.py --split test --metrics all --n 20` | 挂接率 99.4%、定位准确率 100%、严重度一致率 100%、字段级 F1 1.00、JSON 合法率 100%、闭环率 91.4%、贯通时延 2.1h、系统耗时中位数 7.0s |
| Agent 真实运行 | `uv run python scripts/quality/agent_model_evidence.py` | 8 条任务（含 RAG 引用与拒答）全部通过，证据在 `eval/agent/` |
| 双链路降级 | `uv run python scripts/quality/dual_chain_degrade_check.py` | 9/9 通过，主链路与兜底链路互不影响 |

指标口径与原始数据见 `eval/metrics/report.json`、`eval/rag/report.json`、`eval/agent/*.json`，均可由上述脚本重新生成。

---

## 八、关键设计取舍

1. **人机边界分三档**：桩号归一、区间匹配、检索召回、指标复算由机器自动完成；字段抽取、挂接结果、建议措辞、派发对象由机器建议、人确认；确认入库、建议发布、派工/作废/完工、对外报送必须人工决策。
2. **四条强制转人工**：`confidence < 0.75`（逐字段人工改选）、`severity = 重`（双人复核，两条审核日志）、`spec_ref` 缺失（禁用自动生成建议，必须手写）、抽取连续两次失败（停止重试，原文进 badcase）。
3. **SQLite 单文件**：数据规模单机可承载，换取零部署成本与「一个文件即可核对数据」；`DATABASE_URL` 可平滑切换。
4. **混合检索而非纯向量**：规范条文强调精确条号，纯向量易漏；BM25 与向量按 0.55/0.45 融合，权重可调且可同查询对比。
5. **Agent 工具只读**：写操作仍走业务接口与页面，模型不参与状态变更，避免越权与责任不清。
6. **降级而非报错**：模型不可用时 RAG 退回抽取式、Agent 退回本地规划器，页面显示实际来源，不静默失败也不伪造结果。

---

## 九、已知限制

- **P95 响应 11.74s，略高于 10s 目标**：20 条在线样本、本地 CPU 推理，多次复测在 10.4–11.7s 间波动，如实记录未达标；换更快的本地模型或走规则抽取可改善。
- 前端未做按需拆分，Element Plus / ECharts 全量引入，产物体积偏大；本地与内网访问不受影响。
- 检索为进程内计算，规模到百万级片段需替换为专业向量库。
- 演示数据由固定随机种子生成，非真实路况；规范条文为公开文件的节选。
- 抽取质量依赖模型能力，置信度低时依赖人工核对，不追求全自动。

---

## 十、文档

| 文档 | 说明 |
| --- | --- |
| [`docs/道路智慧运维平台设计文档.md`](docs/道路智慧运维平台设计文档.md) | 业务模型、表结构、RAG 与 Agent 详细设计、接口与指标定义（初版设计基线；后续工具扩充、多智能体、MCP、可视化编排与部署以本文、本 README 与 [`CHANGELOG.md`](CHANGELOG.md) 为准） |
| [`docs/智能体流程图.md`](docs/智能体流程图.md) | 单智能体、多智能体与可视化 DAG 的 Mermaid 流程、节点说明、工具与权限子集 |
| [`docs/项目目录结构.md`](docs/项目目录结构.md) | 目录职责、数据三分法与例外白名单、命名约定与「新文件放哪」决策表 |
| [`docs/验收记录_四阶段.md`](docs/验收记录_四阶段.md) / [`docs/迭代说明-项目二.md`](docs/迭代说明-项目二.md) / [`docs/迭代说明-项目三.md`](docs/迭代说明-项目三.md) / [`docs/迭代说明-项目四.md`](docs/迭代说明-项目四.md) | 四阶段验收与迭代过程记录（历史口径，以 README / CHANGELOG 为实现基线） |
| [`CHANGELOG.md`](CHANGELOG.md) / [`VERSION`](VERSION) | 版本变更记录（当前 v1.0.0） |

## 许可

MIT，见 [`LICENSE`](LICENSE)。
