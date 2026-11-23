<template>
  <div class="orch-page">
    <!-- 页头 -->
    <div class="page-head">
      <div>
        <div class="page-head-label">Visual Workflow Builder</div>
        <div class="page-head-title">智能体编排</div>
        <div class="page-head-sub">
          两种编排方式：画布模式可拖拽自定义执行图并试运行；表单配置控制在线问答链路。
        </div>
      </div>
      <div class="page-head-actions">
        <el-radio-group v-model="viewMode" size="small" class="mode-switch">
          <el-radio-button value="canvas">画布编排</el-radio-button>
          <el-radio-button value="form">表单配置</el-radio-button>
        </el-radio-group>
        <el-button :icon="Grid" @click="archVisible = true">七大架构</el-button>
        <el-button v-if="viewMode === 'form' && canManage" type="primary" :icon="Checked" :loading="saving" @click="save">保存编排</el-button>
        <el-tag v-else-if="viewMode === 'form'" size="small" type="info" effect="plain">仅管理员可修改</el-tag>
      </div>
    </div>

    <!-- 画布编排 -->
    <FlowDesigner v-if="viewMode === 'canvas'" />

    <!-- 表单配置 -->
    <div v-else class="orch-grid">
      <el-card shadow="never" class="flow-card">
        <template #header>
          <div class="flow-head">
            <span class="flow-title"><span class="flow-dot"></span> RAG + Agent 执行图</span>
            <span class="muted">单次调用 · 混合检索 · 可选工具扩展</span>
          </div>
        </template>

        <div class="flow-steps">
          <div class="flow-step">
            <div class="step-ico ico-blue"><el-icon :size="20"><ChatDotRound /></el-icon></div>
            <div class="step-meta">
              <div class="step-label">STEP 01</div>
              <div class="step-name">接收问题</div>
              <div class="step-desc">接收用户提问与上下文，组装对话历史</div>
            </div>
            <el-tag size="small" type="success" effect="plain">✓ 必需节点</el-tag>
          </div>

          <div class="flow-arrow">↓</div>

          <div class="flow-step" :class="{ 'step-off': !form.retrieval_enabled }">
            <div class="step-ico ico-green"><el-icon :size="20"><Search /></el-icon></div>
            <div class="step-meta">
              <div class="step-label">STEP 02</div>
              <div class="step-name">知识检索（RAG）</div>
              <div class="step-desc">从规范条文与上传资料中召回 Top-{{ form.top_k }} 相关片段</div>
            </div>
            <el-switch v-model="form.retrieval_enabled" active-text="开启" :disabled="!canManage" />
          </div>

          <div class="flow-arrow">↓</div>

          <div class="flow-step">
            <div class="step-ico ico-orange"><el-icon :size="20"><MagicStick /></el-icon></div>
            <div class="step-meta">
              <div class="step-label">STEP 03</div>
              <div class="step-name">组装回答</div>
              <div class="step-desc">结合检索结果生成答案，标注条文出处</div>
            </div>
            <el-tag size="small" type="success" effect="plain">✓ 必需节点</el-tag>
          </div>
        </div>

        <div class="flow-note">
          <el-icon><InfoFilled /></el-icon>
          当前链路：接收问题 → {{ form.retrieval_enabled ? `知识检索（Top-${form.top_k}）→ ` : '' }}大模型组装回答{{ form.retrieval_enabled ? '，引用可回溯原文' : '（检索已关闭，模型凭自身知识作答）' }}。
          智能体模式下模型还可在回答前自主调用知识检索与业务查询工具。
        </div>
      </el-card>

      <el-card shadow="never" class="conf-card">
        <template #header>
          <div class="flow-head">
            <span class="flow-title">流程配置</span>
            <el-icon class="muted"><Setting /></el-icon>
          </div>
        </template>

        <div class="conf-form">
          <div class="conf-label">智能体名称</div>
          <el-input v-model="form.agent_name" maxlength="50" placeholder="甘谷云路学习助手" :disabled="!canManage" />

          <div class="conf-label">系统提示词</div>
          <el-input
            v-model="form.system_prompt"
            type="textarea"
            :rows="8"
            maxlength="4000"
            show-word-limit
            :disabled="!canManage"
            placeholder="留空使用内置提示词；自定义后问答链路即时生效"
          />
          <div class="conf-tip">定义角色、回答风格与引用规则</div>

          <div class="conf-label">模型温度 <span class="conf-val">{{ Number(form.temperature).toFixed(2) }}</span></div>
          <el-slider v-model="form.temperature" :min="0" :max="1" :step="0.05" :disabled="!canManage" />
          <div class="conf-tip"><span>严谨稳定</span><span>发散灵活</span></div>

          <div class="conf-label">知识检索召回条数（K）</div>
          <el-slider v-model="form.top_k" :min="1" :max="10" :step="1" show-stops :disabled="!canManage" />
          <div class="conf-tip">检索片段越多上下文越全，耗时略增</div>
        </div>
      </el-card>
    </div>

    <!-- 七大智能体架构：选型对照（点击页头按钮弹窗显示，不参与执行） -->
    <el-dialog v-model="archVisible" title="七大智能体架构 · 选型对照" width="1080px" class="arch-dialog" append-to-body>
      <div class="arch-summary">
        <div class="arch-stat stat-done"><b>3</b><span>已落地</span></div>
        <div class="arch-stat stat-part"><b>3</b><span>部分实现 / 借鉴</span></div>
        <div class="arch-stat stat-none"><b>1</b><span>未采用</span></div>
        <div class="arch-summary-text">
          本项目主链路采用 <strong>ReAct</strong>（模型自主选工具 + 多步回灌），扩展能力采用
          <strong>Orchestrator + Workers</strong> 与 <strong>Blackboard</strong>；
          可视化画布提供节点 + 边 + 条件分支的可执行图（图工作流的部分实现）；
          其余架构与评分项无关或会引入额外复杂度，因此只作对比、不做堆叠。
        </div>
      </div>

      <div class="arch-grid">
        <div
          v-for="a in ARCHITECTURES"
          :key="a.key"
          class="arch-item"
          :class="[`state-${a.state}`, { 'is-active': activeArch === a.key }]"
          @click="activeArch = a.key"
        >
          <div class="arch-item-top">
            <span class="arch-no">{{ a.no }}</span>
            <span class="arch-state" :class="`tag-${a.state}`">{{ a.stateText }}</span>
          </div>
          <div class="arch-name">{{ a.name }}</div>
          <div class="arch-en">{{ a.en }}</div>
          <div class="arch-flow">{{ a.flow }}</div>
          <div class="arch-desc">{{ a.desc }}</div>
          <div class="arch-use">适用：{{ a.use }}</div>
        </div>
      </div>

      <div v-if="activeDetail" class="arch-detail">
        <div class="arch-detail-title">
          <span class="arch-detail-no">{{ activeDetail.no }}</span>
          {{ activeDetail.name }} · 本项目对应关系
        </div>
        <div class="arch-detail-row"><span class="arch-detail-label">落地情况</span><span>{{ activeDetail.project }}</span></div>
        <div class="arch-detail-row"><span class="arch-detail-label">代码证据</span><code>{{ activeDetail.evidence }}</code></div>
        <div class="arch-detail-row"><span class="arch-detail-label">选型理由</span><span>{{ activeDetail.why }}</span></div>
      </div>

      <div class="arch-note">
        <el-icon><InfoFilled /></el-icon>
        <span>
          说明：可视化画布是<strong>可配置、可执行的有向图</strong>（顺序 / 条件分支 / 工具与检索节点），但不含循环、检查点与人工审批门，
          故「图工作流引擎」仅记为部分实现；模型自主决定工具调用顺序的是「智能体问答」页（ReAct），多角色协同在「多智能体协同研判」页。
        </span>
      </div>
    </el-dialog>
  </div>
</template>

<script setup>
import { computed, reactive, ref, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { ChatDotRound, Search, MagicStick, Setting, InfoFilled, Checked, Grid } from '@element-plus/icons-vue'
import { platformApi } from '../api'
import FlowDesigner from '../components/FlowDesigner.vue'
import { useAuthStore } from '../stores/auth'

const auth = useAuthStore()
const canManage = computed(() => auth.role === 'admin')

const viewMode = ref('canvas')
const archVisible = ref(false)

// 默认系统提示词：与后端 platform.DEFAULT_SYSTEM_PROMPT 保持一致
// 注意：Knowledge 链路会用编排提示词整体替换内置模板，故此默认值自带引用与防编造约束。
const DEFAULT_SYSTEM_PROMPT = `你是「甘谷云路」公路养护智能助手，服务对象是甘谷县公路养护管理站的技术人员。

回答要求：
1. 优先依据知识库检索到的规范条文与上传资料作答，逐条标注引用编号（如 [1]）及条文出处（规范编号 + 条号）。
2. 资料中有依据时，直接给出结论、处置措施和条文编号，不要再声明“资料不足”。
3. 完全找不到可用依据时，才回答“现有资料不足以回答”，且不得编造条文号、数值或结论。
4. 涉及现场处置建议时，给出可操作步骤，并提示按《公路养护安全作业规程》布设作业区。
5. 可调用路况查询、气象、巡查等业务工具获取实时信息辅助判断；工具数据与现行规范冲突时，以规范为准并说明差异。
6. 回答简明、分点，使用中文。`

const form = reactive({
  agent_name: '甘谷云路学习助手',
  system_prompt: DEFAULT_SYSTEM_PROMPT,
  temperature: 0.3,
  retrieval_enabled: true,
  top_k: 3,
})
const saving = ref(false)

// 七大经典智能体架构（按复杂度递增）。仅用于选型讲解与答辩对照，不参与执行。
const ARCHITECTURES = [
  {
    key: 'single', no: '01', en: 'Single Agent', name: '单智能体',
    flow: '用户 → LLM + 工具 → 回答',
    desc: '一个模型、一条上下文、少量工具，循环处理输入，不做任务拆分与角色交接。',
    use: '任务边界清晰、工具少、无需交接',
    state: 'none', stateText: '未单独采用',
    project: '表单模式的 3 步执行图（接收问题 → 知识检索 → 组装回答）是单智能体固定链路示意；本项目问答链路直接采用 ReAct 工具循环，未把「无工具单智能体」单独成模块。',
    evidence: 'OrchestrationView.vue（表单执行图）；services/agent.py:run_agent',
    why: '纯单智能体体现不出「模型自主选工具 + 有依赖多步调用」，覆盖评分项不足，故起点即 ReAct。',
  },
  {
    key: 'react', no: '02', en: 'ReAct（Reason + Act）', name: '推理 - 行动循环',
    flow: 'Thought → Action → Observation → Thought → …',
    desc: '模型边推理边调工具，工具真实结果回灌同一条 messages 链，再决定下一步。',
    use: '查什么、查几步无法预先写死的开放性任务',
    state: 'done', stateText: '已落地 · 主链路',
    project: 'tool_choice="auto" + role=tool 回灌，最多 5 步，RAG 与多个业务工具统一由模型规划循环编排；模型不可用时降级本地规则规划器。',
    evidence: 'services/agent.py:_run_agent_loop / run_agent；mcp/registry.py:TOOLS',
    why: '最贴合「模型自主选工具 + 有依赖多步调用」，问答链路即时生效、可控可审计。',
  },
  {
    key: 'plan', no: '03', en: 'Plan & Execute', name: '规划 - 执行分离',
    flow: 'Planner 出计划 → Executor 逐步执行 → 回写修订',
    desc: '先由规划器拆出完整步骤清单，执行器按清单执行，必要时把新信息回灌修订计划。',
    use: '步骤可预先枚举、需要显式计划与进度跟踪的复杂任务',
    state: 'part', stateText: '部分借鉴',
    project: '多智能体协调 Agent 由模型产出 JSON 派发计划（任务 + depends_on 依赖），但子 Agent 各自仍可自主调工具，不是无脑 Executor。',
    evidence: 'services/multi_agent.py:COORDINATOR_PROMPT / parse_plan / default_plan',
    why: '完全预生成计划会削弱「据真实工具结果动态修正」的能力，与多步依赖要求冲突，故只借鉴计划环节。',
  },
  {
    key: 'orch', no: '04', en: 'Orchestrator + Workers', name: '协调者 - 专业工人',
    flow: '协调 Agent → [数据员 ∥ 气象员] → 规程员 → 审核员',
    desc: '一个协调者拆任务，多个专业子 Agent 各有独立 system prompt、messages 链与专属工具，最后汇总。',
    use: '一个任务跨多类数据源、需要不同知识与权限边界',
    state: 'done', stateText: '已落地 · 扩展',
    project: '5 角色：协调 / 数据员 / 气象员 / 规程员 / 审核；两批并行子 Agent、各自域内工具、父子运行记录。',
    evidence: 'services/multi_agent.py:WORKER_ROLES / _coordinator / _worker；/multi-agent',
    why: '解决上下文与责任边界：数据、气象、规程的提示词与容错要求差异大，塞进一个 prompt 会互相干扰。',
  },
  {
    key: 'router', no: '05', en: 'Router + Skills', name: '路由 - 技能',
    flow: '输入 → Router 分类 → Skill A / B / C → 输出',
    desc: '先用分类步骤判断任务类型，再分发给专门提示词或技能模块，共享同一个 Agent 上下文。',
    use: '任务类别界限清晰、可共享上下文的问答分流',
    state: 'part', stateText: '部分借鉴',
    project: '没有独立的路由模型；由 tool_choice="auto" 在工具 schema 中动态选择，效果等价于「按任务选能力」。画布的条件分支提供显式分流。',
    evidence: 'services/agent.py:tool_choice；mcp/registry.py:TOOL_SCHEMAS；FlowDesigner（condition 节点）',
    why: '多加一层分类模型只增加一次调用耗时，硬编码分类规则反而违背「模型自主决策」。',
  },
  {
    key: 'blackboard', no: '06', en: 'Blackboard', name: '共享黑板',
    flow: 'Agent A / B / C ⇄ 共享事实板 ⇄ 控制器按依赖调度',
    desc: '多个 Agent 不直接互发消息，而是读写同一份共享状态，由控制器按依赖激活下一步。',
    use: '多角色基于彼此中间结果协作、需要依赖顺序的复杂研判',
    state: 'done', stateText: '已落地 · 扩展',
    project: 'blackboard 共享事实板 + depends_on：规程员读取数据员查到的真实结果后改写检索词，审核员读全部事实做失败与引用裁决。',
    evidence: 'services/multi_agent.py:blackboard / depends_on；models/multi_agent_entities.py',
    why: '这是本项目「Agent 间消息传递」的具体实现，也是多步依赖在多角色场景下的延伸。',
  },
  {
    key: 'graph', no: '07', en: 'Graph / Workflow Engine', name: '图工作流引擎',
    flow: 'Start → 节点 A → 条件分支 → [B ∥ C] → 检查点 → End',
    desc: '用节点与边建模执行，支持条件分支、并行、循环、重试、检查点与人工审批门。',
    use: '需要回滚、审计、人工介入的企业级或强合规流程',
    state: 'part', stateText: '部分实现',
    project: '画布以节点 + 边表达真实执行计划（开始 / 检索 / 工具 / 条件分支 / 大模型 / 输出），按拓扑序执行并逐步记录轨迹，支持条件分支与试运行；但不含并行调度、循环、重试、检查点与人工审批。',
    evidence: 'components/FlowDesigner.vue；api/agent_flow_api.py（validate/run）；services/agent.py（停止条件）',
    why: '全量状态机引擎会引入额外复杂度且无对应评分收益，故实现「可视化编排 + 可执行 DAG + 试运行」这一层。',
  },
]
const activeArch = ref('react')
const activeDetail = computed(() => ARCHITECTURES.find((a) => a.key === activeArch.value) || null)

onMounted(async () => {
  try {
    const d = await platformApi.getOrchestration()
    form.agent_name = d.agent_name || '甘谷云路学习助手'
    form.system_prompt = d.system_prompt || DEFAULT_SYSTEM_PROMPT
    form.temperature = Number(d.temperature ?? 0.3)
    form.retrieval_enabled = d.retrieval_enabled !== false
    form.top_k = Number(d.top_k ?? 3)
  } catch (err) { /* 使用默认配置 */ }
})

async function save() {
  saving.value = true
  try {
    await platformApi.saveOrchestration({ ...form })
    ElMessage.success('编排配置已保存，对在线问答与智能体即时生效')
  } finally {
    saving.value = false
  }
}
</script>

<style scoped>
.orch-page { max-width: 1600px; margin: 0 auto; }
.page-head-actions { display: flex; align-items: center; gap: 8px; align-self: flex-end; }
.mode-switch { margin-right: 4px; flex: none; flex-wrap: nowrap; white-space: nowrap; }
.mode-switch :deep(.el-radio-button) { white-space: nowrap; }

.orch-grid { display: grid; grid-template-columns: 1.5fr 1fr; gap: 16px; align-items: start; }
@media (max-width: 960px) { .orch-grid { grid-template-columns: 1fr; } }

.flow-head { display: flex; align-items: center; gap: 10px; }
.flow-title { font-size: 15px; font-weight: 600; display: inline-flex; align-items: center; gap: 8px; }
.flow-dot { width: 8px; height: 8px; border-radius: 50%; background: #22c55e; }
.flow-steps { display: flex; flex-direction: column; padding: 6px 4px; }
.flow-step { display: flex; align-items: center; gap: 14px; border: 1px solid var(--zk-border); border-radius: 10px; padding: 14px 16px; background: #fff; transition: opacity .2s; }
.flow-step.step-off { opacity: .5; }
.flow-arrow { text-align: center; color: #c4c9d4; padding: 2px 0; }
.step-ico { width: 42px; height: 42px; border-radius: 10px; display: inline-flex; align-items: center; justify-content: center; flex: none; }
.ico-blue { background: #eef5fa; color: #2f6b9d; }
.ico-green { background: #e8f8ef; color: #12805a; }
.ico-orange { background: #fff4e6; color: #f59e0b; }
.step-meta { flex: 1; min-width: 0; }
.step-label { font-size: 10.5px; letter-spacing: 1px; color: var(--zk-text-3); }
.step-name { font-size: 14.5px; font-weight: 600; margin: 2px 0; }
.step-desc { font-size: 12px; color: var(--zk-text-2); }
.flow-note { display: flex; gap: 8px; align-items: flex-start; margin-top: 14px; padding: 10px 12px; background: #fafafa; border: 1px dashed var(--zk-border); border-radius: 8px; font-size: 12px; color: var(--zk-text-2); line-height: 1.7; }
.conf-form { display: flex; flex-direction: column; }
.conf-label { font-size: 13px; font-weight: 600; margin: 14px 0 8px; }
.conf-label:first-child { margin-top: 0; }
.conf-val { color: #27587f; float: right; }
.conf-tip { display: flex; justify-content: space-between; font-size: 11.5px; color: var(--zk-text-3); margin-top: 4px; }
.muted { color: var(--zk-text-3); font-size: 12px; }

/* ===== 七大智能体架构 · 弹窗 ===== */
.arch-dialog :deep(.el-dialog__body) { max-height: 70vh; overflow-y: auto; padding-top: 8px; }
.arch-summary { display: flex; align-items: center; gap: 16px; flex-wrap: wrap; padding: 2px 0 16px; border-bottom: 1px dashed var(--zk-border); }
.arch-stat { display: flex; flex-direction: column; align-items: center; min-width: 68px; padding: 8px 12px; border-radius: 8px; }
.arch-stat b { font-size: 22px; line-height: 1.15; }
.arch-stat span { font-size: 11.5px; margin-top: 2px; }
.stat-done { background: #e8f8ef; color: #12805a; }
.stat-part { background: #eef5fa; color: #2f6b9d; }
.stat-none { background: #f4f4f5; color: #909399; }
.arch-summary-text { flex: 1; min-width: 280px; font-size: 12.5px; line-height: 1.8; color: var(--zk-text-2); }
.arch-summary-text strong { color: #303133; }
.arch-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(250px, 1fr)); gap: 12px; margin-top: 16px; }
.arch-item { display: flex; flex-direction: column; cursor: pointer; border: 1px solid var(--zk-border); border-left-width: 3px; border-radius: 10px; padding: 14px; background: #fff; transition: box-shadow .18s, transform .18s; }
.arch-item:hover { box-shadow: 0 4px 14px rgba(0,0,0,.07); transform: translateY(-1px); }
.arch-item.is-active { border-color: #2f6b9d; box-shadow: 0 0 0 2px rgba(47,107,157,.12); }
.arch-item.state-done { border-left-color: #12805a; }
.arch-item.state-part { border-left-color: #2f6b9d; }
.arch-item.state-none { border-left-color: #c4c9d4; }
.arch-item-top { display: flex; align-items: center; justify-content: space-between; }
.arch-no { font-size: 12px; color: var(--zk-text-3); letter-spacing: 1px; }
.arch-state { font-size: 11px; padding: 2px 8px; border-radius: 10px; white-space: nowrap; }
.tag-done { background: #e8f8ef; color: #12805a; }
.tag-part { background: #eef5fa; color: #2f6b9d; }
.tag-none { background: #f4f4f5; color: #909399; }
.arch-name { font-size: 15px; font-weight: 600; margin-top: 10px; }
.arch-en { font-size: 11.5px; color: var(--zk-text-3); margin-top: 2px; }
.arch-flow { font-family: ui-monospace, SFMono-Regular, Consolas, monospace; font-size: 11.5px; line-height: 1.6; background: #f7f8fa; color: #27587f; border-radius: 6px; padding: 8px 10px; margin: 10px 0; word-break: break-all; }
.arch-desc { font-size: 12px; color: var(--zk-text-2); line-height: 1.7; flex: 1; }
.arch-use { font-size: 11.5px; color: var(--zk-text-3); margin-top: 8px; line-height: 1.6; }
.arch-detail { margin-top: 16px; padding: 14px 16px; border: 1px solid #d9e6ff; background: #f7fbfe; border-radius: 10px; }
.arch-detail-title { display: flex; align-items: center; gap: 8px; font-size: 14px; font-weight: 600; margin-bottom: 8px; }
.arch-detail-no { font-size: 11px; color: #2f6b9d; background: #eef5fa; padding: 1px 7px; border-radius: 8px; }
.arch-detail-row { display: flex; gap: 10px; font-size: 12.5px; line-height: 1.85; margin-top: 4px; }
.arch-detail-label { flex: none; width: 64px; color: var(--zk-text-3); }
.arch-detail-row code { font-family: ui-monospace, SFMono-Regular, Consolas, monospace; font-size: 11.5px; background: #eef5fa; color: #27587f; padding: 1px 6px; border-radius: 4px; word-break: break-all; }
.arch-note { display: flex; gap: 8px; align-items: flex-start; margin-top: 14px; padding: 10px 12px; background: #fafafa; border: 1px dashed var(--zk-border); border-radius: 8px; font-size: 12px; color: var(--zk-text-2); line-height: 1.8; }
.arch-note .el-icon { flex: none; margin-top: 3px; }
@media (max-width: 960px) { .arch-summary-text { min-width: 100%; } }
</style>
