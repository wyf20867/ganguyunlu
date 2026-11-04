# 更新日志

## v1.0.0（2026-11-04）

四阶段验收版本（传统 FastAPI → +RAG → +Agent → 综合项目）。

### 新增

- 知识库资料**版本更新**接口 `PUT /api/v1/knowledge/files/{file_no}`：覆盖存储、删除旧分块、按新内容重建索引（R-08 修改后同步）。
- 检索权重参数 `bm25_weight`（0~1，默认 `RAG_BM25_WEIGHT=0.55`），响应回显 `weights`、`query_expansion`，支持同一查询对比关键词/向量两种排序。
- Agent 运行记录 `stop_reason`（正常结束 / 达到最大步数 / 预算用尽 / 模型失败），接口与页面均可查看（A-07）。
- 运行记录递归脱敏（`sk-*`、`api_key=`、`Bearer *`），避免把密钥写入展示层（A-07）。
- `scripts/start_mysql.ps1` 改为 WMI 拉起 + 端口轮询 + 失败日志回显，并限制只监听 `127.0.0.1`；新增 `-Foreground` 调试模式。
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
